"""Personal travel markings. A mark follows the specified land, independent of a cultural grouping."""
from collections import defaultdict
from functools import cache
import gzip
import json
import runpy
from xml.etree import ElementTree as ET

import numpy as np
from pyproj import Transformer
from shapely import make_valid
from shapely.geometry import Polygon, box, shape
from shapely.ops import transform, unary_union

from footprint_web_geometry import compact_path
from world_atlas_sources import ROOT, read, write

POLICY = read(ROOT/'assets/maps/relief/travel-policy.json')['entries']
WHOLE_MARKS = {code:code for code,entry in POLICY.items() if 'scope' not in entry}
UNIT_MARKS = defaultdict(dict)
SCOPED = {}
EXTRA_MARKS = {}
for mark,entry in POLICY.items():
    scope=entry.get('scope',{})
    for territory in scope.get('territories',[]):
        WHOLE_MARKS[territory]=mark
    for country,units in scope.get('units',{}).items():
        UNIT_MARKS[country].update(dict.fromkeys(units,mark))
        SCOPED[country]=mark
    for country in scope.get('geometry',[]):
        EXTRA_MARKS[country]=SCOPED[country]=mark
GAZA = 'GAZ+00?'
WEST_BANK = 'WEB+00?'
LABELS = {
    'gaza': {'en':'Gaza Strip','zh-CN':'加沙地带','zh-TW':'加薩走廊'},
    'west-bank': {'en':'West Bank','zh-CN':'约旦河西岸','zh-TW':'約旦河西岸'},
}

def mark_for_unit(country, unit):
    return UNIT_MARKS.get(country,{}).get(unit) or WHOLE_MARKS.get(country)

@cache
def local_areas():
    data=json.loads(gzip.decompress((ROOT/'tools/relief-atlas/travel/local-areas.geojson.gz').read_bytes()))
    return {f['properties']['country']:make_valid(shape(f['geometry'])) for f in data['features']
            if EXTRA_MARKS.get(f['properties']['country'])==f['properties']['mark']}


def unit_clips(country, shapes):
    """Keep each named local area inside the original outline of its parent unit."""
    if country not in EXTRA_MARKS:return {}
    area=local_areas()[country]
    result={}
    for unit,land in shapes.items():
        if unit in UNIT_MARKS.get(country,{}) or not area.intersects(land):continue
        pieces=polygons(area.intersection(land))
        if pieces and sum(p.area for p in pieces)>0.0000002:
            result[unit]=unary_union(pieces)
    return result


def mark_geometries(territories, units):
    """Use the same land components for the global mask and fitted cultural plates."""
    pieces=defaultdict(list)
    for territory,mark in WHOLE_MARKS.items():
        pieces[mark].append(territories[territory])
    for unit_marks in UNIT_MARKS.values():
        for unit,mark in unit_marks.items():
            pieces[mark].append(units[unit])
    for country,mark in EXTRA_MARKS.items():pieces[mark].append(local_areas()[country])
    return {mark:make_valid(unary_union(parts)) if len(parts)>1 else make_valid(parts[0])
            for mark,parts in pieces.items()}


def polygons(shape):
    if shape.is_empty:
        return []
    if shape.geom_type == 'Polygon':
        return [shape]
    return [p for part in getattr(shape,'geoms',()) for p in polygons(part)]


def path_of(shape, precision=1):
    def ring_path(ring):
        points = list(ring.coords)
        for digits in range(precision,8):
            rounded = [(round(x,digits),round(y,digits)) for x,y in points]
            if len(set(rounded)) >= 3 and Polygon(rounded).is_valid:
                break
        def fmt(v):
            return ('%.*f'%(digits,v)).rstrip('0').rstrip('.') if digits else str(round(v))
        return 'M'+'L'.join(fmt(x)+','+fmt(y) for x,y in rounded)+'Z'
    return ''.join(ring_path(r) for p in polygons(shape) for r in (p.exterior,*p.interiors))


def pixel_transform(meta):
    x0,y0,x1,y1 = meta.get('extent_m') or [v*1000 for v in meta['extent_km']]
    width,height=meta['width'],meta['height']
    fwd=Transformer.from_crs(4326,meta['projection'],always_xy=True)
    def pixels(lon,lat):
        x,y=fwd.transform(lon,lat)
        return (np.asarray(x)-x0)*width/(x1-x0),(y1-np.asarray(y))*height/(y1-y0)
    return pixels


def mask_file(directory, key, width, height, paths, insets=()):
    """An independent alpha mask is available with the poster, before hit geometry is fetched."""
    svg=ET.Element('svg',{'xmlns':'http://www.w3.org/2000/svg','viewBox':f'0 0 {width} {height}','preserveAspectRatio':'none'})
    layer=svg
    if insets:
        clip=ET.SubElement(ET.SubElement(svg,'defs'),'clipPath',{'id':'land'})
        rectangles=f'M0,0h{width}v{height}h-{width}z'
        for inset in insets:
            f=inset['frame'];rectangles+=f'M{f["x"]},{f["y"]}h{f["width"]}v{f["height"]}h-{f["width"]}z'
        ET.SubElement(clip,'path',{'d':rectangles,'clip-rule':'evenodd'})
        layer=ET.SubElement(svg,'g',{'clip-path':'url(#land)'})
    for code,path in paths.items():
        if path: ET.SubElement(layer,'path',{'id':code,'d':path,'fill':'white','fill-rule':'evenodd'})
    filename=f'{key}-travel-mask.svg'
    (directory/filename).write_bytes(ET.tostring(svg,encoding='utf-8'))
    return filename


def split_palestine(meta, source, geography):
    pixels=pixel_transform(source)
    clip=box(0,0,source['width'],source['height'])
    result=[]
    for ident,key in [('gaza',GAZA),('west-bank',WEST_BANK)]:
        geom=transform(pixels,geography[key]).intersection(clip).simplify(.28)
        if geom.is_empty: continue
        hit={'id':ident,'root':'world:'+ident,'replaces':['PSX'] if not result else [],
             'boundary_path':path_of(geom),'visited':False}
        if ident in POLICY:hit['restricted']=ident
        result.append(hit)
    for view in ('overview','detail'):
        meta.setdefault('territories',{})[view]=[r for r in meta['territories'].get(view,[]) if r['id'] not in LABELS]+result
    return result


def regional_masks(geography, marks, directory=ROOT/'assets/maps/relief'):
    from footprint_web_geometry import HIT_TOLERANCE
    preview=read(directory/'atlas-preview.json')
    combined=read(directory/'atlas-runtime.json')
    sources=read(directory/'atlas.json')['maps']
    entries=read(ROOT/'assets/maps/hierarchy/manifest.json')['entryPoints']
    shape_of=runpy.run_path(str(ROOT/'scripts/build-region-coverage.py'))['shape_of']
    preview['placeNames'].update(LABELS)
    for key,source in sources.items():
        meta=read(directory/f'{key}-runtime.json')
        hits=read(directory/f'{key}-hits.json')
        for data in (meta,hits):
            for view,rows in data.get('territories',{}).items():
                data['territories'][view]=[r for r in rows if not r['id'].startswith('travel-area:')]
        # Some maps draw a country as several cultural or provincial shapes.
        paths={}
        for item in source['overview']['regions']:
            code=item.get('country') or item['id']
            mark=WHOLE_MARKS.get(code)
            if mark:
                paths[mark]=paths.get(mark,'')+compact_path(item.get('boundary_path') or item['path'],2.5,1)
        if key=='europe_usa':
            replacements=split_palestine(meta,source,geography)
            for r in replacements:
                if r['id'] in POLICY:paths[r['id']]=r['boundary_path']
            # Vatican City is smaller than the legacy country's outline tolerance.
            if 'VAT' in POLICY and 'VAT' in geography and 'VAT' not in paths:
                paths['VAT']=path_of(transform(pixel_transform(source),geography['VAT']))
            for view in ('overview','detail'):
                hits['views'][view]=[r for r in hits['views'][view] if r['id'] not in ('PSX',*LABELS)]+[
                    {**{k:v for k,v in r.items() if k not in ('replaces','boundary_path')},
                     'path':compact_path(r['boundary_path'],HIT_TOLERANCE,0)} for r in replacements]
        def mark(item,originals):
            ident=item['id']
            code='PRK' if ident=='peninsula:korea-north' else originals.get(ident,{}).get('country',ident)
            travel=mark_for_unit(code,ident)
            if travel:item['restricted']=travel
            else:item.pop('restricted',None)
        for view,items in hits['views'].items():
            layer=source if view=='detail' else source[view]
            originals={r['id']:r for r in layer['regions']}
            for item in [*items,*meta.get('territories',{}).get(view,[])]:
                mark(item,originals)
            for item in (meta if view=='detail' else meta[view])['regions']:mark(item,originals)
            if view not in ('overview','detail'):continue
            candidates=[*originals.values(),*meta.get('territories',{}).get(view,[])]
            pixels=pixel_transform(source)
            local_hits=[]
            for item in candidates:
                country=item.get('country') or item['id']
                slug=SCOPED.get(country)
                if not slug:continue
                parent_path=item.get('boundary_path') or item.get('path')
                if not parent_path:continue
                footprint=make_valid(transform(pixels,marks[slug])).intersection(shape_of(parent_path))
                if not polygons(footprint):continue
                path=path_of(footprint.simplify(.5))
                if view=='overview':paths[slug]=paths.get(slug,'')+path
                entry=entries.get(f'{key}:{view}:{item["id"]}',{}).get('start',[])
                root=item.get('root') or next(iter(entry),'world:'+country)
                local_hits.append({'id':f'travel-area:{slug}:{item["id"]}','root':root,'label':POLICY[slug]['name'],
                    'restricted':slug,'visited':item.get('visited',False),'replaces':[],'boundary_path':path})
            if key=='europe_usa' and 'CNM' in WHOLE_MARKS and 'CYP' in originals and 'CNM' not in originals:
                slug=WHOLE_MARKS['CNM'];path=path_of(transform(pixels,geography['CNM']).simplify(.15))
                if view=='overview':paths[slug]=path
                local_hits.append({'id':'travel-area:'+slug,'root':'world:CNM','label':POLICY[slug]['name'],
                    'restricted':slug,'visited':False,'replaces':[],'boundary_path':path})
            if local_hits:
                meta.setdefault('territories',{}).setdefault(view,[]).extend(local_hits)
                hits.setdefault('territories',{}).setdefault(view,[]).extend(local_hits)
        if paths:
            file=mask_file(directory,key,source['width'],source['height'],paths,source.get('insets',[]))
            meta['travel_mask']=preview['maps'][key]['travel_mask']=file
        else:
            meta.pop('travel_mask',None)
            preview['maps'][key].pop('travel_mask',None)
        if key=='europe_usa':
            anchor=pixel_transform(source)(34.36,31.43)
            meta['gaza_point']=preview['maps'][key]['gaza_point']=list(map(lambda x:round(float(x),2),anchor))
        write(directory/f'{key}-hits.json',hits)
        write(directory/f'{key}-runtime.json',meta)
        combined['maps'][key]=meta
    if (directory/'world-preview.json').exists():preview['maps']['world']=read(directory/'world-preview.json')
    write(directory/'atlas-preview.json',preview)
    write(directory/'atlas-runtime.json',combined)
