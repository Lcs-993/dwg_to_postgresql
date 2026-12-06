from pathlib import Path
import csv
from typing import Dict, Tuple


def carregar_checkpoint(caminho_csv: str | Path) -> Dict[str, dict]:
    """
    Carrega o log de checkpoint existente.
    Retorna dicionário: {nome_arquivo: dados_do_registro}
    """
    caminho = Path(caminho_csv)
    if not caminho.exists():
        return {}

    dados: Dict[str, dict] = {}
    with open(caminho, 'r', encoding='utf-8', newline='') as f:
        leitor = csv.DictReader(f)
        for linha in leitor:
            nome = linha.get('nome_arquivo', '')
            if nome:
                dados[nome] = linha

    return dados


def salvar_checkpoint(caminho_csv: str | Path, registros: list[dict]):
    """
    Salva o log de checkpoint completo em CSV.
    """
    caminho = Path(caminho_csv)
    caminho.parent.mkdir(parents=True, exist_ok=True)

    colunas = [
        'nome_arquivo',
        'data_processamento',
        'status',
        'qtd_pontos',
        'qtd_linhas',
        'qtd_poligonos',
        'ultima_modificacao_dwg',
        'tamanho_dwg_bytes',
        'hash_dwg',
        'mensagem_erro',
    ]

    with open(caminho, 'w', encoding='utf-8', newline='') as f:
        escritor = csv.DictWriter(f, fieldnames=colunas)
        escritor.writeheader()
        for reg in registros:
            escritor.writerow({col: reg.get(col, '') for col in colunas})


def assinatura_arquivo(caminho: str | Path) -> Tuple[str, int]:
    """
    Retorna assinatura simples do arquivo: (mtime como string, tamanho em bytes).
    Usada para detecção de alterações.
    """
    p = Path(caminho)
    stat = p.stat()
    return (str(stat.st_mtime), stat.st_size)