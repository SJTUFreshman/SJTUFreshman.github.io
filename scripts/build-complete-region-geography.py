"""Rebuild clipped regional plates from complete source geometry and real DEM.

No overview-map crop is used as a geographic or elevation source. The archived
Natural Earth admin-1 polygons and administrative WGS84 polygons supply full
extents. DEM samples are cached as compact offline scenes in the repository.
"""
from __future__ import annotations
import argparse, concurrent.futures, gzip, hashlib, importlib.util, json, math, re
from pathlib import Path
import numpy as np
from PIL import Image
from pyproj import Transformer
from shapely import make_valid
from shapely.geometry import shape, Polygon, box, Point, mapping
from shapely.ops import transform, unary_union
from rasterio.transform import from_bounds
from rasterio.warp import reproject, Resampling
from scipy.ndimage import map_coordinates
from atlas_islands import add_island_groups

ROOT=Path(__file__).resolve().parents[1]
OUT=ROOT/'assets/maps/regions'
ARCHIVE=ROOT/'tools/relief-atlas/complete-regions'
def read(p):return json.loads(Path(p).read_text(encoding='utf-8'))
def write(p,d):
    Path(p).parent.mkdir(parents=True,exist_ok=True)
    Path(p).write_text(json.dumps(d,ensure_ascii=False,separators=(',',':'))+'\n',encoding='utf-8')
def load(name,filename):
    spec=importlib.util.spec_from_file_location(name,ROOT/'scripts'/filename);m=importlib.util.module_from_spec(spec);spec.loader.exec_module(m);return m
regional=load('complete_regional','build-region-terrain.py')
coverage=load('complete_coverage','build-region-coverage.py')
CURRENT='scene'
CURRENT_ARCHIVE=''
WRAP_BOUNDARIES=False
def catalog():
    data=json.loads(gzip.decompress((ROOT/'tools/relief-atlas/footprints/administrative-20261016/cache/ne_10m_admin_1_states_provinces.geojson.gz').read_bytes()))
    result={};countries={};regional_groups={}
    for f in data['features']:
        p=f['properties'];g=regional.polygonal(make_valid(shape(f['geometry'])))
        unit={'id':p['adm1_code'],'name':p['name'],'country':p['adm0_a3'],'geometry':g,'label':regional.label(p.get('name_en') or p['name'],p.get('name_zh') or p['name'])}
        result[p['adm1_code']]=unit
        if p.get('iso_3166_2'):result[p['iso_3166_2']]=unit
        countries.setdefault(p['adm0_a3'],[]).append(g)
        if p['adm0_a3'] in ('FRA','ITA','ESP','GBR'):
            regional_groups.setdefault(p['adm0_a3']+':'+(p.get('region') or p['name']),[]).append(g)
    for code,gs in countries.items():result[code]={'id':code,'name':code,'geometry':regional.polygonal(unary_union(gs)),'country':code}
    for code,gs in regional_groups.items():result[code]={'id':code,'name':code.split(':',1)[1],'geometry':regional.polygonal(unary_union(gs)),'country':code[:3]}
    # Natural Earth snapshot predates the federal district's 2016 name/code
    # change; the outer administrative boundary is the same unit.
    result['MX-CMX']={**result['MX-DIF'],'id':'MX-CMX','name':'Mexico City','label':regional.label('Mexico City','墨西哥城','墨西哥城')}
    for current,former in [('NO-55','NO-19'),('NO-56','NO-20')]:result[current]={**result[former],'id':current}
    result['NO-50']={'id':'NO-50','name':'Trøndelag','country':'NOR','geometry':unary_union([result['NO-16']['geometry'],result['NO-17']['geometry']])}
    admin=json.loads(gzip.decompress((ROOT/'tools/relief-atlas/administrative/units-wgs84.geojson.gz').read_bytes()))
    for f in admin['features']:
        p=f['properties'];ident=str(p.get('id') or p.get('adcode'));result[ident]={**p,'id':ident,'geometry':regional.polygonal(make_valid(shape(f['geometry'])))}
    result['RU-TY']=dict(result['RUS:Tuva']) if 'RUS:Tuva' in result else result['RU-TY']
    result['RUS:Tuva']=result['RU-TY']
    add_island_groups(result)
    from atlas_places import label
    archive=ROOT/'tools/relief-atlas/regions/east-asia-admin1.geojson.gz'
    from atlas_administered_land import provincial_features
    for feature in provincial_features(json.loads(gzip.decompress(archive.read_bytes()))['features']):
        p=feature['properties']
        result[p['id']]={**p,'label':label(p['name'],p['zh']),'geometry':regional.polygonal(make_valid(shape(feature['geometry'])))}
    city_file=archive.with_name('korean-special-cities.geojson')
    for feature in read(city_file)['features']:
        p=feature['properties']; parent=result[p['within']]
        footprint=parent['geometry'].intersection(make_valid(shape(feature['geometry'])))
        result[p['id']]={**p,'label':label(p['name'],p['zh']),'geometry':regional.polygonal(footprint)}
        parent['geometry']=regional.polygonal(parent['geometry'].difference(footprint))
    for feature in json.loads(gzip.decompress(archive.with_name('european-local-boundaries.geojson.gz').read_bytes()))['features']:
        key=feature['properties']['id']
        result[key]={'id':key,'geometry':regional.polygonal(make_valid(shape(feature['geometry'])))}
    atlas=read(ROOT/'assets/maps/relief/atlas.json')['maps']
    for meta in atlas.values():
        for r in meta.get('overview',{}).get('regions',[])+meta.get('cultural',{}).get('regions',[])+meta.get('regions',[]):
            members=[result[str(i)]['geometry'] for i in r.get('members',[]) if str(i) in result]
            if r['id'] not in result and members:result[r['id']]={**r,'geometry':regional.polygonal(unary_union(members))}
            if r['id'] in result:result[r['id']]['visited']=result[r['id']].get('visited',False) or r.get('visited',False)
    return result

def dem(bounds,crs,extent,width,height):
    """Adaptive global Terrarium sampling; handles dateline wrap and polar cap."""
    global CURRENT_ARCHIVE
    metadata={'bounds':list(bounds),'projection':crs,'extent_m':list(extent),'width':width,'height':height,'sampling':'inverse-geographic-v1'}
    archive=ARCHIVE/('scene-'+hashlib.sha256(json.dumps(metadata,sort_keys=True).encode()).hexdigest()[:24]+'.npz')
    CURRENT_ARCHIVE=archive.relative_to(ROOT).as_posix()
    if archive.exists():
        with np.load(archive,allow_pickle=False) as d:
            md=json.loads(str(d['metadata']))
            if all(md.get(k)==v for k,v in metadata.items()):return d['elevation_qm'].astype(np.float32)/4,md['zoom']
    west,south,east,north=bounds
    zoom=max(2,min(11,math.ceil(math.log2(360/max(east-west,(north-south)*1.25)))+2))
    n=2**zoom
    def xy(lon,lat):return (lon+180)/360*n,(1-math.asinh(math.tan(math.radians(max(-85.051128,min(85.051128,lat)))))/math.pi)/2*n
    left,top=map(math.floor,xy(west,north));right,bottom=map(math.floor,xy(east,south))
    top=max(0,top);bottom=min(n-1,bottom)
    mosaic=np.zeros(((bottom-top+1)*256,(right-left+1)*256),dtype=np.float32)
    def fetch(pair):
        x,y=pair;f=regional.CACHE/f'terrarium/{zoom}/{x%n}/{y}.png'
        regional.download(f'{regional.TILE}/{zoom}/{x%n}/{y}.png',f)
        a=np.asarray(Image.open(f).convert('RGB'),dtype=np.float32)
        return x,y,a[:,:,0]*256+a[:,:,1]+a[:,:,2]/256-32768
    with concurrent.futures.ThreadPoolExecutor(max_workers=12) as pool:
        for x,y,a in pool.map(fetch,[(x,y) for y in range(top,bottom+1) for x in range(left,right+1)]):mosaic[(y-top)*256:(y-top+1)*256,(x-left)*256:(x-left+1)*256]=a
    # Inverse sampling keeps longitude continuous through the dateline. A
    # normal GDAL Mercator warp silently returns empty elevations for positive
    # longitudes beyond 180 degrees (notably the independently fitted USA).
    x0,y0,x1,y1=extent
    xs=x0+(np.arange(width)+.5)*(x1-x0)/width;ys=y1-(np.arange(height)+.5)*(y1-y0)/height
    xx,yy=np.meshgrid(xs,ys)
    lon,lat=Transformer.from_crs(crs,'EPSG:4326',always_xy=True).transform(xx,yy)
    lon=lon+360*np.round(((west+east)/2-lon)/360)
    lat=np.clip(lat,-85.051128,85.051128)
    sx=(lon+180)/360*n*256-left*256-.5
    sy=(1-np.arcsinh(np.tan(np.radians(lat)))/math.pi)/2*n*256-top*256-.5
    elevation=map_coordinates(mosaic,[sy,sx],order=1,mode='constant',cval=0).astype(np.float32)
    q=np.round(np.clip(elevation,0,16383)*4).astype('uint16');metadata['zoom']=zoom
    archive.parent.mkdir(parents=True,exist_ok=True)
    temporary=archive.with_suffix('.tmp.npz');np.savez_compressed(temporary,elevation_qm=q,metadata=json.dumps(metadata));temporary.replace(archive)
    return q.astype(np.float32)/4,zoom

regional.dem=dem
# Use archived border lines and the existing eastern-sector display exclusion.
regional.boundary_lines=lambda:json.loads(gzip.decompress((ROOT/'tools/relief-atlas/regions/international-borders.geojson.gz').read_bytes()))['features']
_visible_boundaries=regional.visible_boundary_lines
def wrapped_boundaries():
    features=_visible_boundaries()
    if not WRAP_BOUNDARIES:return features
    return [{**f,'geometry':mapping(transform(lambda x,y,z=None:(np.where(np.asarray(x)<0,np.asarray(x)+360,np.asarray(x)),y),shape(f['geometry'])))} for f in features]
regional.visible_boundary_lines=wrapped_boundaries

def unwrapped(g):
    if g.bounds[2]-g.bounds[0]>300:
        return transform(lambda x,y,z=None:(np.where(np.asarray(x)<0,np.asarray(x)+360,np.asarray(x)),y),g)
    return g
def clusters(g):
    """Keep remote islands visible in their own fitted geographic frames."""
    g=unwrapped(g)
    polygons=list(g.geoms) if hasattr(g,'geoms') else [g]
    # Near-coastal islands stay with the adjacent mainland. Remote components
    # get inset frames; none are discarded merely because they are small.
    merged=unary_union([p.buffer(1.25) for p in polygons])
    groups=list(merged.geoms) if hasattr(merged,'geoms') else [merged]
    groups=sorted([regional.polygonal(g.intersection(part)) for part in groups],key=lambda p:p.area,reverse=True)
    # Nearby offshore pieces often already lie inside the mainland's geographic
    # frame (Mexico is the clearest example). Keep their true spatial relation;
    # do not enlarge every small island into a competing standalone panel.
    main=groups[0];separate=[]
    west,south,east,north=main.bounds
    if east-west>60:return groups
    for part in groups[1:]:
        w,s,e,n=part.bounds
        if max(east,e)-min(west,w)<=max(east-west,1)*1.3 and max(north,n)-min(south,s)<=max(north-south,1)*1.3:main=unary_union([main,part])
        else:separate.append(part)
    return [main,*separate]

def render_record(record,geometry,members):
    global CURRENT,WRAP_BOUNDARIES
    name=Path(record['image']).stem
    groups=[geometry] if record['id'] in ('people:vietnamese','culture:vietnam-central','cod:VN48','cod:VN56') else clusters(geometry)
    # A few near-by islands can be covered in one enlarged frame rather than
    # dozens of unreadable specks; grouping preserves every source polygon.
    if len(groups)>9:
        groups=groups[:8]+[unary_union(groups[8:])]
    subregions=[];frames=[];archives=[]
    image=Image.new('RGBA',(1280,1000))
    cols=2 if len(groups)>1 else 0
    main_width=900 if cols else 1280
    transform_docs=[]
    for i,g in enumerate(groups):
        WRAP_BOUNDARIES=geometry.bounds[2]-geometry.bounds[0]>300
        CURRENT=f'{name}-{i}'
        if i==0:width,height=main_width,1000;x=y=0
        elif i==1:
            width=350;height=700 if len(groups)==2 else 390;x=915;y=150 if len(groups)==2 else 25
        else:
            rows=math.ceil((len(groups)-2)/cols);width=175;height=min(250,530//rows)
            x=915+(i-2)%cols*180;y=440+(i-2)//cols*(height+10)
        source_members=[]
        for member in members:
            member_g=transform(lambda x,y,z=None:(np.where(np.asarray(x)<0,np.asarray(x)+360,np.asarray(x)),y),member['geometry']) if geometry.bounds[2]-geometry.bounds[0]>300 else member['geometry']
            part=regional.polygonal(member_g.intersection(g))
            if not part.is_empty:source_members.append(dict(member,geometry=part))
        if not source_members:source_members=[{'id':record['id'],'name':record['title'].get('en',record['id']),'label':record['title'],'geometry':g}]
        elif record.get('includeUnassignedLand'):
            remaining=regional.polygonal(g.difference(unary_union([m['geometry'] for m in source_members])))
            if not remaining.is_empty and remaining.area>1e-7:
                source_members.append({'id':record['id'],'name':record['title']['en'],'label':record['title'],'geometry':remaining})
        # Small inset frames need proportionate margins; the default 110px
        # margin would consume most of a 175px frame.
        plate,data,pixels=regional.plate(source_members,width,height,padding=30 if i else 110)
        image.alpha_composite(plate,(x,y))
        def move_path(p):return coverage.transform_path(p,-x,-y,1)
        for sub in data['subregions']:
            original=next((m for m in members if m['id']==sub['id']),{})
            sub['path']=move_path(sub['path']);sub['center']=[sub['center'][0]+x,sub['center'][1]+y]
            for key in ('explore','administrative','hierarchyNode'):
                if key in original:sub[key]=original[key]
            subregions.append(sub)
        archives.append(CURRENT_ARCHIVE)
        if i:
            title=regional.label(f'Detached territory {i}',f'离岛／分离地域 {i}',f'離島／分離地域 {i}')
            labels=[m.get('label') for m in source_members if m.get('label')]
            if len(labels)==1 and labels[0]!=record['title']:title=labels[0]
            if record.get('source_id')=='USA' and g.bounds[1]>50:title=regional.label('Alaska / Aleutian Islands','阿拉斯加／阿留申群岛','阿拉斯加／阿留申群島')
            frames.append({'id':f'part-{i}','x':x,'y':y,'width':width,'height':height,'title':title,'projection':data['projection'],'extent_m':data['extent_m'],'outline':data['outline']})
        transform_docs.append((data,x,y,width,height,g))
    merged={}
    for sub in subregions:
        if sub['id'] in merged:merged[sub['id']]['path']+=sub['path']
        else:merged[sub['id']]=sub
    subregions=list(merged.values())
    image.save(ROOT/record['image'],quality=88,method=5)
    first=transform_docs[0][0]
    record['main_outline']=first['outline']
    record.update(width=1280,height=1000,outline=''.join(coverage.transform_path(d['outline'],-x,-y,1) for d,x,y,w,h,g in transform_docs),subregions=subregions,
        borders=[{**b,'path':coverage.transform_path(b['path'],-x,-y,1)} for d,x,y,w,h,g in transform_docs for b in d['borders']],inset_frames=frames,projection=first['projection'])
    # Main view is drawn at its own width. Expand the public coordinate extent
    # so map-coordinate projection remains correct in the 1280-wide SVG.
    x0,y0,x1,y1=first['extent_m'];record['extent_m']=[x0,y0,x0+(x1-x0)*1280/main_width,y1]
    # The global content table supplies true city / sight coordinates. Refit
    # those anchors through the same geographic frame used by each plate.
    record['places']=regional.places_for(record,{'mode':record.get('mode','culture'),'members':members})
    for place in record['places']:
        lon,lat=place['lngLat'];point=Point(lon+360 if lon<0 and geometry.bounds[2]-geometry.bounds[0]>300 else lon,lat)
        for data,x,y,width,height,g in transform_docs:
            if g.buffer(.002).covers(point):
                tx,ty=Transformer.from_crs('EPSG:4326',data['projection'],always_xy=True).transform(point.x,point.y)
                a,b,c,d=data['extent_m'];place['point']=[round(x+(tx-a)/(c-a)*width,1),round(y+(d-ty)/(d-b)*height,1)];break
    record['geographic_bounds']=list(unwrapped(geometry).bounds)
    record['terrain_provenance']={'method':'independent complete-geometry DEM bake','geometry_source':'tools/relief-atlas/footprints/administrative-20261016/cache/ne_10m_admin_1_states_provinces.geojson.gz','dem_source':'https://registry.opendata.aws/terrain-tiles/','source_archives':archives,'independent_lighting_bake':True,'scope':'Complete source geometry, fitted independently of all overview map windows; detached parts retain separate fitted frames.'}
    record['complete_geometry_version']='20261130-v2'
    record['dem_sampling_version']='inverse-geographic-v1'
    record['geographic_layout_version']='nearby-islands-20261130'
    record['source_geometry_sha256']=hashlib.sha256(geometry.wkb).hexdigest()
    return record

def source_for(record,lookup):
    ident=record.get('source_id',record['id'])
    return lookup.get(ident)


def project_overlay(geometry, record):
    """Draw a geographic mask in the same main and inset frames as the DEM."""
    pieces = []
    frames = [dict(record, x=0, y=0, outline=record['main_outline']), *record.get('inset_frames', [])]
    for frame in frames:
        projection = Transformer.from_crs('EPSG:4326', frame['projection'], always_xy=True)
        x0, y0, x1, y1 = frame['extent_m']
        def pixels(x, y):
            mx, my = projection.transform(x, y)
            return ((np.asarray(mx)-x0)*frame['width']/(x1-x0),
                    (y1-np.asarray(my))*frame['height']/(y1-y0))
        area = make_valid(transform(pixels, geometry)).intersection(make_valid(coverage.shape_of(frame['outline'])))
        if not area.is_empty:
            pieces.append(coverage.transform_path(regional.path(area.simplify(.5)), -frame['x'], -frame['y'], 1))
    return ''.join(pieces)

def build_hierarchy(only=None, force=False):
    lookup=catalog();nodes=read(ROOT/'scripts/atlas-hierarchy-geography.json')['nodes'];by={n['id']:n for n in nodes}
    index=read(OUT/'manifest.json');articles=read(OUT/'content.json')['entries']
    admin=read(ROOT/'assets/maps/administrative/manifest.json')['units']
    for n in nodes:
        if only and n['id'] not in only:continue
        missing=[i for i in n['members'] if i not in lookup]
        if missing:raise ValueError(f'{n["id"]}: missing geometry {missing}')
        geometry=unary_union([lookup[i]['geometry'] for i in n['members']])
        members=[]
        for division in n.get('divisions', []):
            parts = [lookup[key] for key in division['members']]
            members.append({**division, 'name':division['label']['en'], 'geometry':unary_union([part['geometry'] for part in parts]),
                            'visited':any(part.get('visited') for part in parts)})
        for child_id in ([] if members else n.get('children',[])):
            child=by.get(child_id)
            if not child:continue
            members.append({'id':child_id,'hierarchyNode':('admin:'+child_id if child['level']=='administrative' else child_id),'label':child['title'],'name':child['title']['en'],'visited':any(lookup[i].get('visited',False) for i in child['members']),
                'geometry':unary_union([lookup[i]['geometry'] for i in child['members']]),'explore':{'map':'hierarchy','view':child['level'],'region':{'id':child_id,'label':child['title']}}})
        if not members:
            for ident in n['members']:
                member=dict(lookup[ident]);member['id']=ident;member['administrative']=ident in admin
                if ident in articles:member['label']=articles[ident].get('label') or member.get('label')
                members.append(member)
        name='hierarchy-'+n['id'].replace(':','-')
        record={'id':n['id'],'mode':n['level'],'title':n['title'],'width':1280,'height':1000,'image':f'assets/maps/regions/{name}.webp','visited':any(bool(lookup[i].get('visited')) for i in n['members']),'material':regional.MATERIAL,'note':n.get('geometryNote',{}),'source_members':n['members'],'hierarchy_source_children':n.get('children',[]),'includeUnassignedLand':bool(n.get('divisions'))}
        print('Hierarchy plate',n['id'],flush=True)
        previous=read(OUT/(name+'.json')) if (OUT/(name+'.json')).exists() else {}
        stable_layout=not previous.get('inset_frames') or previous.get('geographic_layout_version')=='nearby-islands-20261130'
        division_key = hashlib.sha256(b''.join(m['id'].encode() + m['geometry'].wkb for m in members)).hexdigest() if n.get('divisions') else None
        if not force and previous.get('complete_geometry_version')=='20261130-v2' and stable_layout and previous.get('division_hash')==division_key and previous.get('hierarchy_source_children')==n.get('children',[]) and previous.get('source_geometry_sha256')==hashlib.sha256(geometry.wkb).hexdigest():record=previous
        else:render_record(record,geometry,members)
        record['title']=n['title']
        if division_key:record['division_hash']=division_key
        current_labels={m['id']:m.get('label') for m in members if m.get('label')}
        for sub in record['subregions']:
            if sub['id'] in current_labels:sub['label']=current_labels[sub['id']]
        if n.get('restrictedMembers'):
            footprint=unary_union([lookup[i]['geometry'] for i in n['restrictedMembers']])
            record['restrictedPath']=project_overlay(footprint,record)
        if n['level']=='administrative':record['subregions']=[]
        write(OUT/(name+'.json'),record)
        article={k:v for k,v in n.items() if k in ('description','title','sources','geometryNote')}
        article['label']=n['title'];article['textKind']='editorial-cultural';article['textSources']=n.get('sources',[])
        article['source']=next(iter(n.get('sources',[])),None)
        photo_keys=[n['photoMember']] if n.get('photoMember') else n['members']
        source=next((articles[i] for i in photo_keys if articles.get(i,{}).get('photo')), {})
        if source.get('photo'):article['photo']=source['photo']
        else:
            photo_builder=load('complete_photos','build-region-content.py')
            p=geometry.representative_point()
            article['photo']=photo_builder.satellite_photograph(n['id'],{'lngLat':[p.x,p.y],'label':n['title']})
        entries={n['id']:article}
        for sub in record['subregions']:
            entry=articles.get(sub['id'])
            if sub['id'] in by:
                node=by[sub['id']];entry={'label':node['title'],'description':node.get('description',{}),'textKind':'editorial-cultural','textSources':node.get('sources',[]),'source':next(iter(node.get('sources',[])),None)}
                photo_keys=[node['photoMember']] if node.get('photoMember') else node['members']
                child_source=next((articles[i] for i in photo_keys if articles.get(i,{}).get('photo')), {})
                if child_source.get('photo'):entry['photo']=child_source['photo']
                else:
                    photo_builder=load('complete_photos','build-region-content.py');point=unary_union([lookup[i]['geometry'] for i in node['members']]).representative_point()
                    entry['photo']=photo_builder.satellite_photograph(node['id'],{'lngLat':[point.x,point.y],'label':node['title']})
            if entry:entries[sub['id']]=entry
        for place in record.get('places',[]):
            if place['id'] in articles:entries[place['id']]=articles[place['id']]
        write(OUT/'content'/(name+'.json'),{'entries':entries})
        index['regions'][f'hierarchy:{n["level"]}:{n["id"]}']={'file':name+'.json','title':n['title'],'visited':record['visited']}
        index['regions'][n['id']]=index['regions'][f'hierarchy:{n["level"]}:{n["id"]}']
        for ident in n['members']:
            if ident not in ('RU-BU','RU-KL') or len(n['members'])!=1:continue
            leaf={**record,'id':ident,'mode':'administrative','subregions':[]}
            leaf_name='hierarchy-admin-'+ident.lower()+'.json'
            write(OUT/leaf_name,leaf);write(OUT/'content'/leaf_name,{'entries':{ident:article}})
            index['regions'][f'hierarchy:administrative:{ident}']={'file':leaf_name,'title':n['title'],'visited':False}
    write(OUT/'manifest.json',index)

def audit_and_build(build=False,only=None):
    lookup=catalog();index=read(OUT/'manifest.json')['regions'];seen=set();audit=[]
    articles=read(OUT/'content.json')['entries'] if build else {}
    for entry in index.values():
        file=entry['file']
        if file in seen or not file.startswith('coverage-'):continue
        seen.add(file);record=read(OUT/file)
        if only and only not in record['id']:continue
        if record.get('terrain_provenance',{}).get('method') not in ('masked original atlas relief','independent complete-geometry DEM bake'):continue
        src=source_for(record,lookup)
        if not src:raise ValueError('No full source geometry: '+record['id'])
        g=src['geometry'];ratio=1.0
        if not record.get('complete_geometry_version'):
            forward=Transformer.from_crs('EPSG:4326',record['projection'],always_xy=True)
            pg=make_valid(transform(forward.transform,g));x0,y0,x1,y1=record['extent_m']
            old=coverage.shape_of(record['outline'])
            metres=transform(lambda x,y,z=None:(x0+np.asarray(x)/record['width']*(x1-x0),y1-np.asarray(y)/record['height']*(y1-y0)),old)
            ratio=pg.intersection(metres.buffer(max((x1-x0)/record['width'],(y1-y0)/record['height'])*1.5)).area/max(pg.area,1)
        fit_changed=bool(record.get('inset_frames')) and record.get('geographic_layout_version')!='nearby-islands-20261130' and len(clusters(g))!=len(record['inset_frames'])+1
        needs=(ratio<.997 and not record.get('complete_geometry_version')) or (record.get('complete_geometry_version')=='20261130-v1' and bool(record.get('inset_frames'))) or (g.bounds[2]-g.bounds[0]>300 and record.get('dem_sampling_version')!='inverse-geographic-v1') or fit_changed
        audit.append({'file':file,'id':record['id'],'source_bounds':list(g.bounds),'legacy_covered_area_fraction':round(ratio,6) if not record.get('complete_geometry_version') else None,'repair_needed':needs,'independently_completed':bool(record.get('complete_geometry_version'))})
        if build and needs and (not only or only in record['id']):
            members=[]
            for sub in record.get('subregions',[]):
                source=lookup.get(sub['id'])
                if source:members.append({**source,**{k:v for k,v in sub.items() if k not in ('path','center')},'geometry':source['geometry']})
            # The plate outline must include all country territory, including
            # provinces absent from the overview's visible hit geometry.
            if not members:members=[{**src,'id':record.get('source_id',record['id']),'label':record['title']}]
            member_union=unary_union([m['geometry'] for m in members]);remaining=g.difference(member_union)
            if not remaining.is_empty and remaining.area>.000001:members.append({'id':record.get('source_id',record['id'])+':context','name':'Regional extent','label':record['title'],'geometry':remaining})
            print('Rebuilding',record['id'],'coverage',round(ratio,3),flush=True)
            render_record(record,g,members);write(OUT/file,record)
        if build and record.get('complete_geometry_version'):
            content_file=OUT/'content'/file;content=read(content_file) if content_file.exists() else {'entries':{}}
            entries=content.setdefault('entries',{});parent=entries.get(record['id'],articles.get(record['id'],{}))
            for sub in record.get('subregions',[]):
                if sub['id'] not in entries:
                    entries[sub['id']]=articles.get(sub['id']) or {**{k:v for k,v in parent.items() if k!='photo'},'label':sub['label']}
            for place in record.get('places',[]):
                if place['id'] in articles:entries[place['id']]=articles[place['id']]
            write(content_file,content)
    write(ARCHIVE/'coverage-audit.json',{'version':1,'records':audit})
    print('Audited',len(audit),'foreign plates;',sum(r['repair_needed'] for r in audit),'clipped plates',flush=True)
    return audit

def compact_scenes():
    """Share identical fitted DEM scenes across overview/detail entry points."""
    index=read(OUT/'manifest.json')['regions'];seen=set();retained=set();before=sum(p.stat().st_size for p in ARCHIVE.glob('*.npz'))
    for entry in index.values():
        if entry['file'] in seen:continue
        seen.add(entry['file']);file=OUT/entry['file'];record=read(file)
        if not record.get('complete_geometry_version'):continue
        # Explicit local masks prevent inset pixels from being interpreted as
        # mainland coordinates by settlement and visited-city overlays.
        grouped=[[] for _ in range(len(record.get('inset_frames',[]))+1)]
        for ring in coverage.rings(record['outline']):
            target=0;x,y=ring[0]
            for i,frame in enumerate(record.get('inset_frames',[]),1):
                if frame['x']<=x<=frame['x']+frame['width'] and frame['y']<=y<=frame['y']+frame['height']:target=i;break
            grouped[target].append(ring)
        def mask_path(rings,x=0,y=0):return ''.join('M'+'L'.join(f'{px-x:.2f},{py-y:.2f}' for px,py in ring)+'Z' for ring in rings)
        record['main_outline']=mask_path(grouped[0])
        for i,frame in enumerate(record.get('inset_frames',[]),1):frame['outline']=mask_path(grouped[i],frame['x'],frame['y'])
        merged={}
        for sub in record.get('subregions',[]):
            if sub['id'] in merged:merged[sub['id']]['path']+=sub['path']
            else:merged[sub['id']]=sub
        record['subregions']=list(merged.values())
        for i,frame in enumerate(record.get('inset_frames',[]),1):
            if frame.get('title',{}).get('en')==record.get('title',{}).get('en'):
                frame['title']=regional.label(f'Island / detached group {i}',f'离岛／分离地域 {i}',f'離島／分離地域 {i}')
            latitude=re.search(r'\+lat_ts=([\d.]+)',frame['projection'])
            if record.get('source_id')=='USA' and latitude and float(latitude[1])>50:frame['title']=regional.label('Alaska / Aleutian Islands','阿拉斯加／阿留申群岛','阿拉斯加／阿留申群島')
        refs=[]
        for source in record['terrain_provenance']['source_archives']:
            old=ROOT/source
            with np.load(old,allow_pickle=False) as scene:
                metadata=json.loads(str(scene['metadata']));elevation=scene['elevation_qm'].copy()
            # Legacy geographic warps were valid within the standard Mercator
            # longitude interval. Dateline scenes must have been rebuilt with
            # explicit inverse sampling before they can be compacted.
            if 'sampling' not in metadata and -180<=metadata['bounds'][0]<=metadata['bounds'][2]<=180:metadata['sampling']='inverse-geographic-v1'
            params={k:v for k,v in metadata.items() if k!='zoom'}
            name='scene-'+hashlib.sha256(json.dumps(params,sort_keys=True).encode()).hexdigest()[:24]+'.npz'
            target=ARCHIVE/name
            if not target.exists() or target.stat().st_size==0:
                temporary=target.with_suffix('.tmp.npz');np.savez_compressed(temporary,elevation_qm=elevation,metadata=json.dumps(metadata));temporary.replace(target)
            retained.add(target.resolve());refs.append(target.relative_to(ROOT).as_posix())
        record['terrain_provenance']['source_archives']=refs;write(file,record)
    # Only unreferenced NPZ files in this newly owned archive are removed.
    archive_root=ARCHIVE.resolve()
    for path in ARCHIVE.glob('*.npz'):
        resolved=path.resolve();assert resolved.parent==archive_root
        if resolved not in retained:path.unlink()
    after=sum(p.stat().st_size for p in ARCHIVE.glob('*.npz'))
    print(f'Scene archive: {before/1024/1024:.1f} MiB -> {after/1024/1024:.1f} MiB; {len(retained)} shared scenes.',flush=True)

if __name__=='__main__':
    ap=argparse.ArgumentParser();ap.add_argument('--build',action='store_true');ap.add_argument('--only');ap.add_argument('--hierarchy',action='store_true');ap.add_argument('--force',action='store_true');ap.add_argument('--compact-scenes',action='store_true');args=ap.parse_args()
    if args.compact_scenes:compact_scenes()
    elif args.hierarchy:build_hierarchy(set(args.only.split(',')) if args.only else None,args.force)
    else:audit_and_build(args.build,args.only)
