"""Turn map regions into the first geographic level of the cultural atlas.

The displayed region opens its own complete relief. Named local cultures are
its next level; current administrative units remain the leaves. Countrywide
reference indexes are removed from the public graph.
"""
from __future__ import annotations
import json
from collections import defaultdict
from pathlib import Path

ROOT=Path(__file__).resolve().parents[1]
GRAPH=ROOT/'assets/maps/hierarchy/manifest.json'
REGIONS=ROOT/'assets/maps/regions'
def read(path):return json.loads(path.read_text(encoding='utf-8'))
def write(path,data):path.write_text(json.dumps(data,ensure_ascii=False,separators=(',',':'))+'\n',encoding='utf-8')
def main():
    graph=read(GRAPH);nodes=graph['nodes'];entries=graph['entryPoints']
    registry=read(REGIONS/'manifest.json')['regions']
    geography_path=ROOT/'scripts/atlas-hierarchy-geography.json'
    geography=read(geography_path)
    context={key:node for key,node in list(nodes.items()) if node.get('kind')=='context-index'}
    def record_for(map_id,view,ident):
        reference={'map':map_id,'view':view,'region':{'id':ident}}
        key=f'{map_id}:{view}:{ident}'
        if key not in registry:return reference,None
        item=registry[key];name=item if isinstance(item,str) else item['file']
        return reference,read(REGIONS/name)
    def children_for(entry):
        return list(dict.fromkeys(key for key in entry['cultures'] if key not in context))
    area_for_source={}
    for key,entry in entries.items():
        map_id,view,ident=key.split(':',2)
        if view not in ('cultural','overview'):continue
        record,base=record_for(map_id,view,ident)
        if not base:continue
        area_id='area:'+map_id+':'+ident
        cultures=children_for(entry)
        title=base['title']
        description=title
        if ident=='CHN:qilu':
            cultures=['culture:qilu-qi','culture:qilu-lu','culture:qilu-canal']
            definitions=[
                ('culture:qilu-qi',{'en':'Qi cultural heartland','zh-CN':'齐文化','zh-TW':'齊文化'},['370100','370300'],
                 {'en':'The historical Qi centre around Linzi and the northern valleys, with Jinan and Zibo as present-day geographic entrances.','zh-CN':'以临淄及山东北部河谷为核心的齐文化；济南、淄博是进入这一地域的现行行政入口。','zh-TW':'以臨淄及山東北部河谷為核心的齊文化；濟南、淄博是進入這一地域的現行行政入口。'}),
                ('culture:qilu-lu',{'en':'Lu and Mount Tai traditions','zh-CN':'鲁文化与泰山','zh-TW':'魯文化與泰山'},['370900','370800'],
                 {'en':'Lu traditions connect Qufu, ritual learning and Mount Tai. Jining and Tai’an locate these centres without claiming their complete current boundaries were historical Lu.','zh-CN':'鲁文化联系曲阜的礼学传统与泰山。济宁、泰安用于定位这些中心，并不把现行市界当作古鲁国边界。','zh-TW':'魯文化聯繫曲阜的禮學傳統與泰山。濟寧、泰安用於定位這些中心，並不把現行市界當作古魯國邊界。'}),
                ('culture:qilu-canal',{'en':'Liaocheng canal traditions','zh-CN':'聊城运河文化','zh-TW':'聊城運河文化'},['371500'],
                 {'en':'Liaocheng’s canal-side towns formed a distinct exchange corridor within the broader Qilu landscape.','zh-CN':'聊城沿运河的城镇与商路在齐鲁地域形成有自身特色的交流走廊。','zh-TW':'聊城沿運河的城鎮與商路在齊魯地域形成有自身特色的交流走廊。'})]
            source='https://www.sdxc.gov.cn/whql/whqlsy/202607/t20260728_17970567.htm'
            for cid,ct,units,description in definitions:
                geo={'id':cid,'level':'culture','title':ct,'description':description,'sources':[source],'members':units,'children':[],
                     'geometryNote':graph['policy']['note'],'membershipKind':'administrative-envelope'}
                geography['nodes'].append(geo)
                nodes[cid]={'id':cid,'level':'culture','title':ct,'description':description,'sources':[source],
                            'children':['admin:'+u for u in units],'parents':[],'record':{'map':'hierarchy','view':'culture','region':{'id':cid}},
                            'geometryNote':graph['policy']['note'],'membershipKind':'administrative-envelope','visited':False}
            units=['370100','370300','370900','370800','371500']
            area_geometry='area:china:CHN:qilu'
            geography['nodes'].append({'id':area_geometry,'level':'area','title':title,'description':description,
                'sources':[source],'members':units,'children':cultures,'geometryNote':graph['policy']['note'],'membershipKind':'administrative-envelope'})
            record={'map':'hierarchy','view':'area','region':{'id':area_geometry}}
            # The new plate includes Qufu/Jining, missing from the old Qilu
            # region and wrongly available only through Huaihai.
            base={**base,'title':title,'image':'assets/maps/regions/hierarchy-area-china-CHN-qilu.webp'}
        elif ident=='CHN:qingzang':
            # The whole Tibetan cultural world is the people tier itself.
            # Its existing relief and local traditions already cross borders.
            area_for_source[key]='people:tibetan'
            entry['start']=['people:tibetan']
            continue
        elif ident in ('CHN:mongolian-steppe','MNG'):
            area_for_source[key]='people:mongolic'
            entry['start']=['people:mongolic']
            continue
        title=base['title']
        source_culture=next((nodes[c] for c in cultures if c=='culture:'+ident),None)
        article=read(REGIONS/'content'/registry[key]['file'])['entries']
        description=(source_culture or {}).get('description') or article.get(base['id'],{}).get('description') or title
        sources=(source_culture or {}).get('sources') or graph.get('sources',{}).get('diversity')
        if isinstance(sources,str):sources=[sources]
        fallback=[]
        for old in entry['cultures']:
            if old in context:fallback+=context[old]['children']
        if source_culture and len(cultures)==1:
            # A pre-existing named regional culture is the whole area. Its
            # local administrative divisions remain available in this view.
            cultures=[];fallback+=source_culture['children']
        covered={aid for c in cultures for aid in nodes[c]['children'] if nodes[aid]['level']=='administrative'}
        fallback=[aid for aid in dict.fromkeys(fallback) if aid not in covered]
        children=list(dict.fromkeys(cultures+fallback))
        if not children:continue
        country_context=next((context[c] for c in entry['cultures'] if c in context),None)
        if country_context and len(ident)==3:
            title={lang:country_context['title'][lang].split('·')[0].strip() for lang in ('en','zh-CN','zh-TW')}
            description=article.get(base['id'],{}).get('description') or description
        if ident in ('USA','MEX') and map_id=='europe_usa':
            translated={'USA':{'en':'United States','zh-CN':'美国','zh-TW':'美國'},
                        'MEX':{'en':'Mexico','zh-CN':'墨西哥','zh-TW':'墨西哥'}}
            title=translated[ident]
            area_record='area:europe_usa:'+ident
            members=sorted({child.removeprefix('admin:') for culture in cultures for child in nodes[culture]['children'] if child.startswith('admin:')})
            geography['nodes'].append({'id':area_record,'level':'area','title':title,'description':description,
                'sources':sources,'members':members,'children':cultures,'geometryNote':graph['policy']['note'],'membershipKind':'administrative-envelope'})
            record={'map':'hierarchy','view':'area','region':{'id':area_record}}
            base={**base,'image':f'assets/maps/regions/hierarchy-area-europe_usa-{ident}.webp'}
        nodes[area_id]={'id':area_id,'level':'area','title':title,'description':description,'sources':sources,'children':children,'parents':[],
            'record':record,'visited':base.get('visited',False),'preview':base.get('image'),'geometryNote':base.get('note') or graph['policy']['note']}
        area_for_source[key]=area_id
        entry['start']=[area_id]
    # Detail views return to the cultural area containing their present-day
    # unit. This also keeps every Han city reachable after removing the
    # redundant Han people heading.
    def administrative_below(start):
        found=set();seen=set();pending=[start]
        while pending:
            current=pending.pop()
            if current in seen:continue
            seen.add(current)
            if current.startswith('admin:'):found.add(current)
            else:pending.extend(nodes[current]['children'])
        return found
    roots_by_admin=defaultdict(list)
    for source,root in area_for_source.items():
        mp,view,_=source.split(':',2)
        if view!=('cultural' if mp=='china' else 'overview'):continue
        for admin_id in administrative_below(root):
            if root not in roots_by_admin[mp,admin_id]:roots_by_admin[mp,admin_id].append(root)
    by_country=defaultdict(list)
    for key,aid in area_for_source.items():
        mp,view,ident=key.split(':',2)
        if view=='overview' and len(ident)==3:by_country[(mp,ident)].append(aid)
    for key,entry in entries.items():
        if key in area_for_source:continue
        mp,view,ident=key.split(':',2)
        if view!='detail':continue
        cultural_roots=list(dict.fromkeys(root for admin_id in entry['administrative']
                                            for root in roots_by_admin[mp,admin_id]))
        if cultural_roots:
            entry['start']=cultural_roots
            continue
        country=ident.split(':',1)[0] if ':' in ident else None
        if not country:
            country=next((code for code in ('USA','MEX') if ident.startswith(code)),None)
        candidates=by_country.get((mp,country),[])
        if candidates:entry['start']=candidates
        elif mp in ('china','east_asia'):
            matches=[aid for source,aid in area_for_source.items() if source.startswith(mp+':') and any(c in nodes[aid]['children'] for c in entry['cultures'])]
            if matches:entry['start']=list(dict.fromkeys(matches))
    country_by_entry={}
    atlas=read(ROOT/'assets/maps/relief/atlas.json')['maps']
    for mp,data in atlas.items():
        for view,regions in [('overview',data.get('overview',{}).get('regions',[])),('cultural',data.get('cultural',{}).get('regions',[])),('detail',data.get('regions',[]))]:
            for region in regions:country_by_entry[f'{mp}:{view}:{region["id"]}']=region.get('country')
        for inset in data.get('insets',[]):
            for view in ('overview','detail'):
                for region in inset.get('regions',[]):country_by_entry[f'{mp}:{view}:{region["id"]}']=region.get('country')
    # Retire the previously exposed generic country indexes entirely.
    for old in context:nodes.pop(old)
    # Han regions are already named cultural regions on the map. There is no
    # intervening Han-people screen between Qilu/Wuyue/etc. and their places.
    nodes.pop('people:han',None)
    for node in nodes.values():
        node['children']=[child for child in node['children'] if child not in context and child in nodes]
        if 'related' in node:node['related']=[related for related in node['related'] if related in nodes]
        node['parents']=[]
    for old in [key for key,node in nodes.items() if node['level']=='people' and not node['children']]:nodes.pop(old)
    for node in nodes.values():
        for child in node['children']:nodes[child]['parents'].append(node['id'])
    for entry in entries.values():
        entry['cultures']=[c for c in entry['cultures'] if c not in context]
        entry['people']=[p for p in entry['people'] if p in nodes and nodes[p]['children']]
        if not entry['people']:entry['skipPeople']=True
        if any(s not in nodes for s in entry['start']):entry['start']=[s for s in entry['start'] if s in nodes]
    for key,entry in entries.items():
        if entry['start']:continue
        mp,view,ident=key.split(':',2)
        country=country_by_entry.get(key) or (ident if len(ident)==3 else None)
        candidates=by_country.get((mp,country),[])
        if not candidates:
            candidates=[aid for source,aid in area_for_source.items() if source.startswith(mp+':') and any(c in nodes[aid]['children'] for c in entry['administrative'])]
        if candidates:entry['start']=list(dict.fromkeys(candidates))
    def cultures_below(node_id,seen=None):
        seen=set() if seen is None else seen
        if node_id in seen:return set()
        seen.add(node_id)
        node=nodes[node_id]
        found={node_id} if node['level']=='culture' else set()
        for child in node['children']:found.update(cultures_below(child,seen))
        return found
    for entry in entries.values():
        entry['cultures']=sorted(set().union(*(cultures_below(s) for s in entry['start'])))
    graph['mapRoots']={mp:list(dict.fromkeys(aid for key,aid in area_for_source.items()
        if key.startswith(mp+':'+('cultural' if mp=='china' else 'overview')+':'))) for mp in graph['mapRoots']}
    for node in nodes.values():
        if node.get('previewCaption'):
            node['previewCaption']={lang:value.replace('·文化资料索引','').replace('·文化資料索引','').replace(' · Cultural index','')
                for lang,value in node['previewCaption'].items()}
    write(geography_path,geography)
    graph['version']='20261130-regional-cultures-v1'
    write(GRAPH,graph)
    print('Regional hierarchy:',len(area_for_source),'whole areas,',len(nodes),'nodes,',len(entries),'map entries')
if __name__=='__main__':main()
