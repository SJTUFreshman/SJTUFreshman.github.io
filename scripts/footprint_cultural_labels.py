"""Match archived China cultural geometry to the current map labels by region ID."""
import json
from pathlib import Path

CATALOG = Path(__file__).resolve().parents[1] / 'tools/relief-atlas/china-cultural-regions.json'


def verify_cultural_config(metadata, partial=False):
    config = json.loads(CATALOG.read_text(encoding='utf-8'))
    if metadata.get('classification_version') != config['version']:
        raise ValueError('Cultural classification version differs from the rendered input')
    configured = {region['id']: region for region in config['groups']}
    groups = [region for region in metadata['regions'] if region.get('country') == 'CHN']
    ids = {region['id'] for region in groups}
    if not ids or ids - configured.keys() or (not partial and ids != configured.keys()):
        raise ValueError('Cultural region IDs differ from the rendered input')
    for region in groups:
        if set(region['members']) != set(configured[region['id']]['members']):
            raise ValueError(f"{region['id']}: cultural memberships differ from the rendered input")
    return configured


def apply_cultural_labels(metadata, partial=False):
    configured = verify_cultural_config(metadata, partial)
    for region in metadata['regions']:
        if region['id'] in configured:
            current = configured[region['id']]
            region.update(name=current['label']['en'], label=current['label'], basis=current.get('basis', ''))
