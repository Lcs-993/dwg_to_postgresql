from pathlib import Path
import os
from datetime import datetime
from dotenv import load_dotenv
from tqdm import tqdm

from .filtro_layers import carregar_layers
from .conversor_dxf import converter_dwg_para_dxf
from .leitor_dxf import extrair_entidades
from .saida_shapefile import escrever_todos
from .checkpoint import (
    carregar_checkpoint,
    salvar_checkpoint,
    assinatura_arquivo,
)


def main():
    load_dotenv()

    pasta_entrada = Path(os.getenv('PASTA_ENTRADA', './entrada'))
    pasta_dxf_temp = Path(os.getenv('PASTA_DXF_TEMP', './dxf_temp'))
    pasta_saida_shp = Path(os.getenv('PASTA_SAIDA_SHAPEFILE', './saida_shp'))
    pasta_logs = Path(os.getenv('PASTA_LOGS', './logs'))
    arquivo_layers = Path(os.getenv('ARQUIVO_LAYERS', './config/layers.txt'))
    arquivo_log = Path(os.getenv('ARQUIVO_LOG', './logs/processamento.csv'))
    oda_path = Path(os.getenv('ODA_CONVERTER_PATH', './ODAFileConverter.exe'))

    # Criar pastas necessárias
    for p in [pasta_dxf_temp, pasta_saida_shp, pasta_logs]:
        p.mkdir(parents=True, exist_ok=True)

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
    print(f"Pasta existe: {pasta_entrada.exists()}")

    dwgs = sorted(set(
        list(pasta_entrada.glob('*.dwg')) + list(pasta_entrada.glob('*.DWG'))
    ))

    print(f"Arquivos .dwg/.DWG encontrados: {len(dwgs)}")
    for d in dwgs:
        print(f"  - {d.name}")

    for dwg in tqdm(dwgs, desc="Processando DWGs"):
        nome = dwg.name
        mtime, tamanho = assinatura_arquivo(dwg)

        # Verificar checkpoint para decidir se processa
        ja_processado = nome in checkpoint
        registro_anterior = checkpoint.get(nome, {})
        status_anterior = registro_anterior.get('status', '')
        mtime_antigo = registro_anterior.get('ultima_modificacao_dwg', '')
        tamanho_antigo = registro_anterior.get('tamanho_dwg_bytes', '')

        pular = False
        reprocessar = False

        if ja_processado and status_anterior == 'SUCESSO':
            if str(mtime) == mtime_antigo and str(tamanho) == str(tamanho_antigo):
                pular = True
            else:
                reprocessar = True
        elif ja_processado and status_anterior == 'ERRO':
            reprocessar = True
        else:
            reprocessar = True  # arquivo novo

        if pular:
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
            caminho_dxf = converter_dwg_para_dxf(dwg, pasta_dxf_temp, oda_path)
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

            # 4. Escrever/atualizar shapefiles (remove registros antigos do mesmo source_file)
            escrever_todos(
                pasta_saida_shp,
                entidades['pontos'],
                entidades['linhas'],
                entidades['poligonos'],
                nome,
            )

        except Exception as e:
            status = 'ERRO'
            mensagem_erro = str(e)
            print(f"Erro processando {nome}: {e}")
        finally:
            # 5. Limpar DXF temporário
            if caminho_dxf is not None and Path(caminho_dxf).exists():
                try:
                    Path(caminho_dxf).unlink()
                except Exception:
                    pass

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

        # Salvar checkpoint após cada arquivo (resiliência contra interrupções)
        salvar_checkpoint(arquivo_log, registros_log)

    print("Processamento concluído.")


if __name__ == '__main__':
    main()