"""Prepare the reviewed sub-provincial polygons used by the offline atlas build."""
import argparse
from functools import cache
import gzip
import json
import math
from pathlib import Path

import pyogrio
import requests
from requests.adapters import HTTPAdapter
from urllib3.util.retry import Retry
from pyproj import Transformer
from shapely import line_merge, make_valid
from shapely.geometry import Polygon, box, mapping, shape
from shapely.ops import substring, transform, unary_union

from world_atlas_sources import ROOT, divisions, natural_earth, read

FOLDER=ROOT/'tools/relief-atlas/travel'
SOURCES=read(FOLDER/'sources.json')


def build(directory,refresh=False):
    directory.mkdir(parents=True,exist_ok=True)
    session=requests.Session()
    session.mount('https://',HTTPAdapter(max_retries=Retry(total=3,backoff_factor=.6,status_forcelist=(429,502,503,504))))
    def download(name,url,params=None):
        path=directory/name
        if refresh or not path.exists():
            response=session.get(url,params=params,timeout=(20,120))
            response.raise_for_status()
            tmp=path.with_suffix('.download')
            tmp.write_bytes(response.content)
            tmp.replace(path)
        return path

    countries={r['ADM0_A3']:make_valid(r['geometry']) for r in natural_earth('countries.zip')}
    for f in divisions():
        if f['properties']['adm1_code']=='GAZ+00?':countries['gaza']=make_valid(shape(f['geometry']))
    disputed=pyogrio.read_dataframe(download('ne-disputed_areas.zip',SOURCES['disputed']))
    disputes={k:make_valid(g) for k,g in zip(disputed.BRK_A3,disputed.geometry)}

    @cache
    def gazetteer(key):
        data=read(download(key+'.json',SOURCES['geoBoundaries'][key]['url']))
        return data['features']

    def selected(features,field,names):
        subset=[f for f in features if f['properties'][field] in names]
        found=[f['properties'][field] for f in subset]
        if sorted(found)!=sorted(names):raise ValueError(f'Ambiguous or missing boundaries for {names}: {found}')
        return unary_union([make_valid(shape(f['geometry'])) for f in subset])

    def border_zone(country,neighbour,km):
        land=countries[country]
        other=countries[neighbour]
        common=line_merge(land.boundary.intersection(other.boundary))
        if common.is_empty:
            # Gaza's admin-1 line is sampled differently from the admin-0 coast.
            common=line_merge(other.boundary.intersection(land.buffer(.0003)))
        if common.is_empty:raise ValueError(f'No shared border for {country}/{neighbour}')
        buffers=[]
        for line in getattr(common,'geoms',[common]):
            if line.geom_type!='LineString':continue
            n=max(1,math.ceil(line.length/4))
            for i in range(n):
                seg=substring(line,i/n,(i+1)/n,normalized=True)
                mid=seg.interpolate(.5,normalized=True)
                crs=f'+proj=aeqd +lat_0={mid.y} +lon_0={mid.x} +datum=WGS84 +units=m'
                forward=Transformer.from_crs(4326,crs,always_xy=True)
                reverse=Transformer.from_crs(crs,4326,always_xy=True)
                buffers.append(transform(reverse.transform,transform(forward.transform,seg).buffer(km*1000)))
        if not buffers:raise ValueError(f'Missing land border for {country}/{neighbour}')
        return unary_union(buffers).intersection(land)

    features=[]
    for region in read(FOLDER/'review.json')['regions']:
        for country,rule in region.get('areas',{}).items():
            parts=[disputes[k] for k in rule.get('disputed',[])]
            for key,names in rule.get('gb',{}).items():
                parts.append(selected(gazetteer(key),'shapeName',names))
            for neighbour,km in rule.get('borders',{}).items():
                parts.append(border_zone(country,neighbour,km))
            for neighbour,km,key,area in rule.get('bands',[]):
                boundary=selected(gazetteer(key),'shapeName',[area])
                parts.append(border_zone(country,neighbour,km).intersection(boundary))
            if 'municipal' in rule:
                key=rule['municipal'];record=SOURCES['municipal'][key]
                names=record['names'];field=record['field']
                where=field+' IN ('+','.join("'"+n.replace("'","''")+"'" for n in names)+')'
                data=read(download('municipal-'+key+'.json',record['url'],
                        {'where':where,'outFields':field,'outSR':4326,'f':'geojson'}))
                parts.append(selected(data['features'],field,names))
            if rule.get('lineEast')=='darien':
                points=[(x,y) for _,_,x,y in SOURCES['darien']['points']]
                west,south,east,north=countries[country].bounds
                parts.append(Polygon([*points,(points[-1][0],south-1),(east+1,south-1),
                                      (east+1,north+1),(points[0][0],north+1)]))
            land=countries[country]
            if rule.get('limitDisputed'):
                land=land.intersection(unary_union([disputes[k] for k in rule['limitDisputed']]))
            geom=unary_union(parts).intersection(land).simplify(.00025)
            if geom.is_empty:raise ValueError(f'Empty {region["id"]} scope in {country}')
            features.append({'type':'Feature','properties':{'country':country,'mark':region['id']},
                             'geometry':mapping(geom)})
    payload=json.dumps({'type':'FeatureCollection','features':features},separators=(',',':')).encode()
    (FOLDER/'local-areas.geojson.gz').write_bytes(gzip.compress(payload,mtime=0))
    print(len(features),'reviewed local geometries')


if __name__=='__main__':
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--cache',type=Path,default=ROOT/'.render-work/risk-sources/audit-geo')
    parser.add_argument('--refresh',action='store_true',help='Redownload source geometry after revising a selection or source')
    args=parser.parse_args()
    build(args.cache,args.refresh)
