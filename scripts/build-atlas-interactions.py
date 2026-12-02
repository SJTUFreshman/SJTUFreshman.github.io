"""Fit cultural hit areas to each atlas projection and publish trilingual place labels."""
import argparse
import importlib.util
import json
from pathlib import Path

import numpy as np
from pyproj import Transformer
from shapely import make_valid
from shapely.geometry import Polygon, box
from shapely.ops import transform, unary_union

from atlas_places import ROOT, read, place_names
from footprint_web_geometry import compact_path, coordinate, hit_manifest, HIT_TOLERANCE, source_coordinate


def write(path, obj):
    path.write_text(json.dumps(obj, ensure_ascii=False, separators=(',',':'))+'\n',encoding='utf-8')


def projected_ring(ring):
    points = list(ring.coords)
    # Some offshore islands are narrower than a tenth of a source pixel.
    for precision in (1, 2, 3, 4, 5, 6):
        rounded = [(round(x, precision), round(y, precision)) for x, y in points]
        if Polygon(rounded).is_valid:
            return 'M' + 'L'.join(f'{coordinate(x, precision)},{coordinate(y, precision)}' for x, y in rounded) + 'Z'
    return 'M' + 'L'.join(f'{source_coordinate(x)},{source_coordinate(y)}' for x, y in points) + 'Z'


def territory_path(shape):
    if shape.is_empty:
        return ''
    if shape.geom_type != 'Polygon':
        return ''.join(territory_path(part) for part in shape.geoms)
    return ''.join(projected_ring(ring) for ring in (shape.exterior, *shape.interiors))


def install(directory):
    spec=importlib.util.spec_from_file_location('relief',ROOT/'scripts/build-complete-region-geography.py')
    relief=importlib.util.module_from_spec(spec);spec.loader.exec_module(relief)
    lookup=relief.catalog()
    canon=read(directory/'atlas.json')['maps']
    graph=read(ROOT/'assets/maps/hierarchy/manifest.json')
    geos={n['id']:n for n in read(ROOT/'scripts/atlas-hierarchy-geography.json')['nodes']}
    manifest=read(directory/'atlas-preview.json')
    names=place_names(canon)
    combined=read(directory/'atlas-runtime.json')
    for mp,view in [('china','cultural'),('east_asia','overview'),('europe_usa','overview')]:
        carto=canon[mp];metadata=read(directory/(mp+'-runtime.json'))
        original=metadata[view]['regions']
        x0,y0,x1,y1=[n*1000 for n in carto['extent_km']]
        w,h=carto['width'],carto['height']; viewport=box(0,0,w,h)
        projection=Transformer.from_crs('EPSG:4326',carto['projection'],always_xy=True)
        def project(lon,lat):
            x,y=projection.transform(lon,lat)
            return (np.asarray(x)-x0)*w/(x1-x0),(y1-np.asarray(y))*h/(y1-y0)
        replacements=[]
        def add(ident,root,replaces,shape,restricted=False):
            if shape.is_empty:return
            path=territory_path(relief.regional.polygonal(make_valid(shape).intersection(viewport)).simplify(.35))
            if not path:return
            item={'id':ident,'root':root,'replaces':replaces,'boundary_path':compact_path(path,tolerance=.9),
                  'visited':bool(graph['nodes'][root].get('visited'))}
            if restricted:item['restricted']='closed'
            names[ident]=graph['nodes'][root]['title']
            replacements.append(item)
        def physical(keys):
            return transform(project,unary_union([lookup[k]['geometry'] for k in keys]))
        groups={}
        for r in original:
            if not (r['id'].startswith('CHN:') or r['id']=='MNG'):continue
            root=graph['entryPoints'][f'{mp}:{view}:'+r['id']]['start'][0]
            if root.startswith('people:'):groups.setdefault(root,[]).append(r)
        for root,items in sorted(groups.items(),key=lambda pair:pair[0] in ('people:tibetan','people:mongolic')):
            ids=[r['id'] for r in items]
            if root in ('people:tibetan','people:mongolic'):
                keys=geos[root]['members']
                if mp=='china':keys=[k for k in keys if k.isdigit() and len(k)==6]
                shape=physical(keys)
            else:
                if len(ids)==1:
                    names[ids[0]]=graph['nodes'][root]['title'];continue
                shape=unary_union([relief.coverage.shape_of(r.get('boundary_path') or r['path']) for r in items])
            add(ids[0] if len(ids)==1 else root,root,ids,shape)
        if mp=='east_asia':
            from atlas_singapore import publish_inset, NAME
            publish_inset(next(i for i in metadata['insets'] if i['id']=='singapore'),directory)
            names['SGP']=NAME
            north=next(r for r in original if r['id']=='PRK')
            north_shape=relief.coverage.shape_of(north.get('boundary_path') or north['path'])
            def country_codes(prefix):return [r['id'] for r in original if r['id'].startswith(prefix)]
            add('archipelago:japan','people:japanese',country_codes('JPN:'),physical(geos['people:japanese']['members']))
            add('archipelago:ryukyu','people:ryukyuan',[],physical(geos['people:ryukyuan']['members']))
            south=physical([k for k in geos['people:korean']['members'] if not k.startswith('cod:')])
            add('peninsula:korea','people:korean',[*country_codes('KOR:'),'PRK'],unary_union([north_shape,south]))
            add('peninsula:korea-north','people:korean',[],north_shape,restricted=True)
        if mp=='europe_usa':
            def land(key):
                if key in geos:return geos[key]['members']
                n=graph['nodes'][key]
                if n['level']=='administrative':return [key[6:]]
                return [unit for child in n['children'] for unit in land(child)]
            for slug in ('sami','english','scots','welsh','breton','norman','basque'):
                key='people:'+slug
                add(key,key,[],physical(land(key)))
        metadata['territories']={view:replacements}
        combined['maps'][mp]=metadata
        write(directory/(mp+'-runtime.json'),metadata)
        hits=hit_manifest(metadata)
        # Hit shards only carry the visible boundaries. Preserve original
        # administrative and visit geometry in the separately loaded full map.
        source_ids={r['id'] for r in original}
        all_replaced={i for r in replacements for i in r['replaces']}
        keep=[r for r in hits['views'][view] if r['id'] in source_ids and r['id'] not in all_replaced]
        hits['views'][view]=keep+[{**{k:v for k,v in r.items() if k not in ('boundary_path','replaces')},
            'path':compact_path(r['boundary_path'],HIT_TOLERANCE,precision=0)} for r in replacements]
        # A card uses just an outline, a destination and travel status. Its
        # accessible name comes from the same locale dictionary as the full map.
        for items in [*hits['views'].values(),*(inset['regions'] for inset in hits.get('insets',[]))]:
            for item in items:
                for field in set(item)-{'id','path','visited','restricted','root'}:del item[field]
        write(directory/(mp+'-hits.json'),hits)
    manifest['placeNames']=names
    write(directory/'atlas-preview.json',manifest)
    write(directory/'atlas-runtime.json',combined)
    cards=relief.load('regional_cards','build-footprint-previews.py')
    for mp,m in combined['maps'].items():
        for view in [*m.get('territories',{}),*(['detail'] if mp=='east_asia' else [])]:
            if view!='detail' and view not in m:continue
            cards.draw_territory_card(m,view,directory,directory/manifest['maps'][mp]['views'][view]['image'])
    from atlas_travel import regional_masks
    regional_masks({k:v['geometry'] for k,v in lookup.items()},directory)


if __name__=='__main__':
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('--directory',type=Path,default=ROOT/'assets/maps/relief')
    install(p.parse_args().directory)
