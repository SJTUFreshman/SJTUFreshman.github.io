"""Give Jining/Qufu a Qilu hit area on both small maps.

Huaihai still retains its own overlapping association. This intentionally
does not turn cultural overlap into an exclusive political border. Afterward,
rebake the legacy plate with ``python scripts/build-region-terrain.py --only
CHN:qilu`` while preserving the complete regions manifest.
"""
import json
from pathlib import Path
ROOT=Path(__file__).resolve().parents[1]/'assets/maps/relief'
def update_region(regions,city,preview=False):
    if not city:return
    qilu=next(r for r in regions if r['id']=='CHN:qilu')
    if '370800' in qilu.get('members',[]) or qilu.get('includes_qilu_jining'):return
    if 'members' in qilu:qilu['members'].append('370800')
    if 'member_names' in qilu:qilu['member_names'].append('济宁市')
    key='path' if preview else 'boundary_path' if qilu.get('boundary_path') else 'path'
    qilu[key]=qilu.get(key,'')+(city.get('path') or '')
    if qilu.get('boundary_path') and key!='boundary_path':qilu['boundary_path']+=city.get('path') or ''
    qilu['includes_qilu_jining']=True
def write(path,data):path.write_text(json.dumps(data,ensure_ascii=False,separators=(',',':'))+'\n',encoding='utf8')
atlas=ROOT/'atlas.json';data=json.loads(atlas.read_text(encoding='utf8'))
for map_id,view in [('china','cultural'),('east_asia','overview')]:
    m=data['maps'][map_id]
    city=next((r for r in m['regions'] if r['id']=='370800'),None)
    update_region(m[view]['regions'],city)
write(atlas,data)
for map_id,view in [('china','cultural'),('east_asia','overview')]:
    runtime=ROOT/(map_id+'-runtime.json');data=json.loads(runtime.read_text(encoding='utf8'))
    city=next((r for r in data['regions'] if r['id']=='370800'),None)
    update_region(data[view]['regions'],city)
    write(runtime,data)
    hits=ROOT/(map_id+'-hits.json');data=json.loads(hits.read_text(encoding='utf8'))
    update_region(data['views'][view],city,preview=True)
    write(hits,data)
regions=ROOT.parent/'regions'
content=regions/'content'/'cultural-chn-qilu.json'
entries=json.loads(content.read_text(encoding='utf8'))
entries['entries']['370800']=json.loads((regions/'content.json').read_text(encoding='utf8'))['entries']['370800']
write(content,entries)
print('Qilu hit areas now include Jining/Qufu on the China and East Asia maps.')
