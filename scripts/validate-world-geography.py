"""Check every published destination, both DEM windows, local media and rest-state travel ink."""
from pathlib import Path
import re
import struct
from xml.etree import ElementTree as ET
import zlib

from shapely.geometry import Point, Polygon
from shapely.ops import unary_union

from atlas_travel import pixel_transform
from footprint_web_geometry import rings
from world_atlas_sources import OUT, ROOT, read


def contains(path,point):
    return sum(Polygon(r).covers(Point(point)) for r in rings(path))%2==1


def main():
    rel=ROOT/'assets/maps/relief'
    manifest=read(rel/'atlas-preview.json')
    assert set(manifest['maps'])=={'china','east_asia','europe_usa','world'}
    graph=read(ROOT/'assets/maps/hierarchy/manifest.json')['nodes']
    world=read(rel/'world-runtime.json'); overview=world['overview']['regions']; detail=read(rel/world['regions_file'])
    hits=read(rel/'world-hits.json');small=read(rel/hits['view_files']['detail'])
    assert {r['id'] for r in overview}=={r['id'] for r in hits['views']['overview']}
    assert {r['id'] for r in detail}=={r['id'] for r in small}
    docs={p.stem:read(p) for p in (OUT/'countries').glob('*.json')}
    for r in overview+detail:
        assert r['path'] and all(r['label'].get(l) for l in ('en','zh-CN','zh-TW')),r['id']
        assert re.search(r'[\u3400-\u9fff]',r['label']['zh-CN']),r['id']
        target=r['root']
        if target.startswith('world:'):
            code,_,unit=target[6:].partition('/')
            assert code in docs and (not unit or unit in docs[code]['units']),target
        else:assert target in graph,target
    for code,n in [('VNM',34),('LAO',18),('PRK',13),('gaza',5),('west-bank',11)]:
        assert len(docs[code]['units'])==n and sum(r['root'].startswith('world:'+code+'/') for r in detail)==n,code
    all_units=0;images=0;models=0
    for code,d in docs.items():
        data=(OUT/'countries'/(code+'.wgd')).read_bytes();articles=read(OUT/'articles'/(code+'.json'))
        pack=OUT/'images'/(code+'.wph')
        photo_bytes=pack.read_bytes() if pack.exists() else b''
        assert '@' in d['regions'] and '@' in articles,code
        for key,entry in articles.items():
            p=entry.get('photo')
            if p and p.get('packed'):
                iso,i,n=p['packed'];assert iso==code and photo_bytes[i:i+4]==b'RIFF' and photo_bytes[i+8:i+12]==b'WEBP' and i+n<=len(photo_bytes)
                assert p['source'] and p['license'] and p['credit'];images+=1
            elif p:assert p['src'].startswith('assets/') and (ROOT/p['src']).is_file(),p['src']
        for key,area in d['regions'].items():
            for child,path in area['children'].items():
                assert (child in d['units'] or child in d['regions']) and path,(code,key,child)
        def grid(frame):
            start,size,w,h=frame['grid'];raw=zlib.decompress(data[start:start+size])
            assert len(raw)==w*h*3 and frame['outline'] and any(v&1 for v in raw[2*w*h:]),(code,key)
            assert all(k in d['places'] for k in frame['points'])
        for key,frame in d['regions'].items():grid(frame)
        for key,unit in d['units'].items():
            grid(unit['whole']);grid(unit['urban']);models+=2;all_units+=1
            if unit['focus']:assert unit['focus'] in d['places']
    import runpy
    frame=runpy.run_path(str(ROOT/'scripts/build-world-atlas.py'))['WORLD']
    xy=pixel_transform(frame)
    paths={p.get('id'):p.get('d') for p in ET.parse(rel/world['travel_mask']).getroot().iter() if p.tag.endswith('path') and p.get('id')}
    probes={'RUS':(37.62,55.75),'PRK':(125.75,39.03),'LAO':(102.62,17.96),'PHL':(121,14.6),'SYR':(36.3,33.51),'UKR':(30.52,50.45),'MEX':(-99.13,19.43),'gaza':(34.43,31.50)}
    assert set(paths)==set(probes)
    for code,point in probes.items():assert contains(paths[code],xy(*point)),code
    for point in [(126.98,37.57),(35.2,31.90),(34.78,32.08),(-100.35,25.74+5.9),(105.85,21.03)]:
        assert not any(contains(p,xy(*point)) for p in paths.values()),point
    masks=read(rel/'travel-details.json')
    assert masks['regions'].get('people:korean') and masks['regions']['people:korean'] is not True
    assert masks['regions'].get('people:mongolic') and masks['regions']['people:mongolic'] is not True
    print(f'{len(overview)} cultural/geographic hits, {len(detail)} administrative hits, {len(docs)} complete country/territory books, {all_units} units, {models} DEM models, {images} local photo references. Eight positive and five negative geographic travel controls passed.')


if __name__=='__main__':main()
