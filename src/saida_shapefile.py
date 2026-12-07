from pathlib import Path
from typing import List, Dict, Any
import geopandas as gpd

# Nomes de campos limitados a 10 caracteres (restrição do Shapefile)
CAMPOS_SHP = ['source_fi', 'layer_nam', 'elev', 'arq_layer']


def _texto(valor: Any) -> str:
    """Converte um valor em texto, tratando None e NaN."""
    if valor is None:
        return ''
    if isinstance(valor, float) and valor != valor:  # NaN
        return ''
    return str(valor)


def _codigo_arquivo(source_fi: Any) -> str:
    """
    Extrai o código do arquivo: parte antes do primeiro '-'.

    Equivalente a trim(string_to_array("source_fi", '-')[0]) no QGIS.
    """
    return _texto(source_fi).split('-')[0].strip()


def _nome_arquivo_layer(source_fi: Any, layer_nam: Any) -> str:
    """Monta 'codigo_Layer' (nome do arquivo + camada)."""
    return f"{_codigo_arquivo(source_fi)}_{_texto(layer_nam)}"


def _preparar_registro(reg: Dict[str, Any], source_file: str) -> Dict[str, Any]:
    """Prepara um dicionário de feature para gravação em Shapefile."""
    source_fi = str(source_file)
    layer_nam = str(reg.get('layer_name', ''))

    return {
        'source_fi': source_fi,
        'layer_nam': layer_nam,
        'elev': float(reg.get('elevation', 0.0)),
        'arq_layer': _nome_arquivo_layer(source_fi, layer_nam),
        'geometry': reg['geometry'],
    }


def escrever_atualizar_shapefile(
    pasta_saida: str | Path,
    tipo: str,
    novas_features: List[Dict[str, Any]],
    source_file: str,
) -> None:
    """
    Lê o shapefile existente (se houver), remove registros do source_file
    informado, adiciona as novas features e reescreve o shapefile.

    tipo: 'pontos', 'linhas' ou 'poligonos'
    """
    pasta = Path(pasta_saida)
    pasta.mkdir(parents=True, exist_ok=True)

    caminho_shp = pasta / f'{tipo}.shp'

    registros: List[Dict[str, Any]] = []

    # Ler shapefile existente, se houver
    if caminho_shp.exists():
        try:
            gdf_existente = gpd.read_file(caminho_shp)
            if 'source_fi' in gdf_existente.columns:
                # Remove os registros deste arquivo. Inclui o nome truncado
                # em 10 caracteres para limpar resíduos de versões antigas.
                nomes = {str(source_file), str(source_file)[:10]}
                gdf_existente = gdf_existente[
                    ~gdf_existente['source_fi'].astype(str).isin(nomes)
                ]
            registros.extend(gdf_existente.to_dict('records'))
        except Exception as e:
            print(
                f"Aviso: não foi possível ler shapefile existente "
                f"{caminho_shp}: {e}"
            )

    # Adicionar novas features
    for reg in novas_features:
        registros.append(_preparar_registro(reg, source_file))

    # Garante a coluna derivada também nos registros já existentes
    # (shapefiles gerados antes da criação de 'arq_layer')
    for reg in registros:
        if not _texto(reg.get('arq_layer')):
            reg['arq_layer'] = _nome_arquivo_layer(
                reg.get('source_fi', ''),
                reg.get('layer_nam', ''),
            )

    if not registros:
        # Remover shapefile associado se não restar nada
        if caminho_shp.exists():
            caminho_shp.unlink()
            for sufixo in ['.shx', '.dbf', '.prj', '.cpg']:
                Path(str(caminho_shp).replace('.shp', sufixo)).unlink(
                    missing_ok=True
                )
        return

    gdf = gpd.GeoDataFrame(registros, geometry='geometry', crs='EPSG:31983')
    gdf = gdf[CAMPOS_SHP + ['geometry']]

    gdf.to_file(caminho_shp, driver='ESRI Shapefile', encoding='UTF-8')


def escrever_todos(
    pasta_saida: str | Path,
    pontos: List[Dict[str, Any]],
    linhas: List[Dict[str, Any]],
    poligonos: List[Dict[str, Any]],
    source_file: str,
) -> None:
    """Escreve/atualiza os três shapefiles para um determinado source_file."""
    escrever_atualizar_shapefile(pasta_saida, 'pontos', pontos, source_file)
    escrever_atualizar_shapefile(pasta_saida, 'linhas', linhas, source_file)
    escrever_atualizar_shapefile(pasta_saida, 'poligonos', poligonos, source_file)
