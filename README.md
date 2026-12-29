![LIHTC Tracker — Low-Income Housing Tax Credit · United States](docs/assets/title.svg)

Map housing financed by the Low-Income Housing Tax Credit, compare annual credit authority across states and territories, and explore areas designated by HUD.

The charts show regular annual credit authority under the federal formula. A state’s authority for one year does not measure the credits awarded to properties that entered service that year.

[**Open live tracker ↗**](https://lihtc-tracker.mpk-insights.workers.dev/)

| Property map | State Credit Authority |
| --- | --- |
| [![National map of LIHTC properties](docs/assets/property-map.png)](docs/assets/property-map.png) | [![Annual credit authority in Trend Explorer](docs/assets/authority.png)](docs/assets/authority.png) |
| Explore 55,345 properties. Filter by year or credit type, zoom to a district, and download the records behind the map. | Trace annual credit authority from 1987 to 2026. Compare two states or explore the national series. |

## Data and methods

Property records come from [HUD’s LIHTC database](https://www.huduser.gov/portal/datasets/lihtc/property.html). Census boundaries assign properties to counties and congressional districts. For 1987–1990, the tracker estimates authority from Census Bureau population figures. IRS population tables are used from 1991 onward. The national total includes territories beginning in 1994.

[Reproduce the analysis](docs/REPRODUCTION.md) · [Geographic validation](docs/LOCATION_REVIEW.md) · [Credit authority methodology](pipeline/authority/README.md)

## Repository structure

Start with [web/data/](web/data/) to use the published figures or [pipeline/](pipeline/) to trace how they were calculated.

| Directory | Contents |
| --- | --- |
| [web/](web/) | Property Map, State Credit Authority, QCT & DDA Explorer and Data Notes |
| [web/data/](web/data/) | Property records, geographic boundaries, credit authority and summary figures |
| [web/src/](web/src/) | JavaScript and CSS for interactive features, calculations and presentation |
| [pipeline/](pipeline/) | Scripts that retrieve, clean, locate and validate HUD records |
| [pipeline/authority/](pipeline/authority/) | Historical sources, credit authority calculations and annual checks |
| [pipeline/tests/](pipeline/tests/) | Tests for data processing and geographic assignments |
| [tests/](tests/) | Website, formula and CSV download tests |
| [docs/](docs/) | Methodology, reproduction instructions, file guide and credits |
| [web/vendor/](web/vendor/) | Mapping and color libraries with their license notices |
| [.github/](.github/) | Issue forms, automated checks and release publication |

[**Browse the complete file guide →**](docs/FILE_GUIDE.md)

## Releases

See the [release history](CHANGELOG.md) for changes in each version. The [release instructions](docs/RELEASES.md) explain how one proposal updates Data Notes and the citation, and how the owner’s merge publishes the tested version on GitHub.

## How the tracker works

**Property Map** uses HUD’s LIHTC property records and Census Bureau boundaries to locate projects and show property and unit counts by state, county and congressional district.

**State Credit Authority** applies each year’s federal formula to population figures to calculate regular credit authority. It reports National Pool receipts separately.

**QCT & DDA Explorer** displays [HUD’s 2027 boundaries](https://www.huduser.gov/portal/datasets/qct.html#year2027) for Qualified Census Tracts (QCTs) and Difficult Development Areas (DDAs). Search by ZIP code, outline a county or congressional district, or select a shaded area to see its HUD record.

The Explorer does not map individual LIHTC properties or determine whether a project received an increase in eligible basis. An address search checks an estimated Census Bureau location against HUD’s boundaries. Near a boundary, check the matched address and compare the pin with [HUD’s interactive map](https://www.huduser.gov/portal/sadda/sadda_qct.html).

![The Property Map locates HUD projects and checks totals. State Credit Authority calculates and checks annual figures. The QCT and DDA Explorer displays HUD boundaries separately from property records.](docs/assets/workflows.svg)

## Citation and use

If you use the LIHTC Tracker in research, analysis, or other publications, citation is appreciated.

> Keightley, Mark P. (YYYY). *[LIHTC Tracker](https://lihtc-tracker.mpk-insights.workers.dev/)* (Version XX.YY.ZZ).

Replace `YYYY` with the release year and `XX.YY.ZZ` with the version number. Both appear just below the disclaimer in [Data Notes](https://lihtc-tracker.mpk-insights.workers.dev/data-notes.html#software-version).

No permission is granted for commercial reuse of the original source code. Please contact the author regarding commercial applications.

Underlying datasets and third-party software remain subject to their respective terms of use. [Sources and notices](docs/THIRD_PARTY.md)

## Research and development

Mark P. Keightley directed the research and reviewed the tracker. AI tools assisted with implementation, prototyping and testing.

## Feedback and contributions

Reports of technical problems, data discrepancies and methodology questions are welcome through [Issues](../../issues). Code contributions are by invitation.
