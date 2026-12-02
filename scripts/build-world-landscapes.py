"""Bake complete local landscapes, administrative and settlement relief grids, and field notes.

Country-sized files let a visitor open one region without loading worldwide elevation
models or thousands of photographs. Each grid encodes elevation in metres and
independent land / GHSL built-up bits; the browser lights the same data in 2D and 3D.
"""
import argparse
from collections import defaultdict
import gzip
import io
import math
import re
import zipfile
import zlib

import numpy as np
from pyproj import Transformer
import rasterio
from rasterio.features import rasterize
from rasterio.transform import from_bounds
from scipy.ndimage import map_coordinates
from shapely import make_valid
from shapely.geometry import Point, box, shape
from shapely.ops import transform, unary_union
from shapely.strtree import STRtree

from atlas_places import label, SIMPLIFIED, TRADITIONAL
from atlas_travel import WHOLE_MARKS, UNIT_MARKS, SCOPED, LABELS, path_of, polygons, unit_clips
from world_atlas_sources import BUILT, CACHE, OUT, ROOT, world_divisions, natural_earth, read, source, write
from world_regions import group_for, SOURCES

NE='https://www.naturalearthdata.com/downloads/10m-cultural-vectors/10m-admin-1-states-provinces/'
HDX='https://data.humdata.org/dataset/cod-ab-pse'
W,H=800,640


def region_title(en,cn,trad=None):
    return label(en,SIMPLIFIED.convert(cn or en),trad or None)


def split_dateline(geometry):
    if geometry.bounds[2]-geometry.bounds[0]<180:return geometry,False
    shifted=transform(lambda x,y:(np.mod(x,360),y),geometry)
    return (make_valid(shifted),True) if shifted.bounds[2]-shifted.bounds[0]<geometry.bounds[2]-geometry.bounds[0]-2 else (geometry,False)


class Frame:
    def __init__(self,geo,focus=None):
        self.land,self.wrap=split_dateline(geo)
        west,south,east,north=self.land.bounds
        if focus is not None:
            lon,lat,radius=focus
            if self.wrap:lon%=360
            self.cos=max(.06,math.cos(math.radians(lat)))
            delta=radius/111.2
            west,east,south,north=lon-delta/self.cos,lon+delta/self.cos,lat-delta,lat+delta
        else:self.cos=max(.07,math.cos(math.radians((south+north)/2)))
        scale=max((east-west)*self.cos/W,(north-south)/H,.000001)*1.09
        dx=scale*W/self.cos;dy=scale*H
        self.bounds=((west+east-dx)/2,(south+north-dy)/2,(west+east+dx)/2,(south+north+dy)/2)
        self.metre=scale*111200
        self.clip=box(*self.bounds)
        self.mask=self.land.intersection(self.clip)

    def coords(self,x,y):
        a,b,c,d=self.bounds
        return (np.asarray(x)-a)*W/(c-a),(d-np.asarray(y))*H/(d-b)

    def point(self,coord):
        x,y=coord
        return [round(float(v),1) for v in self.coords(x%360 if self.wrap else x,y)]

    def vector(self,geo):
        if self.wrap:geo=make_valid(transform(lambda x,y:(np.mod(x,360),y),geo))
        return path_of(transform(self.coords,geo.intersection(self.clip)).simplify(.4))


class Elevation:
    def __init__(self):
        with rasterio.open(source('etopo.tif')) as d:self.z=d.read(1,out_dtype='int16')
        with rasterio.open(BUILT) as b:
            self.b=b.read(1);self.bt=~b.transform;self.proj=Transformer.from_crs(4326,b.crs,always_xy=True)

    def sample(self,frame,nx,ny):
        a,b,c,d=frame.bounds
        x,y=np.meshgrid(a+(np.arange(nx)+.5)*(c-a)/nx,d-(np.arange(ny)+.5)*(d-b)/ny)
        lon=(x+180)%360-180;lat=np.clip(y,-90,90)
        height=map_coordinates(self.z,[(90-lat)*60-.5,(lon+180)*60-.5],order=1,mode='nearest')
        mask=rasterize([(frame.mask,1)],out_shape=(ny,nx),transform=from_bounds(a,b,c,d,nx,ny),
                       all_touched=True,dtype='uint8') if not frame.mask.is_empty else np.zeros((ny,nx),dtype='uint8')
        bx,by=self.proj.transform(lon,lat); col,row=self.bt*(bx,by)
        city=self.b[np.clip(row.astype('int32'),0,self.b.shape[0]-1),np.clip(col.astype('int32'),0,self.b.shape[1]-1)]
        flags=mask|(mask*(city>0).astype('uint8')<<1)
        return zlib.compress(np.where(mask,height,0).astype('<i2').tobytes()+flags.tobytes(),7)


def sites_and_cities():
    qids=read(CACHE/'heritage-qids.json')
    places=[]
    for site in read(source('heritage.json')):
        geo=site.get('coordinates') or {}
        coords=geo.get('geometry',{}).get('coordinates') or []
        if coords and isinstance(coords[0],(int,float)):coords=[coords]
        if not coords and site.get('geo_point_2d'):coords=[[site['geo_point_2d']['lon'],site['geo_point_2d']['lat']]]
        for i,p in enumerate(coords):
            if len(p)!=2 or not isinstance(p[0],(float,int)):continue
            sid=str(site['id_no'])
            places.append({'id':'heritage-'+sid+'-'+str(i),'qid':qids.get(sid),'title':region_title(site['name_en'],site.get('name_zh')),
                'lngLat':p,'kind':'heritage','url':'https://whc.unesco.org/en/list/'+sid+'/','year':str(site.get('date_inscribed',''))[:4]})
    for c in natural_earth('cities.zip'):
        places.append({'id':'city-'+str(c['NE_ID']),'qid':c.get('WIKIDATAID'),
            'title':region_title(c['NAME_EN'] or c['NAME'],c.get('NAME_ZH'),c.get('NAME_ZHT')),'lngLat':[c['LONGITUDE'],c['LATITUDE']],
            'kind':'city','population':int(c['POP_MAX'] or 0),'capital':bool(c['ADM0CAP'])})
    cached=ROOT/'.render-work/atlas-cities15000.zip'
    with zipfile.ZipFile(cached if cached.exists() else source('cities15000.zip')) as archive:
        for line in archive.read('cities15000.txt').decode().splitlines():
            row=line.split('\t')
            names=[v for v in row[3].split(',') if re.fullmatch(r'[\u3400-\u9fff·]{2,20}',v)]
            places.append({'id':'geonames-'+row[0],'title':region_title(row[1],names[0] if names else row[1]),
                'lngLat':[float(row[5]),float(row[4])],'kind':'town','population':int(row[14] or 0),
                'url':'https://www.geonames.org/'+row[0]+'/'})
    from atlas_singapore import landmarks
    for entry in landmarks():places.append({k:v for k,v in entry.items() if k not in ('pages','photo')})
    return places,STRtree([Point(p['lngLat']) for p in places])


def pick_places(geo,places,tree):
    indices=tree.query(geo,predicate='covers')
    contained=[places[i] for i in indices]
    # A boundary point occasionally falls one street outside a generalized coast.
    if not contained and geo.area<.1:
        contained=[places[i] for i in tree.query(geo.buffer(.0015),predicate='covers')]
    cities=sorted([p for p in contained if p['kind']=='city'],key=lambda p:-p['population'])
    if not cities:cities=sorted([p for p in contained if p['kind']=='town'],key=lambda p:-p['population'])
    heritage=sorted([p for p in contained if p['kind'] in ('heritage','landmark')],key=lambda p:p['id'])
    unique={}
    for p in heritage:
        unique.setdefault(p['url'],p)
    return list(unique.values()),cities


def select_places(sites,cities,count=8):
    candidates=[*sites,*cities[:4]]
    if not candidates:return []
    chosen=[candidates[0]]
    if cities and sites:chosen.append(cities[0])
    def distance(p):
        x,y=p['lngLat']
        return min((min(abs(x-q['lngLat'][0]),360-abs(x-q['lngLat'][0]))*math.cos(math.radians(y)))**2+(y-q['lngLat'][1])**2 for q in chosen)
    while len(chosen)<min(count,len(candidates)):
        p=max((p for p in candidates if p not in chosen),key=distance)
        chosen.append(p)
    return chosen


def record_frame(frame,grid,pack,nx,ny,places):
    payload=grid.sample(frame,nx,ny); offset=len(pack);pack.extend(payload)
    points={p['id']:xy for p in places if 0<=(xy:=frame.point(p['lngLat']))[0]<=W and 0<=xy[1]<=H}
    return {'outline':path_of(transform(frame.coords,frame.mask).simplify(.35)),'grid':[offset,len(payload),nx,ny],
            'metresPerPixel':round(frame.metre,4),'bounds':[round(n,7) for n in frame.bounds],'points':points}


def dc_geometry(features,country_names):
    result=defaultdict(list)
    for f in features:
        p=f['properties'];geo=make_valid(shape(f['geometry']))
        if geo.is_empty or p['adm0_a3']=='PSX':continue
        en=p.get('name_en') or p.get('name') or p['admin']
        name=region_title(en,p.get('name_zh'),p.get('name_zht'))
        if not p.get('name_zh') and p['adm0_a3'] in country_names:
            c=country_names[p['adm0_a3']];name=label(c['en']+' (unassigned area)',c['zh-CN']+'（未分区）',c['zh-TW']+'（未分區）')
        result[p['adm0_a3']].append({'id':p['adm1_code'],'qid':p.get('wikidataid'),'title':name,
                                    'geo':geo,'group':group_for(p['adm0_a3'],p)})
    palestine=read(ROOT/'tools/relief-atlas/regions/palestine-governorates.json')
    for f in palestine['features']:
        p=f['properties'];result[p['part']].append({**p,'geo':shape(f['geometry']),'group':None})
    return result


def article(record,bank):
    a=bank.get(record.get('qid'),{})
    title=record['title'].copy()
    if not re.search('[\u3400-\u9fff]',title['zh-CN']):
        zh=a.get('titles',{}).get('zh') or a.get('labels',{}).get('zh','')
        if zh:title=region_title(title['en'],zh)
    result={'title':title}
    if a.get('photo'):result['photo']=a['photo']
    return result


def urban_frame(geo,frame,focus,radius_km=None):
    if focus:
        lon,lat=focus['lngLat']
        radius=radius_km or max(4,min(44,3+math.sqrt(focus['population'])*.017))
    else:
        center=frame.land.representative_point();lon,lat=center.x,center.y
        radius=max(.65,min(14,frame.metre*W/2800))
    return Frame(geo,(lon,lat,radius))


def apply_book_travel(book, country_shape, unit_shapes):
    code=book['code']
    whole=WHOLE_MARKS.get(code)
    book['restricted']=bool(whole)
    book.pop('travel',None)
    if whole:
        if whole!=code:book['travel']={'code':whole}
        return
    if code not in SCOPED:return
    unit_marks=dict(UNIT_MARKS.get(code,{}))
    if not unit_marks.keys()<=book['units'].keys():
        raise ValueError(f'Missing marked administrative area in {code}')
    shapes={u:unit_shapes[u] for u in book['units']}
    clips=unit_clips(code,shapes)
    region_masks={}
    def descendants(key):
        if key in book['units']:return [key]
        return [unit for child in book['regions'][key]['children'] for unit in descendants(child)]
    for key in book['regions']:
        members=descendants(key)
        marked=[u for u in members if u in unit_marks or u in clips]
        if not marked:continue
        shape=country_shape if key=='@' else make_valid(unary_union([unit_shapes[u] for u in members]))
        # Reuse the exact frame used for this plate's terrain and child hit areas.
        path=True if all(u in unit_marks for u in members) else Frame(shape).vector(
            make_valid(unary_union([clips.get(u,unit_shapes[u]) for u in marked])).intersection(shape))
        if path:region_masks[key]={'path':path,'codes':[SCOPED[code]]}
    for u,piece in clips.items():
        unit=book['units'][u];frame=Frame(shapes[u])
        close=urban_frame(shapes[u],frame,book['places'].get(unit['focus']))
        unit_marks[u]={'code':SCOPED[code],'whole':frame.vector(piece),'urban':close.vector(piece)}
    book['travel']={'units':unit_marks,'regions':region_masks}


def country_book(code,country,units,places,tree,grid):
    geo=make_valid(country['geometry']); pack=bytearray()
    doc={'code':code,'title':country['title'],'qid':country.get('qid'),'source':HDX if code in LABELS else NE,
         'restricted':False,'regions':{},'units':{},'places':{}}
    groups=defaultdict(list);group_names={};all_shapes={}
    if not units:
        units=[{'id':code,'title':country['title'],'qid':country.get('qid'),'geo':geo,'group':None}]
    neighbourhood=country.get('neighbourhood',geo).simplify(.0008,preserve_topology=True)
    def anchors(frame,nx,ny,chosen,context=True):
        for place in chosen:doc['places'][place['id']]=place
        result=record_frame(frame,grid,pack,nx,ny,chosen)
        if context:
            nearby=neighbourhood
            if frame.wrap:nearby=make_valid(transform(lambda x,y:(np.mod(x,360),y),nearby))
            nearby=nearby.intersection(frame.clip)
            if not nearby.is_empty:
                rest=make_valid(transform(frame.coords,nearby)).difference(transform(frame.coords,frame.mask).buffer(.55)).simplify(.8)
                if rest.area>3:result['context']=path_of(rest)
        return result
    for unit in units:
        g=unit['geo'];key=unit['id'];all_shapes[key]=g
        sites,cities=pick_places(g,places,tree); selected=select_places(sites,cities,5)
        frame=Frame(g)
        nx,ny=(168,134) if code=='SGP' else (100,80)
        whole=anchors(frame,nx,ny,selected)
        focus=cities[0] if cities else None
        close=urban_frame(g,frame,focus,8 if code=='SGP' else None)
        urban=anchors(close,nx,ny,selected)
        if focus:doc['places'][focus['id']]=focus
        doc['units'][key]={'title':unit['title'],'qid':unit.get('qid'),'whole':whole,'urban':urban,'focus':focus['id'] if focus else None}
        if unit.get('group'):
            slug,title=unit['group'];groups[slug].append(key);group_names[slug]=title
    def region(key,title,g,members):
        frame=Frame(g);sites,cities=pick_places(g,places,tree)
        data=anchors(frame,340,272,select_places(sites,cities),key!='@')
        data['title']=title;data['children']={id:frame.vector(part) for id,part in members.items()}
        doc['regions'][key]=data
    root_children={}
    grouped=set()
    for slug,keys in groups.items():
        grouped.update(keys);g=make_valid(unary_union([all_shapes[k] for k in keys]));key='@'+slug
        root_children[key]=g
        region(key,group_names[slug],g,{k:all_shapes[k] for k in keys})
    root_children.update({k:g for k,g in all_shapes.items() if k not in grouped})
    region('@',country['title'],geo,root_children)
    if groups:doc['groupSource']=SOURCES[code]
    apply_book_travel(doc,geo,all_shapes)
    write(OUT/'countries'/(code+'.json'),doc)
    (OUT/'countries'/(code+'.wgd')).write_bytes(pack)


def build_content():
    bank=read(CACHE/'world-articles.json')
    for path in (OUT/'countries').glob('*.json'):
        doc=read(path)
        articles={'@':article(doc,bank)}
        for k,v in {**doc['units'],**doc['places']}.items():articles[k]=article(v,bank)
        write(OUT/'articles'/path.name,articles)
    from atlas_singapore import publish_landmark_content
    publish_landmark_content()


def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--only',nargs='*');parser.add_argument('--content',action='store_true')
    parser.add_argument('--bounds-only', action='store_true', help='Add geographic extents to previously baked administrative views')
    args=parser.parse_args()
    if args.content:return build_content()
    rows={r['ADM0_A3']:{'geometry':r['geometry'],'qid':r.get('WIKIDATAID'),
         'title':region_title(r['NAME_EN'] or r['NAME'],r['NAME_ZH'],r.get('NAME_ZHT'))} for r in natural_earth('countries.zip') if r['ADM0_A3']!='PSX'}
    units=dc_geometry(world_divisions(),{code:r['title'] for code,r in rows.items()})
    rows['SGP']['geometry']=units['SGP'][0]['geo']
    rows['VNM']['geometry']=unary_union([unit['geo'] for unit in units['VNM']])
    strait_land=unary_union([make_valid(rows[c]['geometry']) for c in ('CHN','TWN','HKG','MAC')])
    for code in ('CHN','TWN','HKG','MAC'):rows[code]['neighbourhood']=strait_land
    for code,title in LABELS.items():
        rows[code]={'title':title,'geometry':unary_union([u['geo'] for u in units[code]]),'qid':'Q39760' if code=='gaza' else 'Q36678'}
    # Include every independent map unit in both Natural Earth layers.
    for code,items in units.items():
        if code not in rows:rows[code]={'title':items[0]['title'],'geometry':unary_union([u['geo'] for u in items])}
    if not args.bounds_only:
        places,tree=sites_and_cities(); grid=None if args.only==['SGP'] else Elevation()
    for i,(code,row) in enumerate(rows.items(),1):
        if args.only and code not in args.only:continue
        if args.bounds_only:
            path=OUT/'countries'/(code+'.json')
            book=read(path)
            geometries={unit['id']:unit['geo'] for unit in units.get(code,[])} or {code:row['geometry']}
            for key,unit in book['units'].items():
                geo=geometries[key];whole=Frame(geo)
                urban=urban_frame(geo,whole,book['places'].get(unit['focus']),8 if code=='SGP' else None)
                for view,frame in [('whole',whole),('urban',urban)]:
                    current=unit[view]
                    if abs(current['metresPerPixel']-frame.metre)>.0001:
                        raise ValueError(f'Mismatched terrain frame: {code}/{key}/{view}')
                    current['bounds']=[round(n,7) for n in frame.bounds]
            write(path,book)
            continue
        if code=='SGP':
            from atlas_singapore import SingaporeTerrain
            country_book(code,row,units[code],places,tree,SingaporeTerrain())
        else:
            country_book(code,row,units.get(code),places,tree,grid)
        if i%20==0:print('World local landscapes',i,'/',len(rows),flush=True)
    print('Countries and territories:',len(rows),flush=True)


if __name__=='__main__':main()
