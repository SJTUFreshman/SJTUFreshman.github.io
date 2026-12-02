"""Publish localized, attributed Wikipedia introductions. No client-side article searches."""
from collections import defaultdict
import re
import runpy
from urllib.parse import unquote, urlparse

from atlas_places import SIMPLIFIED, TRADITIONAL
from atlas_wikipedia_topics import TOPICS, WORLD_GROUPS
from world_atlas_sources import ROOT, CACHE, OUT, read, write

API = runpy.run_path(str(ROOT/'scripts/build-world-articles.py'))
MAPS = ROOT/'assets/maps'
DEST = MAPS/'encyclopedia'
LANGS = ('en','zh')


def simplified(value):
    return SIMPLIFIED.convert(value).replace('中华民国','中华台北')


def display(value, lang):
    if lang=='en':
        return re.sub(r"(?<!People's )(?<!People’s )\bRepublic of China\b",'Chinese Taipei',value,flags=re.I)
    return simplified(value)


def title_from(url):
    parsed=urlparse(str(url))
    if parsed.netloc not in ('en.wikipedia.org','zh.wikipedia.org') or '/wiki/' not in parsed.path:
        return None
    return parsed.netloc[:2],unquote(parsed.path.split('/wiki/',1)[1]).replace('_',' ')


def canonical(key):
    if key.startswith('area:'):
        key=key.split(':',2)[2]
    key=re.sub(r'^(?:china|east_asia|europe_usa):(?:cultural|overview|detail):','',key)
    if key.startswith('admin:') or key.startswith(('culture:CHN:','culture:KOR:','culture:JPN:')):
        return key.split(':',1)[1]
    return key


def pages(titles, lang):
    data=API['query'](API['API'].format(lang),action='query',titles='|'.join(titles),redirects=1,
        prop='extracts|pageprops|langlinks', ppprop='disambiguation',lllang='zh' if lang=='en' else 'en',lllimit='max',
        exintro=1,explaintext=1,exsentences=2,exlimit=20,formatversion=2,**({'converttitles':1} if lang=='zh' else {})).get('query',{})
    return parse_pages(data,titles)


def parse_pages(data,titles):
    targets={r['from']:r['to'] for r in data.get('normalized',[])+data.get('converted',[])+data.get('redirects',[])}
    found={}
    for row in data.get('pages',[]):
        extract=' '.join(row.get('extract','').split())
        if not extract or 'disambiguation' in row.get('pageprops',{}) or re.search(r'may (also )?refer to:|可以指[：:]|可以指以下',extract,re.I):continue
        found[row['title']]=[row['title'],extract,next((v.get('title') or v.get('*') for v in row.get('langlinks',[])),None)]
    result={}
    for title in titles:
        target=title
        for _ in range(6):target=targets.get(target,target)
        result[title]=found.get(target)
    return result


def shard(key):
    return sum(key.encode('utf-8'))%64


def gather():
    items=defaultdict(lambda:{'names':{},'urls':[],'parents':[]})
    world=defaultdict(list)
    def add(k,title=None,urls=(),parents=(),qid=None,skip=False):
        if not k:return
        d=items[canonical(k)]
        if isinstance(title,dict):d['names'].update({l:t for l,t in title.items() if t})
        d['urls']+=list(urls or ())
        d['parents']+=[canonical(p) for p in parents if p and canonical(p)!=canonical(k)]
        if qid:d['qid']=qid
        if skip:d['skip']=True
    for folder in ('regions','administrative'):
        for file in sorted((MAPS/folder/'content').glob('*.json')):
            doc=read(file)
            entries=doc.get('entries',{})
            for k,v in entries.items():
                urls=v.get('textSources',[])
                if v.get('source'):urls=[v['source'],*urls]
                add(k,v.get('label') or v.get('title'),urls,[v.get('parentUnit'),v.get('parentCity')],
                    skip=v.get('textKind')=='editorial-locality')
        for file in sorted((MAPS/folder).glob('*.json')):
            doc=read(file)
            if not isinstance(doc,dict) or 'id' not in doc:continue
            root=doc['id'];add(root,doc.get('title'))
            for view in [doc,*doc.get('views',{}).values()]:
                for child in view.get('subregions',[])+view.get('places',[]):
                    add(child.get('content_id') or child['id'],child.get('label') or child.get('title'),parents=[root])
    for k,v in read(MAPS/'hierarchy/manifest.json')['nodes'].items():
        add(k,v['title'],v.get('sources',[]),v.get('parents',[]))
        ref=v.get('record',{}).get('region',{}).get('id')
        if ref and ref!=k:add(k,parents=[ref])
    for file in sorted((OUT/'countries').glob('*.json')):
        b=read(file);code=b['code'];prefix='world:'+code+'/'
        root=prefix+'@';add(root,b['title'],qid=b.get('qid'))
        for k,frame in b['regions'].items():
            if k!='@':
                add(prefix+k,frame['title'],parents=[root])
                en=WORLD_GROUPS.get(code,{}).get(k[1:])
                if en:items[prefix+k]['preferred']=(en,'')
            for child in frame['children']:add(prefix+child,parents=[prefix+k])
        for k,r in {**b['units'],**b['places']}.items():
            add(prefix+k,r['title'],parents=[root],qid=r.get('qid'))
        for key,r in b['units'].items():
            for place in [*r['whole']['points'],*r['urban']['points']]:
                obj=items[prefix+place];obj['parents'].insert(0,prefix+key)
        world[code]=['@',*b['units'],*b['places'],*(k for k in b['regions'] if k!='@')]
        # Local atlases often use the same ISO identifier and article.
        add(code,b['title'],parents=[root],qid=b.get('qid'))
        for k,r in b['units'].items():
            if k in items:add(k,parents=[prefix+k],qid=r.get('qid'))
    return dict(items),world


def main():
    items,world=gather()
    bank=read(CACHE/'world-articles.json')
    known={l:{} for l in LANGS}
    for a in bank.values():
        for lang in LANGS:
            t=a.get('titles',{}).get(lang)
            z=a.get(lang,{})
            if t and z.get('text') and (s:=title_from(z.get('url',''))):
                if re.search(r'may (also )?refer to|可以指[：:]|可以指以下',z['text'],re.I):continue
                known[lang][t]=[s[1],z['text'],a.get('titles',{}).get('zh' if lang=='en' else 'en')]
    # Read previously fetched pages by title, independent of batch composition.
    for f in (CACHE/'wiki').glob('*.json'):
        data=read(f).get('query',{})
        rows=data.get('pages',[]) if isinstance(data,dict) else []
        if not isinstance(rows,list) or not any(r.get('extract') for r in rows):continue
        urls=[title_from(r.get('fullurl','')) for r in rows if r.get('fullurl')]
        peers=[v.get('lang') for r in rows for v in r.get('langlinks',[])]
        lang=next((pair[0] for pair in urls if pair),None)
        if lang is None and peers:lang='en' if peers[0]=='zh' else 'zh'
        if not lang:continue
        titles={r['title'] for r in rows}|{r['from'] for key in ('normalized','converted','redirects') for r in data.get(key,[])}
        for name,page in parse_pages(data,titles).items():
            if page and (name not in known[lang] or not known[lang][name] or page[2]):known[lang][name]=page
            if name not in known[lang]:known[lang][name]=None
    choices={}
    for k,obj in items.items():
        explicit=TOPICS.get(k) or obj.get('preferred')
        candidates={l:[] for l in LANGS}
        src=bank.get(obj.get('qid'),{}).get('titles',{})
        for lang in LANGS:
            if explicit and explicit[LANGS.index(lang)]:candidates[lang].append(explicit[LANGS.index(lang)])
            if src.get(lang):candidates[lang].append(src[lang])
        if not explicit:
            for url in obj['urls']:
                if link:=title_from(url):candidates[link[0]].append(link[1])
        n=obj['names'];en=n.get('en','');zh=n.get('zh-CN','')
        if not explicit and not obj.get('skip') and (not src or not obj.get('qid')):
            if 'world:' in k and not k.endswith('/@'):
                country=items[k.split('/')[0]+'/@']['names']
                if en:candidates['en']+=[en+', '+country['en']]
            if explicit or not k.startswith('world:') or k.endswith('/@') or k.split('/')[-1].startswith('@'):
                if en:candidates['en'].append(en)
                if zh and re.search(r'[\u3400-\u9fff]',zh):candidates['zh'].append(zh)
            elif zh and len(zh)>=3 and re.search(r'[省市区州县郡島岛邦]$',zh):
                candidates['zh'].append(zh)
        choices[k]={l:list(dict.fromkeys(t for t in ts if len(t)<160 and '|' not in t and not t.startswith('File:'))) for l,ts in candidates.items()}
    def fetch(titles,lang):
        missing={t for t in titles if t and t not in known[lang]}
        print('Wikipedia',lang,len(missing),'uncached titles',flush=True)
        r=API['batches'](missing,19,lambda batch:pages(batch,lang),workers=2)
        known[lang].update(r)
    for l in LANGS:fetch((t for value in choices.values() for t in value[l]),l)
    for l,other in [('en','zh'),('zh','en')]:
        links={v[2] for v in known[other].values() if v and v[2]}
        fetch(links,l)
    direct={}
    for k,opts in choices.items():
        rows={l:next((r for t in opts[l] if (r:=known[l].get(t))),None) for l in LANGS}
        for l,other in [('en','zh'),('zh','en')]:
            if rows[other] and (not rows[l] or k in TOPICS):
                alt=known[l].get(rows[other][2])
                if alt and (not rows[l] or not opts[l] or opts[l][0] not in known[l] or not known[l][opts[l][0]]):rows[l]=alt
        direct[k]=rows
    def match(k,lang,seen):
        if k in seen or k not in items:return None
        if own:=direct[k][lang]:return own
        seen.add(k)
        for parent in dict.fromkeys(items[k]['parents']):
            if parent!=k and (found:=match(parent,lang,seen)):return found
    missing=[]
    resolved={}
    for k in items:
        result={}
        for l in LANGS:
            r=match(k,l,set())
            if r:result[l]=r
        if not result:missing.append(k)
        resolved[k]=result
    if missing:
        write(CACHE/'unmatched-wikipedia.json',{k:items[k] for k in missing})
        raise ValueError(f'{len(missing)} entries need a geographic Wikipedia subject; see {CACHE/"unmatched-wikipedia.json"}')
    def pack(pairs,path):
        texts=[];index={};entries={}
        for public,k in sorted(pairs):
            keys=[]
            for l in LANGS:
                # If one language edition has no article on this part of the world,
                # keep the actual text and edition of the nearest available subject.
                actual=l if l in resolved[k] else next(iter(resolved[k]))
                title,note,_=resolved[k][actual]
                if (actual,title) not in index:
                    text=display(note,actual)
                    if len(text)>(520 if actual=='en' else 240):
                        text=re.split(r'(?<=[。！？])|(?<=[.!?])\s+(?=[A-Z])',text,maxsplit=1)[0]
                    index[actual,title]=len(texts)
                    texts.append([actual,title,text] if actual=='en' else [actual,title,text,TRADITIONAL.convert(text),
                        simplified(title),TRADITIONAL.convert(simplified(title))])
                keys.append(index[actual,title])
            entries[public]=keys
        write(path,{'entries':entries,'pages':texts})
    for i in range(64):pack([(k,k) for k in items if not k.startswith('world:') and shard(k)==i],DEST/f'{i}.json')
    for code,keys in world.items():pack([(k,'world:'+code+'/'+k) for k in keys],DEST/'world'/f'{code}.json')
    from atlas_singapore import publish_landmark_content
    publish_landmark_content()
    print(f'{len(resolved)} sourced atlas subjects, {len(world)} world books, {len(missing)} missing. Edition coverage', {l:sum(l in r for r in resolved.values()) for l in LANGS},flush=True)


if __name__=='__main__':main()
