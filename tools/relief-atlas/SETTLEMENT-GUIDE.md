# Settlement and visit layers

The four footprint maps use the same interaction rules. A region's visited
flag changes its appearance, never whether its geography can be opened.
Restricted destinations retain their warning hatch. Insets have their own
hit geometry, rather than activating the mainland underneath.

## Built-up reference

`assets/maps/settlements/manifest.json` indexes the generalized overlays used on
regional plates. The source is GHSL GHS-BUILT-S
R2023A, epoch 2020, at 1 km resolution. Cells with at least 50,000 m² of built
surface are included. This is a generalized building-density reference, not a
planning boundary, a legal urban boundary, or individual building footprints.
Small or sparse settlements may be absent. The UI states these limits.

The derived threshold raster, source checksum, attribution and rebuild
instructions are archived in [settlements/README.md](settlements/README.md).
No remote bake server is needed to regenerate this layer.

## City streets

Both administrative views draw residential, commercial, retail and industrial
land use together with streets from the OpenMapTiles vector schema. At closer
scales the renderer includes mapped buildings and service streets. It projects
the original vertices into each terrain frame and clips the ink to its outline.
The flat plate and rotating surface use the same image, including separate
georeferencing for island insets. [OpenFreeMap](https://openfreemap.org/) ·
[OpenMapTiles](https://openmaptiles.org/schema/) · [OpenStreetMap contributors](https://www.openstreetmap.org/copyright)

The 38 visited cities and Singapore have same-origin WebP editions under
`assets/maps/streets`. Other locations fetch tiles when opened and cache up to
24 completed views in the browser. Map coverage follows the source data.
The signed geographic bounds in the world books include the camera margins.

To rebake the local editions, run `node scripts/bake-city-streets.mjs` with
Node 22+, `@napi-rs/canvas` and `sharp`. The `--plan` option lists the required
tiles and `--all` includes every published city view. `ATLAS_TILE_CACHE`
selects a reusable download directory. Set `ATLAS_TILE_TEMPLATE` to the
edition recorded in `assets/maps/streets/index.json` for a repeatable bake.
The browser decoder bundles `@mapbox/vector-tile@2.0.4` and `pbf@4.0.1`.

Singapore's single city-state entry uses the URA land outline distributed by
geoBoundaries, archived Terrarium elevations and credited photographs.
Run `python scripts/build-world-landscapes.py --only SGP`, then
`python scripts/atlas_singapore.py` to rebuild its map entries and field notes.

## Visits and geographic coverage

Visited city dots come from the existing explicit visit list and known city
coordinates. A visited country or province does not imply that its capital was
visited. Opening or browsing a region never edits the travel history.

`scripts/build-region-coverage.py` supplies missing atlas detail records from
the existing geographic outlines and baked terrain. Existing administrative
views are reused where available. Additional regional plates are isolated from
the matching atlas relief; their data records retain this provenance.
`subregions[].explore` describes another regional view; `administrative: true`
links a unit to its whole-area and urban guide.

## Verification and publication

Run the coverage and settlement data validators alongside:

```text
node scripts/validate-footprint-region-access.cjs
node scripts/validate-settlement-ui.cjs
node scripts/validate-admin-terrain-3d.cjs
```

After changing localized descriptions, regenerate the site font subsets and
check their coverage. Keep all Life and Observatory runtime `v=` parameters on
one release version (the two shared typography stylesheets have independent
versions). Bump both the atlas loader and regional loader versions when their
JSON changes. `scripts/validate-life-http.cjs` checks the complete served
release before publication.
