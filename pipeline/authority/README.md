# Annual federal LIHTC authority by jurisdiction, 1987–2026

[Download the complete CSV](../../web/data/authority.csv) · [Annual totals and coverage](annual-checks.csv) · [Rebuild script](build.py)

The state and DC series uses IRS population tables starting in **1991**. The **1987–1990** estimates use Census Bureau population figures. Comparable totals including all five territories start in **1994**. National Pool receipts are reported separately from **1992** onward, including years with no distribution.

## What each dollar means

One row represents a calendar year and jurisdiction. The unique key is `calendar_year` plus `state_code`. Values are nominal annual federal credit dollars. The file contains two separate measures.

1. **Regular formula authority** (`base_annual_credit_dollars_unrounded`). Multiply the prescribed resident population by that year's effective rate. Starting in 2001, use the statutory minimum if larger. Keep full precision through aggregation. The result estimates the regular annual component of the credit ceiling.
2. **National Pool receipts** (`national_pool_credit_dollars`). Use the amount the IRS assigned to that recipient in the year covered by the procedure, even when published later. The pool redistributes unused authority. A multiyear sum of both columns can count the same authority twice.

On [2026 IRS Form 8610](https://www.irs.gov/pub/irs-prior/f8610--2026.pdf), these correspond to lines 7b and 7d. The full state ceiling on line 7g also requires other information such as unused prior authority, returns and special increases. Allocations against that ceiling appear on line 8c. Older forms differ. **Do not label the two columns “credits awarded,” “full ceiling,” “utilization,” “equity raised” or “ten-year value.”** Keep bond-financed credits outside this calculation. Never match a year's formula amount to the same year's units entering service as a measure of cost per unit.

## Coverage and evidence

The fixed panel has 2,240 rows. It covers the 50 states, DC, American Samoa, Guam, Northern Mariana Islands, Puerto Rico and U.S. Virgin Islands over 40 years. Of the 2,205 calculated base amounts, 2,001 use IRS tables and 204 use historical Census evidence. Thirty-five territory amounts remain blank. The fixed geography excludes Palau, documented in the [base source notes](base-sources.md).

| Years | Coverage | Evidence and cautions |
|---|---|---|
| 1987–90 | 51 base estimates per year | [Early evidence](early-evidence.md) and [Census extract](early-census.csv). [Treasury’s rule](https://www.govinfo.gov/content/pkg/CFR-2024-title26-vol1/xhtml/CFR-2024-title26-vol1-sec1-42-1T.html) specifies contemporary resident estimates and $1.25 per capita. The Census tables report thousands. The final 1990 law restored $1.25 retroactively. |
| 1991–93 | 51 per year | [IRS tables and rate evidence](base-sources.md). The 1991 procedure used July 1989 estimates. Repeated 1990 and 1991 population figures are intentional. |
| 1994–2017 | 56 per year | [Historical base extract](base.csv). Use territory supplements where prescribed. The IRS repeated 1995 populations in 1996. The 2008 and 2009 rates and floors include the temporary increases. |
| 2018–26 | 56 per year | [Recent extract](lihtc-authority-2018-2026.csv). The effective rates and floors already include the temporary 2018–21 increase and the 2026 increase. Check [IRS Notice 2026-22](https://www.irs.gov/irb/2026-15_IRB) before comparing with early forecasts. |
| 1992–2026 National Pool | 56 per year, 1,043 positive receipts | [1992–2017 sources and cross-checks](pool-sources.md), [early pool extract](pool.csv) and linked procedures in the recent extract. [1992 rules](https://www.govinfo.gov/content/pkg/GOVPUB-T22-ef1df1a16d70d7731bd1a17696f722e7/pdf/GOVPUB-T22-ef1df1a16d70d7731bd1a17696f722e7-1.pdf) start with unused 1991 carryovers. |

### How to read missing values and flags

- `base_status = irs_table` identifies an estimate calculated with IRS-prescribed population figures. `population_source` and `formula_source` may differ. `formula_branch` identifies whether the rate or minimum determined the result. A blank minimum through 2000 means no floor applied.
- `census_reconstruction` identifies early estimates using Census tables. `census_conflict` marks Hawaii and Massachusetts in 1988. Other contemporary tables imply differences of $2,500 each in opposite directions. The file uses the P-25 series named in Treasury’s rule. `census_indirect` marks all 51 estimates for 1989. The original December release could not be confirmed directly. A January reprint of provisional figures is the best evidence located.
- `unknown_population` leaves the five territories’ 1987–93 populations and amounts blank. A published rate alone cannot establish the base. The annual file withholds the 56-jurisdiction base total in those years. A separate pool observation can still be valid.
- `pool_status = not_applicable` leaves 1987–91 receipts blank. `irs_recipient` means a published positive amount. `not_listed` means zero because the complete IRS distribution table omits the jurisdiction. `no_pool_available` records explicit zero in [2010](https://www.irs.gov/irb/2010-46_IRB). If an upcoming table cannot be verified, add an unknown status and leave that amount blank. Do not delay the independent base series.

### Checks and remaining uncertainty

For 2026 the 50 states plus DC have **$1,176,754,954.312** in calculated regular authority. All 56 have **$1,203,448,750.672**. The [2026 pool procedure](https://www.irs.gov/pub/irs-drop/rp-26-38.pdf) lists **$7,200,808** for 26 recipients. The extra decimals preserve the formula, not the precision of a filing. Display rounded dollars after calculating totals.

For 1992–2026 the published receipts sum to $295,912,254. An independent calculation using recipients’ same-year population shares found four years with discrepancies over $40. Earlier populations reproduce the 1994 and 1999 results to the nearest dollar. The differences for [California in 2009](https://www.irs.gov/pub/irs-drop/rp-09-40.pdf#page=2) and [North Carolina in 2011](https://www.irs.gov/pub/irs-drop/rp-11-57.pdf#page=2) remain unexplained. Preserve the published amounts. See the [comparison and affected values](pool-sources.md#comparison-with-population-shares).

Run `python pipeline/authority/build.py` from the repository root to regenerate both output CSVs from the four saved extracts. No network access is needed. The script checks year and jurisdiction coverage, unique keys, population and minimum calculations, source references, repeated population vintages and 2026 totals. The combined file was also read back against all four extracts and checked against the tracker’s 56 state codes. Those checks verify the calculations and assembly. The linked original tables remain the authority for transcription checks.
