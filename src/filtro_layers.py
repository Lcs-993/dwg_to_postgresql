from pathlib import Path
from typing import Dict, List, Set


def carregar_layers(caminho_arquivo: str | Path) -> Dict[str, List[str]]:
    """
    Carrega o arquivo layers.txt.
    Retorna dicionário: {nome_layer: [atributos]}
    """
    caminho = Path(caminho_arquivo)
    if not caminho.exists():
        return {}

    layers: Dict[str, List[str]] = {}
    with open(caminho, 'r', encoding='utf-8') as f:
        for linha in f:
            linha = linha.strip()
            if not linha or linha.startswith('#'):
                continue
            partes = [p.strip() for p in linha.split(';')]
            if len(partes) < 1:
                continue
            nome_layer = partes[0]
            atributos = partes[1:] if len(partes) > 1 else []
            layers[nome_layer] = atributos

    return layers


def layer_permitida(layers: Dict[str, List[str]], nome_layer: str) -> bool:
    return nome_layer in layers