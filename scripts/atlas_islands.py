"""Island groups used by the East Asia cultural maps (WGS84).

Keep every source coastline intact. The Natural Earth snapshot places Amami
in its Okinawa geometry, so read both prefectures before assigning islands.
"""
from shapely.ops import unary_union


def add_island_groups(catalog):
    groups = {name: [] for name in ('kagoshima', 'amami', 'okinawa', 'miyako', 'yaeyama', 'daito')}
    for prefecture in ('JP-46', 'JP-47'):
        for island in catalog[prefecture]['geometry'].geoms:
            point = island.representative_point()
            if point.y > 29.1:
                name = 'kagoshima'
            elif point.y > 27.25 and point.x > 128.35:
                name = 'amami'
            elif point.x > 130.5:
                name = 'daito'
            elif point.x < 124.85:
                name = 'yaeyama'
            elif point.x < 126:
                name = 'miyako'
            else:
                name = 'okinawa'
            groups[name].append(island)
    for name, polygons in groups.items():
        if not polygons:
            raise ValueError(f'Missing island geometry for {name}')
        key = 'islands:' + name
        catalog[key] = {'id': key, 'country': 'JPN', 'geometry': unary_union(polygons)}
