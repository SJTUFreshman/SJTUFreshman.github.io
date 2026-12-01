"""Independent controls for the continuous island plates, neighbouring land and encyclopedia."""
import gzip
from pathlib import Path

from shapely.geometry import Point, Polygon, shape
from atlas_administered_land import provincial_features
from atlas_travel import pixel_transform
from footprint_web_geometry import rings
from world_atlas_sources import ROOT, read

MAPS=ROOT/'assets/maps'


def inside(path,point):
    return sum(Polygon(r).covers(Point(point)) for r in rings(path))%2==1


def main():
    archive=ROOT/'tools/relief-atlas/regions'
    from json import loads
    source=provincial_features(loads(gzip.decompress((archive/'east-asia-admin1.geojson.gz').read_bytes()))['features'])
    provinces={f['properties']['id']:shape(f['geometry']) for f in source}
    vietnam=read(MAPS/'regions/hierarchy-people-vietnamese.json')
    assert not vietnam.get('inset_frames')
    features=read(archive/'vietnam-administered-islands.geojson')['features']
    assert len(features)==21
    for f in features:
        assert provinces['cod:VN56'].covers(shape(f['geometry']).representative_point()),f['properties']['name']
    for p in [(112.337,16.835),(114.367,10.378),(112.89,9.545),(114.28,11.052),(109.869,7.412)]:
        assert all(not provinces[k].covers(Point(p)) for k in ('cod:VN48','cod:VN56')),p
        assert not inside(vietnam['outline'],pixel_transform(vietnam)(*p)),p
    for file in ('cultural-chn-taiwan','overview-710000'):
        d=read(MAPS/'regions'/(file+'.json'))
        assert not d['inset_frames']
        for k,lon,lat in [('TWN:Dongsha',116.72,20.7),('TWN:Taiping',114.367,10.378)]:
            unit=next(s for s in d['subregions'] if s['id']==k)
            expected=Point(pixel_transform(d)(lon,lat));actual=Point(unit['center'])
            assert expected.distance(actual)<1.5,(file,k,actual,expected)
    kinmen=read(MAPS/'administrative/tw-kin.json')['views']['whole']
    key=Path(kinmen['image']).stem
    cx=read(MAPS/'neighbours'/f'{sum(key.encode())%64}.json')[key][0][-1]
    assert inside(cx,pixel_transform(kinmen)(118.135,24.483))  # Xiamen Island
    assert not inside(cx,pixel_transform(kinmen)(118.36,24.44))  # selected Kinmen land
    assert not inside(cx,pixel_transform(kinmen)(118.19,24.47))  # the channel
    bank=MAPS/'encyclopedia';subjects=0
    for p in bank.rglob('*.json'):
        d=read(p)
        for k,(en,zh) in d['entries'].items():
            e,c=d['pages'][en],d['pages'][zh]
            assert e[0]=='en' and c[0]=='zh' and all([e[1],e[2],c[1],c[2],c[3]]),(p,k)
            subjects+=1
    print(f'21 administered offshore features, two continuous Taiwan plates, three Kinmen coastal controls and {subjects} bilingual Wikipedia records passed.')


if __name__=='__main__':main()
