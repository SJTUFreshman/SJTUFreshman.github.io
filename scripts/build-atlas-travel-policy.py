"""Refresh the sourced personal travel markings consumed by all atlas builds.

Run this script before build-world-atlas.py and build-atlas-travel-details.py when
reviewing the policy. The checked-in JSON is the offline input for ordinary builds.
"""
import argparse
import csv
from collections import defaultdict
from datetime import date
from pathlib import Path

from lxml import html
from openpyxl import load_workbook
import requests

from atlas_places import label, SIMPLIFIED
from world_atlas_sources import ROOT, natural_earth, read, write

MFA = 'https://www.mfa.gov.cn/ziliao_674904/2193_674977/200812/t20081221_9284708.shtml'
BHUTAN = 'https://www.mfa.gov.cn/gjhdq_676201/gj_676203/yz_676205/1206_676380/sbgx_676384/'
CBP = 'https://www.help.cbp.gov/s/article/Article-1278'
INDEX = 'https://ocindex.net/downloads/2025/'
HOMICIDE = 'https://data.unodc.org/datareport/hom-victim'
WAR = 'https://warwatch.ch/wp-json/warwatch/v1/open-data'
UCDP = 'https://ucdp.uu.se/downloads/'
INPUTS = {'oc.xlsx':'https://ocindex.net/assets/downloads/global_oc_index.xlsx',
          '2026-07.xlsx':'https://data.unodc.org/sites/dataportal.unodc.org/files/2026-07/data_cts_intentional_homicide.xlsx',
          'ucdp-sept.csv':UCDP+'candidateged/GEDEvent_v26_01_26_09.csv',
          'ucdp-oct.csv':UCDP+'candidateged/GEDEvent_v26_0_10.csv',
          'wwopen':WAR, 'mfa':MFA}
PERSONAL = ('PRK','RUS','LAO','PHL','SYR','UKR','MEX','gaza')
# The natural-earth atlas has distinct records for both parts of Palestine.
ATLAS_CODES = {'PSE':('gaza','west-bank'), 'SSD':('SDS',), 'ESH':('SAH',)}
EN_NAMES = {'Congo, Dem. Rep.':'COD','Congo, Rep.':'COG','Sao Tome and Principe':'STP',
            'St. Lucia':'LCA','St. Vincent and the Grenadines':'VCT','Korea, DPR':'PRK',
            'Korea, Rep.':'KOR','Micronesia (Federated States of)':'FSM'}
ZH_NAMES = {'朝鲜':'PRK','蒙古':'MNG','韩国':'KOR','中非':'CAF','刚果（金）':'COD','刚果（布）':'COG','密克罗尼西亚':'FSM'}
# Each entry concerns the location of a sustained armed division. Overseas
# military participants in a conflict do not inherit the mark at home.
PARTITIONS = [
    (('CYP','CYN','CNM'), 'https://peacekeeping.un.org/en/mission/unficyp'),
    (('MDA',), 'https://warwatch.ch/situations/international-armed-conflict-between-moldova-and-russian-federation/'),
    (('GEO',), 'https://warwatch.ch/situations/international-armed-conflict-between-georgia-and-russian-federation/'),
    (('MAR','SAH'), 'https://warwatch.ch/situations/international-armed-conflict-between-morocco-and-western-sahara/'),
    (('SRB','KOS'), 'https://nato.int/en/what-we-do/operations-and-missions/natos-role-in-kosovo'),
    (('SOM','SOL'), 'https://www.euaa.europa.eu/somalia-security-situation/27-sool-sanaag-cayn-and-north-eastern-state-nes'),
    (('LBY',), 'https://unsmil.unmissions.org/en/unsmil-mandate'),
    (('RUS','UKR'), 'https://warwatch.ch/situations/international-armed-conflict-between-the-russian-federation-and-ukraine/'),
]
TITLES = {
    'PRK':label('North Korea','北韩','北韓'), 'gaza':label('Gaza Strip','加沙地带','加薩走廊'),
    'west-bank':label('West Bank','约旦河西岸','約旦河西岸'), 'VAT':label('Holy See (Vatican City)','圣座（梵蒂冈）','聖座（梵蒂岡）'),
    'CNM':label('UN buffer zone in Cyprus','塞浦路斯联合国缓冲区','賽普勒斯聯合國緩衝區'),
}

def inputs(cache, refresh):
    cache.mkdir(parents=True,exist_ok=True)
    for filename,url in INPUTS.items():
        path=cache/filename
        if refresh or not path.is_file():
            response=requests.get(url,timeout=(15,120))
            response.raise_for_status()
            temporary=path.with_suffix('.tmp')
            temporary.write_bytes(response.content)
            temporary.replace(path)


def homicide_rates(path):
    rates=defaultdict(dict)
    for row in load_workbook(path,read_only=True,data_only=True).worksheets[0].values:
        iso, _, _, _, indicator, dimension, category, sex, age, year, unit, value, _ = row
        if (indicator!='Victims of intentional homicide' or unit!='Rate per 100,000 population'
                or sex!='Total' or age!='Total' or not isinstance(year,int) or year<2023 or not isinstance(value,(int,float))):
            continue
        if (dimension,category) not in (('Total','Total'),('by situational context','Organized criminal groups or gangs')):
            continue
        key='gang' if dimension!='Total' else 'total'
        if year>rates[iso].get(key,(0,0))[0]:rates[iso][key]=(year,value)
    return rates


def recent_internal_fighting(cache):
    # UCDP candidate releases can revise an event from the preceding month.
    events={}
    for name in ('ucdp-sept.csv','ucdp-oct.csv'):
        with (cache/name).open(encoding='utf-8-sig',newline='') as source:
            for row in csv.DictReader(source):
                events[row['id']]=row
    dyads=defaultdict(list)
    for r in events.values():
        day=r['date_end'][:10]
        if (r['type_of_violence']=='1' and r['gwnoa']==r['country_id'] and not r['gwnob']
                and 'Government of ' not in r['side_b']
                and '2026-01-01'<=day<='2026-10-31'):
            dyads[(r['country'],r['dyad_new_id'])].append((day,int(r['best'])))
    local_names={'DR Congo (Zaire)':'COD','Myanmar (Burma)':'MMR','Yemen (North Yemen)':'YEM'}
    for (name,dyad),rows in dyads.items():
        last=max(day for day,_ in rows);deaths=sum(n for _,n in rows)
        if deaths>=25 and last>='2026-08-01':
            yield local_names.get(name,name),{'dyad':dyad,'deaths':deaths,'last':last}


def build(cache,as_of):
    geo=natural_earth('countries.zip')
    by_en={str(r[k]).casefold():r['ADM0_A3'] for k in ('FORMAL_EN','ADMIN','NAME_LONG','NAME_EN','NAME') for r in geo if r.get(k)}
    by_zh={r[k]:r['ADM0_A3'] for k in ('NAME_ZHT','NAME_ZH') for r in geo if r.get(k)}
    by_en.update({k.casefold():v for k,v in EN_NAMES.items()}); by_zh.update(ZH_NAMES)
    names={r['ADM0_A3']:label(r['NAME_EN'],SIMPLIFIED.convert(r['NAME_ZH'] or r['NAME_ZHT']),r['NAME_ZHT']) for r in geo}
    names.update(TITLES)
    marks=defaultdict(dict)
    for code in PERSONAL:marks[code]['personal']={}
    for code in 'PRK IRN IRQ LBY SOM SDN SYR YEM CUB'.split():marks[code]['esta']={'since':'2021-01-12' if code=='CUB' else '2011-03-01'}

    rates=homicide_rates(cache/'2026-07.xlsx')
    wb=load_workbook(cache/'oc.xlsx',read_only=True,data_only=True)
    rows=iter(wb['2025_dataset'].values); headers=next(rows)
    members=set()
    for cells in rows:
        r=dict(zip(headers,cells))
        if not r.get('Country'):continue
        code=by_en[r['Country'].casefold()]
        assert code not in members,code
        members.add(code)
        iso={'SDS':'SSD'}.get(code,code)
        total=rates.get(iso,{}).get('total'); gangs=rates.get(iso,{}).get('gang')
        if gangs and gangs[1]>=3:
            marks[code]['gang']={'year':gangs[0],'rate':round(gangs[1],2)}
        mafia=r['Mafia-style groups']; drug=max(r[key] for key in ('Heroin trade','Cocaine trade','Synthetic drug trade'))
        if total and total[1]>=10 and (mafia>=7 or drug>=8):
            marks[code]['markets']={'year':total[0],'rate':round(total[1],2),'mafia':mafia,'drug':drug}
        elif r['Extortion and protection racketeering']>=7 and (mafia>=8 or (drug>=9 and r['Criminal networks']>=7)):
            marks[code]['coercion']={'mafia':mafia,'extortion':r['Extortion and protection racketeering'],
                                    'drug':drug,'networks':r['Criminal networks']}
    assert len(members)==193, f'Expected the full UN membership in the crime index, got {len(members)}'
    # Territory-level homicide statistics can also qualify when reported separately.
    for iso,r in rates.items():
        gangs=r.get('gang')
        if iso in names and iso not in members and gangs and gangs[1]>=3:
            marks[iso]['gang']={'year':gangs[0],'rate':round(gangs[1],2)}
    relations=set()
    for tr in html.fromstring((cache/'mfa').read_text(encoding='utf-8')).xpath('//tr'):
        cells=tr.xpath('./td')
        if len(cells)<2:continue
        cn=cells[0].text_content().strip()
        if cn=='国名':continue
        relations.add(by_zh[cn])
    if len(relations)<175:raise ValueError('Incomplete diplomatic-relations table')
    for code in (members|{'VAT','PSX'})-relations-{'CHN'}:
        marks[code]['diplomacy']={}

    snapshot=read(cache/'wwopen')
    for situation in snapshot['situations']:
        if situation['status']!='ongoing':continue
        for conflict in situation['conflicts']:
            if not conflict['is_ongoing'] or 'niac' not in conflict['types']:continue
            for country in conflict['location_countries']:
                iso=country['iso3']
                for code in ATLAS_CODES.get(iso,(iso,)):
                    marks[code].setdefault('conflict',{'url':situation['public_url']})
    for name,record in recent_internal_fighting(cache):
        code=name if name in names else by_en[name.casefold()]
        if 'conflict' not in marks[code] and record['last']>marks[code].get('events',{}).get('last',''):
            marks[code]['events']=record
    marks['PNG']['reports']={'url':'https://www.dfat.gov.au/sites/default/files/country-information-report-papua-new-guinea.pdf#page=13',
        'note':label('Australia’s foreign ministry documents violent robberies by raskol gangs, particularly in urban centres.',
            '澳大利亚外交贸易部的国别报告记录了当地帮派在城市地区实施的暴力抢劫。')}
    marks['PER']['reports']={'url':'https://www.gob.pe/institucion/mpfn/noticias/1412258-ministerio-publico-identifica-152-fallecidos-en-menos-de-dos-anos-durante-ataques-contra-el-transporte-publico-en-lima-y-callao',
        'note':label('Peru’s public prosecutor documents repeated deadly attacks on public transport in Lima and Callao in the context of extortion.',
            '秘鲁检察机关记录了利马和卡亚俄公共交通业遭勒索、从业人员反复遇袭身亡的情况。')}
    for codes,link in PARTITIONS:
        for code in codes:marks[code]['division']={'url':link}
    # A national statistic or the presence of a domestic conflict is a review
    # candidate. Only separately established national grounds cover the country.
    review=read(ROOT/'tools/relief-atlas/travel/review.json')
    entries={}
    candidates=set(marks)|{'KAS'}
    reviewed=set(review['withdrawn'])
    for code,reasons in sorted(marks.items()):
        national={k:v for k,v in reasons.items() if k in ('personal','diplomacy','esta')}
        if code in review['nationwide']:
            national={**reasons,'coverage':{'url':review['nationwide'][code]}}
        if national:
            entries[code]={'name':names[code],'reasons':national}
            reviewed.add(code)
    for region in review['regions']:
        owners=set(region['reviewed'])
        reviewed.update(owners)
        if not owners.intersection(candidates):continue
        scope={k:region[k] for k in ('units','territories') if k in region}
        if 'areas' in region:scope['geometry']=list(region['areas'])
        reference={'url':region['url'],'note':label(*region['note'])}
        if region.get('corroboration'):reference['corroboration']=region['corroboration']
        entries[region['id']]={'name':label(*region['title']),'scope':scope,
            'reasons':{region['reason']:reference}}
    for code,rule in review['travelHistoryTerritories'].items():
        entry=entries[code]
        entry['scope']={'territories':rule['territories']}
        entry['reasons']['esta'].update(url=rule['source'],note=label(*rule['note']))
        reviewed.update(rule['territories'])
    if candidates-reviewed:print('Awaiting geographic corroboration:',', '.join(sorted(candidates-reviewed)))
    return {'asOf':as_of,'conflictSnapshot':snapshot['meta']['generated_at'][:10],
            'sources':{'diplomacy':MFA,'bhutan':BHUTAN,'esta':CBP,'gang':HOMICIDE,'markets':INDEX,'conflict':WAR,'events':UCDP},
            'entries':dict(sorted(entries.items()))}


if __name__=='__main__':
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--cache',type=Path,default=ROOT/'.render-work/risk-sources')
    parser.add_argument('--refresh',action='store_true',help='Download current inputs before building')
    parser.add_argument('--as-of',default=date.today().isoformat())
    args=parser.parse_args()
    inputs(args.cache,args.refresh)
    result=build(args.cache,args.as_of)
    write(ROOT/'assets/maps/relief/travel-policy.json',result)
    print(len(result['entries']),'marked atlas destinations')
