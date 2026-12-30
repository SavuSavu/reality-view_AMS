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
