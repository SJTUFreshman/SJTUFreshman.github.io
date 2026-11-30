"""Build the sourced, non-exclusive people/culture/administrative navigation graph.

This is an editorial navigation graph, not an ethnic population boundary dataset.
USA and Mexico deliberately start at culture level. Cultural envelopes use named
current administrative units as navigation anchors; partial affiliation is explicit.
Run after geographic coverage, then build complete-geography --hierarchy if needed.
"""
from pathlib import Path
from collections import defaultdict
import importlib.util, json, re, sys

ROOT=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT/'.render-work/hierarchy-deps'))
from opencc import OpenCC
TRAD=OpenCC('s2t')
OUT=ROOT/'assets/maps/hierarchy'
REGIONS=ROOT/'assets/maps/regions'
_spec=importlib.util.spec_from_file_location('cultural_regions',ROOT/'scripts/cultural-hierarchy-regions.py')
EDITORIAL=importlib.util.module_from_spec(_spec);_spec.loader.exec_module(EDITORIAL)
def read(p):return json.loads(Path(p).read_text(encoding='utf-8'))
def write(p,d):p.parent.mkdir(parents=True,exist_ok=True);p.write_text(json.dumps(d,ensure_ascii=False,separators=(',',':'))+'\n',encoding='utf-8')
def L(en,cn,tw=None):return {'en':en,'zh-CN':cn,'zh-TW':tw or TRAD.convert(cn)}
SOURCES={
 'tibet':'https://texts.mandala.library.virginia.edu/text/cultural-regions-tibet',
 'tibetMaps':'https://treasuryoflives.org/aboutmaps',
 'mongolic':'https://www.slm.uni-hamburg.de/en/inel/projekt/sprachen/kalmueckisch.html',
 'oirat':'https://www.oeaw.ac.at/de/vlach/collections/oirat-kalmyk',
 'tuva':'https://unora.unior.it/handle/11574/203586',
 'bhutan':'https://bhutangcf.gov.bt/wp-content/uploads/2024/10/ESIA_Mangchukha_final.pdf',
 'europe':'https://www.coe.int/en/web/european-charter-regional-or-minority-languages/languages-covered-by-the-charter',
 'diversity':'https://www.unesco.org/en/legal-affairs/unesco-universal-declaration-cultural-diversity',
 'mexico':'https://lugares.inah.gob.mx/en/regiones-culturales',
 'usa':'https://www.loc.gov/research-centers/american-folklife-center/about-this-research-center/',
 'nepal':'https://ntb.gov.np/en/people',
 'sikkim':'https://sikkimtourism.gov.in/Public/ExperienceSikkim/CultureAndTradition',
 'ladakh':'https://ladakh.gov.in/culture-heritage/'
}
NOTE=L('Cultural affiliations overlap. These administrative envelopes locate communities and traditions; they are not exclusive ethnic territories or exact cultural borders.',
 '文化关系可以交错。本图借现行行政单元定位相关社区与传统，范围仅作导览参考，不表示该范围全部居民属于同一民族，也不等同于精确文化边界。',
 '文化關係可以交錯。本圖借現行行政單元定位相關社區與傳統，範圍僅作導覽參考，不表示該範圍全部居民屬於同一民族，也不等同於精確文化邊界。')

def geography_catalog():
    definitions=[
     ('people:tibetan','Tibetan cultural world','藏族文化世界','藏族文化世界',[],
      'Tibetan communities share literary, religious and historical connections while maintaining distinct regional cultures. Bhutan, Sikkim, Ladakh and Himalayan Nepal are linked contexts with their own peoples and identities, not a claim that their entire populations are Tibetan.',
      '藏族社区共享文字、宗教与历史联系，内部仍有前藏、后藏、康、安多等文化差异。不丹、锡金、拉达克与尼泊尔喜马拉雅地区作为相关文化入口保留自身族群与身份，不将其全部人口统称为藏族。', ['tibet','tibetMaps','bhutan']),
     ('culture:tibet-u','Ü · Central Tibetan valleys','前藏','前藏',['540100','540500'],
      'Ü centres on Lhasa and the central Tibetan valleys. Lhasa and Shannan are present-day administrative anchors; their boundaries are not a reconstruction of historical Ü.',
      '前藏以拉萨及藏中河谷为文化中心。这里用拉萨、山南等现行单元定位，行政范围不等同于历史前藏的精确边界。',['tibet','tibetMaps']),
     ('culture:tibet-tsang','Tsang','后藏','後藏',['540200'],
      'Tsang is a distinct historical region associated with Shigatse and the western central valleys. The Shigatse administrative area is a guide to its landscape, not a uniform ethnic area.',
      '后藏是以日喀则及藏中西部河谷为重要中心的历史文化地域。日喀则行政单元用于地理导览，不代表内部文化与人口完全同质。',['tibet','tibetMaps']),
     ('culture:tibet-kham','Kham','康区','康區',['540300','513300','533400','632700','540400'],
      'Kham extends across present-day administrative boundaries in eastern Tibet and neighbouring highlands. Chamdo, Garze and Diqing are major anchors; Yushu and eastern Nyingchi contain transitional or partly associated areas, so their full administrative envelopes are not exact Kham borders.',
      '康区跨越现行行政边界，昌都、甘孜、迪庆是重要地域入口；玉树及林芝东部存在相关或过渡地区。图中这些行政单元的完整范围只是定位框架，不把其全域都认定为康区。',['tibet','tibetMaps']),
     ('culture:tibet-amdo','Amdo','安多','安多',['513200','623000','632200','632300','632500','632600','632800'],
      'Amdo is a northeastern Tibetan cultural region spanning parts of Qinghai, Gansu and northern Sichuan. Present-day prefectures contain Tibetan and other communities; Aba and Haixi are especially broad administrative reference envelopes.',
      '安多位于藏文化世界东北部，跨青海、甘肃和川北的部分地区。现行州域内生活着藏族及其他族群，阿坝、海西等范围较大的行政单元尤其不能直接当成民族或文化的排他边界。',['tibet','tibetMaps']),
     ('culture:tibet-ngari','Ngari · Western Tibet','阿里','阿里',['542500'],
      'Ngari is the western Tibetan highland region, historically connected with Guge and neighbouring Himalayan valleys. Modern Ngari provides the administrative entry point.',
      '阿里是藏地西部高原文化地域，与古格及周边喜马拉雅河谷有长期联系。下一级以现行阿里地区作为行政入口。',['tibet','tibetMaps']),
     ('culture:tibet-changthang','Changthang · Northern pastoral plateau','羌塘与藏北牧地','羌塘與藏北牧地',['540600'],
      'Changthang denotes a high northern pastoral plateau extending beyond one prefecture. Nagqu is an administrative anchor; western Changthang also intersects Ngari and Ladakh.',
      '羌塘是跨越单一行政区的高寒牧业地域。这里以那曲作为行政入口，西部羌塘与阿里、拉达克相接，文化关系允许交错。',['tibet']),
     ('culture:bhutan','Bhutan · Distinct Himalayan traditions','不丹诸文化传统','不丹諸文化傳統',['BTN'],
      'Bhutan has distinct Ngalop, Sharchop, Lhotshampa and other communities. Tibetan cultural connections are particularly important to Ngalop traditions, but do not make all Bhutanese people Tibetan.',
      '不丹包含宁洛、夏却、洛昌及其他社区。藏文化联系对宁洛传统尤为重要，但不能据此把不丹所有族群与地区视作同一藏族文化。',['bhutan']),
     ('culture:sikkim','Sikkim · Lepcha, Bhutia and Nepali traditions','锡金多族群文化','錫金多族群文化',['IND:Sikkim'],
      'Sikkim brings together Lepcha, Bhutia and Nepali cultural traditions. Its Himalayan Buddhist connections coexist with distinct languages, histories and communities.',
      '锡金汇合雷布查、菩提亚和尼泊尔裔等文化传统。喜马拉雅佛教联系与各族群不同的语言、历史和身份并存。',['sikkim']),
     ('culture:ladakh','Ladakh and connected western Himalayan valleys','拉达克与西喜马拉雅河谷','拉達克與西喜馬拉雅河谷',['IND:Ladakh','IND:LahaulSpiti'],
      'Ladakh and neighbouring Spiti have long Tibetan cultural connections alongside Muslim, Buddhist and other local traditions. The guide uses the union territory and Lahaul-Spiti as geographic reference units; it does not equate the entire modern district with the historical Ladakh kingdom.',
      '拉达克与相邻斯皮提有长期藏文化联系，也包含穆斯林、佛教及其他地方传统。导览以拉达克中央直辖区和拉豪尔—斯皮提作地理参考，不把现代完整行政区等同于历史拉达克王国。',['ladakh','tibet']),
     ('culture:nepal-himalaya','Nepal · Himalayan cultural connections','尼泊尔喜马拉雅文化联系','尼泊爾喜馬拉雅文化聯繫',['NPL'],
      'Sherpa and other Himalayan communities have Tibetan cultural connections, while Nepal as a whole is deeply multilingual and multiethnic. The country outline is a contextual locator, not the boundary of Tibetan culture in Nepal.',
      '夏尔巴等喜马拉雅社区与藏文化有联系，尼泊尔整体则是多语言、多族群社会。国家轮廓仅作位置参照，不是尼泊尔境内藏文化分布的边界。',['nepal']),
     ('people:mongolic','Mongolic peoples','蒙古语族诸族群','蒙古語族諸族群',[],
      'Mongolic-speaking communities include Mongols, Buryats and Oirat/Kalmyks across present-day borders. The guide distinguishes these regional identities. Tuva is a related cultural neighbour whose language is Turkic, and is not classified here as a Mongolic people.',
      '蒙古语族诸族群跨越现行国界，包括蒙古人、布里亚特人和卫拉特／卡尔梅克人等，导览保留各自地域身份。图瓦是有深厚联系的文化邻区，其语言属突厥语族，因此不归为蒙古语族。',['mongolic','oirat','tuva']),
     ('culture:mongolia','Mongolian plateau · Mongolia','蒙古高原·蒙古国','蒙古高原·蒙古國',['MNG'],
      'The Mongolian state contains Khalkha, Oirat, Buryat, Kazakh and other communities. Its complete outline is a geographic guide to traditions on the Mongolian plateau, not an ethnic census boundary.',
      '蒙古国境内有喀尔喀、卫拉特、布里亚特、哈萨克及其他社区。完整国家轮廓用于蒙古高原文化导览，不表示所有居民属于同一族群。',['mongolic','oirat']),
     ('culture:inner-mongolia','Inner Mongolian cultural regions','内蒙古诸文化地域','內蒙古諸文化地域',['150100','150200','150300','150400','150500','150600','150700','150800','150900','152200','152500','152900'],
      'Inner Mongolia encompasses varied Mongolian traditions and other communities. Present-day leagues and cities provide access to the landscapes; they are not exclusively Mongolian-populated territories.',
      '内蒙古包含多种蒙古地方传统及其他族群社区。下一级盟、市用于进入当地山川与城市，不能把完整盟市边界理解为蒙古族人口的排他分布。',['mongolic','oirat']),
     ('culture:buryatia','Buryat traditions · Baikal region','布里亚特·贝加尔地域','布里亞特·貝加爾地域',['RU-BU'],
      'Buryats are a Mongolic people with communities around Lake Baikal and across borders. The Republic of Buryatia is an important administrative anchor, not the entire Buryat distribution and not an assertion of a Buryat population majority.',
      '布里亚特是蒙古语族族群，社区分布于贝加尔湖周边并跨越国界。布里亚特共和国是重要行政入口，并不涵盖全部布里亚特社区，也不表示该共和国人口以布里亚特人为多数。',['mongolic']),
     ('culture:kalmykia','Kalmyk–Oirat traditions · Lower Volga','卡尔梅克—卫拉特·伏尔加下游','卡爾梅克—衛拉特·伏爾加下游',['RU-KL'],
      'Kalmyk traditions form part of the Oirat/Mongolic cultural world. Migration to the lower Volga created a distinctive European centre whose connections extend to Oirat communities in Mongolia and Xinjiang.',
      '卡尔梅克传统属于卫拉特及蒙古语族文化世界。迁徙至伏尔加河下游形成了独特的欧洲地域中心，并与蒙古国、新疆等地的卫拉特社区保持历史联系。',['oirat','mongolic']),
     ('culture:tuva','Tuva · Turkic traditions with Mongolic connections','图瓦·突厥传统与蒙古文化联系','圖瓦·突厥傳統與蒙古文化聯繫',['RUS:Tuva'],
      'Tuvans are a Turkic-speaking people with extensive Mongolic linguistic and cultural contacts. Tuva is offered as a related neighbour of the Mongolic world while retaining a separate people-level affiliation.',
      '图瓦人使用突厥语族语言，与蒙古语族有广泛语言及文化交流。图瓦可从蒙古文化世界的相关地域进入，同时保留独立的族群归属。',['tuva'])
    ]
    result=[]
    for ident,en,cn,tw,members,de,dc,src in definitions:
        result.append({'id':ident,'level':ident.split(':')[0],'title':L(en,cn,tw),'members':members,'description':L(de,dc),'sources':[SOURCES[s] for s in src], 'children':[], 'geometryNote':NOTE,'membershipKind':'administrative-envelope'})
    by={x['id']:x for x in result}
    by['people:tibetan']['children']=['culture:tibet-'+x for x in ['u','tsang','kham','amdo','ngari','changthang']]+['culture:bhutan','culture:sikkim','culture:ladakh','culture:nepal-himalaya']
    by['people:mongolic']['children']=['culture:'+x for x in ['mongolia','inner-mongolia','buryatia','kalmykia']]
    for ident in ['people:tibetan','people:mongolic']:
        by[ident]['members']=sorted({m for child in by[ident]['children'] for m in by[child]['members']})
    for slug,en,cn,states,de,dc in EDITORIAL.MEXICO:
        result.append({'id':'culture:mexico-'+slug,'level':'culture','title':L(en,cn),'description':L(de,dc),'members':['MX-'+s for s in states],'children':['MX-'+s for s in states], 'sources':[SOURCES['mexico'],'https://sic.cultura.gob.mx/index.php?table=grupo_etnico'],'geometryNote':NOTE,'membershipKind':'administrative-envelope','skipPeople':True})
    for code,en,cn in EDITORIAL.MEXICAN_STATES:
        result.append({'id':'MX-'+code,'level':'administrative','title':L(en,cn),'description':L(f'{en} is a current federal entity of Mexico. It is an administrative reference, with cultural affiliations that may cross its boundaries.',f'{cn}是墨西哥的现行联邦实体。这里提供行政地域入口，其文化联系可以跨越本行政区边界。'),'members':['MX-'+code],'children':[],'sources':['https://www.inegi.org.mx/app/areasgeograficas/'],'geometryNote':NOTE,'membershipKind':'administrative-envelope'})
    for slug,pen,pcn,en,cn,members,countries,de,dc,sources in EDITORIAL.EUROPE:
        result.append({'id':'culture:'+slug,'level':'culture','title':L(en,cn),'description':L(de,dc),'members':members,'children':[],'sources':sources,'geometryNote':NOTE,'membershipKind':'administrative-envelope'})
    sami_admin=[('FI-10','Lapland','拉普兰',['FI-10']),('NO-56','Finnmark','芬马克',['NO-20']),('NO-55','Troms','特罗姆斯',['NO-19']),('NO-18','Nordland','诺尔兰',['NO-18']),('NO-50','Trøndelag','特伦德拉格',['NO-16','NO-17']),('SE-BD','Norrbotten','北博滕',['SE-BD']),('SE-AC','Västerbotten','西博滕',['SE-AC']),('SE-Z','Jämtland','耶姆特兰',['SE-Z']),('SE-W','Dalarna','达拉纳',['SE-W']),('RU-MUR','Murmansk Oblast','摩尔曼斯克州',['RU-MUR'])]
    for code,en,cn,members in sami_admin:
        result.append({'id':code,'level':'administrative','title':L(en,cn),'description':L(f'{en} provides a current administrative reference for northern landscapes. The boundary dataset is a dated geographic outline; cultural homelands are not identical to its full extent.',f'{cn}提供北方地域的现行行政入口。几何轮廓来自有版本日期的地理资料，完整行政范围并不等同于某一族群故土。'),'members':members,'children':[],'sources':['https://www.naturalearthdata.com/about/terms-of-use/','https://matkailu.samediggi.fi/en/sanasto/sami-also-written-as-sami-saami/'],'geometryNote':NOTE,'membershipKind':'administrative-envelope'})
    next(n for n in result if n['id']=='culture:sami')['children']=[a[0] for a in sami_admin]
    return result

def build():
    atlas=read(ROOT/'assets/maps/relief/atlas.json')['maps']
    registry=read(REGIONS/'manifest.json')['regions']
    administrative=read(ROOT/'assets/maps/administrative/manifest.json')['units']
    entries=read(REGIONS/'content.json')['entries']
    nodes={};entryPoints={};mapRoots={k:[] for k in atlas}
    rows=[];raw={};recordBySource={};docs={};docFiles={};articleFiles={}
    def ref(mapid,view,r):return {'map':mapid,'view':view,'region':{k:r[k] for k in ['id','name','label','visited','country'] if k in r}}
    def getdoc(record):
        if not record:return None
        keys=[record['map']+':'+record['view']+':'+record['region']['id'],record['map']+':'+record['region']['id'],record['region']['id']]
        r=next((registry[k] for k in keys if k in registry),None)
        if not r:return None
        if r['file'] not in docs:docs[r['file']]=read(REGIONS/r['file'])
        docFiles[id(docs[r['file']])]=r['file']
        return docs[r['file']]
    def article_for(d):
        file=docFiles[id(d)];path=REGIONS/'content'/file
        if file not in articleFiles:articleFiles[file]=read(path).get('entries',{}) if path.exists() else {}
        return articleFiles[file].get(d.get('id')) or entries.get(d.get('id')) or entries.get(d.get('source_id')) or {}
    for mapid,m in atlas.items():
        views=[('overview',m['overview']['regions']),('detail',m['regions'])]
        if m.get('cultural'):views.append(('cultural',m['cultural']['regions']))
        views += [(view,i['regions']) for i in m.get('insets',[]) for view in ['overview','detail']]
        for view,regions in views:
            for r in regions:
                key=f'{mapid}:{view}:{r["id"]}';record=ref(mapid,view,r)
                rows.append((key,mapid,view,r,record));raw.setdefault(r['id'],r)
                recordBySource.setdefault(r['id'],record)
                if view=='overview' and ':' not in r['id']:recordBySource[r['id']]=record
    def node(ident,level,title,description,sources,record=None,**kw):
        n=nodes.setdefault(ident,{'id':ident,'level':level,'title':title,'description':description,'sources':sources,'children':[],'parents':[]})
        n.update(title=title,description=description,sources=sources)
        n.update(kw)
        if record:
            n['record']=record;d=getdoc(record)
            if d:
                n['preview']=d.get('image');n['visited']=bool(d.get('visited'))
                article=article_for(d)
                if article.get('photo'):n['photo']=article['photo']
        return n
    def connect(parent,child):
        if child not in nodes[parent]['children']:nodes[parent]['children'].append(child)
        if parent not in nodes[child]['parents']:nodes[child]['parents'].append(parent)
    def admin(ident,record=None):
        nid='admin:'+ident
        if nid in nodes:return nid
        a=read(ROOT/administrative[ident]['file']) if ident in administrative else None
        r=raw.get(ident,{})
        title=entries.get(ident,{}).get('label') or (a or {}).get('title') or r.get('label') or L(r.get('name',ident),r.get('name',ident))
        if ident in EDITORIAL.COUNTRY_NAMES:title=L(title.get('en',r.get('name',ident)),EDITORIAL.COUNTRY_NAMES[ident])
        if ident=='RU-BU':title=L('Republic of Buryatia','布里亚特共和国')
        if ident=='RU-KL':title=L('Republic of Kalmykia','卡尔梅克共和国')
        sources=[SOURCES['diversity']]
        description=L('A present-day administrative reference for local geography. Cultural associations may cover only part of it; administrative boundaries do not define every resident’s identity.', '现行行政单元是进入当地山川、城市与资料的入口。文化联系可能只涉及其部分地区，行政边界不定义每一位居民的族群身份。')
        n=node(nid,'administrative',title,description,sources,record or recordBySource.get(ident))
        if ident.startswith('GBR:'):
            n['unitType']='statistical-reference'
            n['title']=L(title['en']+' · source regional unit',title['zh-CN']+'·来源地域单元')
            n['description']=L('This is a geographic/statistical reference area in the source boundary dataset, not a claim that it is a current local government. Cultural navigation uses its dated outline to locate the landscape; present-day council boundaries can differ.', '这是边界来源资料中的地理／统计地域参照，不声称它是今天的地方政府单元。文化导览借其有版本的轮廓定位景观，现行地方议会边界可能不同。')
            n['sources']=['https://www.naturalearthdata.com/downloads/10m-cultural-vectors/10m-admin-1-states-provinces/']
        if a:n['administrativeId']=ident
        return nid
    peopleRows=[
      ('han','Han communities and connected regional traditions','汉族及相关地域传统'),('mongolic','Mongolic peoples','蒙古语族诸族群'),('tibetan','Tibetan cultural world','藏族文化世界'),('turkic','Turkic-speaking peoples','突厥语族诸族群'),
      ('hmong-mien','Hmong–Mien communities','苗瑶诸族群'),('tai-kadai','Tai–Kadai communities','壮侗语族诸族群'),('yi','Yi and related highland communities','彝族及相关高地社区'),('tungusic','Manchu and other Tungusic communities','满族及其他通古斯族群'),('hui','Hui communities','回族社区'),('taiwan-indigenous','Indigenous peoples of Taiwan','台湾原住民族'),
      ('japanese','Japanese communities','日本族群与地方传统'),('ainu','Ainu people','阿伊努族'),('ryukyuan','Ryukyuan communities','琉球诸社区'),('korean','Korean communities','朝鲜民族'),('vietnamese','Vietnamese and neighbouring communities','越南诸族群'),('lao','Lao and neighbouring communities','老挝诸族群'),('philippine','Peoples of the Philippine islands','菲律宾群岛诸族群'),('singapore','Singapore’s plural communities','新加坡多元族群'),
      ('german','German-speaking communities','德语族群'),('french','French-speaking and regional communities','法语及相关地域族群'),('dutch','Dutch and Frisian communities','荷兰与弗里斯兰族群'),('english','English communities','英格兰族群'),('scots','Scots and Scottish Gaelic communities','苏格兰与盖尔社区'),('welsh','Welsh communities','威尔士族群'),('irish','Irish communities','爱尔兰族群'),('scandinavian','Scandinavian communities','斯堪的纳维亚诸族群'),('sami','Sámi communities','萨米族群'),('finnic','Finnic communities','芬兰语支诸族群'),('baltic','Baltic communities','波罗的诸族群'),('east-slavic','East Slavic communities','东斯拉夫诸族群'),('west-slavic','West Slavic communities','西斯拉夫诸族群'),('south-slavic','South Slavic communities','南斯拉夫诸族群'),('albanian','Albanian communities','阿尔巴尼亚族群'),('greek','Greek communities','希腊族群'),('hungarian','Hungarian communities','匈牙利族群'),('italian','Italian and regional communities','意大利及地方族群'),('iberian','Iberian peoples','伊比利亚诸族群'),('romanian','Romanian-speaking communities','罗马尼亚语族群'),('inuit','Inuit and other northern communities','因纽特及北方诸社区'),('canadian','Canada’s Indigenous and settler communities','加拿大原住民与移民社区'),
      ('arab','Arab-speaking and neighbouring communities','阿拉伯语及相邻族群'),('amazigh','Amazigh communities','阿马齐格族群'),('sahel','Sahelian communities','萨赫勒诸族群'),('levant','Levantine plural communities','黎凡特多元族群'),('caribbean','Caribbean and Atlantic island communities','加勒比与大西洋岛屿社区')]
    for key,en,cn in peopleRows:
        node('people:'+key,'people',L(en,cn),L('This entrance follows communities and cultural connections across political borders. The branches are regional traditions, not a claim that everyone in the shown territory shares one ethnicity.', '这一入口按族群及跨越国界的文化联系组织，下一级展示地域传统；图示区域并不意味着其中全部居民属于同一民族。'),[SOURCES['europe'] if key in [r[0] for r in peopleRows[18:]] else SOURCES['diversity']],geometryNote=NOTE)
        if key in EDITORIAL.PEOPLE_INTROS:nodes['people:'+key]['description']=L(*EDITORIAL.PEOPLE_INTROS[key])
    geo=geography_catalog();geoBy={n['id']:n for n in geo}
    for n in geo:
        if n['level']=='administrative':
            a=admin(n['id'],{'map':'hierarchy','view':'administrative','region':{'id':n['id'],'label':n['title']}})
            nodes[a].update(title=n['title'],description=n['description'],sources=n['sources'])
            continue
        record={'map':'hierarchy','view':n['level'],'region':{'id':n['id'],'label':n['title']}}
        node(n['id'],n['level'],n['title'],n['description'],n['sources'],record,geometryNote=NOTE,membershipKind='administrative-envelope',members=n['members'],skipPeople=n.get('skipPeople',False))
    for n in geo:
        if n['level']=='administrative':continue
        if n['level']=='people':
            for child in n['children']:connect(n['id'],child)
        else:
            members=n['members'] if n['id']!='culture:sami' else ['FI-10','NO-56','NO-55','NO-18','NO-50','SE-BD','SE-AC','SE-Z','SE-W','RU-MUR']
            for ident in members:
                special={'map':'hierarchy','view':'administrative','region':{'id':ident}} if ident in ['RU-BU','RU-KL'] else None
                connect(n['id'],admin(ident,special))
    connect('people:turkic','culture:tuva')
    nodes['people:mongolic']['related']=['culture:tuva']
    nodes['culture:tuva']['related']=['people:mongolic']
    for key in ['bhutan','sikkim','nepal-himalaya']:
        nodes['culture:'+key]['relationship']='related-multiethnic-context'
    culturalForSource=defaultdict(list)
    for key,r in registry.items():
        if not key.startswith('china:cultural:'):continue
        ident=key.split(':',2)[2];d=getdoc({'map':'china','view':'cultural','region':{'id':ident}})
        if ident=='CHN:qingzang':culturalForSource[ident]=nodes['people:tibetan']['children'][:];continue
        if ident=='CHN:mongolian-steppe':culturalForSource[ident]=nodes['people:mongolic']['children'][:];continue
        cid='culture:'+ident;article=entries.get(ident,{})
        desc=article.get('description') or d.get('description') or L('A regional cultural landscape with overlapping historical and linguistic traditions.','由历史、语言与生活方式共同形成的地域文化，允许与相邻传统交错。')
        node(cid,'culture',d['title'],desc,article.get('textSources') or [article.get('source') or SOURCES['diversity']],{'map':'china','view':'cultural','region':{'id':ident}},geometryNote=NOTE,membershipKind='administrative-envelope')
        parents=['han']
        if ident=='CHN:zhuang':parents=['tai-kadai','han']
        elif ident=='CHN:panxi':parents=['yi','han']
        elif ident in ['CHN:qian','CHN:xiangxi']:parents=['hmong-mien','han']
        elif ident in ['CHN:dian-south','CHN:dian-west']:parents=['tai-kadai','yi','han']
        elif ident in ['CHN:dian']:parents=['yi','han']
        elif ident in ['CHN:ningxia','CHN:hehuang']:parents=['hui','han']
        elif ident.startswith('CHN:xinjiang'):parents=['turkic','han']
        elif ident=='CHN:dongbei-mongdong':parents=['han','tungusic']
        elif ident=='CHN:taiwan':parents=['han','taiwan-indigenous']
        for p in parents:connect('people:'+p,cid)
        for u in d['subregions']:connect(cid,admin(u['id']))
        culturalForSource[ident].append(cid)
    # Actual named traditional regions, not prefectures relabelled as cultures.
    for mapid,m in atlas.items():
        if mapid!='east_asia':continue
        for r in m['overview']['regions']:
            if not r['id'].startswith(('JPN:','KOR:')):continue
            ident=r['id'];record=ref(mapid,'overview',r);d=getdoc(record);cid='culture:'+ident
            article=entries.get(d['id'],{})
            node(cid,'culture',d['title'],article.get('description') or L('A traditional regional grouping with distinct local histories and contemporary administrative districts.','具有地方历史传统的地域分组，下一级进入现行行政单元。'),article.get('textSources') or [article.get('source') or SOURCES['diversity']],record,geometryNote=NOTE,membershipKind='administrative-envelope')
            connect('people:'+('japanese' if ident.startswith('JPN:') else 'korean'),cid)
            if ident=='JPN:hokkaido':connect('people:ainu',cid)
            if ident=='JPN:kyushu-okinawa':connect('people:ryukyuan',cid)
            for sub in d['subregions']:connect(cid,admin(sub['id'],sub.get('explore')))
            culturalForSource[ident].append(cid)
    countryPeople={
      'ALB':['albanian'],'ALD':['scandinavian','finnic'],'AND':['iberian'],'AUT':['german'],'BEL':['dutch','french','german'],'BGR':['south-slavic'],'BHS':['caribbean'],'BIH':['south-slavic'],'BLR':['east-slavic'],'BMU':['caribbean'],'CAN':['canadian','french','inuit'],'CHE':['german','french','italian'],'CYN':['turkic'],'CYP':['greek','turkic'],'CZE':['west-slavic'],'DEU':['german'],'DNK':['scandinavian'],'DZA':['arab','amazigh'],'EGY':['arab'],'ESB':['greek'],'ESP':['iberian'],'EST':['finnic'],'FIN':['finnic','scandinavian','sami'],'FRA':['french'],'FRO':['scandinavian'],'GBR':['english','scots','welsh','irish'],'GGY':['english','french'],'GIB':['english','iberian'],'GRC':['greek'],'GRL':['inuit'],'HRV':['south-slavic'],'HUN':['hungarian'],'IMN':['scots'],'IRL':['irish'],'IRQ':['arab','levant'],'ISL':['scandinavian'],'ISR':['levant'],'ITA':['italian'],'JEY':['english','french'],'JOR':['arab','levant'],'KOS':['albanian','south-slavic'],'LBN':['levant','arab'],'LBY':['arab','amazigh'],'LIE':['german'],'LTU':['baltic'],'LUX':['german','french'],'LVA':['baltic'],'MAR':['arab','amazigh'],'MCO':['french'],'MDA':['romanian'],'MKD':['south-slavic'],'MLI':['sahel'],'MLT':['arab','italian'],'MNE':['south-slavic'],'MRT':['arab','sahel'],'NLD':['dutch'],'NOR':['scandinavian','sami'],'POL':['west-slavic'],'PRT':['iberian'],'PSX':['levant','arab'],'ROU':['romanian'],'RUS':['east-slavic','turkic','mongolic'],'SAH':['arab','amazigh'],'SAU':['arab'],'SMR':['italian'],'SPM':['french'],'SRB':['south-slavic'],'SVK':['west-slavic'],'SVN':['south-slavic'],'SWE':['scandinavian','sami'],'SYR':['levant','arab'],'TUN':['arab','amazigh'],'TUR':['turkic'],'UKR':['east-slavic'],'WSB':['greek'],'LAO':['lao'],'PHL':['philippine'],'PRK':['korean'],'VNM':['vietnamese'],'SGP':['singapore']}
    # Multicultural states and geographic crossroads are not invented ethnicities.
    cultureFirst={'USA','MEX','CAN','SGP','PHL','BHS','BMU','ISR','LBN','IRQ','SYR','MLI','MRT'}
    for country,ps in countryPeople.items():
        countryPeople[country]=[] if country in cultureFirst else [p for p in ps if p not in ['canadian','singapore','philippine','caribbean','levant','sahel']]
    countryPeople['RUS']=['east-slavic']
    for country in ['FIN','NOR','SWE']:countryPeople[country]=[p for p in countryPeople[country] if p!='sami']
    countryPeople['MLT']=[]
    cultureFirst.add('MLT')
    # Country outlines are explicitly contextual, not asserted ethnic borders.
    if 'SGP' not in recordBySource:
        singapore=next((rr for k,mp,v,r,rr in rows if r['id'].startswith('SGP')),None)
        if singapore:recordBySource['SGP']=singapore
    for country,ps in countryPeople.items():
        if country not in recordBySource:continue
        record=recordBySource[country];d=getdoc(record);title=entries.get(country,{}).get('label') or d['title'];en=title.get('en',country);cn=EDITORIAL.COUNTRY_NAMES.get(country,title.get('zh-CN',en))
        if country=='SGP':en='Singapore'
        cid='culture:regional-'+country.lower()
        desc=L(f'This is the geographic cultural index for {en}. It gathers available regional and local references within the complete country outline; that outline does not define a cultural region. Named cross-border traditions remain separate entries, and the administrative links below lead to place-specific geography and articles.',f'这里是{cn}的文化资料地理索引，在完整国家轮廓中汇集现有地域与地方资料；这个轮廓不定义文化区。有明确名称的跨境文化传统保留独立入口，下列行政链接用于进入具体地方的山川、城市与文章。')
        node(cid,'culture',L(en+' · Cultural index',cn+'·文化资料索引'),desc,[SOURCES['diversity'],SOURCES['europe']] if record['map']=='europe_usa' else [SOURCES['diversity']],record,geometryNote=NOTE,membershipKind='administrative-envelope',recordRole='context',kind='context-index')
        for p in ps:connect('people:'+p,cid)
        members=[r for k,mp,v,r,rr in rows if mp==record['map'] and v=='detail' and (r.get('country')==country or r['id']==country)]
        for r in members:connect(cid,admin(r['id']))
        if not nodes[cid]['children']:connect(cid,admin(country))
        if country=='SGP':
            n=nodes[cid]
            n['description']=L('Singapore’s urban cultural life connects Chinese, Malay, Indian and other communities through neighbourhoods, multilingual public life and shared food spaces. Hawker culture is a prominent example of this exchange. The five community-development areas below are local geographic references, not separate ethnic territories.', '新加坡城市文化通过街区、多语言生活与共同饮食空间联系华人、马来人、印度人及其他社区，小贩文化是这种交流的重要例子。下列五个社区发展地域是地方地理参照，并非五块不同民族的地域。')
            n['sources']=['https://ich.unesco.org/en/state/singapore-SG']
            n['record']={'map':'hierarchy','view':'culture','region':{'id':cid,'label':n['title']}}
            published=getdoc(n['record'])
            if published:n['preview']=published.get('image')
            geo.append({'id':cid,'level':'culture','title':n['title'],'description':n['description'],'sources':n['sources'],'members':list(dict.fromkeys(r['id'] for r in members)),'children':[],'geometryNote':NOTE,'membershipKind':'administrative-envelope'})
        culturalForSource[country].append(cid)
    culturalForSource['MNG']=['culture:mongolia']
    culturalForSource['RUS']+=['culture:buryatia','culture:kalmykia','culture:tuva']
    culturalForSource['710000']=['culture:CHN:taiwan']
    for slug,pen,pcn,en,cn,members,countries,de,dc,sources in EDITORIAL.EUROPE:
        pid='people:'+slug;cid='culture:'+slug
        node(pid,'people',L(pen,pcn),L(de,dc),sources,geometryNote=NOTE)
        connect(pid,cid)
        for country in countries:culturalForSource[country].append(cid)
        for ident in members:culturalForSource[ident].append(cid)
    european=read(ROOT/'scripts/atlas-europe-cultures.json')
    for p in european['people']:
        node(p['id'],'people',p['title'],p['description'],p['sources'],geometryNote=NOTE)
    for c in european['nodes']:
        cid=c['id'];members=c['members'];anchor=recordBySource[c['recordAnchor']]
        record={'map':'hierarchy','view':'culture','region':{'id':cid,'label':c['title']}} if len(members)>1 else recordBySource[members[0]]
        n=node(cid,'culture',c['title'],c['description'],c['sources'],record,geometryNote=c['geometryNote'],membershipKind='administrative-envelope',members=members)
        if not getdoc(record):
            anchorDoc=getdoc(anchor)
            if anchorDoc:n['preview']=anchorDoc.get('image')
        for p in c['parents']:connect(p,cid)
        for ident in members:connect(cid,admin(ident));culturalForSource[ident].append(cid)
        for country in c['entryCountries']:culturalForSource[country].append(cid)
        if len(members)>1:geo.append({'id':cid,'level':'culture','title':c['title'],'description':c['description'],'sources':c['sources'],'members':members,'children':[],'geometryNote':c['geometryNote'],'membershipKind':'administrative-envelope'})
    # Iberia is a geographic peninsula, not one people. Keep contextual country
    # indexes under the relevant language community, with named branches first.
    iberian=nodes['people:iberian']
    for cid in iberian['children'][:]:
        nodes[cid]['parents'].remove('people:iberian')
        country=cid.removeprefix('culture:regional-').upper()
        pid='people:portuguese' if country=='PRT' else ('people:catalan' if country=='AND' else 'people:castilian')
        connect(pid,cid)
    iberian['children']=[]
    # A country-to-culture selector is intentional for US/Mexico: no people tier.
    usGroups=[('new-england','New England','新英格兰',['Maine','New Hampshire','Vermont','Massachusetts','Rhode Island','Connecticut']),('mid-atlantic','Mid-Atlantic urban traditions','中大西洋城市传统',['New York','New Jersey','Pennsylvania','Delaware','Maryland','District of Columbia']),('appalachia','Appalachian traditions','阿巴拉契亚传统',['West Virginia','Kentucky','Tennessee','Virginia','North Carolina','Pennsylvania','Ohio']),('south','Southern and Gulf traditions','南方与墨西哥湾传统',['Virginia','North Carolina','South Carolina','Georgia','Alabama','Mississippi','Louisiana','Arkansas','Tennessee','Florida']),('great-lakes','Great Lakes and Midwestern traditions','五大湖与中西部传统',['Ohio','Michigan','Indiana','Illinois','Wisconsin','Minnesota','Iowa','Missouri']),('plains','Great Plains traditions','大平原传统',['North Dakota','South Dakota','Nebraska','Kansas','Oklahoma','Montana','Wyoming']),('southwest','Southwestern borderlands','西南边地传统',['Texas','New Mexico','Arizona','Colorado','Utah','Nevada','California']),('pacific','Pacific coast and mountain traditions','太平洋海岸与山地传统',['California','Oregon','Washington','Idaho','Montana','Wyoming','Colorado']),('alaska','Alaska · northern traditions','阿拉斯加北方传统',['Alaska']),('hawaii','Hawaiian and Pacific island traditions','夏威夷与太平洋岛屿传统',['Hawaii'])]
    usMembers=[(r,rr) for k,mp,v,r,rr in rows if v=='detail' and r.get('country')=='USA']
    for slug,en,cn,names in usGroups:
        cid='culture:usa-'+slug;members={r['id']:rr for r,rr in usMembers if r.get('name') in names or ('Hawaii' in names and 'hawaii' in r['id'].lower())}
        if slug=='alaska':
            members={'US-AK':{'map':'hierarchy','view':'administrative','region':{'id':'US-AK','label':L('Alaska','阿拉斯加')}}}
            aid=admin('US-AK',members['US-AK']);nodes[aid]['title']=L('Alaska','阿拉斯加')
            geo.append({'id':'US-AK','level':'administrative','title':nodes[aid]['title'],'description':nodes[aid]['description'],'sources':['https://www.census.gov/geographies/mapping-files/time-series/geo/carto-boundary-file.html'],'members':['US-AK'],'children':[],'geometryNote':NOTE,'membershipKind':'administrative-envelope'})
        if not members:continue
        record=recordBySource['USA'];n=node(cid,'culture',L(en,cn),L('An overlapping regional lens on vernacular music, foodways, storytelling, migration and Indigenous traditions. It is neither a census region nor an ethnic boundary. State memberships are geographic reference envelopes, and may be shared with neighbouring cultural regions.', '从地方音乐、饮食、口述传统、迁徙与原住民文化理解这一地域。这里的分组不是人口普查区，也不是民族边界；州域是地理参考，可以与相邻文化区重复归属。'),[SOURCES['usa']],record,geometryNote=NOTE,membershipKind='administrative-envelope',recordRole='context',skipPeople=True)
        n['description']=L(*EDITORIAL.US_INTROS[slug])
        for ident,rr in members.items():connect(cid,admin(ident,rr));culturalForSource[ident].append(cid)
        culturalForSource['USA'].append(cid)
        n['record']={'map':'hierarchy','view':'culture','region':{'id':cid,'label':n['title']}}
        n.pop('recordRole',None)
        published=getdoc(n['record'])
        if published:n['preview']=published.get('image')
        geo.append({'id':cid,'level':'culture','title':n['title'],'description':n['description'],'sources':n['sources'],'members':list(members),'children':[],'geometryNote':NOTE,'membershipKind':'administrative-envelope','skipPeople':True})
    for slug,en,cn,members,de,dc in EDITORIAL.MEXICO:
        cid='culture:mexico-'+slug
        culturalForSource['MEX'].append(cid)
    # Explicit administrative-to-cultural reverse membership supplies all views.
    adminCultures=defaultdict(list)
    for cid,n in nodes.items():
        if n['level']=='culture':
            for ch in n['children']:
                if nodes[ch]['level']=='administrative':adminCultures[ch.removeprefix('admin:')].append(cid)
    def people_for(cultures):return sorted({p for cid in cultures for p in nodes[cid]['parents'] if nodes[p]['level']=='people'})
    for key,mp,view,r,record in rows:
        ident=r['id'];cs=list(culturalForSource.get(ident) or adminCultures.get(ident) or [])
        if not cs and r.get('country'):cs=culturalForSource.get(r['country'],[])[:]
        if not cs and re.fullmatch(r'\d{6}',ident):
            # Provincial entries open cultures associated with their city members.
            cs=sorted({c for aid,v in adminCultures.items() if re.fullmatch(r'\d{6}',aid) and aid[:2]==ident[:2] for c in v})
        if not cs and ident.startswith('CHN:'):raise ValueError('Unassigned Chinese cultural region '+ident)
        if not cs:
            # Inset city units can use their parent country's existing cultural node.
            country=r.get('country') or ('SGP' if ident.startswith('SGP') else None)
            if country:cs=culturalForSource.get(country,[])[:]
        if not cs:raise ValueError('Unassigned map region '+key+' '+str(r))
        skip=ident in cultureFirst or r.get('country') in cultureFirst or ident.startswith('SGP')
        ps=[] if skip else people_for(cs)
        start=cs if skip or not ps else ps
        entryPoints[key]={'people':ps,'cultures':sorted(set(cs)),'administrative':[('admin:'+ident)] if 'admin:'+ident in nodes else [],'skipPeople':skip,'start':sorted(set(start))}
        for nid in start:
            if nid not in mapRoots[mp]:mapRoots[mp].append(nid)
    # Remove unused people headings, keep graph fully traversable.
    for ident in [k for k,n in nodes.items() if n['level']=='people' and not n['children']]:del nodes[ident]
    # A newly published union owns its own scene/photo. Never retain the USA
    # country image as the photo of every US region from the pre-bake pass.
    for n in nodes.values():
        d=getdoc(n.get('record'))
        if d:
            n['preview']=d.get('image');n['visited']=bool(d.get('visited'))
            article=article_for(d)
            if article.get('photo'):n['photo']=article['photo']
    visit_cache={}
    def visited(ident):
        if ident not in visit_cache:
            n=nodes[ident];visit_cache[ident]=any(visited(c) for c in n['children']) if n['children'] else bool(n.get('visited'))
        return visit_cache[ident]
    for ident,n in nodes.items():n['visited']=visited(ident)
    primaryPeople={
      'hmong-mien':'https://glottolog.org/resource/reference/id/120591',
      'taiwan-indigenous':'https://www.cip.gov.tw/en/menu/data-list/87257EF55B9F062E/index.html?cumid=87257EF55B9F062E',
      'ainu':'https://ainu-upopoy.go.jp/en/about/',
      'albanian':'https://ich.unesco.org/en/lists?RL=00155',
      'inuit':'https://www.arcticcouncil.org/about/permanent-participants/icc/',
      'amazigh':'https://tal.ircam.ma/talam/index.php',
      'german':'https://ich.unesco.org/en/state/germany-DE',
      'french':'https://ich.unesco.org/en/state/france-FR?info=elements-on-the-lists',
      'turkic':SOURCES['tuva']}
    def landscape_photo(n):
        candidates=[nodes[c] for c in n['children'] if nodes[c].get('photo')]
        for child in candidates:
            p=child['photo']
            if p.get('src') and 'landsat' not in str(p).lower():return p,child
        for ch in n['children']:
            for grand in nodes[ch]['children']:
                child=nodes[grand];p=child.get('photo')
                if p and p.get('src') and 'landsat' not in str(p).lower():return p,child
        return None
    for n in nodes.values():
        if n['level']=='people':
            key=n['id'].removeprefix('people:')
            if key in primaryPeople:n['sources']=list(dict.fromkeys([primaryPeople[key],*n['sources']]))
            regional_sources=[s for c in n['children'] for s in nodes[c].get('sources',[]) if s not in [SOURCES['diversity'],SOURCES['europe']]]
            n['sources']=list(dict.fromkeys([*n['sources'],*regional_sources[:4]]))
            choice=landscape_photo(n)
            if choice:
                p,child=choice;n['photo']=p;n['preview']=p['src'];n['previewKind']='photo';n['previewCredit']=p.get('credit','');n['previewSource']=p.get('source','');n['previewLicenseUrl']=p.get('licenseUrl','');n['previewCaption']=L('Landscape reference · '+child['title']['en'],'地域景观参照·'+child['title']['zh-CN'])
    for n in nodes.values():
        if n.get('sources'):n['sources']=list(dict.fromkeys(s for s in n['sources'] if isinstance(s,str) and s.startswith('https://')))
        n['description']={**n['description'],'zh-TW':n['description'].get('zh-TW') or TRAD.convert(n['description']['zh-CN'])}
    write(OUT/'manifest.json',{'version':'20261130-cultural-hierarchy-v1','policy':{'exclusive':False,'skipPeopleCountries':sorted(cultureFirst),'note':NOTE},'sources':SOURCES,'nodes':nodes,'entryPoints':entryPoints,'mapRoots':mapRoots})
    write(ROOT/'scripts/atlas-hierarchy-geography.json',{'version':'20261130','nodes':geo})
    print(f'Hierarchy: {len(nodes)} nodes, {len(entryPoints)} entry points, '+', '.join(f'{level}={sum(n["level"]==level for n in nodes.values())}' for level in ['people','culture','administrative']))

if __name__=='__main__':build()
