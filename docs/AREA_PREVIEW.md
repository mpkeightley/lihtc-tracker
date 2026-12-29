# Area explorer preview

Open `areas-2027.html` through the tracker’s web server. The existing URL stays the same when more years become available. No property records are used.

## Add a designation year

1. Obtain the original HUD QCT and DDA map files. Check the actual coverage year and the geographic identifiers against [HUD’s annual releases](https://www.huduser.gov/portal/datasets/qct.html). HUD’s download URLs can retain older year labels. Record gaps and discrepancies. A count alone cannot verify the shapes.
2. Place the unchanged files in `web/data/hud-2026/qct.geojson` and `web/data/hud-2026/dda.geojson` for 2026. The reader expects the same Web Mercator GeoJSON format as 2027, with Polygon or MultiPolygon geometry. QCTs use GEOID and NAME. DDAs use ZCTA5, DDA_CODE, DDA_NAME and DDA_TYPE (SA or NM). Keep identifiers as text, including leading zeros. If HUD supplies a different format, adapt the reader and verify the map before enabling the year.
3. Copy one entry in [the release settings](../web/src/area-releases.js). Set the year, both actual feature counts, annual notice link, QCT exclusion rule and any missing areas for that year. Use an empty gaps array if none are known. Confirm the January 1 effective date before adding older years. [HUD’s 2026 notice](https://www.govinfo.gov/content/pkg/FR-2025-09-30/pdf/2025-19007.pdf#page=4) describes the exclusion.
4. The selector appears automatically when two years are configured. The newest year opens first. Changing the year updates the title, clears prior answers and reloads the files. Reset restores the national extent and all layers within the chosen year. Update the Explorer section in `web/data-notes.html` with the new year's source links and known gaps.
5. Run `python tests/check_area_preview.py` with Playwright Chromium for offline interaction tests. These use artificial data. Check real areas against [HUD’s map](https://www.huduser.gov/portal/sadda/sadda_qct.html) separately, including split ZIP areas and known gaps.

## 2027 files

The [QCT file](https://catalog.data.gov/dataset/qualified-census-tracts-2026) has 14,539 features. The [DDA file](https://catalog.data.gov/dataset/difficult-development-areas-2026) has 3,000. HUD lists the Penobscot County portion of 04429 in [its published list](https://www.huduser.gov/portal/Datasets/qct/DDA2027M.PDF#page=5) but that entry is absent from the map file. The preview preserves this gap.

## ZIP navigation

Both search boxes accept five digits or ZIP+4. The map uses the first five digits to move the view, without changing HUD data or assigning a designation. It fits the bounding box of a 2020 Census ZIP Code Tabulation Area where possible. For areas crossing the international date line it uses a Census interior point. Supplemental ZIPs use approximate points. No lookup sends the ZIP to a search service. The base map still requests tiles for the visible area.

To refresh the local directory, use the [Census 2020 archive](https://www2.census.gov/geo/tiger/TIGER2020/ZCTA520/tl_2020_us_zcta520.zip) in `pipeline/data/dda/` and download [GeoNames US.zip](https://download.geonames.org/export/zip/US.zip) ([CC BY 4.0](https://creativecommons.org/licenses/by/4.0/)). Run `python pipeline/zip_views.py path/to/US.zip`. The script selects place names and supplemental points from GeoNames. Keep the attribution in the explorer. The index is independent of the HUD year. Some postal codes lack a geographic location or may be newer than the source files.

## Address search

Only an explicit address submission sends text to the [Census Geocoder](https://geocoding.geo.census.gov/geocoder/Geocoding_Services_API.html). The page uses the current address ranges for all designation years. It requests a one-line match through an isolated frame and compares the estimated point locally with all three layers. A matched location may be on the wrong side of a boundary. Puerto Rico addresses that require a municipio and urbanization may fail or match incorrectly. The map is for reference. No address is added to the tracker URL or saved by the tracker.
