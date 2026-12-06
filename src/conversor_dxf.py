from pathlib import Path
import subprocess
import shutil
from typing import Optional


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
    """
    caminho_dwg = Path(caminho_dwg)
    pasta_saida = Path(pasta_saida)
    pasta_saida.mkdir(parents=True, exist_ok=True)

    nome_dxf = caminho_dwg.stem + '.dxf'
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

        resultado = subprocess.run(
            cmd,
            capture_output=True,
            text=True,
            timeout=300,
        )

        if resultado.returncode != 0:
            print(
                f"Aviso: ODA converter retornou código {resultado.returncode} "
                f"para {caminho_dwg.name}"
            )
            if resultado.stderr:
                print(resultado.stderr.strip())

        # Procura o DXF gerado na pasta de saída
        dxf_gerado = pasta_saida / nome_dxf
        if dxf_gerado.exists():
            return dxf_gerado

        # Fallback: buscar por stem em caso de nome diferente
        for arquivo in pasta_saida.iterdir():
            if (
                arquivo.stem == caminho_dwg.stem
                and arquivo.suffix.lower() == '.dxf'
            ):
                return arquivo

        return None

    finally:
        # Remove pasta temporária de entrada
        shutil.rmtree(pasta_entrada_temp, ignore_errors=True)