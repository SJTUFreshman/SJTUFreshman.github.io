# Complete regional geography

The detail plates in this archive are fitted to complete source polygons. They
are independent of the three atlas overview windows. In particular, Mexico's
southern states and Yucatán, Alaska and the Aleutians, and detached territories
are retained. Separated land masses receive separately projected inset frames.

## Rebuild

Use the repository's geospatial Python environment (NumPy, Pillow, SciPy,
Shapely, pyproj, rasterio, requests, and OpenCC for editorial photographs):

```sh
python scripts/build-complete-region-geography.py --build
python scripts/build-complete-region-geography.py --hierarchy
python scripts/build-complete-region-geography.py --compact-scenes
python scripts/validate-complete-region-geography.py
python scripts/build-settlement-overlays.py
```

The ordinary `build-region-coverage.py` publisher preserves already complete
plates and runs the full-geometry repair audit before returning. The separate
hierarchy build reads `scripts/atlas-hierarchy-geography.json`.

## Sources and reproducibility

- Full Natural Earth administrative outlines are archived at
  `../footprints/administrative-20261016/cache/ne_10m_admin_1_states_provinces.geojson.gz`.
  These are source-version boundaries, not assertions of exact cultural or
  ethnic territory. Natural Earth data is public domain.
- Previously sourced Chinese and cross-border administrative outlines are
  archived at `../administrative/units-wgs84.geojson.gz`.
- International boundary lines are archived at
  `../regions/international-borders.geojson.gz`. The existing display exclusion
  for the undetermined China/India eastern-sector line is preserved.
- Elevation comes from the real Terrarium terrain tiles distributed through
  [AWS Open Data](https://registry.opendata.aws/terrain-tiles/), not from a
  stretched overview bitmap or generated terrain. Each `.npz` contains the
  sampled elevation in quarter-metre unsigned integers and JSON metadata for
  its complete geographic bounds, target projection, projected extent, pixel
  size, and source tile zoom. Lighting is computed afresh for each visible
  geographic part. The surface remains neutral plaster.
- Archive filenames are derived deterministically from bounds, projection,
  pixel dimensions, and sampling version. The baker checks these shared scenes
  before requesting tiles; scene compaction updates all published references
  and retains one file per fitted sample grid. Run compaction after all bake
  processes have finished, before rebuilding settlement overlays.
- Each public JSON records its source geometry hash, independently fitted
  frames, and exact scene archive paths. Cached scenes suffice to reproduce
  their published lighting offline; newly added regions require tile downloads.
- Mexico City retains the archived federal district boundary under its current
  `MX-CMX` identifier. Norwegian current-reference IDs `NO-55` / `NO-56` use
  the archived Troms / Finnmark shapes, and `NO-50` unions the two archived
  Trøndelag counties. These explicit aliases avoid treating renamed units as
  different geographical territories.

`coverage-audit.json` compares the prior displayed outlines to the complete
source geometry. Validation checks source hashes, every elevation archive,
source-island representative points and mainland interior samples, plus
independent southern Mexico and Yucatán controls. Subpixel coastal islands are
retained in the vector geometry; raster checks allow their normal display
resolution limit rather than artificially enlarging land.

The validator disables tile downloads and resolves every unique sampled scene
through the baker's normal cache path, comparing the recovered elevation array
with its archive. Scene writes use a temporary file followed by replacement so
an interrupted run cannot publish a zero-length shared scene.

All scripts and sampled elevation scenes are retained in this repository; this
workflow creates no persistent build files on the Zhongwei server.
