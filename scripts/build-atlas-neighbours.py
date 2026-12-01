"""Project national land into each existing viewport. The subject alone determines its scale."""
from collections import defaultdict
from pathlib import Path
import runpy
import re

import numpy as np
from pyproj import Transformer
from shapely import STRtree, make_valid
from shapely.geometry import box
from shapely.ops import transform, unary_union

from atlas_travel import path_of, pixel_transform, polygons
from world_atlas_sources import ROOT, natural_earth, divisions, read, write

VIEWS=runpy.run_path(str(ROOT/'scripts/build-settlement-overlays.py'))['region_views']
MAPS=ROOT/'assets/maps'


def shard(key):
    return sum(key.encode('utf-8'))%64


def viewport(view):
    w,h=view['width'],view['height'];x0,y0,x1,y1=view['extent_m']
    inv=Transformer.from_crs(view['projection'],4326,always_xy=True)
    a,b=np.meshgrid(np.linspace(x0,x1,13),np.linspace(y0,y1,11))
    lon,lat=inv.transform(a,b)
    good=np.isfinite(lon)&np.isfinite(lat);xs=lon[good];ys=lat[good]
    if not len(xs):return []
    south=max(-90,ys.min()-.3);north=min(90,ys.max()+.3)
    if xs.max()-xs.min()>230:
        return [box(xs[xs>=0].min()-.5,south,180,north),box(-180,south,xs[xs<0].max()+.5,north)]
    return [box(max(-180,xs.min()-.3),south,min(180,xs.max()+.3),north)]


class Neighbours:
    def __init__(self):
        self.parts=[];self.codes=[]
        for r in natural_earth('countries.zip'):
            for part in polygons(make_valid(r['geometry'])):
                self.parts.append(part);self.codes.append(r['ADM0_A3'])
        self.index=STRtree(self.parts)
        self.known={}
        for f in divisions():
            p=f['properties']
            for k in ('adm1_code','iso_3166_2'):
                if p.get(k):self.known[p[k]]=p['adm0_a3']
        self.codeset=set(self.codes)

    def origin(self,key):
        key=str(key or '').removeprefix('admin:')
        if key in self.codeset:return key
        if key.startswith(('TWN:','TW-')) or key=='710000':return 'TWN'
        if re.match(r'^(\d{6}$|CHN[-:])',key):return 'CHN'
        if key.startswith('cod:'):return {'VN':'VNM','KP':'PRK','LA':'LAO'}.get(key[4:6])
        if key[:3] in self.codeset and key[3:4] in (':','-'):return key[:3]
        return self.known.get(key)

    def draw(self,view,land,countries):
        if land.is_empty:return ''
        w,h=view['width'],view['height'];sheet=box(0,0,w,h)
        targets=defaultdict(list);project=pixel_transform(view)
        for window in viewport(view):
            for i in self.index.query(window,predicate='intersects'):
                code=self.codes[i]
                if countries and code not in countries:continue
                cut=self.parts[i].intersection(window)
                if cut.is_empty:continue
                projected=transform(project,cut)
                if projected.is_empty or not np.isfinite(projected.bounds).all():continue
                targets[code].extend(polygons(make_valid(projected).intersection(sheet)))
        if not countries:
            countries={code for code,parts in targets.items() if sum(g.intersection(land).area for g in parts) > .07*land.area}
            if countries&{'CHN','TWN'}:countries.update(('CHN','TWN','HKG','MAC'))
        parts=[g for code,gs in targets.items() if code in countries for g in gs]
        if not parts:return ''
        adjacent=make_valid(unary_union(parts)).difference(land.buffer(.5)).simplify(.9,preserve_topology=True)
        return path_of(unary_union([p for p in polygons(adjacent) if p.area>2])) if adjacent.area>12 else ''

    def frames(self,doc,countries):
        paths=[];fitted=VIEWS(doc)
        for view,land,frame in fitted:
            w,h=view['width'],view['height']
            if not frame:
                x=y=0;sw=w;sh=h
            else:
                x,y,sw,sh=(frame[k] for k in ('x','y','width','height'))
            path=self.draw(view,land,countries)
            if path:paths.append([x,y,sw,sh,w,h,path])
        return paths

    def run(self):
        result=defaultdict(dict)
        for folder in ('regions','administrative'):
            for file in sorted((MAPS/folder).glob('*.json')):
                doc=read(file)
                if not isinstance(doc,dict) or 'id' not in doc or not ('image' in doc or 'views' in doc):continue
                countries={c for key in [doc.get('country'),doc.get('source_id'),doc['id'],*doc.get('source_members',())] if (c:=self.origin(key))}
                if countries&{'CHN','TWN','HKG','MAC'} or doc['id'] in ('CHN:taiwan','710000'):
                    countries.update(('CHN','TWN','HKG','MAC'))
                for view in doc.get('views',{'whole':doc}).values():
                    for plate in [view]+([view['strait']] if view.get('strait') else []):
                        key=Path(plate['image']).stem
                        a=self.frames(plate,countries)
                        if a:result[shard(key)][key]=a
        for i in range(64):write(MAPS/'neighbours'/f'{i}.json',result[i])
        print(sum(len(v) for v in result.values()),'fitted views with adjacent land',flush=True)


if __name__=='__main__':Neighbours().run()
