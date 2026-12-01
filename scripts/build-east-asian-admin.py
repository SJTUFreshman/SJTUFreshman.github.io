"""Build whole-region and principal-city terrain for the eastern atlas's new ADM1s.

The saved city coordinates come from the linked GeoNames records (CC BY 4.0).
The same DEM, mesh, settlement and attribution formats are used throughout the atlas.
"""
import argparse
import concurrent.futures
import importlib.util
import json

from pyproj import Transformer
from shapely.geometry import Point
from atlas_places import ROOT, read, label


def load(name):
    spec=importlib.util.spec_from_file_location(name,ROOT/'scripts'/(name+'.py'))
    module=importlib.util.module_from_spec(spec);spec.loader.exec_module(module)
    return module


def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--workers',type=int,default=3)
    args=parser.parse_args()
    terrain=load('build-admin-terrain'); mesh=load('build-admin-mesh'); regions=load('build-complete-region-geography')
    photos=load('build-region-content')
    outlines=regions.catalog()
    seats=read(ROOT/'tools/relief-atlas/regions/east-asia-cities.json')['places']
    graph=read(ROOT/'assets/maps/hierarchy/manifest.json')['nodes']
    out=terrain.OUT
    index=read(out/'manifest.json')
    titles=list(dict.fromkeys([outlines[s['parent']]['label']['zh-CN'] for s in seats]+[s['zh'] for s in seats]))
    zh_pages=photos.pages(titles,'zh')
    english_titles={key:next((v['*'] for v in p.get('langlinks',[]) if v['lang']=='en'),None) for key,p in zh_pages.items()}
    en_pages=photos.pages(list(dict.fromkeys(t for t in english_titles.values() if t)),'en')
    candidates=[p for p in [*zh_pages.values(),*en_pages.values()] if photos.acceptable_image(p)]
    metadata=photos.image_metadata(list(dict.fromkeys(p['pageimage'] for p in candidates)))
    def build(seat):
        key=seat['parent'];code=key[4:6];slug=terrain.slug(key)
        unit={**outlines[key],'cultures':graph['admin:'+key]['parents'],'source_crs':'EPSG:4326','country':{'KP':'PRK','LA':'LAO','VN':'VNM'}[code]}
        file=out/(slug+'.json')
        if file.exists():
            saved=read(file)
            if all(saved.get('views',{}).get(view,{}).get('mesh') for view in ('whole','urban')) and saved.get('urbanFocus',{}).get('lngLat')==seat['lngLat']:
                return key,{'file':file.relative_to(ROOT).as_posix()}
        title=unit['label'];name=label(seat['name'],seat['zh'])
        lng,lat=seat['lngLat']
        if not unit['geometry'].covers(Point(lng,lat)):raise ValueError(f'{key}: city outside outline')
        source=seat.get('source') or 'https://www.geonames.org/'+seat['id']+'/'
        focus={'label':name,'lngLat':[lng,lat],'kind':'principal-settlement','extentKm':seat['extentKm'],
               'coordinateSystem':'WGS84','source':source,'coordinateSource':source,'selectionSource':source,
               'definition':label(f'The urban view is centred on {name["en"]}. The built-up overlay shows the settlement footprint.',
                                  '城区视图以'+name['zh-CN']+'为中心，建筑分布标出了聚落的实际范围。')}
        regional_file=ROOT/'assets/maps/regions/content'/('hierarchy-'+key.replace(':','-')+'.json')
        article=read(regional_file)['entries'][key]
        local={**article,'id':key,'label':title,'urbanFocus':focus}
        page=zh_pages.get(name['zh-CN'],{})
        # Disambiguation and same-name foreign cities must never supply a photograph.
        coords=next(iter(page.get('coordinates',[])),{})
        correct=abs(coords.get('lat',-90)-lat)<.32 and abs(coords.get('lon',-180)-lng)<.32
        photograph=None
        if correct:
            for candidate in [page,en_pages.get(english_titles.get(name['zh-CN']),{})]:
                if photos.acceptable_image(candidate) and candidate.get('thumbnail'):
                    try:photograph=photos.licensed_photograph(candidate,metadata)
                    except (ValueError, OSError, RuntimeError):pass
                    if photograph:break
        if not photograph:
            photograph=photos.satellite_photograph('city:'+seat['id'],{'label':name,'lngLat':[lng,lat]})
        def encyclopedia(item,page,english):
            if not page.get('extract') or not english.get('extract'):return
            cn=photos.SIMP.convert(photos.excerpt(page['extract']))
            item.update(description=label(photos.excerpt(english['extract']),cn),source=page['fullurl'],
                        textSources=[page['fullurl'],english['fullurl']],textKind='encyclopedia',
                        textLicenseUrl='https://creativecommons.org/licenses/by-sa/4.0/')
        province=zh_pages.get(title['zh-CN'],{})
        province_coords=next(iter(province.get('coordinates',[])),{})
        if province_coords and unit['geometry'].buffer(.1).covers(Point(province_coords['lon'],province_coords['lat'])):
            encyclopedia(local,province,en_pages.get(english_titles.get(title['zh-CN']),{}))
        city={**seat,'id':'city:'+seat['id'],'label':name,'photo':photograph,'source':source,'visited':False,
              'description':label(f'{name["en"]} is the urban centre shown in this view of {title["en"]}.',
                                  name['zh-CN']+'位于'+title['zh-CN']+'，图中显示的是这座城市及其近郊。')}
        if correct:encyclopedia(city,page,en_pages.get(english_titles.get(name['zh-CN']),{}))
        terrain.write(out/'content'/(slug+'.json'),{'entries':{key:local,city['id']:city}})
        terrain.build_unit((unit,['whole','urban'],focus,True))
        file=out/(slug+'.json');doc=read(file)
        for view in doc['views'].values():
            mapper=Transformer.from_crs('EPSG:4326',view['projection'],always_xy=True)
            x,y=mapper.transform(lng,lat);x0,y0,x1,y1=view['extent_m']
            view['places']=[{'id':city['id'],'label':name,'lngLat':[lng,lat],
                'point':[round((x-x0)*view['width']/(x1-x0),2),round((y1-y)*view['height']/(y1-y0),2)]}]
        terrain.write(file,doc)
        mesh.build_unit(file)
        return key,{'file':file.relative_to(ROOT).as_posix()}
    with concurrent.futures.ThreadPoolExecutor(max_workers=args.workers) as pool:
        for key,item in pool.map(build,seats):
            index['units'][key]=item
    terrain.write(out/'manifest.json',index)


if __name__=='__main__':
    main()
