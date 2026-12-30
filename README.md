# Reality View • Amsterdam 001

## Drive the canal sprint

Use Node 22 and Python 3.12. Run `npm ci` then `npm start` in this directory and open http://127.0.0.1:8080/. Hold ↑ or Go to start, ↓ to brake, ←/→ to move laterally, R or Reset to retry. The finish is 152 m away. This is an assisted sprint: the camera follows the road tangent and the car slows at the lateral limit. No free steering, traffic, suspension, lap circuit or road legality is implied. Time is simulation time; stalls above 100 ms slow the simulation. The HUD shows actual frame rate. This test course uses the canal road, away from the narrow seed path and bridge outliers.

`python course.py` samples a configured axis at half-metre intervals, fits the road centre, checks the 3.5 m corridor and projects samples onto collision triangles. course.json stores Y-up [east, elevation, south] points. Rebuild after changing geography. `npm test` checks a full run, braking, steering, restart, and visual/collider ray intersections. `node test-web.mjs` runs a renderer smoke test using installed Chromium (`CHROMIUM` override) with software WebGL. It serves requests in memory, without external hosting. Hardware and mobile FPS require separate measurement.

![Street preview](street.png)
![Tile](overview.png)

500 × 500 m research tile at 52.38249926 N, 4.96164069 E. Import **tile.glb** for visuals and **collision.glb** as an invisible static triangle collider. Metres, Y up, X east, −Z north in RD New grid axes. Spawn near (0,1.5,0), forward (0.608,0,-0.794). No continuous circuit, guardrails, solid buildings or validated racing physics. Road surfaces follow smoothed terrain; collider and visual road coincide. Steep outliers near bridges outside the canal segment require engineering before racing. The actual path is narrow. Don't infer vehicle access from the road classification.

## Rebuild

Python 3.12: `python3 -m venv .venv`, `.venv/bin/pip install -r requirements.txt`, `.venv/bin/python build.py`, `.venv/bin/python verify.py`. Optional `blender -b --python-exit-code 1 -P render.py` (5.2). Committed inputs work offline. To refresh geography remove cache/ and ortho.jpg then run `.venv/bin/python fetch.py` before building. Delete wall.jpg and track.jpg to repeat photo extraction. Keep the 2025 camera record for reproducibility. HTTP 200 from WMS can contain XML; verify JPEG before using a new layer.

## Data contract

fetch.py is the Amsterdam/PDOK adapter. tile.json uses local [east,north] metres relative to origin in EPSG:28992. roads.geojson uses the same local axes, not RFC 7946 longitude/latitude. To port, supply a square north-up ortho.jpg, size in metres, and arrays of [class,geometry] using the same keys: pand buildings, wegdeel pavement, begroeidterreindeel planting, vegetatieobject_punt trees, paal lights. Use polygons or multipolygons and individual points. waterdeel supplies water polygons. Cameras are [east,north,reported heading,UTC,image URL]; provider heading may be zero. Supply wall.jpg and track.jpg for offline use. Set site.json landmark and trail points, clockwise grid bearing and road class. Amsterdam pixel controls in materials() and preview camera poses need replacement per site. Use separate directories for tiles; caches are site-specific.

## What the pictures support

The May 2016 8000 px panorama supplied the manually rectified brick wall. A nearby October 2025 4000 px frame supplied the path patch. The index contains 2,883 camera records, 273 from 2025. The first build sampled two images; V2 adds the canal atlas below. These are historical surveys. V1 used one repeated wall. Building heights and roof shapes are estimates, trees are simplified, and the aerial base includes baked shadows and boats. No depth reconstruction, live feed or on-device FPS test yet.

### Research direction

[Tesla AI](https://www.tesla.com/AI) motivates separating camera observations from a stable world representation. Here the metric map anchors geometry offline. For the next experiment choose a 50 m segment, align adjacent same-year frames to surveyed corners, project each wall into several panoramas, reject occluded and grazing views using depth, mask moving objects and bake the sharpest consistent patches into an atlas. Check seams and corner error against a held-out camera at driver height. Compare [COLMAP](https://colmap.github.io/) on small perspective crops where geometry is missing. [Gaussian splatting](https://repo-sam.inria.fr/fungraph/3d-gaussian-splatting/) is a visual comparator for a short segment; retain separate collision surfaces and measure memory and frame times before extending. Neither approach was trained or benchmarked here. Prioritize unique street-facing walls, terrain heights, vegetation cards and road continuity before expanding.

### Sources

Gemeente Amsterdam [panorama API](https://api.data.amsterdam.nl/panorama/panoramas/) (seed.json and tile.json retain image links), Kadaster/PDOK [BGT](https://api.pdok.nl/kadaster/bgt/ogc/v1/collections) clipped to tile with ended registrations removed, [PDOK aerial WMS](https://service.pdok.nl/hwh/luchtfotorgb/wms/v1_0?service=WMS&request=GetCapabilities) 2025_orthoHR at 2048². Retain attribution. Verify imagery redistribution and commercial game rights with providers before publication. Raw street photographs excluded.

## V2 • Street reconstruction

![Canal-side street](canal.png)

`python facades.py` optionally regenerates the atlas from 2025 360geo imagery (network or cache required). `site.json` defines the street corridor and a manual selection of wall endpoint keys with estimated eave heights in metres. View cache/review.jpg and cache/keys.json after running without accepted entries in a fresh directory. Candidate selection checks front-facing angles, distance and line of sight against footprints; each accepted wall uses one camera, no blending. Camera height is estimated, north is approximated by grid north. Shadows, planters and parked objects can be baked into the image. Unselected walls use generated masonry except the original landmark. Atlas capacity is 25 wall patches. `python -m unittest` checks yaw, azimuth and vertical convention.

Panoramas © [Gemeente Amsterdam, Kernregistratie Panoramabeelden](https://data.overheid.nl/dataset/jtwywakh0dstkg), [CC BY 4.0](https://creativecommons.org/licenses/by/4.0/), cropped, reprojected, resized and packed into textures. Retain this notice when distributing. [Amsterdam documents north-facing normalization](https://amsterdam.github.io/projects/open-panorama/). Other providers may need different yaw and eye heights.

## V3 • Vertical alignment

The included height.npz contains two 1000² Float32 arrays dtm and dsm in metres, missing values NaN, matching the tile origin and extent, pixel centres counted from northwest. `python elevation.py` requests [Rijkswaterstaat AHN](https://service.pdok.nl/rws/actueel-hoogtebestand-nederland/wcs/v1_0?SERVICE=WCS&REQUEST=GetCapabilities) via PDOK at 0.5 m spacing. Clear cached TIFF files when changing tiles. Other cities can supply the same arrays. Terrain fills gaps by nearest valid cell then smooths at sigma 1.6 m. All geometry uses a local vertical reference (centre datum in survey.json). Without a height file the builder uses flat terrain and estimated heights.

Roads and surroundings are partitioned by mapped class and cut on a 5 m grid. Collider and visible road share triangles. Curbs are visual 9 cm strips. Roof estimates use 20th and 90th percentiles inside inset footprints; foliage can bias them. Photo heights and the seed house have priority over automated eaves. Estimated pitched roofs are simple fans on suitable footprints, not surveyed roof planes. Ground heights under water and buildings are interpolated. No banked track, suspension or physical curbs.

## V4 • Visual materials

`finishes.py` generates repeating 512 px asphalt, pavers, brick, tile, water and clipped foliage maps. Keep MASK alpha testing and two-sided rendering on Crown. Three crossed cards per tree reduce geometry at the cost of overdraw and silhouettes from above. Road materials are artistic approximations including the seed path. Interior water vertices use an assumed −0.4 m NAP; shoreline vertices follow shared terrain, so bank slopes remain approximate. Blender renders use a procedural sky and sun; GLB consumers supply their own lighting. Geometry is static; no reflections are baked or simulated. Ground outside mapped classes and flat roofs use aerial photography.

## V6 • Stream sections or import a city

Default mode loads the compact full GLB. Open `http://127.0.0.1:8080/?stream` to load geometry near the camera. `python stream.py` builds a 100 m grid of binary sections. Each triangle goes to its centre cell with its original positions; the runtime uses actual bounds, preloads all shared materials once, fetches sections within 210 m, and disposes departed geometry. It recomputes normals per batch, so shading can differ at cell borders. This streams one local world; it does not stitch separate cities or fetch new imagery while driving. The small pilot has fewer draw calls in full-GLB mode. Run `npm test` for triangle parity and `node test-web.mjs --stream` for the streaming drive test.

### Bring licensed data

Run `python city.py SOURCE NEW_GAME` from this repository with Python dependencies installed. No Amsterdam inputs required. It clips features, reprojects them, builds and validates both GLBs, fits a sprint, packs sections and copies the player. In NEW_GAME run `npm ci` and `npm start`. The output directory must be new. For a minimal working example see test_city.py (synthetic WGS84 data transformed to UTM 35N). Provide the following in SOURCE:

- `city.json` using this schema, with a projected metric CRS, an absolute [easting,northing] origin in that CRS, a square side length in metres and all other horizontal positions in **local east/north metres**:

```json
{"size":100,"crs":"EPSG:32635","origin":[500000,5000000],"credit":"Source, changes and licence URL","spawn":[0,0],"course":{"name":"Example","axis":[[0,-40],[0,40]],"range":[0,80],"halfWidth":1.75}}
```

- `features.geojson` WGS84 FeatureCollection in longitude,latitude order. `properties.kind` is `road`, `walk`, `grass`, `water`, `building` (Polygon or MultiPolygon) or `tree`, `lamp`, `camera` (Point). Roads must cover spawn. The sprint starts at the first fitted point. Use a mostly straight corridor: range is metres along the axis from its first point, scans extend 16 m on each side. The fitted corridor must remain on road with gentle grades. This is not a general routing algorithm.
- `ortho.jpg` square, north up, covering the exact extent. Optional `height.npz` as in V3 and `water_level` in the same vertical datum. Without heights the terrain is flat. Only trusted, licensed local packages should be imported.
- Optional `facades.json` and `facades.jpg` as in V2. Or provide camera records with `timestamp`, `url` (equirectangular JPEG) and optional `heading`, and `projection` in city.json following site.json. For new walls first import with no accepted keys, then run `python /absolute/path/to/repo/facades.py` from NEW_GAME for the review sheet. Add chosen keys and heights to the source config and import to a new folder. Use level panoramas with a common known yaw. Individual pose solving, automatic occlusion removal, licensing checks and provider-specific discovery outside Amsterdam remain manual.

Rebuild Amsterdam from committed inputs: `python build.py && python course.py && python verify.py && python stream.py`. For CI-style checks add `python -m unittest`, `npm ci`, `npm test`, `node test-web.mjs` and `node test-web.mjs --stream`. The browser tests require a Chromium executable.

## District drive (V7 and V9)

Select **Full map** or open `/?full` after `npm start`. The assisted Dike run traverses 2.91 km through the original 500 m tile and its surrounding district. The entire 5 × 5 grid covers 2.5 × 2.5 km, not the entire municipality. Use `/?full&stream` to stream the central geometry as well. Outer 500 m tiles use lower-detail PDOK aerials, smoothed AHN ground and BGT building outlines with estimated heights. Tiles are loaded by proximity and disposed beyond a larger retention radius. The core retains its more detailed ground, water, street furniture and photographed walls. Expect resolution changes and possible small seams at the core boundary.

The road is an assisted game surface: half-metre shortest-path sampling penalizes road edges, closes small survey gaps (12 cm radius), and checks the centerline against the cleaned BGT carriageway union. The separate textured deck follows a smoothed upper envelope of terrain across the road, limiting longitudinal grade to about 5.5%. The visual asphalt is 3.44 m wide; the validated driving corridor is 2.70 m wide, including a 1.66 m vehicle. This limits lateral movement to ±0.52 m on the district run. It is not a survey of individual bridge decks, lanes or vehicle access rights. Do not use for navigation. The continuous run has no free-driving physics or V8 vehicle model.

Run `node test-district.mjs` for a complete simulated run and deck raycasts, `node test-web.mjs --full` for a full Chromium run, and `node test-portrait.mjs --full` for responsive controls. `?bench` (or `?full&bench`) starts a six-second automatic throttle sample after warmup and displays drawing-buffer dimensions, mean FPS, p95 frame interval and sample count. Results are specific to the device and renderer. Reset repeats the sample. Coarse pointers cap pixel ratio at one and disable MSAA.

The published game includes generated assets. For an online regeneration, run the four Python scripts `survey_wide.py`, `survey_grade.py`, `survey_buildings.py`, `survey_expand.py` from this folder, then `district.py` and `route.py`. The survey cache is ignored. Public sources may change over time. The district extends the same PDOK BGT, AHN and 2025 orthophoto sources credited above.

### V7 imagery

Each new source and the finished blend must show sustained vertical edges in at least three of six horizontal bands, including evidence in the lower half. Green coverage is checked separately across the image and in its lower half. When fewer than two views qualify, the builder uses its standard masonry or landmark brick material. This conservative rule can reject plain or green-painted walls. Smaller obstructions may survive, especially when only two cameras agree on the overall scene.

`python atlas.py` scans all building edges of the original tile, preserves the 17 calibrated patches in `reviewed.jpg` / `reviewed.json`, and ranks other observations by incidence and range. Eleven visibility rays reject intervening building footprints; at least two separated 2025 cameras are required for new patches. The quality filter rejects foliage-heavy crops and requires repeatable architectural edges and image agreement. The projection adjusts for local ground differences, then weights pixels by disagreement from the median, favoring the primary camera. This suppresses some transient occlusions. Cars, vegetation, pose errors and perspective differences can still appear in the composite. The atlas trims unused rows when possible; a 4096 × 2048 texture uses about 43 MiB as RGBA with mipmaps on the GPU. Its area of coverage is the central tile. Outer blocks have estimated heights and simplified materials. The original `facades.py` is the manual review workflow and overwrites the active atlas; rerun `atlas.py` before `build.py` to restore automated coverage.

For geometry checks after rebuilding run `python check_route.py`, `python check_deck.py` and `python levels.py`. The full projected centerline follows ground-level local road data. Additional level-1 road polygons overlap the route in plan; BGT levels are ordinal, not elevations. `/?full&bench&canal` starts the benchmark 1,350 m into the district drive to measure the central tile.

Run `python bridges.py` after `route.py` to regenerate the two overhead crossings. The bridge meshes approximate a 0.7 m thick horizontal slab at the median AHN DSM height of each raised road near this course. They are clipped to 65 m from the route, without detailed supports or adjoining highway approaches. `node test-district.mjs` measures the underside against the player path. These are game clearances only.

### Android emulator playback and results

If Chrome shows the controls over an empty background, open `/?full&compat`. This renders WebGL into an offscreen target and copies each frame to a 2D canvas. GPU readback can stall rendering, so this is opt-in. Run `node test-portrait.mjs --full --compat` to check scene pixels, controls and reset in desktop Chromium.

On 2026-12-30 the T3 Pixel 7 emulator (Android 15, Chrome) showed a blank world with direct WebGL. Only visible compatibility-mode runs are reported below. Use `/?full&compat&bench` at the start and append `&canal` for the 1,350 m point. Each result covers one automatic acceleration sample of at least six wall-clock seconds after 11 warm-up frames. Landscape used a fullscreen wrapper with orientation locked and a viewport-sized iframe. Portrait used an ordinary Chrome tab.

| View | Buffer | Location | Frames | FPS | p95 interval |
|---|---|---|---:|---:|---:|
| Portrait | 412 × 783 | Start | 34 | 5.7 | 317 ms |
| Portrait | 412 × 783 | Canal | 31 | 5.0 | 383 ms |
| Landscape | 863 × 412 | Start | 31 | 5.1 | 350 ms |
| Landscape | 863 × 412 | Canal | 29 | 4.7 | 333 ms |

At these rates the simulation's 100 ms per-frame cap slows driving relative to real time. These short samples do not establish a meaningful orientation advantage or predict physical phone performance. In portrait with automatic throttle off, holding Go started the timer and accelerated the car. Reset returned the timer to zero.
