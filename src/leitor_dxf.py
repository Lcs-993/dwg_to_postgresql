from pathlib import Path
from typing import Dict, List, Any, Set
import ezdxf
from shapely.geometry import Point as ShapelyPoint, LineString, Polygon


def extrair_entidades(
    caminho_dxf: str | Path,
    layers_permitidas: Set[str]
) -> Dict[str, List[Dict[str, Any]]]:
    """
    Lê um DXF e extrai apenas as entidades de layers permitidas.

    Entidades importadas:
    - POINT -> ponto
    - LINE -> linha
    - LWPOLYLINE aberta -> linha
    - LWPOLYLINE fechada -> polígono

    Entidades ignoradas: CIRCLE, ARC, INSERT, blocos, HATCH, XREF, etc.

    Retorna dicionário com listas: pontos, linhas, poligonos.
    Cada item é um dict com chaves: layer_name, elevation, geometry,
    entity_type, handle. O campo source_file é preenchido pelo orquestrador.
    """
    caminho = Path(caminho_dxf)
    doc = ezdxf.readfile(str(caminho))
    msp = doc.modelspace()

    pontos: List[Dict[str, Any]] = []
    linhas: List[Dict[str, Any]] = []
    poligonos: List[Dict[str, Any]] = []

    for ent in msp:
        layer = ent.dxf.layer
        if layer not in layers_permitidas:
            continue

        tipo = ent.dxftype()
        handle = ent.dxf.handle
        elevation = float(getattr(ent.dxf, 'elevation', 0.0) or 0.0)

        if tipo == 'POINT':
            loc = ent.dxf.location
            geom = ShapelyPoint(float(loc.x), float(loc.y))
            pontos.append({
                'layer_name': layer,
                'elevation': elevation,
                'geometry': geom,
                'entity_type': tipo,
                'handle': handle,
            })

        elif tipo == 'LINE':
            start = ent.dxf.start
            end = ent.dxf.end
            geom = LineString([(float(start.x), float(start.y)),
                               (float(end.x), float(end.y))])
            linhas.append({
                'layer_name': layer,
                'elevation': elevation,
                'geometry': geom,
                'entity_type': tipo,
                'handle': handle,
            })

        elif tipo == 'LWPOLYLINE':
            pts = list(ent.get_points('xy'))  # lista de (x, y)
            if len(pts) < 2:
                continue

            coordenadas = [(float(p[0]), float(p[1])) for p in pts]
            fechado = bool(ent.closed)

            if fechado and len(coordenadas) >= 3:
                # Polígono: garantir fechamento explícito
                if coordenadas[0] != coordenadas[-1]:
                    coordenadas.append(coordenadas[0])
                geom = Polygon(coordenadas)
                poligonos.append({
                    'layer_name': layer,
                    'elevation': elevation,
                    'geometry': geom,
                    'entity_type': tipo,
                    'handle': handle,
                })
            else:
                # Polilinha aberta -> linha
                geom = LineString(coordenadas)
                linhas.append({
                    'layer_name': layer,
                    'elevation': elevation,
                    'geometry': geom,
                    'entity_type': tipo,
                    'handle': handle,
                })

    return {
        'pontos': pontos,
        'linhas': linhas,
        'poligonos': poligonos,
    }