"""Archive the ADM1 layer of the UN OCHA Common Operational Datasets for the atlas.

Download the admin boundaries GeoJSON ZIP from data.humdata.org/dataset/cod-ab-{vnm,lao,prk}
and pass the extracted *_admin1.geojson files as arguments. See the archive's sources.
"""
import argparse
import gzip
import json
from pathlib import Path

import shapely
from shapely.geometry import mapping, shape

ROOT = Path(__file__).resolve().parents[1]
DEST = ROOT/'tools/relief-atlas/regions/east-asia-admin1.geojson.gz'
ADMIN_NAMES = {
    'VN': '01 河内市|04 高平省|08 宣光省|11 奠边省|12 莱州省|14 山罗省|15 老街省|19 太原省|20 谅山省|22 广宁省|24 北宁省|25 富寿省|31 海防市|33 兴安省|37 宁平省|38 清化省|40 乂安省|42 河静省|44 广治省|46 顺化市|48 岘港市|51 广义省|52 嘉莱省|56 庆和省|66 多乐省|68 林同省|75 同奈省|79 胡志明市|80 西宁省|82 同塔省|86 永隆省|91 安江省|92 芹苴市|96 金瓯省',
    'LA': '01 万象市|02 丰沙里省|03 琅南塔省|04 乌多姆赛省|05 博胶省|06 琅勃拉邦省|07 华潘省|08 沙耶武里省|09 川圹省|10 万象省|11 波里坎赛省|12 甘蒙省|13 沙湾拿吉省|14 沙拉湾省|15 塞公省|16 占巴塞省|17 阿速坡省|18 赛宋本省',
    'KP': '01 两江道|02 咸镜北道|03 咸镜南道|04 江原道|05 慈江道|06 平安北道|07 平安南道|08 黄海北道|09 黄海南道|10 平壤市|11 南浦市'
}
SOURCES = {code:'https://data.humdata.org/dataset/cod-ab-'+code for code in ('lao','vnm','prk')}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('layers', nargs=3, type=Path)
    options = parser.parse_args()
    chinese = {country+row.split()[0]:row.split()[1] for country, rows in ADMIN_NAMES.items() for row in rows.split('|')}
    features = []
    for file in options.layers:
        layer = json.loads(file.read_bytes())['features']
        shapes = [shapely.make_valid(shape(f['geometry'])) for f in layer]
        simplified = shapely.coverage_simplify(shapes, tolerance=.0013)
        for item, geom in zip(layer, simplified):
            props = item['properties']; key = props['adm1_pcode']
            features.append({'type':'Feature', 'properties':{'id':'cod:'+key,'code':key,
                'name':props.get('adm1_name1') if key.startswith('VN') else props['adm1_name'],
                'zh':chinese[key], 'validOn':props['valid_on']},
                'geometry':mapping(shapely.set_precision(shapely.make_valid(geom), .00001))})
    output = {'type':'FeatureCollection','attribution':'UN OCHA Common Operational Datasets; CC BY-IGO',
              'sources':SOURCES,'features':sorted(features,key=lambda f:f['properties']['id'])}
    raw = json.dumps(output,ensure_ascii=False,separators=(',',':')).encode()
    DEST.write_bytes(gzip.compress(raw,mtime=0))


if __name__ == '__main__':
    main()
