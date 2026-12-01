"""Intersect the personal travel list with each existing fitted landscape and its offshore frames."""
from collections import defaultdict
import re
import runpy

import numpy as np
from pyproj import Transformer
from shapely import STRtree, make_valid
from shapely.affinity import affine_transform
from shapely.geometry import box, shape
from shapely.ops import transform, unary_union

from atlas_travel import POLICY, GAZA, WEST_BANK, path_of, pixel_transform, polygons
from world_atlas_sources import ROOT, divisions, natural_earth, read, write

frame_tools=runpy.run_path(str(ROOT/'scripts/build-settlement-overlays.py'))
REGIONS=ROOT/'assets/maps/regions'
ADMIN=ROOT/'assets/maps/administrative'


def main():
    countries={r['ADM0_A3']:r['geometry'] for r in natural_earth('countries.zip')}
    features=divisions()
    palestine={GAZA:'gaza',WEST_BANK:'west-bank'}
    for item in features:
        code=palestine.get(item['properties']['adm1_code'])
        if code:countries[code]=shape(item['geometry'])
    geos=[];owners=[]
    for code in sorted(POLICY):
        for part in polygons(make_valid(countries[code])):
            geos.append(part.simplify(.003));owners.append(code)
    tree=STRtree(geos)
    units=read(ADMIN/'manifest.json')['units']
    known={p['properties']['adm1_code']:p['properties']['adm0_a3'] for p in features}
    known.update({p['properties']['iso_3166_2']:p['properties']['adm0_a3'] for p in features if p['properties']['iso_3166_2']})
    known.update(palestine)
    def country(key):
        key=key.removeprefix('admin:')
        if key.startswith('cod:KP'):return 'PRK'
        if key.startswith('cod:LA'):return 'LAO'
        if key.startswith('cod:VN'):return 'VNM'
        prefix,sep,_=key.partition(':')
        if sep and prefix in countries:return prefix
        if re.fullmatch(r'\d{6}|CHN[-:].*',key):return 'CHN'
        return known.get(key,key if key in countries else None)
    def intersect(doc,allowed):
        pieces=[];total=0;covered=defaultdict(float)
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
            project=pixel_transform(view)
            parts=defaultdict(list)
            for window in windows:
                for index in tree.query(window,predicate='intersects'):
                    code=owners[index]
                    if allowed is not None and code not in allowed:continue
                    cut=geos[index].intersection(window)
                    if not cut.is_empty:parts[code].extend(polygons(make_valid(transform(project,cut))))
            sx,sy=(frame['width']/w,frame['height']/h) if frame else (1,1)
            total+=land.area*sx*sy
            for code,fragments in parts.items():
                clipped=make_valid(unary_union(fragments)).intersection(make_valid(land)).simplify(.6)
                if frame:
                    clipped=affine_transform(clipped,[sx,0,0,sy,frame['x'],frame['y']])
                covered[code]+=clipped.area
                pieces.extend((code,p) for p in polygons(clipped))
        keep=sorted(code for code,area in covered.items() if area>max(.12,total*(.00001 if allowed else .0008)))
        if not total or not keep:return None,[]
        if sum(covered[c] for c in keep)/total>.992:return True,keep
        return path_of(unary_union([p for c,p in pieces if c in keep])),keep
    masks={};region_codes={}
    records={v['file'] if isinstance(v,dict) else v for v in read(REGIONS/'manifest.json')['regions'].values()}
    for i,file in enumerate(sorted(records),1):
        d=read(REGIONS/file); ident=d['id']; simple=country(d.get('source_id') or ident)
        members={country(str(x)) for x in d.get('source_members',[])}
        allowed=members if members and None not in members and 'PSX' not in members else None
        if simple=='PSX':allowed=set(palestine.values())
        if simple in POLICY and not members.difference({simple}):result,codes=True,[simple]
        elif allowed and len(allowed)==1 and next(iter(allowed)) in POLICY:result,codes=True,sorted(allowed)
        elif allowed and not allowed.intersection(POLICY):result,codes=None,[]
        elif simple and simple!='PSX' and not members and not d.get('hierarchy_source_children'):result,codes=None,[]
        elif 'extent_m' in d:result,codes=intersect(d,allowed)
        elif d.get('restrictedPath') and ident=='people:korean':result,codes=d['restrictedPath'],['PRK']
        else:result,codes=None,[]
        if result:masks[ident]=result;region_codes[ident]=codes
        if i%250==0:print('Fitted plates',i,'/',len(records),flush=True)
    admins={};admin_codes={}
    for key,entry in units.items():
        code=country(key)
        if code in POLICY:admins[key]=True;admin_codes[key]=[code]
        elif key=='PSX':
            d=read(ROOT/entry['file'])
            views={k:intersect(v,set(palestine.values())) for k,v in d['views'].items()}
            admins[key]={k:mask or False for k,(mask,_) in views.items()}
            admin_codes[key]=sorted({c for _,codes in views.values() for c in codes})
    write(ROOT/'assets/maps/relief/travel-details.json',{'regions':masks,'administrative':admins,
          'regionCodes':region_codes,'administrativeCodes':admin_codes})
    print('Travel overlays on',len(masks),'fitted regional plates and',len(admins),'administrative records.',flush=True)


if __name__=='__main__':main()
