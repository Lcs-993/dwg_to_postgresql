from pathlib import Path
import argparse
import os
import sys
import time
from datetime import datetime
from typing import List, Dict, Any

from dotenv import load_dotenv
from tqdm import tqdm

from .filtro_layers import carregar_layers
from .conversor_dxf import (
    converter_dwg_para_dxf,
    localizar_oda_converter,
    RAIZ_APLICACAO,
)
from .leitor_dxf import extrair_entidades
from .saida_shapefile import escrever_todos
from .checkpoint import (
    carregar_checkpoint,
    salvar_checkpoint,
    assinatura_arquivo,
)


LINHA = '=' * 60
SUBLINHA = '-' * 60


def _formatar_numero(valor: int) -> str:
    """Formata inteiros com separador de milhar no padrão brasileiro."""
    return f"{valor:,}".replace(',', '.')


def _formatar_duracao(segundos: float) -> str:
    """Formata uma duração em segundos de forma legível."""
    if segundos < 60:
        return f"{segundos:.1f} s".replace('.', ',')

    total = int(round(segundos))
    minutos, resto = divmod(total, 60)
    horas, minutos = divmod(minutos, 60)

    if horas:
        return f"{horas}h {minutos:02d}min {resto:02d}s"
    return f"{minutos}min {resto:02d}s"


def _criar_parser() -> argparse.ArgumentParser:
    """Cria o parser de argumentos de linha de comando."""
    parser = argparse.ArgumentParser(
        prog='src.main',
        description='Pipeline DWG -> Shapefile (ODA + ezdxf + geopandas).',
    )
    parser.add_argument(
        '--reprocessar', '--todos',
        dest='reprocessar',
        action='store_true',
        help='reprocessa TODOS os DWGs, ignorando o checkpoint',
    )
    parser.add_argument(
        '--apenas-mudancas',
        dest='reprocessar',
        action='store_false',
        help='processa apenas arquivos novos ou modificados (padrão)',
    )
    parser.set_defaults(reprocessar=False)
    return parser


def _imprimir_detalhe_arquivos(resultados: List[Dict[str, Any]]):
    """Exibe o resultado individual de cada arquivo da execução."""
    print(SUBLINHA)
    print(f" Detalhe por arquivo ({_formatar_numero(len(resultados))}):")

    for r in resultados:
        status = r['status']

        if status == 'SUCESSO':
            rotulo = '[OK]'
            detalhe = (
                f"pontos: {_formatar_numero(r['qtd_pontos'])}  "
                f"linhas: {_formatar_numero(r['qtd_linhas'])}  "
                f"polígonos: {_formatar_numero(r['qtd_poligonos'])}"
            )
            duracao = r.get('duracao', 0)
            if duracao:
                detalhe += f"  tempo: {_formatar_duracao(duracao)}"
        elif status == 'IGNORADO':
            rotulo = '[IGNORADO]'
            detalhe = 'sem alterações desde o último processamento'
        else:
            rotulo = '[ERRO]'
            detalhe = f"motivo: {r['mensagem_erro']}"

        print(f"   {rotulo:<10} {r['nome_arquivo']}")
        print(f"   {'':<10} {detalhe}")


def _imprimir_resumo(
    resultados: List[Dict[str, Any]],
    duracao_total: float,
    arquivo_log: Path,
    reprocessar: bool = False,
):
    """Exibe o resumo final do processamento no console."""
    sucessos = [r for r in resultados if r['status'] == 'SUCESSO']
    ignorados = [r for r in resultados if r['status'] == 'IGNORADO']
    erros = [r for r in resultados if r['status'] == 'ERRO']

    total_pontos = sum(r['qtd_pontos'] for r in sucessos)
    total_linhas = sum(r['qtd_linhas'] for r in sucessos)
    total_poligonos = sum(r['qtd_poligonos'] for r in sucessos)

    print()
    print(LINHA)
    print(' RESUMO DO PROCESSAMENTO'.center(60))
    print(LINHA)
    print(
        " Modo .......................: "
        + ('Reprocessar todos' if reprocessar else 'Apenas novos/alterados')
    )
    print(f" Arquivos encontrados ......: {_formatar_numero(len(resultados))}")
    print(f"   Sucesso .................: {_formatar_numero(len(sucessos))}")
    print(f"   Ignorados (sem mudança) .: {_formatar_numero(len(ignorados))}")
    print(f"   Erros ...................: {_formatar_numero(len(erros))}")
    print(f" Tempo total ...............: {_formatar_duracao(duracao_total)}")
    print(SUBLINHA)

    if sucessos:
        print(' Entidades gravadas nesta execução:')
        print(f"   Pontos ..................: {_formatar_numero(total_pontos)}")
        print(f"   Linhas ..................: {_formatar_numero(total_linhas)}")
        print(f"   Polígonos ...............: {_formatar_numero(total_poligonos)}")
    else:
        print(' Nenhum arquivo processado nesta execução.')

    print(SUBLINHA)
    print(f" Log de checkpoint .........: {arquivo_log.resolve()}")

    _imprimir_detalhe_arquivos(resultados)

    print(LINHA)
    if erros:
        print(' RESULTADO: processamento finalizado COM ERROS.')
    else:
        print(' RESULTADO: processamento concluído sem erros.')
    print(LINHA)
    print()


def main(argv: List[str] | None = None) -> int:
    argumentos = _criar_parser().parse_args(argv)
    reprocessar = argumentos.reprocessar

    inicio_execucao = time.perf_counter()

    if not Path('.env').exists():
        print(
            "[AVISO] Arquivo .env não encontrado; usando os valores padrão "
            "(veja .env.example)."
        )
    load_dotenv()

    pasta_entrada = Path(os.getenv('PASTA_ENTRADA', './entrada'))
    pasta_dxf_temp = Path(os.getenv('PASTA_DXF_TEMP', './dxf_temp'))
    pasta_saida_shp = Path(os.getenv('PASTA_SAIDA_SHAPEFILE', './saida_shp'))
    pasta_logs = Path(os.getenv('PASTA_LOGS', './logs'))
    arquivo_layers = Path(os.getenv('ARQUIVO_LAYERS', './config/layers.txt'))
    arquivo_log = Path(os.getenv('ARQUIVO_LOG', './logs/processamento.csv'))
    oda_configurado = os.getenv(
        'ODA_CONVERTER_PATH', './ODAFileConverter.exe'
    )

    # Criar pastas necessárias
    for p in [pasta_dxf_temp, pasta_saida_shp, pasta_logs]:
        p.mkdir(parents=True, exist_ok=True)

    # Verificar pasta de entrada
    if not pasta_entrada.is_dir():
        print(f"[ERRO] Pasta de entrada não encontrada: {pasta_entrada.resolve()}")
        print("       Ajuste a variável PASTA_ENTRADA no arquivo .env.")
        return 1

    # Localizar o ODA File Converter (configurado ou instalação padrão)
    oda_path = localizar_oda_converter(oda_configurado)
    if oda_path is None:
        print("[ERRO] ODA File Converter não encontrado.")
        print(f"       Caminho configurado: {oda_configurado}")
        print("       Mantenha a pasta de instalação dentro da aplicação, por exemplo:")
        print(
            f"         {RAIZ_APLICACAO / 'ODA' / 'ODAFileConverter <versão>' / 'ODAFileConverter.exe'}"
        )
        print("       e ajuste ODA_CONVERTER_PATH no arquivo .env se necessário.")
        return 1
    print(f"ODA File Converter: {oda_path}")

    if reprocessar:
        print("Modo: reprocessar TODOS os arquivos (checkpoint ignorado).")
    else:
        print("Modo: processar apenas arquivos novos ou alterados.")

    # Carregar camadas permitidas
    layers_dict = carregar_layers(arquivo_layers)
    layers_permitidas = set(layers_dict.keys())

    if not layers_permitidas:
        print("Aviso: nenhuma layer permitida encontrada em layers.txt")

    # Carregar checkpoint (log de processamento anterior)
    checkpoint = carregar_checkpoint(arquivo_log)
    registros_log = list(checkpoint.values())

    # Listar DWGs na pasta de entrada
    pasta_entrada_abs = pasta_entrada.resolve()
    print(f"\nProcurando DWGs em: {pasta_entrada_abs}")

    dwgs = sorted(set(
        list(pasta_entrada.glob('*.dwg')) + list(pasta_entrada.glob('*.DWG'))
    ))

    print(f"Arquivos .dwg/.DWG encontrados: {len(dwgs)}")
    for d in dwgs:
        print(f"  - {d.name}")

    if not dwgs:
        print("\nNenhum DWG para processar.")
        return 0

    results: List[Dict[str, Any]] = []

    for dwg in tqdm(
        dwgs, desc="Processando DWGs", unit="arq", disable=None
    ):
        nome = dwg.name
        mtime, tamanho = assinatura_arquivo(dwg)
        inicio_arquivo = time.perf_counter()

        # Verificar checkpoint para decidir se processa
        ja_processado = nome in checkpoint
        registro_anterior = checkpoint.get(nome, {})
        status_anterior = registro_anterior.get('status', '')
        mtime_antigo = registro_anterior.get('ultima_modificacao_dwg', '')
        tamanho_antigo = registro_anterior.get('tamanho_dwg_bytes', '')

        pular = False

        if (
            not reprocessar
            and ja_processado
            and status_anterior == 'SUCESSO'
        ):
            if str(mtime) == mtime_antigo and str(tamanho) == str(tamanho_antigo):
                pular = True

        if pular:
            tqdm.write(f"[IGNORADO] {nome} (já processado e sem alterações)")
            results.append({
                'nome_arquivo': nome,
                'status': 'IGNORADO',
                'qtd_pontos': 0,
                'qtd_linhas': 0,
                'qtd_poligonos': 0,
                'mensagem_erro': '',
                'duracao': 0.0,
            })
            continue

        # Variáveis de controle do processamento deste arquivo
        mensagem_erro = ''
        qtd_pontos = 0
        qtd_linhas = 0
        qtd_poligonos = 0
        status = 'SUCESSO'
        caminho_dxf = None

        try:
            # 1. Converter DWG -> DXF temporário
            caminho_dxf = converter_dwg_para_dxf(
                dwg, pasta_dxf_temp, oda_path
            )
            if not caminho_dxf or not caminho_dxf.exists():
                raise RuntimeError("Falha na conversão DWG -> DXF")

            # 2. Ler DXF e extrair entidades
            entidades = extrair_entidades(caminho_dxf, layers_permitidas)

            # 3. Marcar source_file em cada feature
            for reg in entidades['pontos']:
                reg['source_file'] = nome
            for reg in entidades['linhas']:
                reg['source_file'] = nome
            for reg in entidades['poligonos']:
                reg['source_file'] = nome

            qtd_pontos = len(entidades['pontos'])
            qtd_linhas = len(entidades['linhas'])
            qtd_poligonos = len(entidades['poligonos'])

            # 4. Escrever/atualizar shapefiles
            #    (remove registros antigos do mesmo source_file)
            escrever_todos(
                pasta_saida_shp,
                entidades['pontos'],
                entidades['linhas'],
                entidades['poligonos'],
                nome,
            )

            tqdm.write(
                f"[OK] {nome} "
                f"(pontos={qtd_pontos}, linhas={qtd_linhas}, "
                f"polígonos={qtd_poligonos})"
            )

        except Exception as e:
            status = 'ERRO'
            mensagem_erro = str(e)
            tqdm.write(f"[ERRO] {nome}: {mensagem_erro}")

        finally:
            # 5. Limpar DXF temporário
            if caminho_dxf is not None and Path(caminho_dxf).exists():
                try:
                    Path(caminho_dxf).unlink()
                except Exception:
                    pass

        duracao_arquivo = time.perf_counter() - inicio_arquivo

        # 6. Atualizar registro no log/checkpoint
        novo_registro = {
            'nome_arquivo': nome,
            'data_processamento': datetime.now().strftime('%Y-%m-%d %H:%M:%S'),
            'status': status,
            'qtd_pontos': qtd_pontos,
            'qtd_linhas': qtd_linhas,
            'qtd_poligonos': qtd_poligonos,
            'ultima_modificacao_dwg': str(mtime),
            'tamanho_dwg_bytes': tamanho,
            'hash_dwg': '',
            'mensagem_erro': mensagem_erro,
        }

        # Substituir registro anterior do mesmo arquivo (se existir)
        registros_log = [
            r for r in registros_log if r.get('nome_arquivo') != nome
        ]
        registros_log.append(novo_registro)
        checkpoint[nome] = novo_registro

        # Salvar checkpoint após cada arquivo (resiliência a interrupções)
        salvar_checkpoint(arquivo_log, registros_log)

        results.append({
            'nome_arquivo': nome,
            'status': status,
            'qtd_pontos': qtd_pontos,
            'qtd_linhas': qtd_linhas,
            'qtd_poligonos': qtd_poligonos,
            'mensagem_erro': mensagem_erro,
            'duracao': duracao_arquivo,
        })

    duracao_total = time.perf_counter() - inicio_execucao
    _imprimir_resumo(results, duracao_total, arquivo_log, reprocessar)

    return 0 if not any(r['status'] == 'ERRO' for r in results) else 1


if __name__ == '__main__':
    sys.exit(main())
