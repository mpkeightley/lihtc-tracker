# Data sources and third-party notices

Underlying datasets and third-party software remain subject to their respective terms of use.

## Data and research

- [HUD Low-Income Housing Tax Credit database](https://www.huduser.gov/portal/datasets/lihtc/property.html) supplies property records, coordinates and unit counts.
- [U.S. Census Bureau cartographic boundary files](https://www.census.gov/geographies/mapping-files/time-series/geo/cartographic-boundary.html) supply state, county, congressional district and tract boundaries. See [geographic validation](LOCATION_REVIEW.md).
- IRS publications and Census Bureau population estimates support the annual credit authority calculations. The [authority documentation](../pipeline/authority/README.md) identifies the source tables, including the separate National Pool series.
- For background on location errors, see Wilson, Hankinson, Magazinnik and Sands, [“Inaccuracies in Low Income Housing Geocodes: When and Why They Matter”](https://doi.org/10.1177/10780874231165767), *Urban Affairs Review*.

## Map and software

Map data © [OpenStreetMap contributors](https://www.openstreetmap.org/copyright). The map and its screenshot include OpenStreetMap tiles. Review the [tile usage policy](https://operations.osmfoundation.org/policies/tiles/) before hosting a separate instance.

| Included software | Use | Notices |
| --- | --- | --- |
| [Leaflet 1.9.4](https://leafletjs.com/) | Interactive map and controls | [License and copyright](../web/vendor/leaflet-1.9.4/LICENSE) |
| [chroma.js 2.4.2](https://gka.github.io/chroma.js/) | Map colors | [License and ColorBrewer notices](../web/vendor/chroma-js-2.4.2/LICENSE) |

The [Python requirements](../pipeline/requirements.txt) list data processing and testing dependencies. Browser checks use [Playwright](https://playwright.dev/python/).
