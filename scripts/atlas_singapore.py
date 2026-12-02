"""Publish the city-state as one destination, including its outlying islands.

The coast is URA land geometry (geoBoundaries gbOpen SGP ADM0, 2016).
Source and licence are recorded beside the archived GeoJSON.
"""
import runpy
import zlib

import numpy as np
from PIL import Image
from pyproj import Transformer
from rasterio.features import rasterize
from rasterio.transform import from_bounds
from rasterio.warp import reproject, Resampling
from scipy.ndimage import gaussian_filter
from shapely.geometry import box
from shapely.ops import transform

from atlas_travel import path_of, pixel_transform
from footprint_web_geometry import compact_path, HIT_TOLERANCE
from world_atlas_sources import ROOT, read, write, singapore_land, natural_earth

NAME={'en':'Singapore','zh-CN':'新加坡','zh-TW':'新加坡'}

def landmarks():
    return read(ROOT/'tools/relief-atlas/regions/singapore-places.json')


def publish_landmark_content():
    directory=ROOT/'assets/maps/world-atlas'
    book=read(directory/'countries/SGP.json')
    path=directory/'articles/SGP.json'
    old=read(path)
    articles={k:old.get(k,{'title':v['title']}) for k,v in {'@':book,**book['units'],**book['places']}.items()}
    articles['SGP']=articles['@']
    wiki_path=ROOT/'assets/maps/encyclopedia/world/SGP.json'
    wiki=read(wiki_path)
    wiki['entries']['SGP']=wiki['entries']['@']
    for place in landmarks():
        ident=place['id'];articles[ident]={'title':place['title'],'photo':place['photo']}
        ref=[]
        for page in place['pages']:
            if page not in wiki['pages']:wiki['pages'].append(page)
            ref.append(wiki['pages'].index(page))
        wiki['entries'][ident]=ref
    entries={k:wiki['entries'][k] for k in articles if k in wiki['entries']}
    indices=sorted({index for pair in entries.values() for index in pair})
    compact={old:i for i,old in enumerate(indices)}
    write(path,articles)
    write(wiki_path,{'entries':{key:[compact[i] for i in pair] for key,pair in entries.items()},
                     'pages':[wiki['pages'][i] for i in indices]})


def unify_graph(graph):
    key='area:east_asia:SGP'
    old={k for k in graph['nodes'] if k.startswith(('area:east_asia:SGP-','admin:SGP-'))}
    for k in old:del graph['nodes'][k]
    article=read(ROOT/'assets/maps/encyclopedia/world/SGP.json')
    en,zh=[article['pages'][i] for i in article['entries']['@']]
    graph['nodes'][key]={'id':key,'title':NAME,'level':'area','parents':[],'children':[],
        'worldKey':'SGP/SGP','visited':False,'description':{'en':en[2],'zh-CN':zh[2],'zh-TW':zh[3]},
        'sources':['https://en.wikipedia.org/wiki/Singapore','https://zh.wikipedia.org/wiki/新加坡']}
    entries=graph['entryPoints']
    for route in [*entries,'east_asia:overview:SGP','east_asia:detail:SGP']:
        if route.startswith(('east_asia:overview:SGP','east_asia:detail:SGP')):
            entries[route]={'start':[key],'people':[],'cultures':[],'administrative':[],'skipPeople':True}
    roots=graph['mapRoots']['east_asia']
    graph['mapRoots']['east_asia']=list(dict.fromkeys(key if r in old else r for r in roots))


def terrain_source():
    helper=runpy.run_path(str(ROOT/'scripts/prepare-footprint-insets.py'))
    return helper['load_dem_helper'](ROOT/'tools/relief-atlas/footprints/sectional-20261105/detail/cache')

class SingaporeTerrain:
    def __init__(self):
        # The model only samples dry land; the camera's sea margins need no DEM.
        self.dem,self.affine,_=terrain_source().dem_mosaic(singapore_land().buffer(.002).bounds,12)

    def sample(self,frame,nx,ny):
        target=from_bounds(*frame.bounds,nx,ny)
        heights=np.zeros((ny,nx),dtype='float32')
        reproject(self.dem,heights,src_transform=self.affine,src_crs=3857,dst_transform=target,dst_crs=4326,
                  resampling=Resampling.bilinear)
        mask=rasterize([(frame.mask,1)],out_shape=(ny,nx),transform=target,all_touched=True,dtype='uint8')
        return zlib.compress(np.where(mask,heights,0).astype('<i2').tobytes()+mask.tobytes(),7)


def publish_inset(inset,directory):
    w,h=inset['width'],inset['height']
    extent=[v*1000 for v in inset['extent_km']]
    crs=inset['projection'];frame={'width':w,'height':h,'projection':crs,'extent_m':extent}
    land=singapore_land()
    pixels=transform(pixel_transform(frame),land);center=pixels.representative_point()
    inset['regions']=[{'id':'SGP','name':'Singapore','label':NAME,'country':'SGP','unit':'city-state',
                      'visited':False,'center':[round(center.x,2),round(center.y,2)],
                      'path':path_of(pixels.simplify(.35))}]
    inverse=Transformer.from_crs(crs,4326,always_xy=True)
    bounds=(*inverse.transform(*extent[:2]),*inverse.transform(*extent[2:]))
    dem,affine,_=terrain_source().dem_mosaic(bounds,12)
    height=np.zeros((h,w),dtype='float32')
    target=from_bounds(*extent,w,h)
    reproject(dem,height,src_transform=affine,src_crs=3857,dst_transform=target,dst_crs=crs,resampling=Resampling.bilinear)
    near=box(*bounds)
    other=[r['geometry'].intersection(near) for r in natural_earth('countries.zip')
           if r['ADM0_A3']!='SGP' and r['geometry'].intersects(near)]
    proj=Transformer.from_crs(4326,crs,always_xy=True)
    shapes=[(transform(proj.transform,g),1) for g in other]+[(transform(proj.transform,land),2)]
    mask=rasterize(shapes,out_shape=(h,w),transform=target,dtype='uint8')
    sy,sx=np.gradient(gaussian_filter(height,.8))
    shade=np.clip((-sx+.7*sy)*1.2,-38,22)
    ground=np.where((mask==2)[:,:,None],[237,236,226],[226,231,225])+shade[:,:,None]
    sea=np.array([201,214,218])-gaussian_filter((mask>0).astype('float32'),1.6)[:,:,None]*22
    picture=Image.fromarray(np.uint8(np.clip(np.where((mask>0)[:,:,None],ground,sea),0,255)))
    inset['image']='singapore-city-relief.webp'
    inset['preview']={'image':'singapore-city-preview.webp','width':800,'height':400}
    picture.save(directory/inset['image'],quality=90,method=6)
    picture.resize((800,400),Image.Resampling.LANCZOS).save(directory/inset['preview']['image'],quality=85,method=6)
    for k in ('outputs','source_archive'):inset.pop(k,None)


def refresh():
    publish_landmark_content()
    graph_path=ROOT/'assets/maps/hierarchy/manifest.json'
    graph=read(graph_path);unify_graph(graph);write(graph_path,graph)
    directory=ROOT/'assets/maps/relief'
    combined=read(directory/'atlas-runtime.json');east=combined['maps']['east_asia']
    inset=next(i for i in east['insets'] if i['id']=='singapore')
    publish_inset(inset,directory)
    write(directory/'east_asia-runtime.json',east);write(directory/'atlas-runtime.json',combined)
    hits=read(directory/'east_asia-hits.json');small=next(i for i in hits['insets'] if i['id']=='singapore')
    small['regions']=[{'id':'SGP','visited':False,'path':compact_path(inset['regions'][0]['path'],HIT_TOLERANCE,0)}]
    write(directory/'east_asia-hits.json',hits)
    preview=read(directory/'atlas-preview.json');preview['placeNames']['SGP']=NAME
    write(directory/'atlas-preview.json',preview)
    cards=runpy.run_path(str(ROOT/'scripts/build-footprint-previews.py'))
    for view in ['overview','detail']:
        cards['draw_territory_card'](east,view,directory,directory/preview['maps']['east_asia']['views'][view]['image'])
    world=runpy.run_path(str(ROOT/'scripts/build-world-atlas.py'))
    pixels=transform(pixel_transform(world['WORLD']),singapore_land())
    for filename,detail,short in [('world-runtime',False,False),('world-hits',False,True),
                                  ('world-detail',True,False),('world-detail-hits',True,True)]:
        file=directory/(filename+'.json');doc=read(file)
        rows=doc if detail else (doc['views']['overview'] if short else doc['overview']['regions'])
        indices=[i for i,r in enumerate(rows) if r['root'].split('/')[0]=='world:SGP']
        if not indices:raise ValueError('Singapore missing from '+filename)
        path=world['land_path'](pixels,.36 if detail else .26)
        if short:path=world['land_path'](pixels,1) or path
        row={'id':'world-unit:SGP' if detail else 'world-country:SGP','root':'world:SGP/SGP' if detail else 'world:SGP',
             'path':path,'visited':False,'label':NAME}
        rows[indices[0]]=row
        for index in reversed(indices[1:]):rows.pop(index)
        write(file,doc)


if __name__=='__main__':refresh()
