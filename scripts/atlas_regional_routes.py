"""Resolve each footprint to a landscape and its spatially selectable subdivisions."""
import gzip
from collections import defaultdict

from atlas_places import ROOT, read, label, REGIONAL_NAMES, LANDSCAPES, place_names

JAPAN = 'https://www.japan.travel/en/destinations/'
ISLANDS = 'https://visitokinawajapan.com/destinations/'
AMAMI = 'https://www.japan.travel/en/spot/613/'
KOREA = 'https://www.aks.ac.kr/ikorea/upload/intl/korean/UserFiles/UKS7_Geography_of_Korea_eng.pdf'
VIETNAM = 'https://vietnam.travel/place-to-go/'
LAOS = 'https://www.tourismlaos.org/'
ADM = 'https://data.humdata.org/dataset/cod-ab-'


def configure_places(graph, geography, atlas, contexts, countries):
    nodes = graph['nodes']
    entries = graph['entryPoints']
    definitions = {item['id']:item for item in geography['nodes']}
    names = place_names(atlas)
    note = graph['policy']['note']

    def definition(node, members, divisions=None, **settings):
        key = node['id']
        geo_id = key.removeprefix('admin:') if node['level']=='administrative' else key
        definitions[geo_id] = {'id':geo_id,'level':node['level'],'title':node['title'],'description':node['description'],
            'sources':node['sources'],'geometryNote':note,'membershipKind':'administrative-envelope',
            'members':list(dict.fromkeys(members)),'children':[],'divisions':divisions or [],**settings}
        node['record'] = {'map':'hierarchy','view':node['level'],'region':{'id':geo_id}}
        node['preview'] = 'assets/maps/regions/hierarchy-'+geo_id.replace(':','-')+'.webp'

    def geographic_members(node):
        key = node['id']
        if key in definitions:return definitions[key]['members']
        if node['level']=='administrative':return [key.removeprefix('admin:')]
        return list(dict.fromkeys(unit for child in node['children'] for unit in geographic_members(nodes[child])))

    def division(key, members=None):
        return {'id':key,'hierarchyNode':key,'label':nodes[key]['title'],
                'members':members if members is not None else geographic_members(nodes[key])}

    def authored(key, level, title, intro, sources, children):
        node = nodes.setdefault(key, {})
        node.update(id=key, level=level, title=title, description=intro, sources=sources,
                    children=list(children), parents=[], geometryNote=note)
        return node

    def region(key, title, intro, sources, child_members, **settings):
        node = authored(key,'culture',label(*title),label(*intro),sources,[c for c,_ in child_members])
        divisions=[division(c,m) for c,m in child_members]
        definition(node,[unit for d in divisions for unit in d['members']],divisions,**settings)
        return node

    for key, node in nodes.items():
        if key in REGIONAL_NAMES:node['title']=label(*REGIONAL_NAMES[key])
        if key=='people:ryukyuan':
            node['description']=label('The Ryukyu island chain links Amami, Okinawa, Miyako and Yaeyama. Sea routes carried trade and music between islands whose local languages and rituals remain distinct.',
                '琉球群岛由奄美、冲绳、宫古、八重山等岛群相连。海路带来贸易与音乐的交流，各岛的语言和祭仪也保有自己的传统。')
        if key.startswith('admin:') and key[6:] in names:node['title']=names[key[6:]]
        if key.startswith('area:'):
            ident=key.split(':',2)[2]
            if ident in names:node['title']=names[ident]
        if key in definitions:definitions[key]['title']=node['title']
        if node.get('record') and node['record'].get('region',{}).get('label'):
            node['record']={**node['record'],'region':{**node['record']['region'],'label':node['title']}}

    qilu=nodes['culture:CHN:qilu']
    definition(qilu,[i[6:] for i in qilu['children']],photoMember='370800')

    jp=nodes['people:japanese']; kr=nodes['people:korean']
    nodes['culture:JPN:hokkaido']['related']=['people:ainu']
    nodes['culture:CHN:taiwan']['related']=['people:taiwan-indigenous']
    old='culture:JPN:kyushu-okinawa'
    kyushu_children=[(c,['islands:kagoshima'] if c=='admin:JPN-3501' else [c[6:]])
                     for c in nodes[old]['children'] if c!='admin:JPN-3502']
    kyushu=region('culture:japan-kyushu',('Kyushu','九州'),
        ('Kyushu’s volcanic landscapes link the port cities of Nagasaki and Kagoshima with the plains of northern Kyushu.',
         '从北部平原到阿苏火山和萨摩半岛，九州的港口长期联系东海沿岸。长崎和鹿儿岛各有自己的海贸历史。'),
        [JAPAN],kyushu_children,photoMember='JPN-3501')
    jp['children']=[kyushu['id'] if k==old else k for k in jp['children']]
    ryukyu=nodes['people:ryukyuan']; ryukyu['children']=[]
    for key,en,cn,intro_en,intro_cn,unit in [
        ('amami','Amami Islands','奄美群岛','The Amami islands lie between southern Kyushu and Okinawa. Island song and weaving traditions connect the archipelago.','奄美群岛位于九州南部与冲绳之间，岛歌和大岛紬织造是当地延续至今的传统。','JPN-3501'),
        ('okinawa','Okinawa Islands','冲绳群岛','Shuri on Okinawa was the seat of the Ryukyu Kingdom. The surrounding islands share maritime routes with the rest of the chain.','冲绳本岛的首里曾是琉球王国的都城，周边诸岛通过航路与群岛各地相连。','JPN-3502'),
        ('miyako','Miyako Islands','宫古群岛','Miyako’s low limestone islands are home to Miyakoan speech and distinct island song traditions.','宫古群岛地势低平，当地的宫古语、歌谣与岛屿祭仪自成一脉。','JPN-3502'),
        ('yaeyama','Yaeyama Islands','八重山群岛','Ishigaki and Iriomote belong to the southern Yaeyama group, where local music, weaving and island languages remain distinctive.','石垣与西表等岛屿组成八重山群岛，当地保存着各具特色的岛屿语言、织造和民谣传统。','JPN-3502')]:
        node=region('culture:ryukyu-'+key,(en,cn),(intro_en,intro_cn),[AMAMI if key=='amami' else ISLANDS],
                    [('admin:'+unit,['islands:'+key])],photoMember=unit)
        ryukyu['children'].append(node['id'])
    # Daitō is administered by Okinawa but geographically distinct from the Ryukyu arc.
    daito=region('culture:japan-daito',('Daitō Islands','大东群岛'),
        ('These isolated Pacific islands east of Okinawa have a settlement history tied to Hachijō and sugar cultivation.',
         '大东群岛位于冲绳以东的太平洋上。八丈岛移民和甘蔗种植塑造了近代岛上的聚落。'),
        [ISLANDS],[('admin:JPN-3502',['islands:daito'])],photoMember='JPN-3502')
    jp['children'].append(daito['id'])
    nodes.pop(old)
    for n in nodes.values():
        if old in n['children']:n['children']=[kyushu['id'] if c==old else c for c in n['children']]

    import json
    directory=ROOT/'tools/relief-atlas/regions'
    international=json.loads(gzip.decompress((directory/'east-asia-admin1.geojson.gz').read_bytes()))['features']
    special=read(directory/'korean-special-cities.geojson')['features']
    guides=read(ROOT/'assets/maps/administrative/manifest.json')['units']
    for feature in [*international,*special]:
        p=feature['properties'];ident=p['id']; country='vnm' if ident.startswith('cod:VN') else 'lao' if ident.startswith('cod:LA') else 'prk'
        title=label(p['name'],p['zh'])
        node=authored('admin:'+ident,'administrative',title,
            label(f'{title["en"]} is a present-day provincial-level division of '+{'prk':'North Korea','vnm':'Vietnam','lao':'Laos'}[country]+'.',
                  p['zh']+'是'+{'vnm':'越南','lao':'老挝','prk':'北韩'}[country]+'的省级行政单元。'),
            [ADM+country,*([p['source']] if 'source' in p else [])],[])
        definition(node,[ident])
        if ident in guides:
            node['administrativeId']=ident
            book=read(ROOT/'assets/maps/administrative/content'/(ident.lower().replace(':','-')+'.json'))['entries'][ident]
            if book.get('description'):node['description']=book['description']
            if book.get('photo'):node['photo']=book['photo']
            if book.get('textSources'):node['sources']=list(dict.fromkeys([*node['sources'],*book['textSources']]))
    def units(codes):
        return [('admin:cod:'+code,['cod:'+code]) for code in codes.split()]

    for slug,en,cn,codes,de,dc in [
        ('pyongan','Pyeongan','平安','KP05 KP06 KP07 KP10 KP11','The Taedong River runs through Pyongyang and the western plains to the Yellow Sea. Pyeongan takes its name from Pyongyang and Anju.','大同江穿过平壤和西部平原流入黄海。平安之名取自平壤与安州。'),
        ('hwanghae','Hwanghae','黄海','KP08 KP09','Hwanghae, also called Haeseo, opens onto the western sea. Its historic name combines Hwangju and Haeju.','黄海亦称海西，西临黄海，旧名取黄州与海州各一字。'),
        ('hamgyong','Hamgyong','咸镜','KP01 KP02 KP03 KP-RASON','Hamgyong follows the northeastern coast and the highlands around Hamhung. Its historic name links Hamhung and Kyongsong.','咸镜沿半岛东北海岸与内陆高地展开，地域名称来自咸兴与镜城。')]:
        n=region('culture:korea-'+slug,(en,cn),(de,dc),[KOREA,ADM+'prk'],units(codes),restrictedMembers=['cod:'+c for c in codes.split()])
        kr['children'].append(n['id'])
    for key,additional in [('culture:KOR:gwandong','KP04'),('culture:KOR:capital','KP-KAESONG')]:
        n=nodes[key]
        if key.endswith('capital'):n['title']=label('Gyeonggi','京畿')
        n['children']+=['admin:cod:'+additional]
        definition(n,[i[6:] for i in n['children']],restrictedMembers=['cod:'+additional])

    for slug,code,root_id,source,rows in [
      ('vietnam','VN','people:vietnamese',VIETNAM,[
        ('north','Northern Vietnam','北部','01 04 08 11 12 14 15 19 20 22 24 25 31 33 37','Hanoi and the Red River delta connect by river and road with the northern mountain communities.','河内、红河三角洲和北部山地通过河流与山口相连，平原村落和山地集市各有传统。'),
        ('central','Central Vietnam','中部','38 40 42 44 46 48 51 52 56 66 68','The coast, the imperial city of Hue and the Central Highlands connect court music, Cham heritage and highland gong traditions.','顺化的宫廷音乐、沿海的占婆遗产和西原的锣乐，见证了中部沿海与高原不同的文化传统。'),
        ('south','Southern Vietnam','南部','75 79 80 82 86 91 92 96','The Mekong delta and the Saigon river shaped a southern landscape of canals, orchards, ports and river markets.','湄公河三角洲与西贡河沿岸的运河、果园、港口和水上市集构成南部的地方景观。')]),
      ('laos','LA','people:lao',LAOS,[
        ('north','Northern Laos','北部','02 03 04 05 06 07 08','Luang Prabang stands at the meeting of the Mekong and Nam Khan. Mountain villages and river ports link northern Laos.','琅勃拉邦坐落在湄公河和南康河交汇处。山地村寨与河港把老挝北部联系在一起。'),
        ('central','Central Laos','中部','01 09 10 11 12 13 18','Vientiane lies on the Mekong. Farther east, the Plain of Jars preserves the megalithic landscapes of Xieng Khouang.','万象临湄公河而建。向东进入川圹高地，石缸平原保存着古代石器遗址。'),
        ('south','Southern Laos','南部','14 15 16 17','Vat Phou and the settlements of Champasak mark a historic Mekong landscape below the Bolaven Plateau.','占巴塞的瓦普寺与湄公河沿岸的古聚落相连，东侧为波罗芬高原。')])]:
        national='VNM' if code=='VN' else 'LAO'
        area=nodes['area:east_asia:'+national]
        intro=label('Hanoi and the Red River delta, the imperial city of Hue, and the Mekong delta anchor three different regional histories.', '北部的河内与红河三角洲、中部的顺化古都、南部的湄公河三角洲，各有自己的地方历史。') if code=='VN' else label('The Mekong connects Luang Prabang, Vientiane and Champasak. Upland villages, river cities and temple complexes mark different parts of this landscape.', '湄公河把琅勃拉邦、万象和占巴塞联系起来，沿途山村、河港和寺院组成各具特色的地域。')
        root=authored(root_id,'people',label(*REGIONAL_NAMES[root_id]),intro,[source,ADM+national.lower()],[])
        for part,en,cn,codes,de,dc in rows:
            child=region('culture:'+slug+'-'+part,(en,cn),(de,dc),[source,ADM+national.lower()],
                         units(' '.join(code+c for c in codes.split())),photoMember=national)
            root['children'].append(child['id'])

    install_routes(graph, definitions, contexts, countries, names, definition, geographic_members, division)
    geography['nodes']=list(definitions.values())


def install_routes(graph, definitions, contexts, countries, names, define, members, division):
    nodes=graph['nodes']; entries=graph['entryPoints']; note=graph['policy']['note']
    # Contexts belonging to several communities remain country maps. Where several
    # named territories form a connected regional tradition, keep the people tier.
    family_names={
        'scandinavian':('Scandinavia','斯堪的纳维亚'), 'baltic':('Baltic lands','波罗的地区'),
        'west-slavic':('West Slavic lands','西斯拉夫地区'), 'south-slavic':('South Slavic lands','南斯拉夫地区'),
        'finnic':('Finnic lands','芬兰语地区'), 'romanian':('Romanian-speaking lands','罗马尼亚语地区'),
        'dutch':('Low Countries','低地地区'), 'greek':('Greece','希腊'), 'portuguese':('Portugal','葡萄牙'),
        'albanian':('Albania','阿尔巴尼亚'), 'hungarian':('Hungary','匈牙利'), 'irish':('Ireland','爱尔兰'),
        'french':('France','法国'), 'english':('England','英格兰'), 'east-slavic':('East Slavic lands','东斯拉夫地区')}
    import runpy
    from atlas_european_regions import TRADITIONS
    introductions=runpy.run_path(str(ROOT/'scripts/cultural-hierarchy-regions.py'))['PEOPLE_INTROS']
    national={}
    # Use the part with cultural membership when an administrative parent is much wider.
    # The city/province itself is still independently accessible in full on the next click.
    footprints={
        'culture:breton':{'FRA:Pays de la Loire':['FR-44']},
        'culture:basque':{'FRA:Nouvelle-Aquitaine':['territory:french-basque']},
        'culture:catalan':{'FRA:Occitanie':['FR-66'],'ITA:Sardegna':['territory:alghero']},
        'culture:occitan':{'ESP:Cataluña':['territory:aran']},
        'culture:alemannic':{'FRA:Grand Est':['FR-67','FR-68']},
    }
    for cid,parts in footprints.items():
        node=nodes[cid]
        piece=[division(c,parts.get(c[6:],[c[6:]])) for c in node['children']]
        define(node,[m for part in piece for m in part['members']],piece,photoMember=node['children'][0][6:])
    for cid,ctx in contexts.items():
        country=cid.removeprefix('culture:regional-').upper()
        parents=[k for k in ctx['parents'] if k[7:] in family_names]
        if country in ('ESB','WSB','GIB','SPM','MCO','LUX','FRO','GGY','JEY'):continue
        if country in ('NOR','SWE'):parents=['people:scandinavian']
        if country=='FIN':parents=['people:finnic']
        if len(parents)!=1 or country in ('RUS','CAN','GBR','SGP','VNM','LAO','PRK','CYP','BEL','CHE','FRA','JEY','GGY'):continue
        key=parents[0]
        if country in ('DNK','ISL','FRO','ALD') and key!='people:scandinavian':continue
        prefix='area:europe_usa:'
        if prefix+country not in nodes:continue
        culture='culture:territory-'+country.lower()
        area=nodes[prefix+country]
        children=[c for c in ctx['children'] if c in nodes]
        if not children:continue
        nodes[culture]={**area,'id':culture,'level':'culture','title':names.get(country,area['title']),
                        'children':children,'parents':[]}
        if key not in nodes:
            nodes[key]={'id':key,'level':'people','title':label(*family_names[key[7:]]),'sources':area['sources'],
                        'description':label(*introductions[key[7:]]) if key[7:] in introductions else area['description'],'geometryNote':note,'children':[],'parents':[]}
        nodes[key]['children'].append(culture)
        national[country]=key
    # These national maps contain several independently mapped regional traditions.
    # An individual unit such as Brittany can also be entered directly from its own area.
    for country,key in [('FRA','french'),('DEU','german'),('ITA','italian'),('GBR','english')]:
        p='people:'+key; area=nodes['area:europe_usa:'+country]
        if p not in nodes:
            nodes[p]={'id':p,'level':'people','sources':area['sources'],'description':area['description'],
                      'geometryNote':note,'parents':[],'children':[]}
        people=nodes[p];people['title']=label('England','英格兰') if country=='GBR' else names[country]
        if key in introductions:people['description']=label(*introductions[key])
        if country!='GBR':national[country]=p
        old=list(people['children'])
        known=[c for c in area['children'] if nodes[c]['level']=='culture']
        # Keep minority and cross-border regions on the country plate too. Only
        # the portion within this country is painted on that particular plate.
        for child in known:
            if child not in old:old.append(child)
        if country=='GBR':old=[]
        source,traditions=TRADITIONS[country]
        for slug,en,cn,de,dc,units in traditions:
            where='culture:'+slug
            children=['admin:'+ident for ident in units]
            nodes[where]={'id':where,'level':'culture','title':label(en,cn),'description':label(de,dc),
                'sources':[source],'parents':[],'children':children,'geometryNote':note,'membershipKind':'administrative-envelope'}
            define(nodes[where],units,photoMember=units[0])
            old.append(where)
        people['children']=list(dict.fromkeys(old))
        # Full national outline plus the real subregions. The baker clips each
        # division against the model, leaving foreign pieces on the culture's own map.
        footprint=[i for _,_,_,_,_,ids in traditions for i in ids] if country=='GBR' else [country]
        define(people,footprint,[division(c) for c in people['children']],photoMember='GBR:Greater London' if country=='GBR' else country)
    for key,n in list(nodes.items()):
        if n['level']!='people':continue
        n['children']=list(dict.fromkeys(n['children']))
        children=n['children']
        if key in definitions:continue
        if len(children)==1 and nodes[children[0]].get('record'):
            culture = nodes[children[0]]
            n['record'] = culture['record']
            n['preview'] = culture.get('preview')
            # A named cultural region on this same plate already exposes its city boundaries.
            if culture.get('membershipKind') == 'administrative-envelope' and culture['title'] == n['title']:
                n['detailTarget'] = culture['id']
            continue
        divisions=[division(c) for c in children]
        settings={}
        if key=='people:korean':
            settings['restrictedMembers']=[i for d in divisions for i in d['members'] if i.startswith('cod:KP')]
            settings['photoMember']='KOR-2497'
        if key=='people:japanese':settings['photoMember']='JPN-1860'
        if key=='people:ryukyuan':settings['photoMember']='JPN-3502'
        define(n,[i for d in divisions for i in d['members']],divisions,**settings)

    # Expose the related Tuvan landscape on Mongolia's physical model.
    mongolia=nodes['people:mongolic']
    if 'culture:tuva' not in mongolia['children']:mongolia['children'].append('culture:tuva')
    m=definitions['people:mongolic']
    m['children']=mongolia['children'][:]
    m['members']=list(dict.fromkeys([*m['members'],*definitions['culture:tuva']['members']]))
    mongolia['related']=[c for c in mongolia.get('related',[]) if c!='culture:tuva']

    for n in nodes.values():n['parents']=[]
    for n in nodes.values():
        for c in n['children']:nodes[c]['parents'].append(n['id'])
    han_ids={k[8:] for k,v in nodes.items() if k.startswith('culture:CHN:') and
             (not any(p.startswith('people:') for p in v['parents']) or k=='culture:CHN:taiwan')}
    by_admin=defaultdict(list)
    for n in nodes.values():
        if n['level']=='culture':
            for c in n['children']:by_admin[c].append(n['id'])
    def culture_root(cid):
        if cid.startswith('culture:CHN:') and cid[8:] in han_ids:return cid
        parents=[p for p in nodes[cid]['parents'] if p.startswith('people:')]
        return next(iter(parents),cid)
    def start_for(key,entry):
        mp,view,ident=key.split(':',2)
        if ident in LANDSCAPES:return LANDSCAPES[ident]
        if ident.startswith('JPN:'):return 'people:japanese'
        if ident.startswith('KOR:') or ident=='PRK':return 'people:korean'
        if ident.startswith('CHN:') and 'culture:'+ident in nodes:return culture_root('culture:'+ident)
        country=countries.get(key) or (ident if len(ident)==3 else None)
        if country in ('JPN','KOR','PRK'):
            if country=='JPN':return 'people:ryukyuan' if ident=='JPN-3502' else 'people:japanese'
            return 'people:korean'
        if country in ('VNM','LAO'):return 'people:vietnamese' if country=='VNM' else 'people:lao'
        if mp=='europe_usa' and ident.startswith('GBR:'):
            if ident=='GBR:Northern Ireland':return 'area:europe_usa:GBR'
            if ident in ('GBR:Eastern','GBR:North Eastern','GBR:South Western','GBR:Highlands and Islands'):return 'people:scots'
            if 'Wales' in ident:return 'people:welsh'
            return 'people:english'
        if country in ('USA','MEX') or ident in ('USA','MEX'):return 'area:europe_usa:'+(country or ident)
        if ident in national:return national[ident]
        direct=by_admin.get('admin:'+ident,[])
        if view=='detail' and direct:
            exact=[c for c in direct if c.startswith('culture:CHN:') and c[8:] in han_ids]
            ethnic=[c for c in direct if any(p.startswith('people:') for p in nodes[c]['parents'])]
            # Province/country reference units are sometimes shared by very
            # distant areas. Prefer a member of the mapped unit's own territory.
            if country in national:
                region=next((c for c in ethnic if c in nodes[national[country]]['children']),None)
                if region:
                    parents=[p for p in nodes[region]['parents'] if p.startswith('people:') and p!=national[country]]
                    return parents[0] if parents and region.startswith(('culture:norman','culture:breton','culture:basque','culture:galician','culture:catalan')) else national[country]
            if exact:return exact[0]
            if ethnic:return culture_root(ethnic[0])
        if country in national:return national[country]
        if ident.startswith('SGP') and 'area:'+mp+':'+ident in nodes:return 'area:'+mp+':'+ident
        local_area='area:'+mp+':'+(country or ident)
        if local_area in nodes:return local_area
        previous=next((r for r in entry['start'] if r in nodes),None)
        if previous:return previous
        raise ValueError('No geographic entry for '+key)

    memo={}
    def cultures(key):
        if key not in memo:
            n=nodes[key]
            memo[key]=({key} if n['level']=='culture' else set()).union(*(cultures(c) for c in n['children']))
        return memo[key]
    for key,entry in entries.items():
        root=start_for(key,entry)
        root=nodes[root].get('detailTarget',root)
        entry.update(start=[root], people=[root] if nodes[root]['level']=='people' else [],
                     skipPeople=nodes[root]['level']!='people',cultures=sorted(cultures(root)))
    surface_roots={
        'east_asia':[('archipelago:japan','people:japanese'),('archipelago:ryukyu','people:ryukyuan'),
                     ('peninsula:korea','people:korean'),('peninsula:korea-north','people:korean')],
        'europe_usa':[(key,key) for key in ('people:english','people:scots','people:welsh','people:breton','people:norman','people:basque','people:sami')]}
    for mp,pairs in surface_roots.items():
        for ident,root in pairs:
            entries[mp+':overview:'+ident]={'start':[root],'people':[root],'skipPeople':False,'cultures':sorted(cultures(root)),'administrative':[]}
    for mp in graph['mapRoots']:
        prefix=mp+':'+('cultural' if mp=='china' else 'overview')+':'
        graph['mapRoots'][mp]=list(dict.fromkeys(e['start'][0] for k,e in entries.items() if k.startswith(prefix)))
