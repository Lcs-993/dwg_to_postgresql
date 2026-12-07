from pathlib import Path
import subprocess
import shutil
from typing import Optional


# Raiz da aplicação (pasta que contém src/, entrada/, ODA/ etc.)
RAIZ_APLICACAO = Path(__file__).resolve().parent.parent


def localizar_oda_converter(caminho_informado: str | Path) -> Optional[Path]:
    """
    Localiza o executável do ODA File Converter dentro da aplicação.

    1. Usa o caminho informado, se ele existir. Caminhos relativos são
       resolvidos a partir da raiz da aplicação.
    2. Caso contrário, procura o executável nas pastas ODA/ do projeto
       (instalação portátil mantida junto com a aplicação).

    Retorna o caminho do executável ou None se não encontrar.
    """
    caminho = Path(caminho_informado)
    if not caminho.is_absolute():
        caminho = RAIZ_APLICACAO / caminho

    if caminho.is_file():
        return caminho

    padroes = [
        'ODA/ODAFileConverter.exe',
        'ODA/ODAFileConverter*/ODAFileConverter.exe',
        'ODAFileConverter.exe',
        'ODAFileConverter*/ODAFileConverter.exe',
    ]

    candidatos: list[Path] = []
    for padrao in padroes:
        candidatos.extend(RAIZ_APLICACAO.glob(padrao))

    if candidatos:
        # Usa a versão mais recente encontrada
        return sorted(candidatos)[-1]

    return None


def converter_dwg_para_dxf(
    caminho_dwg: str | Path,
    pasta_saida: str | Path,
    oda_converter_path: str | Path
) -> Optional[Path]:
    """
    Converte um único DWG para DXF usando o ODA File Converter.

    Como o ODA File Converter opera em pastas (entrada e saída), este método:
    1. Copia o DWG alvo para uma pasta temporária isolada dentro de pasta_saida.
    2. Chama o conversor.
    3. Localiza o DXF gerado na pasta de saída.
    4. Remove a pasta temporária de entrada.

    Retorna o caminho do DXF gerado ou None em caso de falha.
    Lança RuntimeError com uma mensagem clara quando a conversão falha.
    """
    caminho_dwg = Path(caminho_dwg)
    pasta_saida = Path(pasta_saida)
    pasta_saida.mkdir(parents=True, exist_ok=True)

    nome_dxf = caminho_dwg.stem + '.dxf'
    dxf_gerado = pasta_saida / nome_dxf

    # Remove DXF de execuções anteriores para não confundir o resultado
    dxf_gerado.unlink(missing_ok=True)

    pasta_entrada_temp = pasta_saida / '_entrada_temp'
    pasta_entrada_temp.mkdir(parents=True, exist_ok=True)

    # Copia apenas o DWG alvo para a pasta de entrada temporária
    shutil.copy2(caminho_dwg, pasta_entrada_temp / caminho_dwg.name)

    try:
        cmd = [
            str(oda_converter_path),
            str(pasta_entrada_temp),
            str(pasta_saida),
            'ACAD2010',   # versão de saída DXF
            'DXF',        # formato de saída
            '0',          # não recursivo
            '0',          # sem auditoria
        ]

        try:
            resultado = subprocess.run(
                cmd,
                capture_output=True,
                text=True,
                timeout=300,
            )
        except FileNotFoundError as e:
            raise RuntimeError(
                f"ODA File Converter não encontrado em: {oda_converter_path}"
            ) from e
        except subprocess.TimeoutExpired as e:
            raise RuntimeError(
                "ODA File Converter excedeu o tempo limite de 300s"
            ) from e

        if dxf_gerado.exists():
            return dxf_gerado

        # Fallback: buscar por stem em caso de nome diferente
        for arquivo in pasta_saida.iterdir():
            if (
                arquivo.stem == caminho_dwg.stem
                and arquivo.suffix.lower() == '.dxf'
            ):
                return arquivo

        detalhe = ''
        if resultado.returncode != 0:
            saida = (resultado.stderr or resultado.stdout or '').strip()
            detalhe = f" (código {resultado.returncode}"
            if saida:
                detalhe += f": {saida}"
            detalhe += ')'

        raise RuntimeError(f"ODA File Converter não gerou DXF{detalhe}")

    finally:
        # Remove pasta temporária de entrada
        shutil.rmtree(pasta_entrada_temp, ignore_errors=True)
