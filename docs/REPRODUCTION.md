# Run the tracker and check the data

## View the website

The map and charts read files already included in [web/data](../web/data). From the repository root, run the following command with Python 3.

```sh
python -m http.server 8000 --bind 127.0.0.1 --directory web
```

Open [the map](http://127.0.0.1:8000/), [State Credit Authority](http://127.0.0.1:8000/state-credit-authority.html) or [Data Notes](http://127.0.0.1:8000/data-notes.html). OpenStreetMap background tiles require internet access. Stop the server with Ctrl+C.

## Set up a separate Python environment

Use Python 3.12 and Node.js 24. Run `python -m venv .venv`. Activate with `.venv\Scripts\Activate.ps1` in PowerShell or `source .venv/bin/activate` in bash. Run all commands from the repository root.

```sh
python -m pip install -r pipeline/requirements.txt
python -m pip install playwright
python -m playwright install chromium
```

## Rebuild annual credit authority

The source tables and reviewed inputs are included. See the [methodology](../pipeline/authority/README.md) for population vintages, credit rates, minimums and National Pool receipts.

```sh
python pipeline/authority/build.py
node tests/check_authority_data.cjs
git diff -- web/data/authority.csv web/data/annual-checks.csv pipeline/authority/annual-checks.csv
```

The build overwrites the three listed files. An unchanged build should leave no differences. The 1987–2026 panel covers 56 jurisdictions over 40 years. Of 2,240 rows, 2,205 have authority figures. The 35 missing observations cover five territories before 1994. Keep these separate from reported zeros.

## Rebuild the property data

Download the [HUD LIHTC property database](https://www.huduser.gov/portal/datasets/lihtc/property.html). Save the ZIP as `lihtcpub.zip` outside the repository. The December 2026 snapshot used a ZIP with SHA-256 checksum `e07acee706174b276f89596d614ac5699efa9848659e5834fdfb5198fa0a7288`. HUD may replace the download. Check the archive with `python -m zipfile -t ../lihtcpub.zip` and compare its checksum using `python -c "import hashlib,pathlib; print(hashlib.sha256(pathlib.Path('../lihtcpub.zip').read_bytes()).hexdigest())"`.

Use a new working directory for each vintage. These commands assume the archive is in the parent directory. They keep the published data and comparison baseline intact.

```sh
python -c "from pathlib import Path; import shutil; Path('rebuild').mkdir(); shutil.copyfile('pipeline/release_baseline.json','rebuild/baseline.json')"
python pipeline/export_web_data.py --source ../lihtcpub.zip --pipeline-dir rebuild/inputs --out-dir rebuild/results --baseline rebuild/baseline.json
```

For a current download, omit `--source ../lihtcpub.zip`. The scripts retrieve [2025 Census boundaries](https://www2.census.gov/geo/tiger/GENZ2025/shp/). To reuse archived files, place the seven ZIPs under `rebuild/inputs/boundaries/raw/` before running the export. Use `cb_2025_us_{state,county,cd119,tract}_500k.zip` and `cb_2025_us_{state,county,cd119}_5m.zip`, one file for each item inside braces.

Compare the JSON files in `rebuild/results` with [web/data](../web/data). The generation time and source path in `meta.json` can differ. Remove any local paths before sharing output.

| Check | Reference value |
| --- | ---: |
| Properties | 55,345 |
| Assigned to a state | 55,344 |
| Assigned to a county and district | 53,067 |
| HUD-adjusted units | 3,860,546 |
| Properties missing an adjusted count | 109 |
| Reported low-income units | 3,404,162 |
| Properties missing a reported low-income count | 1,885 |

Properties with missing counts remain in the property total. Each unit sum includes only known counts. Review unexpected geographic differences against the [location review](LOCATION_REVIEW.md). New records may need individual review.

## Run the tests

The browser tests start their own local servers. Chromium must be able to run with its sandbox enabled.

```sh
python -m pytest pipeline/tests -q
node tests/check_authority_data.cjs
python tests/check_authority.py
python tests/check_unit_notes.py
python tests/check_csv_export.py
python tests/check_csv_filenames.py
```

For a manual check, search for a district, refresh the page and verify that the selection persists. Download its properties and compare the count with the map. In Trend Explorer, select all years and inspect the early estimates. Switch to State Comparison and check the same years in the chart and table.
