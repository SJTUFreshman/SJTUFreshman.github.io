"""Match archived China cultural geometry to the current map labels by region ID."""
import json
from pathlib import Path

CATALOG = Path(__file__).resolve().parents[1] / 'tools/relief-atlas/china-cultural-regions.json'


def cultural_catalog():
    config = json.loads(CATALOG.read_text(encoding='utf-8'))
    return config['version'], {region['id']: region for region in config['groups']}


def verify_cultural_config(metadata, partial=False):
    """Validate memberships in the archived render before packaging its geometry."""
    version, configured = cultural_catalog()
    if metadata.get('classification_version') != version:
        raise ValueError('Cultural classification version differs from the rendered input')
    groups = [region for region in metadata['regions'] if region.get('country') == 'CHN']
    ids = {region['id'] for region in groups}
    if not ids or ids - configured.keys() or (not partial and ids != configured.keys()):
        raise ValueError('Cultural region IDs differ from the rendered input')
    for region in groups:
        if set(region['members']) != set(configured[region['id']]['members']):
            raise ValueError(f"{region['id']}: cultural memberships differ from the rendered input")


def apply_cultural_labels(metadata):
    """Refresh display fields by stable ID, including on maps with overlapping cultures."""
    version, configured = cultural_catalog()
    if metadata.get('classification_version') != version:
        return
    for region in metadata['regions']:
        if region['id'] in configured:
            current = configured[region['id']]
            region.update(name=current['label']['en'], label=current['label'], basis=current.get('basis', ''))
