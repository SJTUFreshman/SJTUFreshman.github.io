"""Real-asset regression: an inset's page coordinates are not main-map geography."""
import importlib.util,json
from pathlib import Path
from shapely.geometry import box
ROOT=Path(__file__).resolve().parents[1]
spec=importlib.util.spec_from_file_location('settlement_frames',ROOT/'scripts/build-settlement-overlays.py')
b=importlib.util.module_from_spec(spec);spec.loader.exec_module(b)
manifest=b.read(ROOT/'assets/maps/settlements/manifest.json')['regions']
checks=0;records=0
for path in (ROOT/'assets/maps/regions').glob('*.json'):
    doc=b.read(path)
    if not isinstance(doc,dict) or not doc.get('inset_frames'):continue
    records+=1
    overlay=b.read(ROOT/manifest[doc['id']]['file'])
    main=b.outline_geometry(''.join(overlay['paths']))
    views=b.region_views(doc)
    if main is not None:
        assert main.difference(views[0][1].buffer(.4)).area<1,(doc['id'],'main mask spills outside its geographic outline')
        for frame in doc['inset_frames']:
            area=box(frame['x'],frame['y'],frame['x']+frame['width'],frame['y']+frame['height']).buffer(-.4)
            # New independently fitted parts never overlap the main part.
            # Older baked maps may have deliberately overlaid frames.
            if doc.get('complete_geometry_version'):
                assert main.intersection(area).area<1,(doc['id'],'main projection leaked into an inset')
            checks+=1
    for local,clip,frame in views[1:]:
        part=next((p for p in overlay.get('insets',[]) if p['id']==frame['id']),None)
        if part:
            shapes=b.outline_geometry(''.join(part['paths']))
            if shapes is not None:assert shapes.difference(clip.buffer(.4)).area<1,(doc['id'],frame['id'],'built-up mask spills outside island geography')
        checks+=1
print(f'Settlement inset regression passed: {records} real regional plates, {checks} frame/land checks.')
