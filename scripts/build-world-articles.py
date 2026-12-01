"""Resolve the geographic records to actual Wikipedia pages and licensed Commons photos."""
import argparse
from concurrent.futures import ThreadPoolExecutor
import hashlib
import html
import re
import time

import requests

from world_atlas_sources import AGENT, CACHE, ROOT, divisions, natural_earth, read, write

API = 'https://{}.wikipedia.org/w/api.php'
DATA = 'https://www.wikidata.org/w/api.php'
COMMONS = 'https://commons.wikimedia.org/w/api.php'
SPARQL = 'https://query.wikidata.org/sparql'
REJECT = re.compile(r'\.svg$|(?:^|[\W_])(?:flag|seal|coat of arms|logo|montage|collage|locator|location map|relief map|emblem)(?:[\W_]|$)', re.I)


def query(url, **params):
    key = hashlib.sha256((url + repr(sorted(params.items()))).encode()).hexdigest()
    path = CACHE / 'wiki' / (key + '.json')
    if path.exists():
        return read(path)
    for attempt in range(5):
        try:
            response = requests.get(url, params={**params, 'format':'json'}, headers=AGENT, timeout=(12, 55))
            response.raise_for_status()
            result = response.json()
            if result.get('error'):
                raise ValueError(result['error'])
            write(path, result)
            return result
        except (requests.RequestException, ValueError):
            if attempt == 4:
                raise
            time.sleep(2 ** attempt)


def batches(keys, count, action, workers=3):
    keys = sorted(set(key for key in keys if key))
    groups = [keys[i:i+count] for i in range(0, len(keys), count)]
    result = {}
    with ThreadPoolExecutor(workers) as pool:
        for n, part in enumerate(pool.map(action, groups), 1):
            result.update(part)
            if n % 50 == 0:
                print(n, '/', len(groups), flush=True)
    return result


def sitelinks(keys):
    raw = query(DATA, action='wbgetentities', ids='|'.join(keys), props='sitelinks|descriptions|labels',
                languages='zh|en', sitefilter='enwiki|zhwiki')['entities']
    return {key:{'titles':{k[:2]:v['title'] for k,v in e.get('sitelinks',{}).items()},
                 'labels':{k:v['value'] for k,v in e.get('labels',{}).items()},
                 'summaries':{k:v['value'] for k,v in e.get('descriptions',{}).items()}}
            for key,e in raw.items()}


def pages(keys, lang):
    data = query(API.format(lang), action='query', titles='|'.join(keys), redirects=1, prop='extracts|pageimages|info',
                 exintro=1, explaintext=1, exsentences=2, exlimit=20, piprop='name', pilicense='free',
                 pilimit=20, inprop='url', formatversion=2).get('query', {})
    renames = {r['from']:r['to'] for r in data.get('normalized',[]) + data.get('redirects',[])}
    found = {p['title']:p for p in data.get('pages',[]) if 'missing' not in p}
    result = {}
    for title in keys:
        current = title
        for _ in range(5):
            current = renames.get(current,current)
        p = found.get(current,{})
        extract = ' '.join((p.get('extract') or '').split())
        if len(extract) > (420 if lang=='en' else 210):
            extract = re.split(r'(?<=[。！？])|(?<=[.!?])\s+',extract)[0]
        result[title] = {'text':extract,'url':p.get('fullurl'),'file':p.get('pageimage','').replace('_',' ')}
    return result


def plain(value):
    return ' '.join(html.unescape(re.sub('<[^>]+>', '', str(value))).split())


def photographs(keys):
    data = query(COMMONS, action='query', titles='|'.join('File:'+k for k in keys), redirects=1,
                 prop='imageinfo', iiprop='url|extmetadata', iiextmetadatafilter='Artist|LicenseShortName|LicenseUrl',
                 iiurlwidth=480, formatversion=2).get('query',{})
    images = {}
    for p in data.get('pages',[]):
        info = (p.get('imageinfo') or [{}])[0]
        metadata = info.get('extmetadata') or {}
        if not isinstance(metadata,dict):continue
        meta = {k:plain(v.get('value','')) for k,v in metadata.items()}
        license = meta.get('LicenseShortName','')
        author = meta.get('Artist','') or ('Unknown author' if license=='Public domain' else '')
        if not author or not re.search(r'CC (BY|ZERO)|CC0|Public domain',license,re.I) or not info.get('thumburl'):
            continue
        images[p['title'][5:].replace('_',' ')] = {'src':info['thumburl'],'source':info['descriptionurl'],
            'credit':author+' · '+license, 'license':license,'licenseUrl':meta.get('LicenseUrl') or info['descriptionurl']+'#Licensing'}
    for alias in data.get('redirects',[]):
        target=alias['to'][5:].replace('_',' ')
        if target in images:
            images[alias['from'][5:].replace('_',' ')]=images[target]
    return images


def main(all_cities):
    heritage = query(SPARQL, query='SELECT ?item ?id WHERE { ?item wdt:P757 ?id. }')['results']['bindings']
    sites = {r['id']['value']:r['item']['value'].split('/')[-1] for r in heritage if r['id']['value'].isdigit()}
    cities = natural_earth('cities.zip')
    cities.sort(key=lambda r: r['POP_MAX'] or 0,reverse=True)
    major = {}
    for city in cities:
        if city.get('WIKIDATAID'):
            major.setdefault((city['ADM0_A3'],city['ADM1NAME']),city['WIKIDATAID'])
    qids = [r['WIKIDATAID'] for r in natural_earth('countries.zip')] + list(sites.values())
    qids += [f['properties'].get('wikidataid') for f in divisions()]
    qids += [r['WIKIDATAID'] for r in cities] if all_cities else list(major.values())
    links = batches([q for q in qids if isinstance(q,str) and re.fullmatch('Q[0-9]+',q)], 42, sitelinks)
    special = ['Q39760','Q36678'] + [f['properties'].get('qid') for f in read(ROOT/'tools/relief-atlas/regions/palestine-governorates.json')['features']]
    extra = batches([q for q in special if q and q not in links],42,sitelinks)
    write(CACHE/'heritage-qids.json',sites)
    write(CACHE/'world-wikidata.json',links)
    print('Wikidata:',len(links),flush=True)
    for lang in ['en','zh']:
        data = batches([v['titles'].get(lang) for v in links.values()],20,lambda batch:pages(batch,lang))
        for item in links.values():
            item[lang]=data.get(item['titles'].get(lang),{})
        write(CACHE/'world-articles.json',links)
        print(lang,len(data),flush=True)
    files={v[lang].get('file') for v in links.values() for lang in ['en','zh']}
    photos=batches([f for f in files if f and not REJECT.search(f)],28,photographs)
    if extra:
        for lang in ['en','zh']:
            data=batches([v['titles'].get(lang) for v in extra.values()],20,lambda batch:pages(batch,lang))
            for v in extra.values():v[lang]=data.get(v['titles'].get(lang),{})
        additional={v[lang].get('file') for v in extra.values() for lang in ('en','zh')}
        photos.update(batches([f for f in additional if f and f not in photos and not REJECT.search(f)],28,photographs))
        links.update(extra)
    for item in links.values():
        item['photo']=next((photos[f] for lang in ['en','zh'] if (f:=item[lang].get('file')) in photos),None)
    write(CACHE/'world-articles.json',links)
    print('Commons:',len(photos),flush=True)


if __name__=='__main__':
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--all-cities',action='store_true')
    main(parser.parse_args().all_cities)
