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

from atlas_travel import WHOLE_MARKS, UNIT_MARKS, EXTRA_MARKS, SCOPED, GAZA, WEST_BANK, mark_for_unit, mark_geometries, path_of, pixel_transform, polygons
from world_atlas_sources import ROOT, divisions, natural_earth, read, write

frame_tools=runpy.run_path(str(ROOT/'scripts/build-settlement-overlays.py'))
REGIONS=ROOT/'assets/maps/regions'
ADMIN=ROOT/'assets/maps/administrative'


def main():
    countries={r['ADM0_A3']:r['geometry'] for r in natural_earth('countries.zip')}
    features=divisions()
    palestine={GAZA:'gaza',WEST_BANK:'west-bank'}
    shapes={}
    known={}
    for item in features:
        p=item['properties'];unit=p['adm1_code'];country=p['adm0_a3']
        if unit in palestine:countries[palestine[unit]]=make_valid(shape(item['geometry']))
        if unit in UNIT_MARKS.get(country,{}):shapes[unit]=make_valid(shape(item['geometry']))
        known[unit]=(palestine.get(unit,country),unit)
        if p.get('iso_3166_2') not in ('-99',None):known[p['iso_3166_2']]=known[unit]
    for f in read(ROOT/'tools/relief-atlas/regions/palestine-governorates.json')['features']:
        p=f['properties'];shapes[p['id']]=make_valid(shape(f['geometry']))
        known[p['id']]=(p['part'],p['id'])
    # These fitted Tibetan plates use the atlas's older geographic identifiers.
    for alias,iso in {'IND:Ladakh':'IN-LA','IND:LahaulSpiti':'IN-HP','IND:Sikkim':'IN-SK'}.items():
        known[alias]=known[iso]
    geos=[];owners=[]
    for code,geometry in sorted(mark_geometries(countries,shapes).items()):
        for part in polygons(geometry):
            geos.append(part.simplify(.003));owners.append(code)
    tree=STRtree(geos)
    units=read(ADMIN/'manifest.json')['units']
    def coverage(key):
        """Return a whole-area mark and the set of possible marks, if known."""
        key=str(key).removeprefix('admin:')
        if key in known:
            owner,unit=known[key]
            mark=mark_for_unit(owner,unit)
            return mark,{mark} if mark else {EXTRA_MARKS[owner]} if owner in EXTRA_MARKS else set()
        if key.startswith('cod:KP'):key='PRK'
        elif key.startswith('cod:LA'):key='LAO'
        elif key.startswith('cod:VN'):key='VNM'
        elif re.fullmatch(r'\d{6}|CHN[-:].*',key):key='CHN'
        else:key=key.partition(':')[0]
        if key=='PSX':return None,{area for c in palestine.values() if (area:=WHOLE_MARKS.get(c) or SCOPED.get(c))}
        if key not in countries:return None,None
        mark=WHOLE_MARKS.get(key)
        return mark,{mark} if mark else {SCOPED[key]} if key in SCOPED else set()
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
        d=read(REGIONS/file); ident=d['id']
        sources=d.get('source_members') or [d.get('source_id') or ident]
        refs=[coverage(key) for key in sources]
        whole={mark for mark,_ in refs}
        allowed=None if any(areas is None for _,areas in refs) else set().union(*(areas for _,areas in refs))
        if len(whole)==1 and None not in whole:result,codes=True,sorted(whole)
        elif allowed==set():result,codes=None,[]
        elif 'extent_m' in d:result,codes=intersect(d,allowed)
        elif d.get('restrictedPath') and ident=='people:korean':result,codes=d['restrictedPath'],['PRK']
        else:result,codes=None,[]
        if result:masks[ident]=result;region_codes[ident]=codes
        if i%250==0:print('Fitted plates',i,'/',len(records),flush=True)
    admins={};admin_codes={}
    for key,entry in units.items():
        mark,possible=coverage(key)
        if mark:admins[key]=True;admin_codes[key]=[mark]
        elif possible:
            d=read(ROOT/entry['file'])
            views={k:intersect(v,possible) for k,v in d['views'].items()}
            if not any(mask for mask,_ in views.values()):continue
            admins[key]={k:mask or False for k,(mask,_) in views.items()}
            admin_codes[key]=sorted({c for _,codes in views.values() for c in codes})
    write(ROOT/'assets/maps/relief/travel-details.json',{'regions':masks,'administrative':admins,
          'regionCodes':region_codes,'administrativeCodes':admin_codes})
    print('Travel overlays on',len(masks),'fitted regional plates and',len(admins),'administrative records.',flush=True)


if __name__=='__main__':main()
