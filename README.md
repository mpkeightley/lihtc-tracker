![LIHTC Tracker — Low-Income Housing Tax Credit · United States](docs/assets/title.svg)

Map housing financed by the Low-Income Housing Tax Credit and compare annual credit authority across states and territories.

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
| [web/](web/) | Property map, State Credit Authority and Data Notes pages |
| [web/data/](web/data/) | Property records, geographic boundaries, credit authority and summary figures |
| [web/src/](web/src/) | JavaScript and CSS for interactive features, calculations and presentation |
| [pipeline/](pipeline/) | Scripts that retrieve, clean, locate and validate HUD records |
| [pipeline/authority/](pipeline/authority/) | Historical sources, credit authority calculations and annual checks |
| [pipeline/tests/](pipeline/tests/) | Tests for data processing and geographic assignments |
| [tests/](tests/) | Website, formula and CSV download tests |
| [docs/](docs/) | Methodology, reproduction instructions, file guide and credits |
| [web/vendor/](web/vendor/) | Mapping and color libraries with their license notices |
| [.github/](.github/) | Issue forms and automated checks |

[**Browse the complete file guide →**](docs/FILE_GUIDE.md)

## How the tracker works

The property map uses HUD records and Census boundaries. The authority charts use annual population figures, federal credit rates and National Pool records.

![Property records are cleaned, mapped and checked. Annual credit authority is calculated and validated separately. Both workflows produce the datasets used by the tracker.](docs/assets/workflows.svg)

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
