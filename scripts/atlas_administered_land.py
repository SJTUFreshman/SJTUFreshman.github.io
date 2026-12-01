"""Country detail geometry for the two provincial source files with offshore maritime claims."""
from pathlib import Path
import json
from functools import lru_cache
from shapely import make_valid
from shapely.geometry import mapping, shape
from shapely.ops import unary_union

ROOT=Path(__file__).resolve().parents[1]
SHORE=ROOT/'tools/relief-atlas/regions/vietnam-administered-islands.geojson'


@lru_cache(maxsize=1)
def vietnam_islands():
    return unary_union([shape(f['geometry']) for f in json.loads(SHORE.read_text(encoding='utf-8'))['features']])


def vietnam_land(key, land):
    if key not in ('cod:VN48','cod:VN56'):return land
    # Both source provinces place claimed parcels east of the undisputed coast.
    # Khánh Hòa also administers these separately surveyed emergent islands.
    fixed=make_valid(land)
    parts=list(fixed.geoms) if fixed.geom_type=='MultiPolygon' else [fixed]
    mainland=unary_union([p for p in parts if p.representative_point().x<110 and
                         (key!='cod:VN56' or p.representative_point().y>10.9)])
    return unary_union([mainland,vietnam_islands()]) if key=='cod:VN56' else mainland


def provincial_features(features):
    for f in features:
        key=f['properties']['id']
        if key in ('cod:VN48','cod:VN56'):f['geometry']=mapping(vietnam_land(key,shape(f['geometry'])))
    return features
