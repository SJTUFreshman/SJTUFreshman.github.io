"""Public sources for the world footprint atlas. Local caches are regenerable."""
import gzip
import json
import os
from pathlib import Path

import pyogrio
import requests

ROOT = Path(__file__).resolve().parents[1]
CACHE = ROOT / '.render-work/world-sources'
OUT = ROOT / 'assets/maps/world-atlas'
NE_ADMIN = ROOT / 'tools/relief-atlas/footprints/administrative-20261016/cache/ne_10m_admin_1_states_provinces.geojson.gz'
BUILT = ROOT / 'tools/relief-atlas/settlements/ghsl-2020-builtup-5pct.tif'
ETOPO_URL = 'https://www.ngdc.noaa.gov/mgg/global/relief/ETOPO2022/data/60s/60s_surface_elev_gtif/ETOPO_2022_v1_60s_N90W180_surface.tif'
HERITAGE_URL = 'https://data.unesco.org/api/explore/v2.1/catalog/datasets/whc001/exports/json'
SOURCES = {
    'etopo.tif': ETOPO_URL, 'heritage.json': HERITAGE_URL,
    'countries.zip': 'https://naturalearth.s3.amazonaws.com/10m_cultural/ne_10m_admin_0_countries.zip',
    'cities.zip': 'https://naturalearth.s3.amazonaws.com/10m_cultural/ne_10m_populated_places.zip',
    'cities15000.zip': 'https://download.geonames.org/export/dump/cities15000.zip',
}
AGENT = {'User-Agent': 'FootprintAtlas/1.0 (https://github.com/SJTUFreshman/SJTUFreshman.github.io)'}


def read(path):
    return json.loads(Path(path).read_text(encoding='utf-8'))


def write(path, data):
    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(data, ensure_ascii=False, allow_nan=False, separators=(',', ':')) + '\n', encoding='utf-8')


def source(name):
    target = CACHE / name
    if not target.exists():
        CACHE.mkdir(parents=True, exist_ok=True)
        temporary = target.with_suffix('.download')
        with requests.get(SOURCES[name], headers=AGENT, stream=True, timeout=(20, 180)) as response:
            response.raise_for_status()
            with temporary.open('wb') as output:
                for chunk in response.iter_content(1024 * 1024):
                    output.write(chunk)
        os.replace(temporary, target)
    return target


def divisions():
    return json.loads(gzip.decompress(NE_ADMIN.read_bytes()))['features']


def singapore_land():
    from shapely import make_valid
    from shapely.geometry import shape
    from shapely.ops import unary_union
    path = ROOT / 'tools/relief-atlas/regions/singapore-land.geojson.gz'
    features = json.loads(gzip.decompress(path.read_bytes()))['features']
    return unary_union([make_valid(shape(f['geometry'])) for f in features])


def world_divisions():
    """Use the same newer provincial geometry already published on the East Asia map."""
    from shapely import make_valid
    from shapely.geometry import shape,mapping
    result=[f for f in divisions() if f['properties']['adm0_a3'] not in ('VNM','LAO','PRK','SGP')]
    result.append({'geometry':mapping(singapore_land()),'properties':{'adm0_a3':'SGP','adm1_code':'SGP',
                   'name':'Singapore','name_en':'Singapore','name_zh':'新加坡','admin':'Singapore','wikidataid':'Q334'}})
    folder=ROOT/'tools/relief-atlas/regions'
    from atlas_administered_land import provincial_features
    extra=provincial_features(json.loads(gzip.decompress((folder/'east-asia-admin1.geojson.gz').read_bytes()))['features'])
    by_id={f['properties']['id']:f for f in extra}
    for f in read(folder/'korean-special-cities.geojson')['features']:
        parent=by_id[f['properties']['within']]
        rest=make_valid(shape(parent['geometry']));part=rest.intersection(make_valid(shape(f['geometry'])))
        parent['geometry']=mapping(rest.difference(part));f['geometry']=mapping(part);extra.append(f)
    for f in extra:
        p=f['properties'];iso={'VN':'VNM','KP':'PRK','LA':'LAO'}[p['id'][4:6]]
        result.append({'geometry':f['geometry'],'properties':{'adm0_a3':iso,'adm1_code':p['id'],
            'name':p['name'],'name_en':p['name'],'name_zh':p['zh'],'admin':iso}})
    return result


def natural_earth(name):
    frame=pyogrio.read_dataframe(source(name))
    return frame.astype(object).where(frame.notna(),None).to_dict('records')
