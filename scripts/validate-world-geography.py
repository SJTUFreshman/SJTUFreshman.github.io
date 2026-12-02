"""Check every published destination, both DEM windows, local media and rest-state travel ink."""
from pathlib import Path
from functools import lru_cache
import re
import struct
from xml.etree import ElementTree as ET
import zlib

from shapely.geometry import Point, Polygon
from shapely.ops import unary_union

from atlas_travel import WHOLE_MARKS, mark_for_unit, pixel_transform
from footprint_web_geometry import rings
from world_atlas_sources import OUT, ROOT, natural_earth, read


@lru_cache(maxsize=400)
def polygon_rings(path):
    return [Polygon(r) for r in rings(path)]

def contains(path,point):
    probe=Point(point)
    return sum(r.covers(probe) for r in polygon_rings(path))%2==1


def main():
    rel=ROOT/'assets/maps/relief'
    manifest=read(rel/'atlas-preview.json')
    assert set(manifest['maps'])=={'china','east_asia','europe_usa','world'}
    graph=read(ROOT/'assets/maps/hierarchy/manifest.json')['nodes']
    world=read(rel/'world-runtime.json'); overview=world['overview']['regions']; detail=read(rel/world['regions_file'])
    hits=read(rel/'world-hits.json');small=read(rel/hits['view_files']['detail'])
    for full_map, card in ((overview, hits['views']['overview']), (detail, small)):
        assert {r['id']: r['root'] for r in full_map} == {r['id']: r['root'] for r in card}, 'Small and enlarged maps must open the same places'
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
        assert len(docs[code]['units'])==n and sum(r['id'].startswith('world-unit:') and r['root'].startswith('world:'+code+'/') for r in detail)==n,code
    assert list(docs['SGP']['units'])==['SGP']
    assert [r['id'] for r in detail if r['root'].startswith('world:SGP/')]==['world-unit:SGP']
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
            for view in (unit['whole'],unit['urban']):
                west,south,east,north=view['bounds'];assert west<east and south<north
                for place,(x,y) in view['points'].items():
                    lon,lat=d['places'][place]['lngLat'];lon+=360*round(((west+east)/2-lon)/360)
                    assert abs((lon-west)*800/(east-west)-x)<.11 and abs((north-lat)*640/(north-south)-y)<.11,(code,key,place)
            if unit['focus']:assert unit['focus'] in d['places']
    import runpy
    frame=runpy.run_path(str(ROOT/'scripts/build-world-atlas.py'))['WORLD']
    xy=pixel_transform(frame)
    paths={p.get('id'):p.get('d') for p in ET.parse(rel/world['travel_mask']).getroot().iter() if p.tag.endswith('path') and p.get('id')}
    probes={'RUS':(37.62,55.75),'PRK':(125.75,39.03),'LAO':(102.62,17.96),'PHL':(121,14.6),'SYR':(36.3,33.51),'UKR':(30.52,50.45),'MEX':(-99.13,19.43),'gaza':(34.43,31.50)}
    policy=read(rel/'travel-policy.json')['entries']
    assert set(paths)==set(policy)
    assert {code for code,b in docs.items() if b['restricted']}==set(WHOLE_MARKS)
    assert not {'IND','PAK','ITA','KAS'}.intersection(policy)
    kashmir_units={'IND-2431','IND-20012','PAK-1109','PAK-1111','KAS+00?'}
    assert all(d['reasons'] and all(d['name'].get(lang) for lang in ('en','zh-CN','zh-TW')) for d in policy.values())
    assert {k for k,d in policy.items() if 'esta' in d['reasons']}==set('CUB PRK IRN IRQ LBY SOM SDN SYR YEM'.split())
    assert {k for k,d in policy.items() if 'diplomacy' in d['reasons']}==set('BLZ BTN GTM HTI KNA LCA MHL PLW PRY SWZ TUV VAT VCT'.split())
    for item in detail+small:
        if item['root'].startswith('world:'):
            code=item['root'][6:].partition('/')[0]
            unit=item['id'].removeprefix('world-unit:')
            if item['id'].startswith('world-travel:'):
                assert item['restricted'] in policy and 'scope' in policy[item['restricted']]
                continue
            expected=mark_for_unit(code,unit)
            assert item.get('restricted')==expected,item['id']
    probes.update({'northern-west-bank':(35.30,32.46),'israel-border':(34.60,31.52),
        'BTN':(89.64,27.47),'CUB':(-82.38,23.11),'HTI':(-72.34,18.54),'SDN':(32.55,15.6),
        'thai-deep-south':(101.28,6.87),'lima-callao':(-77.04,-12.05),
        'transnistria':(29.63,46.84),'abkhazia-south-ossetia':(43.97,42.23),
        'northern-kosovo':(20.80,43.10),'papuan-highlands':(138.95,-4.10),
        'northern-mozambique':(39.56,-11.72),'eastern-congo':(29.21,-1.68)})
    for code,point in probes.items():assert contains(paths[code],xy(*point)),code
    # Probe the real polygons at both sides of the Line of Control and in neighbouring provinces.
    for point in [(74.80,34.08),(77.58,34.16),(73.47,34.37),(74.31,35.92),(77.20,35.43)]:
        assert contains(paths['kashmir'],xy(*point)),point
    for point in [(126.98,37.57),(139.69,35.69),(121.55,25.04),(116.40,39.91),(-97.74,30.27),(105.85,21.03),
                  (77.21,28.61),(72.88,19.08),(73.05,33.69),(67.01,24.86),(74.34,31.55),(78.07,32.22),
                  (88.61,27.33),(12.492,41.89),(9.19,45.46),(-47.9,-15.78),(-71.97,-13.52),
                  (100.50,13.75),(100.47,7.01),(98.39,7.89),(-61.75,12.06),(28.84,47.02),
                  (44.80,41.69),(21.16,42.66),(20.46,44.81),(33.03,34.68),(-6.84,34.02),
                  (34.81,32.08),(115.21,-8.64),(106.83,-6.18),(36.82,-1.29),(32.58,-25.97),
                  (30.06,-1.95),(-90.31,-0.74)]:
        assert not any(contains(p,xy(*point)) for p in paths.values()),point
    geo={r['ADM0_A3']:r['geometry'] for r in natural_earth('countries.zip')}
    frame_class=runpy.run_path(str(ROOT/'scripts/build-world-landscapes.py'))['Frame']
    for code,inside,outside in [('IND',(74.80,34.08),(77.21,28.61)),('PAK',(74.31,35.92),(73.05,33.69))]:
        frame=frame_class(geo[code])
        travel=docs[code]['travel']
        mask=travel['regions']['@']
        assert mask['codes']==['kashmir'] and not docs[code]['restricted']
        assert contains(mask['path'],frame.point(inside)) and not contains(mask['path'],frame.point(outside)),code
        assert set(travel['units'])=={u for u in kashmir_units if u.startswith(code+'-')}
    assert set(docs['IND']['travel']['regions'])=={'@','@north'}
    assert docs['KAS']['travel']['code']=='kashmir' and 'travel' not in docs['ITA']
    europe={p.get('id') for p in ET.parse(rel/'europe_usa-travel-mask.svg').iter()}
    assert 'ITA' not in europe and 'VAT' in europe
    for slug in ('transnistria','northern-kosovo','israel-border','cyprus-buffer'):
        assert slug in europe,slug
    for code,book in docs.items():
        travel=book.get('travel',{})
        for unit,record in travel.get('units',{}).items():
            assert unit in book['units'] and not book['restricted']
            if isinstance(record,dict):assert record['whole'] and record['code'] in policy
            else:assert mark_for_unit(code,unit)==record
    masks=read(rel/'travel-details.json')
    assert masks['regions'].get('people:korean') and masks['regions']['people:korean'] is not True
    assert masks['regions'].get('people:mongolic') and masks['regions']['people:mongolic'] is not True
    assert set(masks['regionCodes']['people:tibetan'])=={'BTN','kashmir'}
    assert masks['administrative']['IND:Ladakh'] is True
    assert not {'IND:Sikkim','IND:LahaulSpiti'}.intersection(masks['administrative'])
    assert not {'people:italian','culture:sikkim'}.intersection(masks['regions'])
    ladakh=read(ROOT/'assets/maps/regions/hierarchy-culture-ladakh.json')
    fit=pixel_transform(ladakh);mask=masks['regions']['culture:ladakh']
    assert contains(mask,fit(77.58,34.16)) and not contains(mask,fit(78.07,32.22))
    assert 'europe_usa:detail:ESP:Ceuta' not in masks['regions']
    print(f'{len(overview)} cultural/geographic hits, {len(detail)} administrative hits, {len(docs)} country/territory books, {all_units} units, {models} DEM models, {images} local photo references and {len(paths)} sourced travel masks verified.')


if __name__=='__main__':main()
