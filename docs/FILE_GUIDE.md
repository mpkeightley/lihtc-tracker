# LIHTC Tracker file guide

Start with the [project overview](../README.md) or [reproduction instructions](REPRODUCTION.md).

The files below include source tables, calculation scripts, tests and website assets. Reviewed inputs document decisions or reference values. To update generated files, rerun the calculation or export that produced them.

## Repository root

Project overview, citation, reuse notice and release information.

| File | Role | Purpose |
| --- | --- | --- |
| [`README.md`](../README.md) | Documentation | Introduces the tracker, links to the live site and explains how the data reach the map and charts. |
| [`CITATION.cff`](../CITATION.cff) | Documentation | Supplies author and version information for citing the software. |
| [`CHANGELOG.md`](../CHANGELOG.md) | Documentation | Summarizes changes in each public release, starting with v1.0.0. |
| [`release.py`](../release.py) | Release tool | Prepares a proposal, checks the version and publishes an approved release. |
| [`docs/RELEASES.md`](RELEASES.md) | Documentation | Explains how to prepare, review and verify a release. |
| [`tests/test_release.py`](../tests/test_release.py) | Tests | Checks the release process without publishing anything. |
| [`.gitignore`](../.gitignore) | Configuration | Lists local files that should stay outside version control. |
| [`wrangler.toml`](../wrangler.toml) | Configuration | Tells Cloudflare which directory contains the website. |

## web/

Website pages for the property map, credit authority and Data Notes.

| File | Role | Purpose |
| --- | --- | --- |
| [`index.html`](../web/index.html) | Website | Contains the property map, search controls, national totals and download menu. |
| [`state-credit-authority.html`](../web/state-credit-authority.html) | Website | Hosts Trend Explorer, State Comparison and their data tables. |
| [`data-notes.html`](../web/data-notes.html) | Website | Explains definitions, limitations, geographic corrections and the sources of credit authority figures. |

## web/data/

Property records, geographic totals and annual credit authority data.

| File | Role | Purpose |
| --- | --- | --- |
| [`properties.json`](../web/data/properties.json) | Generated | Supplies property details, locations and unit counts to the map and CSV downloads. |
| [`meta.json`](../web/data/meta.json) | Generated | Records data coverage, update dates, boundary vintage and totals. |
| [`choropleth-state.json`](../web/data/choropleth-state.json) | Generated | Combines state and territory boundaries with property and unit totals. |
| [`choropleth-county.json`](../web/data/choropleth-county.json) | Generated | Provides county outlines and totals for map shading. |
| [`choropleth-district.json`](../web/data/choropleth-district.json) | Generated | Provides congressional district outlines and totals for map shading. |
| [`authority.csv`](../web/data/authority.csv) | Generated | Contains one row per jurisdiction and year, including formula amounts, National Pool receipts and source references. |
| [`annual-checks.csv`](../web/data/annual-checks.csv) | Generated | Publishes annual totals and coverage checks for download. Matches the calculation copy in pipeline/authority/. |

## web/src/

Interactive maps, charts, filters, styling and downloads.

| File | Role | Purpose |
| --- | --- | --- |
| [`authority-chart.js`](../web/src/authority-chart.js) | Website | Draws trend lines and comparison bars and handles year selection. |
| [`authority-data.js`](../web/src/authority-data.js) | Website | Reads authority data and computes totals, comparisons and rankings. |
| [`authority.css`](../web/src/authority.css) | Website | Styles the authority dashboard, chart controls and responsive layouts. |
| [`authority.js`](../web/src/authority.js) | Website | Connects state and date selections with charts, tables, sources and downloads. |
| [`choropleth.js`](../web/src/choropleth.js) | Website | Switches geographic layers at different zoom levels and draws shaded areas and state circles. |
| [`credit-line.js`](../web/src/credit-line.js) | Website | Shows the HUD source and the range of recorded service years. |
| [`csv-export.js`](../web/src/csv-export.js) | Website | Creates a CSV file from selected property records and columns. |
| [`data-notes.js`](../web/src/data-notes.js) | Website | Populates Data Notes with current totals, explanatory text and contact information. |
| [`detail-panel.js`](../web/src/detail-panel.js) | Website | Displays the selected property’s characteristics and location information. |
| [`filters.js`](../web/src/filters.js) | Website | Supports place searches and filters by credit type and year. |
| [`map.js`](../web/src/map.js) | Website | Initializes the map, displays property markers and handles map navigation. |
| [`navigation.js`](../web/src/navigation.js) | Website | Connects the three pages and remembers selections across views. |
| [`results-list.js`](../web/src/results-list.js) | Website | Builds the list of properties matching the current selection. |
| [`styles.css`](../web/src/styles.css) | Website | Defines shared typography, colors, spacing and map controls. |
| [`url-state.js`](../web/src/url-state.js) | Website | Stores and restores map selections through shareable links. |
| [`utils.js`](../web/src/utils.js) | Website | Provides utility functions shared by the website scripts. |

## pipeline/

Python scripts that retrieve, clean, locate and validate HUD records.

| File | Role | Purpose |
| --- | --- | --- |
| [`fetch.py`](../pipeline/fetch.py) | Processing | Retrieves the HUD property archive and extracts the project workbook. |
| [`clean.py`](../pipeline/clean.py) | Processing | Standardizes HUD fields and distinguishes missing values from reported zeros. |
| [`spatial_join.py`](../pipeline/spatial_join.py) | Processing | Uses property coordinates and Census boundaries to assign geographic areas. |
| [`location_reviews.csv`](../pipeline/location_reviews.csv) | Reviewed input | Records evidence and decisions for 13 cases where the mapped state differed from HUD’s project state. |
| [`location_reviews.py`](../pipeline/location_reviews.py) | Processing | Checks the 13 known records before applying their reviewed assignments. Stops if relevant source fields change. |
| [`aggregate_choropleth.py`](../pipeline/aggregate_choropleth.py) | Processing | Groups property and unit counts by geography and prepares map boundaries for the browser. |
| [`release_baseline.json`](../pipeline/release_baseline.json) | Reviewed input | Provides reference totals for checking a new HUD data release. |
| [`requirements.txt`](../pipeline/requirements.txt) | Configuration | Lists the Python packages and versions used for property processing. |
| [`sanity_gate.py`](../pipeline/sanity_gate.py) | Processing | Checks data quality and stops the export if required checks fail. |
| [`export_web_data.py`](../pipeline/export_web_data.py) | Processing | Runs the property workflow and writes the website data files after validation. |

## pipeline/authority/

Historical sources, calculation code and annual checks.

| File | Role | Purpose |
| --- | --- | --- |
| [`README.md`](../pipeline/authority/README.md) | Documentation | Explains the formula, National Pool, available years and remaining uncertainties. |
| [`early-census.csv`](../pipeline/authority/early-census.csv) | Source extract | Contains Census population inputs for estimating 1987–1990 authority. |
| [`early-evidence.md`](../pipeline/authority/early-evidence.md) | Documentation | Describes early sources, conflicting figures and the limits of the estimates. |
| [`base.csv`](../pipeline/authority/base.csv) | Source extract | Supplies annual population and formula inputs for 1991–2017. |
| [`base-sources.md`](../pipeline/authority/base-sources.md) | Documentation | Identifies sources for the historical formula inputs. |
| [`pool.csv`](../pipeline/authority/pool.csv) | Source extract | Records National Pool receipts and coverage for 1992–2017. |
| [`pool-sources.md`](../pipeline/authority/pool-sources.md) | Documentation | Documents pool distributions and differences from independent calculations. |
| [`lihtc-authority-2018-2026.csv`](../pipeline/authority/lihtc-authority-2018-2026.csv) | Source extract | Combines recent population, formula and National Pool inputs for 2018–2026. |
| [`build.py`](../pipeline/authority/build.py) | Processing | Combines the four extracts, calculates authority and validates the results before writing the CSV files. |
| [`annual-checks.csv`](../pipeline/authority/annual-checks.csv) | Generated | Records the annual totals and coverage produced by build.py for comparison with the published copy. |

## pipeline/tests/

Tests for data cleaning, geography, corrections and exports.

| File | Role | Purpose |
| --- | --- | --- |
| [`conftest.py`](../pipeline/tests/conftest.py) | Test | Prepares shared inputs and settings for Python tests. |
| [`fixtures/sample_lihtc.csv`](../pipeline/tests/fixtures/sample_lihtc.csv) | Test | Provides a small sample of HUD-style records for testing. |
| [`test_aggregate_choropleth.py`](../pipeline/tests/test_aggregate_choropleth.py) | Test | Checks how records contribute to geographic summaries. |
| [`test_clean.py`](../pipeline/tests/test_clean.py) | Test | Checks field conversion and missing-value handling. |
| [`test_export_web_data.py`](../pipeline/tests/test_export_web_data.py) | Test | Checks records and metadata written for the website. |
| [`test_location_reviews.py`](../pipeline/tests/test_location_reviews.py) | Test | Checks the rules for applying previously reviewed geographic decisions. |
| [`test_sanity_gate.py`](../pipeline/tests/test_sanity_gate.py) | Test | Verifies that data quality failures are detected. |
| [`test_spatial_join.py`](../pipeline/tests/test_spatial_join.py) | Test | Checks geographic assignments and fallback behavior for missing coordinates. |

## tests/

Browser tests, formula checks and CSV download checks.

| File | Role | Purpose |
| --- | --- | --- |
| [`check_authority.py`](../tests/check_authority.py) | Test | Tests state selection, chart ranges, tables and downloads in a browser. |
| [`check_authority_data.cjs`](../tests/check_authority_data.cjs) | Test | Checks annual totals, formulas, rankings and National Pool figures. |
| [`check_csv_export.py`](../tests/check_csv_export.py) | Test | Checks the columns and rows in property downloads. |
| [`check_csv_filenames.py`](../tests/check_csv_filenames.py) | Test | Verifies that downloaded filenames describe the selected area. |
| [`check_unit_notes.py`](../tests/check_unit_notes.py) | Test | Checks unit-count explanations with a mouse, keyboard and touchscreen. |

## docs/

File guide, geographic review, reproduction instructions and credits.

| File | Role | Purpose |
| --- | --- | --- |
| [`FILE_GUIDE.md`](../docs/FILE_GUIDE.md) | Documentation | Lists the purpose and role of each file in the repository. |
| [`LOCATION_REVIEW.md`](../docs/LOCATION_REVIEW.md) | Documentation | Explains why 13 state mismatches received individual review and how the evidence informed each decision. |
| [`REPRODUCTION.md`](../docs/REPRODUCTION.md) | Documentation | Gives the steps and expected results for rebuilding the datasets. |
| [`THIRD_PARTY.md`](../docs/THIRD_PARTY.md) | Documentation | Collects source acknowledgments, license notices and data reuse terms. |

## web/vendor/

Third-party mapping and color libraries with their licenses.

| File | Role | Purpose |
| --- | --- | --- |
| [`chroma-js-2.4.2/LICENSE`](../web/vendor/chroma-js-2.4.2/LICENSE) | License | Provides the license and notices for chroma.js. |
| [`chroma-js-2.4.2/chroma.min.js`](../web/vendor/chroma-js-2.4.2/chroma.min.js) | Library | Calculates color scales for the map. |
| [`leaflet-1.9.4/LICENSE`](../web/vendor/leaflet-1.9.4/LICENSE) | License | Provides Leaflet’s license and copyright notices. |
| [`leaflet-1.9.4/leaflet.css`](../web/vendor/leaflet-1.9.4/leaflet.css) | Library | Styles the base map controls and layers. |
| [`leaflet-1.9.4/leaflet.js`](../web/vendor/leaflet-1.9.4/leaflet.js) | Library | Provides browser mapping, zooming and interactive layers. |
| [`leaflet-1.9.4/images/layers.png`](../web/vendor/leaflet-1.9.4/images/layers.png) | Library | Standard Leaflet layer selector icon. |
| [`leaflet-1.9.4/images/layers-2x.png`](../web/vendor/leaflet-1.9.4/images/layers-2x.png) | Library | High-resolution Leaflet layer selector icon. |
| [`leaflet-1.9.4/images/marker-icon.png`](../web/vendor/leaflet-1.9.4/images/marker-icon.png) | Library | Standard Leaflet marker image. |
| [`leaflet-1.9.4/images/marker-icon-2x.png`](../web/vendor/leaflet-1.9.4/images/marker-icon-2x.png) | Library | High-resolution Leaflet marker image. |
| [`leaflet-1.9.4/images/marker-shadow.png`](../web/vendor/leaflet-1.9.4/images/marker-shadow.png) | Library | Shadow image for Leaflet’s default marker. |

## .github/

Issue forms and automated project checks.

| File | Role | Purpose |
| --- | --- | --- |
| [`ISSUE_TEMPLATE/bug.yml`](../.github/ISSUE_TEMPLATE/bug.yml) | Configuration | Asks for steps to reproduce a technical problem. |
| [`ISSUE_TEMPLATE/data.yml`](../.github/ISSUE_TEMPLATE/data.yml) | Configuration | Requests the record and evidence behind a data correction. |
| [`ISSUE_TEMPLATE/methodology.yml`](../.github/ISSUE_TEMPLATE/methodology.yml) | Configuration | Collects questions about sources, definitions and calculations. |
| [`workflows/checks.yml`](../.github/workflows/checks.yml) | Configuration | Runs tests and publishes approved releases after the tests pass. |
| [`ISSUE_TEMPLATE/config.yml`](../.github/ISSUE_TEMPLATE/config.yml) | Configuration | Directs reports to the three issue forms. |

## docs/assets/

Images displayed in the project overview.

| File | Role | Purpose |
| --- | --- | --- |
| [`title.svg`](../docs/assets/title.svg) | Graphic | Tracker title and housing mark. |
| [`workflows.svg`](../docs/assets/workflows.svg) | Diagram | Shows how the Property Map, State Credit Authority and QCT & DDA Explorer use their data sources. |
| [`property-map.png`](../docs/assets/property-map.png) | Screenshot | National view of the property map. |
| [`authority.png`](../docs/assets/authority.png) | Screenshot | National series in Trend Explorer. |
