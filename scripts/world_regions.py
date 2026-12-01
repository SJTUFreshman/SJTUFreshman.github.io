"""Geographic groupings for new world-map records, alongside the existing cultural atlas."""
from atlas_places import label

BRAZIL = [
    ('north','North Region','北部地区','AC AP AM PA RO RR TO'),
    ('northeast','Northeast Region','东北部地区','AL BA CE MA PB PE PI RN SE'),
    ('central-west','Central-West Region','中西部地区','DF GO MT MS'),
    ('southeast','Southeast Region','东南部地区','ES MG RJ SP'),
    ('south','South Region','南部地区','PR RS SC'),
]
INDIA={'North':('north','北印度'),'South':('south','南印度'),'East':('east','东印度'),'West':('west','西印度'),
       'Central':('central','中印度'),'Northeast':('northeast','印度东北部')}
INDONESIA=[
    ('sumatra','Sumatra','苏门答腊','AC BB BE JA KR LA RI SB SS SU'),
    ('java','Java','爪哇','BT JB JI JK JT YO'),
    ('kalimantan','Kalimantan','加里曼丹','KB KI KS KT KU'),
    ('sulawesi','Sulawesi','苏拉威西','GO SA SG SN SR ST'),
    ('lesser-sunda','Lesser Sunda Islands','小巽他群岛','BA NB NT'),('maluku','Maluku Islands','马鲁古群岛','MA MU'),
    ('papua','Western New Guinea','新几内亚岛西部','PA PB PD PE PS PT')]
SOURCES={'BRA':'https://www.ibge.gov.br/en/geosciences/territorial-organization/regional-division.html',
         'PHL':'https://psa.gov.ph/classification/psgc','IDN':'https://www.indonesia.travel/','IND':'https://knowindia.india.gov.in/',
         'CAN':'https://www.canada.ca/en/intergovernmental-affairs/services/provinces-territories.html',
         'NZL':'https://gazetteer.linz.govt.nz/'}


def group_for(code, props):
    iso=(props.get('iso_3166_2') or '').split('-')[-1]
    region=props.get('region') or ''
    if code in ('BRA','IDN'):
        for slug,en,cn,keys in (BRAZIL if code=='BRA' else INDONESIA):
            if iso in keys.split():return slug,label(en,cn)
    if code=='PHL':
        if 'Visayas' in region:return 'visayas',label('Visayas','米沙鄢群岛')
        if any(k in region for k in ('Mindanao','Zamboanga','Davao','Soccsksargen','SOCCSKSARGEN','Caraga','Dinagat','ARMM')):
            return 'mindanao',label('Mindanao','棉兰老岛群')
        if region:return 'luzon',label('Luzon','吕宋岛群')
    if code=='IND':
        if iso=='LA':region='North'
        if iso=='AR':region='Northeast'
        if region in INDIA:
            slug,cn=INDIA[region];return slug,label(region+' India',cn)
    if code=='CAN' and region in ('Eastern Canada','Western Canada','Northern Canada'):
        return region.split()[0].lower(),label(region,{'Eastern Canada':'加拿大东部','Western Canada':'加拿大西部','Northern Canada':'加拿大北部'}[region])
    if code=='NZL' and region:
        cn={'North Island':'北岛','South Island':'南岛','New Zealand Outlying Islands':'新西兰外岛','Chatham Islands':'查塔姆群岛'}.get(region)
        if cn:return region.lower().replace(' ','-'),label(region,cn)
    return None
