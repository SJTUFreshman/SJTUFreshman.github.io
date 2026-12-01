"""Archive subaerial coastlines of Vietnam-administered Spratly features (OSM, ODbL)."""
from concurrent.futures import ThreadPoolExecutor
import xml.etree.ElementTree as ET
import requests
from shapely.geometry import Point, LineString, mapping
from shapely.ops import polygonize, unary_union
from world_atlas_sources import AGENT, CACHE, ROOT, write

SUBJECTS='六门礁 安波沙洲 柏礁 中礁 鬼喊礁 南华礁 大现礁 东礁 染青沙洲 日积礁 琼礁 鸿庥岛 毕生礁 舶兰礁 敦谦沙洲 景宏岛 奈罗礁 南子岛 南威岛 无乜礁 西礁'.split()
TRACKER='https://amti.csis.org/island-tracker/vietnam/'
FOLDER=CACHE/'spratly-coast';FOLDER.mkdir(parents=True,exist_ok=True)
API='https://zh.wikipedia.org/w/api.php'


def main():
    data=requests.get(API,params={'action':'query','format':'json','formatversion':2,'titles':'|'.join(SUBJECTS),
        'converttitles':1,'redirects':1,'prop':'coordinates|pageprops','ppprop':'wikibase_item','colimit':'max'},headers=AGENT,timeout=35).json()['query']
    rename={r['from']:r['to'] for r in data.get('converted',[])+data.get('redirects',[])}
    coords={r['title']:r.get('coordinates',[{}])[0] for r in data['pages']}
    missing={r['pageprops']['wikibase_item']:r['title'] for r in data['pages'] if not coords[r['title']]}
    if missing:
        entities=requests.get('https://www.wikidata.org/w/api.php',params={'action':'wbgetentities','format':'json',
            'props':'claims','ids':'|'.join(missing)},headers=AGENT,timeout=40).json()['entities']
        for qid,title in missing.items():
            point=entities[qid]['claims']['P625'][0]['mainsnak']['datavalue']['value']
            coords[title]={'lat':point['latitude'],'lon':point['longitude']}
    def collect(name):
        title=name
        for _ in range(4):title=rename.get(title,title)
        pt=coords[title];x,y=pt['lon'],pt['lat'];half=.085
        cache=FOLDER/(name+'.osm')
        if not cache.exists():
            r=requests.get('https://api.openstreetmap.org/api/0.6/map',params={'bbox':f'{x-half},{y-half},{x+half},{y+half}'},headers=AGENT,timeout=80)
            r.raise_for_status();cache.write_bytes(r.content)
        doc=ET.fromstring(cache.read_bytes());nodes={n.get('id'):(float(n.get('lon')),float(n.get('lat'))) for n in doc.findall('node')}
        lines=[]
        for w in doc.findall('way'):
            tags={n.get('k'):n.get('v') for n in w.findall('tag')}
            if tags.get('natural')!='coastline':continue
            lines.append(LineString([nodes[n.get('ref')] for n in w.findall('nd')]))
        shapes=sorted(polygonize(unary_union(lines)),key=lambda g:g.distance(Point(x,y)))
        # A few neighbouring reefs are administered separately. The compact cay uses
        # its nearest coast only. Long reefs can have several disconnected dry areas.
        radius=.016 if name in ('安波沙洲','鬼喊礁','琼礁','鸿庥岛','舶兰礁','敦谦沙洲','景宏岛','南子岛','南威岛','染青沙洲','奈罗礁') else .063
        land=[g for g in shapes if g.distance(Point(x,y))<radius]
        print(name,round(x,4),round(y,4),len(land),[(round(g.centroid.x,3),round(g.centroid.y,3)) for g in land],flush=True)
        return {'type':'Feature','properties':{'name':name,'article':title,'source':'OpenStreetMap contributors'},
            'geometry':mapping(unary_union(land).simplify(.000012,preserve_topology=True))} if land else None
    with ThreadPoolExecutor(max_workers=3) as pool:parts=list(pool.map(collect,SUBJECTS))
    if not all(parts):raise ValueError('Missing shorelines: '+str([n for n,g in zip(SUBJECTS,parts) if not g]))
    write(ROOT/'tools/relief-atlas/regions/vietnam-administered-islands.geojson',{'type':'FeatureCollection',
        'administration':TRACKER,'coastlines':'https://www.openstreetmap.org/copyright','license':'ODbL-1.0','features':parts})


if __name__=='__main__':main()
