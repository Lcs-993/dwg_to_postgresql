from pathlib import Path
from typing import List, Dict, Any
import geopandas as gpd

# Nomes de campos limitados a 10 caracteres (restrição do Shapefile)
CAMPOS_SHP = ['source_fi', 'layer_nam', 'elev']


def _preparar_registro(reg: Dict[str, Any], source_file: str) -> Dict[str, Any]:
    """Prepara um dicionário de feature para gravação em Shapefile."""
    return {
        'source_fi': str(source_file)[:10],
        'layer_nam': str(reg.get('layer_name', ''))[:10],
        'elev': float(reg.get('elevation', 0.0)),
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
                prefixo = str(source_file)[:10]
                gdf_existente = gdf_existente[
                    gdf_existente['source_fi'] != prefixo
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