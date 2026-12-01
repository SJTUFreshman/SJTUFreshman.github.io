"""Place names and geographic drill-downs shared by the three footprint maps."""
import json
from pathlib import Path

from opencc import OpenCC

ROOT = Path(__file__).resolve().parents[1]
TRADITIONAL = OpenCC('s2t')
SIMPLIFIED = OpenCC('t2s')


def label(english, chinese, traditional=None):
    return {'en': english, 'zh-CN': chinese, 'zh-TW': traditional or TRADITIONAL.convert(chinese)}


def read(path):
    return json.loads(path.read_text(encoding='utf-8'))


REGIONAL_NAMES = {
    'people:tibetan': ('Tibet', '西藏'), 'people:mongolic': ('Mongolia', '蒙古'),
    'people:japanese': ('Japan', '日本'), 'people:ryukyuan': ('Ryukyu', '琉球'),
    'people:korean': ('Korea', '韩国'), 'people:ainu': ('Ainu Mosir', '阿伊努莫希里'),
    'people:vietnamese': ('Vietnam', '越南'), 'people:lao': ('Laos', '老挝', '寮國'),
    'people:german': ('German-speaking Europe', '德语区'), 'people:scots': ('Scotland', '苏格兰'),
    'people:welsh': ('Wales', '威尔士'), 'people:sami': ('Sápmi', '萨米地区'),
    'people:italian': ('Italy', '意大利', '義大利'), 'people:basque': ('Basque Country', '巴斯克'),
    'people:catalan': ('Catalan lands', '加泰罗尼亚语区'), 'people:breton': ('Brittany', '布列塔尼'),
    'people:norman': ('Normandy', '诺曼底'), 'people:occitan': ('Occitania', '奥克西塔尼亚'),
    'people:castilian': ('Castile', '卡斯蒂利亚'), 'people:andalusian': ('Andalusia', '安达卢西亚'),
    'people:galician': ('Galicia', '加利西亚'), 'people:turkic': ('Turkic regions', '突厥语地区'),
    'people:hmong-mien': ('Hmong–Mien regions', '苗瑶地区'), 'people:tai-kadai': ('Kra–Dai regions', '壮侗地区'),
    'people:yi': ('Yi highlands', '彝地'), 'people:tungusic': ('Manchuria', '满洲'),
    'people:hui': ('Hui regions', '回族地区'), 'people:taiwan-indigenous': ('Indigenous Taiwan', '台湾原住民族地区'),
    'culture:tibet-u': ('Ü', '前藏'), 'culture:tibet-ngari': ('Ngari', '阿里'),
    'culture:tibet-changthang': ('Changthang', '羌塘'), 'culture:bhutan': ('Bhutan', '不丹'),
    'culture:sikkim': ('Sikkim', '锡金'), 'culture:ladakh': ('Ladakh and Spiti', '拉达克与斯皮提'),
    'culture:nepal-himalaya': ('Nepal Himalaya', '尼泊尔喜马拉雅地区'),
    'culture:mongolia': ('Mongolia', '蒙古国'), 'culture:inner-mongolia': ('Inner Mongolia', '内蒙古'),
    'culture:buryatia': ('Buryatia', '布里亚特'), 'culture:kalmykia': ('Kalmykia', '卡尔梅克'),
    'culture:tuva': ('Tuva', '图瓦'),
}

SINGAPORE = {
    'SGP-4871': ('Central Singapore', '新加坡中区'),
    'SGP-4872': ('South West', '西南区'), 'SGP-4873': ('North West', '西北区'),
    'SGP-4874': ('North East', '东北区'), 'SGP-4875': ('South East', '东南区'),
}
LANDSCAPES = {
    'CHN:qingzang': 'people:tibetan', 'CHN:mongolian-steppe': 'people:mongolic', 'MNG': 'people:mongolic',
    'peninsula:korea': 'people:korean', 'peninsula:korea-north': 'people:korean',
    'archipelago:japan': 'people:japanese', 'archipelago:ryukyu': 'people:ryukyuan',
}


def place_names(atlas):
    """Prefer the trilingual article. Source vectors often repeat English in all three fields."""
    articles = read(ROOT/'assets/maps/regions/content.json')['entries']
    registry = read(ROOT/'assets/maps/regions/manifest.json')['regions']
    names = {}
    for map_id, data in atlas.items():
        layers = [(v, data.get(v, {})) for v in ('overview', 'cultural')]
        layers.append(('detail', data))
        layers.extend(('detail', inset) for inset in data.get('insets', []))
        for view, layer in layers:
            for item in layer.get('regions', []):
                ident = item['id']
                record = registry.get(f'{map_id}:{view}:{ident}', {})
                candidates = [articles.get(ident, {}).get('label'), record.get('title'), item.get('label'), names.get(ident)]
                translated = next((x for x in candidates if isinstance(x, dict) and any('\u3400' <= c <= '\u9fff' for c in x.get('zh-CN',''))), None)
                if translated:
                    cn = SIMPLIFIED.convert(translated['zh-CN'])
                    names[ident] = label(translated['en'], cn, TRADITIONAL.convert(translated.get('zh-TW') or cn))
    # Full English and Chinese country endonyms are shared with the hierarchy.
    import runpy
    countries = runpy.run_path(str(ROOT/'scripts/cultural-hierarchy-regions.py'))['COUNTRY_NAMES']
    for ident, cn in countries.items():
        if ident not in names:
            article = articles.get(ident, {}).get('label', {})
            item = next((r for mp in atlas.values() for r in mp['overview']['regions'] if r['id']==ident), {})
            if item: names[ident] = label(article.get('en') or item.get('name') or ident, cn)
    names.update({k:label(*v) for k,v in SINGAPORE.items()})
    names.update({k:label(*REGIONAL_NAMES[v]) for k,v in LANDSCAPES.items()})
    names['PRK'] = label('North Korea','北韩','北韓')
    names['GBR:East'] = label('East of England','英格兰东部')
    names['GBR:Eastern'] = label('Eastern Scotland','苏格兰东部')
    return names
