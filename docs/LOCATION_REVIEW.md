# Review of 13 conflicting project states

The initial geographic assignment placed 13 records in a different state from the project state reported by HUD. Detailed boundaries resolved three cases. Eight required representative site locations. One could be placed at county level only and one could be counted only nationally.

Reviewed December 25, 2026. The [register](../pipeline/location_reviews.csv) gives the original HUD fields, previous map state, decision, coordinates, Census identifiers and source for each row. These are tracker decisions. Keep the [HUD release](https://www.huduser.gov/lihtc/lihtcpub.zip) unchanged.

All 55,345 records remain in the default national CSV. The 13 account for 1,099 HUD-adjusted units and 1,030 reported low-income units. No unit values changed. State totals cover 55,344 records. County and district totals each cover 53,067. Another 2,277 records have only state-center pins. The map has 55,343 records with coordinates. Several may share a point.

## Decisions and evidence

- **DCB20100015, DCB20177002, DCB20211002**. VOC-Avalon Courts, Park Southern and Livingston Place sit along Southern Avenue. The simplified border assigned them to Maryland. Detailed Census boundaries put all three original points in DC, tract 98.11 and the DC delegate district. Keep HUD's coordinates.
- **FLA20120801**. Dr Kennedy Homes had no project ZIP and a Connecticut point. [Florida Housing](https://www.floridahousing.org/docs/default-source/data-docs-and-reports/boardpackages/2019/december-13/consent-items/Special_Ex_B.pdf#page=2) supports 108 SW 11th Avenue, Fort Lauderdale, FL 33312. Census address segment 114721448 puts the point on [Broward parcel](https://services.arcgis.com/JMAJrTsHNLrSsWf5/arcgis/rest/services/PARCEL_POLY_BCPA_TAXROLL/FeatureServer/0) 504209280020, identified as Dr Kennedy Homes Housing.
- **KYA19960070, KYA19960075, KYA19960080, KYA19960085**. Imperial Pointe phases V, IV, III and II have an Ohio ZIP and point. Use [Jessamine County's development address](https://jessamineky.gov/wp-content/uploads/2024/12/Comprehensive-Plan.pdf#page=74) at 101 Imperial Pointe Drive, Nicholasville, KY 40356. Census address segment 38464223 gives one representative point in tract 601.03. Keep four records. Phase I (KYA19960065) maps to tract 601.02 and needs separate review. Do not infer an exact phase location.
- **MDA20190007**. Momentum at Shady Grove lists a [developer](https://scgdevelopment.com/project-portfolio/) office in Virginia. Use [16011 Redland Road](https://momentumatshadygrove.com/contact-us/), Rockville, MD 20855.
- **MDA20221001**. Admiral Landing 4 lists 29634 and a South Carolina point. The [financing record](https://dhcd.maryland.gov/media/1875#page=1) and Maryland addresses support 45965, 45975 and 45985 Foxchase Drive, Great Mills, MD 20634. All three fall in tract 8759.04 and MD-05. Use 45975 as a representative point.
- **MDA20240032**. Village at Blenheim Run has a Virginia ZIP and point. Use the [residential address](https://www.blenheimrun.com/) at 1500 Harriet's Way, Havre de Grace, MD 21078, Maryland address ID 02583692.
- **SDA20222001**. [South Dakota Housing](https://www.sdhousing.org/s/HTC-Reservations-Cumulative-by-County-2024.pdf#page=57) places Sicangu Village Estates IV in Todd County near Mission. Count it in SD, Todd County and SD's statewide district. Leave the Nebraska mailing address off the map. No verified point or tract.
- **AKA20185005**. HUD calls this TEST PROPERTY and lists Anchorage, AK, with Washington ZIP 99001 and a Washington point. Its identity is uncertain. Retain its 12 units nationally pending HUD clarification. Leave all geographic assignments blank.

## How to repeat the checks

Use the [Census geocoder](https://geocoding.geo.census.gov/geocoder/) with Public_AR_Current for Florida and Kentucky. Verify Maryland addresses in [Maryland Addressing](https://mdgeodata.md.gov/appdata/rest/services/Addressing/MD_Addressing/MapServer) layers 17, 21 and 13 respectively. Live address services can change. The register preserves the reviewed points.

For the 11 pins, intersect longitude and latitude in NAD83 with [2025 TIGER/Line](https://www2.census.gov/geo/tiger/TIGER2025/) national STATE and COUNTY files and state CD119 (CD folder) and TRACT files for codes 11, 12, 21 and 24. Compare GEOIDs to the register. The eight replacement points represent sites. Their tracts describe those points. Avoid building-level distance claims. The rest of the tracker retains its existing simplified boundary workflow.

On refresh, `location_reviews.py` runs after the spatial join and before the release checks. A missing or duplicate ID, changed HUD name, address or coordinates, or unexpected mapped state stops publication. Recheck the source, remove obsolete decisions if HUD has resolved them, and update the register, tests and public notes together. See the [reproduction instructions](REPRODUCTION.md). These checks apply to the 13 registered exceptions. They do not detect all new state mismatches or verify every street address.
