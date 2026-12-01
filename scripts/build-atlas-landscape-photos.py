"""Publish licensed, geolocated photographs on new cultural landscapes."""
import json
import importlib.util
from pyproj import Transformer
from shapely.geometry import Point
from atlas_places import ROOT, label, read


def module(file):
    spec=importlib.util.spec_from_file_location(file,ROOT/'scripts'/(file+'.py'))
    m=importlib.util.module_from_spec(spec);spec.loader.exec_module(m);return m


SIGHTS=[
    ('Gyeongbokgung','景福宫','people:korean culture:KOR:capital'),
    ('Bulguksa','佛国寺','people:korean culture:KOR:yeongnam'),
    ('Juche Tower','主体思想塔','people:korean culture:korea-pyongan'),
    ('Manwoldae','满月台','people:korean culture:KOR:capital'),
    ('Anak Tomb No. 3','安岳三号墓','culture:korea-hwanghae'),
    ('Kiyomizu-dera','清水寺','people:japanese culture:JPN:kansai'),
    ('Sensō-ji','浅草寺','people:japanese culture:JPN:kanto'),
    ('Kumamoto Castle','熊本城','people:japanese culture:japan-kyushu'),
    ('Shuri Castle','首里城','people:ryukyuan culture:ryukyu-okinawa'),
    ('Amami Ōshima','奄美大岛','people:ryukyuan culture:ryukyu-amami'),
    ('Yonaha Maehama','与那霸前滨','people:ryukyuan culture:ryukyu-miyako'),
    ('Kabira Bay','川平湾','people:ryukyuan culture:ryukyu-yaeyama'),
    ('Hoàn Kiếm Lake','还剑湖','people:vietnamese culture:vietnam-north'),
    ('Imperial City of Huế','顺化皇城','people:vietnamese culture:vietnam-central'),
    ('Bến Thành Market','滨城市场','people:vietnamese culture:vietnam-south'),
    ('Wat Xieng Thong','香通寺','people:lao culture:laos-north'),
    ('Pha That Luang','塔銮','people:lao culture:laos-central'),
    ('Vat Phou','瓦普寺','people:lao culture:laos-south'),
]


def write(file,data):
    file.write_text(json.dumps(data,ensure_ascii=False,separators=(',',':'))+'\n',encoding='utf-8')


def main():
    photos=module('build-region-content');coverage=module('build-region-coverage')
    folder=ROOT/'assets/maps/regions'
    entries=read(folder/'content.json')
    coords=read(folder/'places.json')
    places={p['id']:p for p in coords} if isinstance(coords,list) else coords
    registry=read(folder/'manifest.json')['regions']
    graph=read(ROOT/'assets/maps/hierarchy/manifest.json')['nodes']
    en=photos.pages([v[0] for v in SIGHTS],'en'); zh=photos.pages([v[1] for v in SIGHTS],'zh')
    media=photos.image_metadata([p['pageimage'] for p in en.values() if photos.acceptable_image(p)])
    books={};shards={}
    for title,cn,targets in SIGHTS:
        page=en.get(title,{}); geo=next(iter(page.get('coordinates',[])),None)
        if not geo or not page.get('thumbnail') or not photos.acceptable_image(page):continue
        try:photo=photos.licensed_photograph(page,media)
        except (OSError,ValueError,RuntimeError):continue
        if not photo:continue
        key='poi:atlas-'+str(page['pageid'])
        chinese=zh.get(cn,{}); source=page['fullurl']
        desc=label(photos.excerpt(page.get('extract','')),photos.SIMP.convert(photos.excerpt(chinese.get('extract') or cn)))
        item={'id':key,'label':label(title,cn),'description':desc,'lngLat':[geo['lon'],geo['lat']],
              'photo':photo,'source':chinese.get('fullurl') or source,'textSources':[source],
              'textKind':'encyclopedia','textLicenseUrl':'https://creativecommons.org/licenses/by-sa/4.0/'}
        entries['entries'][key]=item;places[key]={'id':key,'label':item['label'],'lngLat':item['lngLat']}
        for target in targets.split():
            ref=graph[target]['record']
            idx=registry.get(':'.join([ref['map'],ref['view'],ref['region']['id']]))
            if not idx:continue
            name=idx['file']
            if name not in books:
                books[name]=read(folder/name);shards[name]=read(folder/'content'/name)
            doc=books[name];shard=shards[name]['entries']
            frames=[{**doc,'x':0,'y':0,'outline':doc.get('main_outline',doc['outline'])},*doc.get('inset_frames',[])]
            for f in frames:
                px,py=Transformer.from_crs('EPSG:4326',f['projection'],always_xy=True).transform(*item['lngLat'])
                x0,y0,x1,y1=f['extent_m']; x=(px-x0)*f['width']/(x1-x0);y=(y1-py)*f['height']/(y1-y0)
                if not (0<=x<=f['width'] and 0<=y<=f['height']):continue
                if not coverage.shape_of(f['outline']).buffer(1).covers(Point(x,y)):continue
                doc['places']=[p for p in doc['places'] if p['id']!=key]+[
                    {'id':key,'label':item['label'],'lngLat':item['lngLat'],'point':[round(x+f['x'],2),round(y+f['y'],2)]}]
                shard[key]=item
                own=shard.get(doc['id'])
                if own and not own.get('landmarkPhoto'):
                    own.update(photo=photo,landmarkPhoto=key)
                break
    for name,doc in books.items():
        write(folder/name,doc);write(folder/'content'/name,shards[name])
    write(folder/'content.json',entries)
    write(folder/'places.json',list(places.values()) if isinstance(coords,list) else places)
    print('Published geolocated landscape photos on',len(books),'regional maps')


if __name__=='__main__':
    main()
