"""Intersect the personal travel list with each existing fitted landscape and its offshore frames."""
from collections import defaultdict
from pathlib import Path
import re
import runpy

import numpy as np
from pyproj import Transformer
from shapely import make_valid
from shapely.affinity import affine_transform
from shapely.geometry import box, shape
from shapely.ops import transform, unary_union

from atlas_travel import COUNTRIES, GAZA, path_of, pixel_transform, polygons
from world_atlas_sources import ROOT, divisions, read, write

frame_tools=runpy.run_path(str(ROOT/'scripts/build-settlement-overlays.py'))
REGIONS=ROOT/'assets/maps/regions'
ADMIN=ROOT/'assets/maps/administrative'


def main():
    country_parts=defaultdict(list)
    for item in divisions():
        p=item['properties']
        if p['adm0_a3'] in COUNTRIES or p['adm1_code']==GAZA:
            country_parts[p['adm0_a3']].append(make_valid(shape(item['geometry'])))
    geos=[p.simplify(.003) for parts in country_parts.values() for p in polygons(unary_union(parts))]
    units=read(ADMIN/'manifest.json')['units']
    known={p['properties']['adm1_code']:p['properties']['adm0_a3'] for p in divisions()}
    known.update({p['properties']['iso_3166_2']:p['properties']['adm0_a3'] for p in divisions() if p['properties']['iso_3166_2']})
    def country(key):
        key=key.removeprefix('admin:')
        if key.startswith('cod:KP'):return 'PRK'
        if key.startswith('cod:LA'):return 'LAO'
        if key.startswith('cod:VN'):return 'VNM'
        if key.startswith('RUS:'):return 'RUS'
        if re.fullmatch(r'\d{6}|CHN[-:].*',key):return 'CHN'
        return known.get(key,key if key in COUNTRIES else None)
    def intersect(doc):
        pieces=[];total=0;covered=0
        for view,land,frame in frame_tools['region_views'](doc):
            if land.is_empty:continue
            w,h=view['width'],view['height'];x0,y0,x1,y1=view['extent_m']
            inv=Transformer.from_crs(view['projection'],4326,always_xy=True)
            a,b,c,d=land.bounds;px,py=np.meshgrid(np.linspace(a,c,9),np.linspace(b,d,9))
            lon,lat=inv.transform(x0+px*(x1-x0)/w,y1-py*(y1-y0)/h)
            windows=[box(max(-180,lon.min()-.06),max(-90,lat.min()-.06),min(180,lon.max()+.06),min(90,lat.max()+.06))]
            if lon.max()-lon.min()>250:
                east=lon[lon>=0];west=lon[lon<0]
                windows=[box(east.min()-.1,lat.min()-.1,180,lat.max()+.1),box(-180,lat.min()-.1,west.max()+.1,lat.max()+.1)]
            parts=[]
            for window in windows:
                for g in geos:
                    if not window.intersects(g):continue
                    cut=g.intersection(window)
                    if not cut.is_empty:parts.extend(polygons(make_valid(transform(pixel_transform(view),cut))))
            if parts:
                clipped=make_valid(unary_union(parts)).intersection(make_valid(land)).simplify(.6)
                if frame:
                    sx,sy=frame['width']/w,frame['height']/h
                    clipped=affine_transform(clipped,[sx,0,0,sy,frame['x'],frame['y']])
                    total+=land.area*sx*sy
                else:total+=land.area
                covered+=clipped.area;pieces+=polygons(clipped)
            else:total+=land.area
        if not total or covered<max(1,total*.001):return None
        if covered/total>.992:return True
        return path_of(unary_union(pieces))
    masks={}
    records={v['file'] if isinstance(v,dict) else v for v in read(REGIONS/'manifest.json')['regions'].values()}
    for i,file in enumerate(sorted(records),1):
        d=read(REGIONS/file); ident=d['id']; simple=country(d.get('source_id') or ident)
        if simple in COUNTRIES:result=True
        elif simple and not d.get('source_members') and not d.get('hierarchy_source_children'):result=None
        elif d.get('restrictedPath'):result=d['restrictedPath']
        elif 'extent_m' in d:result=intersect(d)
        else:result=None
        if result:masks[ident]=result
        if i%250==0:print('Fitted plates',i,'/',len(records),flush=True)
    admins={}
    for key,entry in units.items():
        code=country(key)
        if code in COUNTRIES:admins[key]=True
        elif key=='PSX':
            d=read(ROOT/entry['file'])
            admins[key]={k:(intersect(v) or False) for k,v in d['views'].items()}
    write(ROOT/'assets/maps/relief/travel-details.json',{'regions':masks,'administrative':admins})
    print('Travel overlays on',len(masks),'fitted regional plates and',len(admins),'administrative records.',flush=True)


if __name__=='__main__':main()
