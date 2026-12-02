"""Independent acceptance checks for the atlas's people/culture/admin graph.

Validate against the displayed atlas rather than merely counting catalog nodes.
Multiple parents are intentional: the visited city and its current administrative
outline must not be duplicated or assigned exclusively to one cultural identity.
"""
from __future__ import annotations

import json
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
LANGUAGES = ('en', 'zh-CN', 'zh-TW')


def read(relative):
    return json.loads((ROOT / relative).read_text(encoding='utf-8'))


def check(condition, message):
    if not condition:
        raise AssertionError(message)


def source_url(source):
    return source if isinstance(source, str) else source.get('url', '')


def main():
    hierarchy = read('assets/maps/hierarchy/manifest.json')
    atlas = read('assets/maps/relief/atlas.json')['maps']
    records = read('assets/maps/regions/manifest.json')['regions']
    admin = read('assets/maps/administrative/manifest.json')['units']
    nodes = hierarchy['nodes']
    entries = hierarchy['entryPoints']
    check(nodes and entries, 'The hierarchy must publish nodes and entry points')
    check('people:han' not in nodes, 'Han regions must open directly at the named cultural area')
    inverse = {node_id: set() for node_id in nodes}
    for node_id, node in nodes.items():
        check(node['level'] in ('area', 'people', 'culture', 'administrative'), f'{node_id}: explicit navigation level')
        for field in ('title', 'description'):
            check(all(isinstance(node.get(field, {}).get(lang), str) and node[field][lang].strip()
                      for lang in LANGUAGES), f'{node_id}: trilingual {field}')
            check(all('\ufffd' not in node[field][lang] for lang in LANGUAGES), f'{node_id}: {field} must not contain broken replacement characters')
        check(bool(node.get('sources')) and all(source_url(s).startswith('https://') for s in node['sources']),
              f'{node_id}: attributable sources')
        children = node.get('children', [])
        check(len(children) == len(set(children)), f'{node_id}: unique children')
        if target := node.get('detailTarget'):
            check(node['level'] == 'people' and children == [target], f'{node_id}: detail target must be the only culture')
            culture = nodes[target]
            check(culture['level'] == 'culture' and culture['title'] == node['title'] and culture['record'] == node['record'],
                  f'{node_id}: the shared detail page must represent the same named landscape')
        for child_id in children:
            check(child_id in nodes, f'{node_id}: missing child {child_id}')
            inverse[child_id].add(node_id)
            child = nodes[child_id]
            check(child['level'] != 'people', f'{node_id}: navigation must not return downward to a people node')
            if node['level'] == 'people':
                check(child['level'] == 'culture', f'{node_id}: people must lead through culture before administration')
            if node['level'] == 'area' and any(nodes[c]['level'] == 'culture' for c in children):
                check(child['level'] in ('culture','administrative'), f'{node_id}: whole area must lead to local cultures or remaining places')
            if node['level'] == 'administrative':
                check(child['level'] == 'administrative', f'{node_id}: administration cannot become an ethnic classification')
        if node.get('worldKey'):
            code,unit=node['worldKey'].split('/')
            book=read(f'assets/maps/world-atlas/countries/{code}.json')
            check(bool(book['units'][unit]['whole']['outline'] and book['units'][unit]['urban']['outline']),f'{node_id}: full city-state detail')
        elif node['level'] != 'administrative':
            check(children, f'{node_id}: navigable cultural branches must not end in an empty page')
        if node.get('administrativeId'):
            check(node['administrativeId'] in admin, f'{node_id}: missing whole-area/urban administrative guide')
        record = node.get('record')
        if record:
            map_id = record['map'].replace('east-asia', 'east_asia').replace('euro-usa', 'europe_usa')
            region_id = record['region']['id']
            keys = (f'{map_id}:{record["view"]}:{region_id}', f'{map_id}:{region_id}', region_id)
            check(any(k in records for k in keys), f'{node_id}: unresolved regional record {keys[0]}')
            published = next(records[key] for key in keys if key in records)
            filename = published if isinstance(published, str) else published.get('file')
            if filename:
                check((ROOT / 'assets/maps/regions' / filename).is_file(), f'{node_id}: regional geometry file is published')
                check((ROOT / 'assets/maps/regions/content' / filename).is_file(), f'{node_id}: on-demand article shard is published')
        else:
            check(node.get('administrativeId') or node.get('worldKey') or node['level'] == 'people', f'{node_id}: a geographic guide needs a published record')
        if node.get('membershipKind') == 'administrative-envelope':
            check(all(node.get('geometryNote', {}).get(lang, '').strip() for lang in LANGUAGES),
                  f'{node_id}: administrative envelopes need an explicit precision/partial-membership note')

    for node_id, node in nodes.items():
        check(set(node.get('parents', [])) == inverse[node_id], f'{node_id}: reverse parent links must preserve every affiliation')

    memo, visiting = {}, set()

    def descendants(node_id):
        check(node_id not in visiting, f'Cultural navigation cycle at {node_id}')
        if node_id in memo:
            return memo[node_id]
        visiting.add(node_id)
        result = {node_id}
        for child in nodes[node_id].get('children', []):
            result.update(descendants(child))
        visiting.remove(node_id)
        memo[node_id] = result
        return result

    for node_id, node in nodes.items():
        reachable = descendants(node_id)
        if node['level'] != 'administrative':
            check(any(nodes[n]['level'] == 'administrative' or nodes[n].get('worldKey') for n in reachable), f'{node_id}: culture must reach actual administrative units')

    required, america = set(), set()
    for map_id, map_data in atlas.items():
        views = [('detail', map_data.get('regions', [])), ('overview', map_data.get('overview', {}).get('regions', []))]
        if map_data.get('cultural'):
            views.append(('cultural', map_data['cultural'].get('regions', [])))
        views.extend((view, inset.get('regions', [])) for inset in map_data.get('insets', []) for view in ('overview', 'detail'))
        for view, regions in views:
            for region in regions:
                key = f'{map_id}:{view}:{region["id"]}'
                required.add(key)
                country = region.get('country') or region.get('country_code') or region.get('iso_a3')
                if country in ('USA', 'MEX') or region['id'] in ('USA', 'MEX') or str(region['id']).startswith(('USA:', 'MEX:')):
                    america.add(key)

    check(required <= set(entries), 'Displayed areas without a hierarchy entry: ' + ', '.join(sorted(required - set(entries))[:20]))
    for key in required:
        entry = entries[key]
        for bucket, level in [('people', 'people'), ('cultures', 'culture'), ('administrative', 'administrative')]:
            check(all(node_id in nodes and nodes[node_id]['level'] == level for node_id in entry.get(bucket, [])),
                  f'{key}: invalid {bucket} links')
        starts = entry.get('start', [])
        check(starts and all(node_id in nodes for node_id in starts), f'{key}: clickable start node')
        check(entry.get('cultures') or any(nodes[start]['level']=='area' for start in starts), f'{key}: region must open its whole area')
        for start in starts:
            check(nodes[start]['level'] != 'administrative', f'{key}: region entry must not skip its whole-area route')
        if entry.get('skipPeople'):
            check(not entry.get('people') and all(nodes[start]['level'] in ('area','culture') for start in starts),
                  f'{key}: culture-first navigation must not insert an ethnicity step')
        for culture in entry['cultures']:
            check(any(culture in descendants(start) for start in starts), f'{key}: assigned culture is unreachable from the entry')
        if key in america:
            check(entry.get('skipPeople') is True and not entry.get('people'), f'{key}: USA/Mexico explicitly omit the ethnicity level')

    check(america, 'Acceptance audit must locate the USA and Mexico in source map data')
    for map_id in ('china', 'east_asia', 'europe_usa'):
        roots = hierarchy.get('mapRoots', {}).get(map_id, [])
        check(roots and all(node_id in nodes for node_id in roots), f'{map_id}: valid map-level roots')

    for node_id in ('people:tibetan', 'culture:tibet-u', 'culture:tibet-tsang', 'culture:tibet-kham',
                    'culture:tibet-amdo', 'culture:tibet-ngari', 'culture:bhutan', 'culture:sikkim',
                    'culture:ladakh', 'culture:nepal-himalaya', 'people:mongolic', 'culture:buryatia',
                    'culture:kalmykia', 'culture:tuva', 'people:turkic'):
        check(node_id in nodes, f'Requested cross-border branch missing: {node_id}')
    tibetan = descendants('people:tibetan')
    for name in ('u', 'tsang', 'kham', 'amdo', 'ngari'):
        check('culture:tibet-' + name in tibetan, f'Tibetan branch {name} is reachable')
    for key in ('china:cultural:CHN:qingzang', 'east_asia:overview:CHN:qingzang'):
        check(entries[key]['start'] == ['people:tibetan'], f'{key}: Tibetan people are the top-level entrance')
        check(all('culture:tibet-kham' in descendants(start) for start in entries[key]['start']), f'{key}: Tibetan whole area exposes its internal regions')
    for key in ('china:cultural:CHN:mongolian-steppe', 'east_asia:overview:CHN:mongolian-steppe', 'east_asia:overview:MNG'):
        check(entries[key]['start'] == ['people:mongolic'], f'{key}: Mongolic peoples are the top-level entrance')
    guandong = 'culture:CHN:dongbei-mongdong'
    guandong_name = {'en': 'Guandong', 'zh-CN': '关东', 'zh-TW': '關東'}
    check(all(nodes[key]['title'] == guandong_name for key in (guandong, 'people:tungusic')),
          'Guandong must have the same localized name at both entrances')
    for key in ('china:cultural:CHN:dongbei-mongdong', 'east_asia:overview:CHN:dongbei-mongdong'):
        check(entries[key]['start'] == [guandong], f'{key}: Guandong opens its city divisions immediately')
    check(nodes['people:tungusic']['detailTarget'] == guandong, 'Legacy Guandong links open the same city map')
    qilu = entries['china:cultural:CHN:qilu']
    check(qilu['start'] == ['culture:CHN:qilu'] and not qilu['people'], 'Qilu is itself the cultural entrance')
    check(set(nodes[qilu['start'][0]]['children']) == {'admin:'+i for i in ('370100','370300','370800','370900','371500')},
          'Qilu opens its five cities directly, including Jining')
    for key, cn in [('people:tibetan','西藏'),('people:mongolic','蒙古'),('people:japanese','日本'),('people:ryukyuan','琉球'),('people:korean','韩国')]:
        check(nodes[key]['title']['zh-CN']==cn,f'{key}: ordinary place title')
    for id in ('PRK','KOR:gwandong','peninsula:korea','peninsula:korea-north'):
        check(entries['east_asia:overview:'+id]['start']==['people:korean'],'Both halves open Korea')
    for root, count, prefix in [('people:vietnamese',34,'admin:cod:VN'),('people:lao',18,'admin:cod:LA'),('people:korean',13,'admin:cod:KP')]:
        check(len([key for key in descendants(root) if key.startswith(prefix)])==count, f'{root}: complete provincial-level membership')
    check('culture:japan-kyushu' not in descendants('people:ryukyuan'), 'Ryukyu excludes mainland Kyushu')
    for mp in atlas:
        hits=read('assets/maps/relief/'+mp+'-hits.json')
        labels=read('assets/maps/relief/atlas-preview.json')['placeNames']
        for item in [*sum(hits['views'].values(),[]),*(r for inset in hits['insets'] for r in inset['regions'])]:
            name=labels[item['id']]
            check(all(any('\u3400'<=c<='\u9fff' for c in name[lang]) for lang in ('zh-CN','zh-TW')), f'{mp}: Chinese hover name for '+item['id'])
            check(bool(name['en']),f'{mp}: English hover name for '+item['id'])
    check(all(len(entry['start'])==1 for entry in entries.values()), 'Every map hit opens one geographic landscape')
    check('culture:buryatia' in descendants(entries['east_asia:overview:MNG']['start'][0]),
          'The East Asia Mongolia whole area reaches the cross-border Buryat region')
    kham_admin = {nodes[n].get('administrativeId') for n in descendants('culture:tibet-kham')}
    check({'540300', '513300', '533400'} <= kham_admin, 'Kham must include Chamdo, Garze and Diqing current administrative guides')
    for node_id in ('culture:buryatia', 'culture:kalmykia'):
        check(node_id in descendants('people:mongolic'), f'{node_id}: Mongolic family includes cross-border branches')
    check('culture:tuva' in descendants('people:mongolic'), 'Tuva is geographically included in the Mongolian landscape')
    check(nodes['people:turkic']['title']['zh-CN']=='新疆' and 'culture:tuva' not in descendants('people:turkic'),
          'Xinjiang contains its own subdivisions, with Tuva accessible through Mongolia')
    mexico_cultures = ['culture:mexico-' + name for name in ('north', 'central', 'gulf', 'oaxaca', 'west', 'southeast')]
    mexico_states = {node_id for node_id in nodes if node_id.startswith('admin:MX-')}
    check(len(mexico_states) == 32, 'Mexico has all 32 federal administrative units, not one reused national leaf')
    reachable_mexico = set().union(*(descendants(culture) for culture in mexico_cultures))
    check(mexico_states <= reachable_mexico, 'Every Mexican federal unit is reachable from a cultural region')
    check(len({nodes[culture]['description']['en'] for culture in mexico_cultures}) == len(mexico_cultures),
          'Mexican regions have their own cultural introductions')
    for culture, required_prefixes in [('culture:basque', ('admin:ESP:', 'admin:FRA:')),
                                        ('culture:catalan', ('admin:ESP:', 'admin:FRA:', 'admin:AND', 'admin:ITA:'))]:
        related = descendants(culture)
        check(all(any(item.startswith(prefix) for item in related) for prefix in required_prefixes),
              f'{culture}: cross-border administrative references remain reachable')
    european_spec = read('scripts/atlas-europe-cultures.json')
    for expected in european_spec['nodes']:
        node_id = expected['id']
        check(node_id in nodes, f'{node_id}: curated European culture is published')
        check(all(nodes[node_id]['description'][language] == expected['description'][language] for language in ('en', 'zh-CN')),
              f'{node_id}: culture-specific copy replaces generic country text')
        check(set(expected['parents']) <= set(nodes[node_id]['parents']), f'{node_id}: correct cultural community parents')
        check({'admin:' + member for member in expected['members']} <= descendants(node_id),
              f'{node_id}: all shared geographic members are reachable')
    print(f'Cultural hierarchy verified: {len(nodes)} nodes, {len(required)} displayed map entries, '
          f'{len(america)} culture-first USA/Mexico entries; acyclic shared affiliations and cross-border branches.')


if __name__ == '__main__':
    main()
