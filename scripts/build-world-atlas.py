"""Bake the global Equal Earth relief and navigation, using the existing atlas hierarchy."""
import argparse
import importlib.util
import math

import numpy as np
from PIL import Image, ImageDraw, ImageFilter
from pyproj import Transformer
import rasterio
from rasterio.features import rasterize
from rasterio.transform import Affine
from scipy.ndimage import map_coordinates
from shapely import make_valid
from shapely.geometry import box, shape
from shapely.ops import transform, unary_union

from atlas_places import label, SIMPLIFIED
from atlas_travel import POLICY, WHOLE_MARKS, SCOPED, GAZA, WEST_BANK, LABELS, mark_for_unit, mark_geometries, mask_file, path_of, pixel_transform, regional_masks, unit_clips
from footprint_web_geometry import rings
from world_atlas_sources import ROOT, OUT, divisions, world_divisions, natural_earth, read, source, write

RELIEF=ROOT/'assets/maps/relief'
PROJECTION='+proj=eqearth +lon_0=0 +datum=WGS84 +units=m +no_defs'
WIDTH,HEIGHT=3600,1770
proj=Transformer.from_crs(4326,PROJECTION,always_xy=True)
xmax=proj.transform(180,0)[0]*1.014
ymax=proj.transform(0,90)[1]*1.025
WORLD={'width':WIDTH,'height':HEIGHT,'extent_m':[-xmax,-ymax,xmax,ymax],'projection':PROJECTION}


def load(name,file):
    spec=importlib.util.spec_from_file_location(name,ROOT/'scripts'/file)
    module=importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def name_of(row):
    en=row.get('NAME_EN') or row['NAME']
    cn=row.get('NAME_ZH') or row.get('NAME_ZHT') or en
    return label(en,SIMPLIFIED.convert(cn),row.get('NAME_ZHT') or None)


def land_path(geo,tolerance):
    if geo.is_empty:return ''
    return path_of(geo.simplify(tolerance,preserve_topology=True))


def raster_world(land, overview, detail, routes):
    width,height=WIDTH,HEIGHT
    mask=rasterize([(g,1) for g in land],out_shape=(height,width),transform=Affine.identity(),dtype='uint8').astype(bool)
    inv=Transformer.from_crs(PROJECTION,4326,always_xy=True)
    dx=2*xmax/width;dy=2*ymax/height
    relief=np.empty((height,width),dtype='float32')
    with rasterio.open(source('etopo.tif')) as dem:
        elev=dem.read(1,out_shape=(2700,5400),resampling=rasterio.enums.Resampling.bilinear)
    for y in range(0,height,100):
        rows=min(100,height-y)
        xx,yy=np.meshgrid((np.arange(width)+.5)*dx-xmax,ymax-(y+np.arange(rows)+.5)*dy)
        lo,la=inv.transform(xx,yy)
        valid=np.isfinite(lo)&np.isfinite(la)
        u=np.where(valid,(lo+180)*15-.5,0);v=np.where(valid,(90-la)*15-.5,0)
        relief[y:y+rows]=map_coordinates(elev,[v,u],order=1,mode='nearest')
    sy,sx=np.gradient(relief)
    tone=np.clip((-sx+.72*sy)/13,-36,31)
    paper=np.array([231,229,215]); sea=np.array([204,218,218])
    water_relief=np.clip(relief/1450,-4,0)
    surface=np.clip(np.where(mask[:,:,None],paper+tone[:,:,None],sea+water_relief[:,:,None]),0,253).astype('uint8')
    # A quiet graticule follows the same projection as the coasts.
    image=Image.fromarray(surface);draw=ImageDraw.Draw(image,'RGBA');pixels=pixel_transform(WORLD)
    for longitude in range(-180,181,30):
        x,y=pixels(np.full(181,longitude),np.arange(-90,91));draw.line(list(zip(x,y)),fill=(89,121,119,35),width=1)
    for latitude in range(-60,61,30):
        x,y=pixels(np.arange(-180,181),np.full(361,latitude));draw.line(list(zip(x,y)),fill=(89,121,119,35),width=1)
    regional=load('world_boundary_display','build-region-terrain.py')
    omit=Image.new('L',(width,height));cut=ImageDraw.Draw(omit)
    for feature in regional.boundary_lines():
        if regional.hidden_eastern_sector_border(feature):
            line=transform(pixels,shape(feature['geometry']))
            for part in getattr(line,'geoms',[line]):cut.line(list(part.coords),fill=255,width=4)
    blank=image.copy()
    for g in land:
        for ring in rings(land_path(g,1.0)):draw.line(ring,fill=(73,87,78,57),width=1)
    image.paste(blank,(0,0),omit)
    image.save(RELIEF/'world-terrain.webp',quality=87,method=5)
    green=np.clip(np.array([127,157,145])+tone[:,:,None],0,255).astype('uint8')
    color=Image.fromarray(green);color.save(RELIEF/'world-visited.webp',quality=82,method=5)
    image.resize((1100,round(height*1100/width)),Image.Resampling.LANCZOS).save(RELIEF/'world-terrain-preview.webp',quality=84)
    for view,items in [('overview',overview),('detail',detail)]:
        card=image.copy();paint=ImageDraw.Draw(card,'RGBA')
        keys=[r['path'] for r in items if r.get('visited')]+([r['corridor_path'] for r in routes] if view=='detail' else [])
        # Each path is its own even-odd mask, so detached islands cannot erase other regions.
        from PIL import ImageChops
        visit=Image.new('1',(width,height))
        for path in keys:
            sub=Image.new('1',(width,height))
            for ring in rings(path):
                polygon=Image.new('1',(width,height));ImageDraw.Draw(polygon).polygon(ring,fill=1);sub=ImageChops.logical_xor(sub,polygon)
            visit=ImageChops.logical_or(visit,sub)
        card.paste(color,(0,0),visit)
        blank=card.copy()
        for item in items:
            for ring in rings(item['path']):paint.line(ring,fill=(57,77,74,68 if view=='overview' else 28),width=1)
        card.paste(blank,(0,0),omit)
        card.resize((1100,round(height*1100/width)),Image.Resampling.LANCZOS).save(RELIEF/f'world-card-{view}.webp',quality=84,method=6)


def build():
    fitter=load('world_coverage','build-complete-region-geography.py')
    catalog=fitter.catalog()
    lookup={k:r['geometry'] for k,r in catalog.items()}
    graph=read(ROOT/'assets/maps/hierarchy/manifest.json')
    old=read(RELIEF/'atlas.json')['maps']
    registry=read(RELIEF/'atlas-preview.json')
    geography={n['id']:n['members'] for n in read(ROOT/'scripts/atlas-hierarchy-geography.json')['nodes']}
    names=registry['placeNames'];countries=natural_earth('countries.zip')
    country_names={r['ADM0_A3']:name_of(r) for r in countries}
    overview=[];detail=[];land=[];pixels=pixel_transform(WORLD)
    def add(items, ident, root, geom, visited, name):
        if geom.is_empty:return
        projected=transform(pixels,geom)
        path=land_path(projected,.26 if items is overview else .36)
        if not path:return
        row={'id':ident,'root':root,'path':path,'visited':bool(visited)}
        items.append(row);names[ident]=name
        return row
    def cultural_shape(k):
        if k in geography:keys=geography[k]
        else:
            node=graph['nodes'][k]
            if node.get('administrativeId'):return lookup.get(node['administrativeId'])
            shapes=[cultural_shape(child) for child in node['children']]
            return unary_union([g for g in shapes if g is not None])
        return unary_union([lookup[i] for i in keys if i in lookup])
    def root_for(code):
        for map_id in ('east_asia','europe_usa','china'):
            entry=graph['entryPoints'].get(map_id+':overview:'+code)
            if not entry:continue
            key=entry['start'][0];children=graph['nodes'][key].get('children',[])
            if len(children)>1 or key.startswith('people:'):return key
        return 'world:'+code
    for row in countries:
        code=row['ADM0_A3'];geom=make_valid(row['geometry'])
        if code=='VNM':geom=unary_union([g for k,g in lookup.items() if k.startswith('cod:VN')])
        land.append(transform(pixels,geom))
        if code=='PSX':continue
        root={'PRK':'people:korean','KOR':'people:korean','JPN':'people:japanese','MNG':'people:mongolic',
              'TWN':'culture:CHN:taiwan','HKG':'area:china:810000','MAC':'area:china:820000'}.get(code) or root_for(code)
        title=graph['nodes'][root]['title'] if root in ('people:korean','people:japanese','people:mongolic') else names.get(code) or name_of(row)
        # Region cards carry individual visit flags. Only use country-level visits that were explicitly recorded.
        seen=any(r.get('visited') and r['id']==code for meta in old.values() for r in meta['overview']['regions'])
        add(overview,'world-country:'+code,root,geom,seen,title)
    for ident,key in [('gaza',GAZA),('west-bank',WEST_BANK)]:
        add(overview,ident,'world:'+ident,lookup[key],False,LABELS[ident])
    for r in old['china']['cultural']['regions']:
        root=graph['entryPoints']['china:cultural:'+r['id']]['start'][0]
        geom=unary_union([lookup[k] for k in r.get('members',[]) if k in lookup])
        if geom.is_empty:
            # Some editorial groups use atlas paths rather than administrative IDs.
            geom=unproject(old['china'],r.get('boundary_path') or r['path'],fitter)
        add(overview,'world-culture:'+r['id'],root,geom,r['visited'],graph['nodes'][root]['title'])
    for slug in ('tibetan','mongolic','sami','english','scots','welsh','breton','norman','basque','ryukyuan'):
        key='people:'+slug;node=graph['nodes'][key];geo=cultural_shape(key)
        add(overview,'world-culture:'+slug,key,geo,node.get('visited'),node['title'])
    # China's city geography is finer than Natural Earth's provincial geography.
    # Preserve current cultural routes and all true city and journey footprints.
    visited_ids={r['id'] for m in old.values() for r in m['regions'] if r.get('visited')}
    admin=read(ROOT/'assets/maps/administrative/manifest.json')['units']
    for f in world_divisions():
        p=f['properties'];code=p['adm0_a3'];key=p['adm1_code']
        if code=='CHN':continue
        if key in (GAZA,WEST_BANK):continue
        ident='world-unit:'+key
        root='world:'+code+'/'+key
        cn=p.get('name_zh') or p.get('name_zht') or ''
        en=p.get('name_en') or p.get('name') or names.get(code,{}).get('en') or code
        name=label(en,SIMPLIFIED.convert(cn) if cn else en)
        if not cn and code in country_names:
            c=country_names[code];name=label(c['en']+' (unassigned area)',c['zh-CN']+'（未分区）',c['zh-TW']+'（未分區）')
        add(detail,ident,root,lookup[key],key in visited_ids,name)
    for f in read(ROOT/'tools/relief-atlas/regions/palestine-governorates.json')['features']:
        p=f['properties'];code=p['part']
        add(detail,'world-unit:'+p['id'],'world:'+code+'/'+p['id'],make_valid(shape(f['geometry'])),False,p['title'])
    for r in old['china']['regions']:
        key=r['id'];geo=lookup.get(key)
        if geo is None:geo=unproject(old['china'],r.get('boundary_path') or r['path'],fitter)
        root=graph['entryPoints']['china:detail:'+key]['start'][0]
        add(detail,'world-unit:'+key,root,geo,r.get('visited'),names.get(key) or r['label'])
    routes=[{**{k:v for k,v in route.items() if k in ('id','corridor_width_km')},'corridor_path':land_path(transform(pixels,unproject(old['china'],route['corridor_path'],fitter)),.12)} for route in old['china'].get('routes',[]) if route.get('corridor_path')]
    view_meta={'image':'world-terrain.webp','color_image':'world-visited.webp','preview':{'image':'world-terrain-preview.webp'},'regions':detail,'routes':routes,'overview':{'color_image':'world-visited.webp','regions':overview}}
    runtime={'id':'world','width':WIDTH,'height':HEIGHT,'display_background':'#ccdadb',**view_meta}
    runtime['gaza_point']=[round(float(x),2) for x in pixels(34.36,31.43)]
    # The smaller card initially fetches only the cultural layer. Provinces arrive on demand.
    def small(items):return [{**r,'path':land_path(fitter.coverage.shape_of(r['path']),1.0) or r['path']} for r in items]
    write(RELIEF/'world-hits.json',{'views':{'overview':small(overview)},'view_files':{'detail':'world-detail-hits.json'}})
    write(RELIEF/'world-detail-hits.json',small(detail))
    registry['maps']['world']={k:runtime[k] for k in ('width','height','display_background','gaza_point')}
    registry['maps']['world'].update(data_file='world-runtime.json',hit_file='world-hits.json',views={
        v:{'image':f'world-card-{v}.webp','width':1100,'height':round(HEIGHT*1100/WIDTH)} for v in ('overview','detail')})
    write(RELIEF/'world-preview.json',registry['maps']['world'])
    # Keep the global names in their own shards, not on the initial three cards.
    for row in overview+detail:
        row['label']=names[row['id']]
    write(RELIEF/'world-detail.json',detail)
    runtime['regions']=[];runtime['regions_file']='world-detail.json'
    write(RELIEF/'world-runtime.json',runtime)
    by_id={r['id']:r['label'] for r in overview+detail}
    for name in ('world-hits.json','world-detail-hits.json'):
        data=read(RELIEF/name)
        for r in (data['views']['overview'] if isinstance(data,dict) else data):r['label']=by_id[r['id']]
        write(RELIEF/name,data)
    for key in list(names):
        if key.startswith(('world-country:','world-culture:','world-unit:')):del names[key]
    write(RELIEF/'atlas-preview.json',registry)
    raster_world(land,overview,detail,routes)
    print('Global cultural targets',len(overview),'administrative targets',len(detail),flush=True)


def update_travel():
    """Apply the dated policy to the existing geographic paths, at both resolutions."""
    runtime=read(RELIEF/'world-runtime.json')
    preview=read(RELIEF/'world-preview.json')
    hits=read(RELIEF/preview['hit_file'])
    geography={r['ADM0_A3']:make_valid(r['geometry']) for r in natural_earth('countries.zip')}
    unit_shapes={};country_units={}
    for f in divisions():
        p=f['properties'];unit=p['adm1_code']
        country=p['adm0_a3']
        if country in SCOPED:
            unit_shapes[unit]=make_valid(shape(f['geometry']))
            country_units.setdefault(country,{})[unit]=unit_shapes[unit]
        if unit in (GAZA,WEST_BANK):
            geography[unit]=geography['gaza' if unit==GAZA else 'west-bank']=make_valid(shape(f['geometry']))
    for f in read(ROOT/'tools/relief-atlas/regions/palestine-governorates.json')['features']:
        p=f['properties'];unit=p['id']
        unit_shapes[unit]=make_valid(shape(f['geometry']))
        country_units.setdefault(p['part'],{})[unit]=unit_shapes[unit]
    mark_shapes=mark_geometries(geography,unit_shapes)
    pixels=pixel_transform(WORLD)
    scoped={k:transform(pixels,g) for k,g in mark_shapes.items() if 'scope' in POLICY[k]}
    shape_of=load('world_travel_coverage','build-region-coverage.py').shape_of

    def local_hit(r,slug,area,tolerance):
        names={}
        for lang,parent in r['label'].items():
            place=POLICY[slug]['name'][lang]
            names[lang]=place if place.startswith(parent+' · ') else parent+' · '+place
        return {**r,'id':f'world-travel:{slug}:{r["id"]}','restricted':slug,
                'label':names,'path':land_path(area,tolerance)}

    clips={code:unit_clips(code,units) for code,units in country_units.items()}
    def mark_units(rows,tolerance):
        result=[]
        for r in rows:
            if r['id'].startswith('world-travel:'):continue
            code=r['root'][6:].partition('/')[0] if r['root'].startswith('world:') else 'CHN'
            unit=r['id'].removeprefix('world-unit:')
            mark=mark_for_unit(code,unit)
            if mark:r['restricted']=mark
            else:r.pop('restricted',None)
            result.append(r)
            if unit in clips.get(code,{}):
                result.append(local_hit(r,SCOPED[code],transform(pixels,clips[code][unit]),tolerance))
        rows[:]=result

    def mark_overview(rows, tolerance):
        result=[]
        for r in rows:
            if r['id'].startswith('world-travel:'):continue
            code=r['id'].removeprefix('world-country:')
            mark=WHOLE_MARKS.get(code)
            if mark:r['restricted']=mark
            else:r.pop('restricted',None)
            result.append(r)
            # Keep country and cultural navigation in its normal stacking order.
            # A pointer over the marked part keeps the underlying region's click target.
            if r['id'].startswith('world-culture:'):
                owner=r['id'].removeprefix('world-culture:').partition(':')
                if owner[1] and owner[0] not in SCOPED:continue
                parent=shape_of(r['path']);candidates=scoped.items()
            elif code in SCOPED:
                slug=SCOPED[code]
                parent=transform(pixels,geography[code]);candidates=[(slug,scoped[slug])]
            else:continue
            for slug,area in candidates:
                if not parent.intersects(area):continue
                overlap=parent.intersection(area)
                if overlap.area<.00001:continue
                result.append(local_hit(r,slug,overlap,tolerance))
        rows[:]=result

    overview=runtime['overview']['regions']
    mark_overview(overview,.26);mark_overview(hits['views']['overview'],1.0)
    write(RELIEF/preview['hit_file'],hits)
    for filename,tolerance in ((runtime['regions_file'],.26),(hits['view_files']['detail'],1)):
        rows=read(RELIEF/filename);mark_units(rows,tolerance);write(RELIEF/filename,rows)
    paths={r['restricted']:r['path'] for r in overview if r.get('restricted') and r['restricted'] not in scoped}
    paths.update({mark:land_path(area,.26) for mark,area in scoped.items()})
    if set(paths)!=set(POLICY):raise ValueError(f'Travel destinations without world geometry: {set(POLICY)-set(paths)}')
    points={}
    for code in paths:
        if code in LABELS:continue
        projected=scoped[code] if code in scoped else transform(pixels,geography[code])
        if projected.area<32:
            anchor=max(getattr(projected,'geoms',[projected]),key=lambda p:p.area).representative_point()
            points[code]=[round(anchor.x,2),round(anchor.y,2)]
    mask=mask_file(RELIEF,'world',WIDTH,HEIGHT,paths)
    for file,data in [('world-runtime.json',runtime),('world-preview.json',preview)]:
        data.update(travel_mask=mask,travel_points=points);write(RELIEF/file,data)
    regional_masks(geography,mark_shapes)
    landscapes=load('world_travel_books','build-world-landscapes.py')
    for path in (OUT/'countries').glob('*.json'):
        book=read(path)
        previous=(book.get('restricted'),book.get('travel'))
        landscapes.apply_book_travel(book,geography.get(path.stem),unit_shapes)
        if previous!=(book['restricted'],book.get('travel')):write(path,book)
    print(len(paths),'travel masks and',len(points),'small-territory locators',flush=True)


def unproject(meta,path,fitter):
    x0,y0,x1,y1=[v*1000 for v in meta['extent_km']]
    inverse=Transformer.from_crs(meta['projection'],4326,always_xy=True)
    def to_geo(x,y):
        return inverse.transform(x0+np.asarray(x)*(x1-x0)/meta['width'],y1-np.asarray(y)*(y1-y0)/meta['height'])
    return transform(to_geo,fitter.coverage.shape_of(path))


if __name__=='__main__':
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--travel-only',action='store_true',help='Keep the existing shaded relief photographs')
    if not parser.parse_args().travel_only:build()
    update_travel()
