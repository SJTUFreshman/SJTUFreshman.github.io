"""Audit full source land coverage, not merely whether a cropped image fits."""
import importlib.util,json,hashlib,math
from pathlib import Path
import numpy as np
from PIL import Image,ImageFilter
from pyproj import Transformer
from shapely.geometry import Point
from shapely.ops import transform
ROOT=Path(__file__).resolve().parents[1]
spec=importlib.util.spec_from_file_location('complete_geometry',ROOT/'scripts/build-complete-region-geography.py')
b=importlib.util.module_from_spec(spec);spec.loader.exec_module(b)
lookup=b.catalog();manifest=b.read(b.OUT/'manifest.json')['regions'];seen=set();checked_scenes=set();checks=0;count=0
def network_forbidden(*args,**kwargs):raise AssertionError('Archived DEM attempted a network download')
b.regional.download=network_forbidden
for entry in manifest.values():
    file=entry['file']
    if file in seen:continue
    seen.add(file);d=b.read(b.OUT/file)
    if not d.get('complete_geometry_version'):continue
    count+=1
    assert d['terrain_provenance']['independent_lighting_bake']
    peaks=[]
    for archive in d['terrain_provenance']['source_archives']:
        with np.load(ROOT/archive,allow_pickle=False) as scene:
            assert scene['elevation_qm'].size>10000 and np.isfinite(scene['elevation_qm']).all();checks+=1
            peaks.append(float(scene['elevation_qm'].max())/4)
            if archive not in checked_scenes:
                metadata=json.loads(str(scene['metadata']))
                cached,zoom=b.dem(metadata['bounds'],metadata['projection'],metadata['extent_m'],metadata['width'],metadata['height'])
                assert np.array_equal(cached*4,scene['elevation_qm']),archive+' changed during offline cache resolution'
                assert zoom==metadata['zoom'];checked_scenes.add(archive);checks+=1
    if d.get('source_id') in ('USA','MEX','RUS'):
        assert peaks[0]>2500,file+' missing real mainland mountain elevations';checks+=1
    if d['id']=='people:tibetan':assert peaks[0]>6000,file+' missing Himalayan elevations';checks+=1
    unit={'geometry':b.unary_union([lookup[i]['geometry'] for i in d['source_members']])} if d.get('source_members') else b.source_for(d,lookup)
    if not unit:
        nodes={n['id']:n for n in b.read(ROOT/'scripts/atlas-hierarchy-geography.json')['nodes']}
        node=nodes.get(d['id'])
        if not node:continue
        geom=b.unary_union([lookup[i]['geometry'] for i in node['members']])
    else:geom=unit['geometry']
    assert hashlib.sha256(geom.wkb).hexdigest()==d['source_geometry_sha256'],file+' source geometry drift';checks+=1
    geom=b.unwrapped(geom)
    image=Image.open(ROOT/d['image']).convert('RGBA');alpha=np.asarray(image.getchannel('A').filter(ImageFilter.MaxFilter(7)))
    frames=[{'x':0,'y':0,'width':d['width'],'height':d['height'],'projection':d['projection'],'extent_m':d['extent_m']},*d.get('inset_frames',[])]
    mappings=[(f,Transformer.from_crs('EPSG:4326',f['projection'],always_xy=True)) for f in frames]
    def visible(lon,lat):
        for f,t in mappings:
            x,y=t.transform(lon,lat);x0,y0,x1,y1=f['extent_m']
            px=f['x']+(x-x0)/(x1-x0)*f['width'];py=f['y']+(y1-y)/(y1-y0)*f['height']
            if math.isfinite(px) and math.isfinite(py) and 0<=px<d['width'] and 0<=py<d['height'] and alpha[int(py),int(px)]>0:return True
        return False
    polygons=list(geom.geoms) if hasattr(geom,'geoms') else [geom]
    for polygon in polygons:
        # All source polygons are retained in the vector outline. A coastline
        # island smaller than two rendered pixels cannot reliably occupy a
        # raster sample; check its fitted frame instead of requiring invented
        # enlargement. Dense interior checks still detect a cropped mainland.
        point=polygon.representative_point()
        if not visible(point.x,point.y):
            subpixel=False
            for f,t in mappings:
                x,y=t.transform(point.x,point.y);x0,y0,x1,y1=f['extent_m']
                if x0<=x<=x1 and y0<=y<=y1:
                    area=transform(t.transform,polygon).area*f['width']*f['height']/((x1-x0)*(y1-y0))
                    if area<2:subpixel=True
            assert subpixel,f'{file}: missing source land at {point.x},{point.y}'
        checks+=1
        if polygon.area>.1:
            x0,y0,x1,y1=polygon.bounds
            for x in np.linspace(x0,x1,9)[1:-1]:
                for y in np.linspace(y0,y1,9)[1:-1]:
                    if polygon.contains(Point(x,y)):
                        assert visible(x,y),f'{file}: source interior missing at {x},{y}';checks+=1
    if d.get('source_id')=='MEX':
        assert d['geographic_bounds'][1]<15 and d['geographic_bounds'][2]>-87
        for p in [(-92.26,14.9),(-89.62,20.97),(-86.85,21.15)]:assert visible(*p),file+' missing Chiapas/Yucatan control';checks+=1
print(f'Complete geography: {count} independently fitted plates, {checks} source/DEM/land controls passed.')
