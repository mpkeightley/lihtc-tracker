# National Pool allocations, 1992–2017

[pool.csv](pool.csv) records annual housing credit authority that the IRS allocated to each jurisdiction from the National Pool under § 42(h)(3)(D). The year is the year of receipt. Unused authority assigned to the pool in the prior year is a separate flow.

[Revenue Procedure 92-31, §§ 4.06 and 5, 1992-1 C.B. 775](https://www.govinfo.gov/content/pkg/GOVPUB-T22-ef1df1a16d70d7731bd1a17696f722e7/pdf/GOVPUB-T22-ef1df1a16d70d7731bd1a17696f722e7-1.pdf) explains the annual publication rule. It starts with 1991 unused carryovers and 1992 requests for allocations. Years before 1992 are outside this series.

There are 56 rows per year, matching the [2018–2026 series](lihtc-authority-2018-2026.csv). [Section 42(h) of the 1994 U.S. Code](https://www.govinfo.gov/content/pkg/USCODE-1994-title26/pdf/USCODE-1994-title26-chap1-subchapA-partIV.pdf#page=65) includes U.S. possessions in the definition of a state. A zero means no National Pool receipt. It says nothing about eligibility, base authority, or credits awarded to projects.

## How to read the sources

- Each revenue procedure below lists all recipients in section 3. For these years, omitted jurisdictions receive zero. Leave any year without a verified complete list or explicit zero notice unknown.
- The first three links open large IRS Cumulative Bulletin scans on GovInfo. The tables were checked against the printed pages in 1992-2 C.B. 441, 1993-2 C.B. 470 and 1994-2 C.B. 715–716.
- In 1996, use the final total column in [Revenue Procedure 96-51, § 3.01](https://www.irs.gov/pub/irs-irbs/irb96-47.pdf#page=10). It already includes the amounts in [Revenue Procedure 96-46](https://www.irs.gov/pub/irs-irbs/irb96-38.pdf#page=144).
- [Notice 2010-74](https://www.irs.gov/irb/2010-46_IRB) confirms the pool had no credits to distribute in 2010. All 56 zeros for that year are explicit at the national level.

## Comparison with population shares

As a check, divide each recipient's [IRS population](base.csv) by the total population of that year's recipients and multiply by the sum of published allocations. Four years show differences above $40. The published figures below agree with the original IRS tables. I found no later IRS correction to these allocations.

- **1994.** All 21 [published amounts](https://www.govinfo.gov/content/pkg/GOVPUB-T22-fa6021c1f704388d418436ab95604a13/pdf/GOVPUB-T22-fa6021c1f704388d418436ab95604a13-2.pdf#page=714) match this calculation to the nearest dollar using the [1993 populations](https://www.govinfo.gov/content/pkg/GOVPUB-T22-ead415109da2009feda00f43f5903456/pdf/GOVPUB-T22-ead415109da2009feda00f43f5903456-2.pdf#page=345) instead of the 1994 populations.
- **1999.** [Puerto Rico received $9,762](https://www.irs.gov/pub/irs-irbs/irb99-34.pdf#page=54). Using its earlier population of 3,522,037 from [Notice 94-16](https://www.govinfo.gov/content/pkg/GOVPUB-T22-fa6021c1f704388d418436ab95604a13/pdf/GOVPUB-T22-fa6021c1f704388d418436ab95604a13-1.pdf#page=348) alongside the other recipients' 1999 populations gives $9,761.85. The 3,860,091 figure in [Notice 99-22](https://www.irs.gov/pub/irs-irbs/irb99-19.pdf#page=5) gives $10,683.47. These matches suggest different population dates. The allocation tables do not identify the population inputs.
- **2009.** The [bulletin](https://www.irs.gov/pub/irs-irbs/irb09-39.pdf#page=52) and [separate procedure](https://www.irs.gov/pub/irs-drop/rp-09-40.pdf#page=2) both give California $882,632. The same-year population calculation gives $833,481.44.
- **2011.** The [bulletin](https://www.irs.gov/pub/irs-irbs/irb11-49.pdf#page=16) and [separate procedure](https://www.irs.gov/pub/irs-drop/rp-11-57.pdf#page=2) both give North Carolina $146,051. The same-year population calculation gives $146,007.30.

The 2009 and 2011 differences remain unexplained. Each check uses a fixed annual total, so a difference for one recipient affects the comparison for others. The CSV retains the published dollars throughout.

## Annual checks

The 1,456 rows include 782 positive allocations. Totals sum the published whole-dollar amounts without adjusting for rounding. The source links point to the IRS publications. In HTML bulletins, search for the procedure or notice number.

| Year | IRS source | Recipients | Total dollars |
| --- | --- | ---: | ---: |
| 1992 | [Rev. Proc. 92-73](https://www.govinfo.gov/content/pkg/GOVPUB-T22-ef1df1a16d70d7731bd1a17696f722e7/pdf/GOVPUB-T22-ef1df1a16d70d7731bd1a17696f722e7-2.pdf#page=452) | 20 | 65,811,965 |
| 1993 | [Rev. Proc. 93-32](https://www.govinfo.gov/content/pkg/GOVPUB-T22-ead415109da2009feda00f43f5903456/pdf/GOVPUB-T22-ead415109da2009feda00f43f5903456-2.pdf#page=481) | 7 | 29,677,166 |
| 1994 | [Rev. Proc. 94-54](https://www.govinfo.gov/content/pkg/GOVPUB-T22-fa6021c1f704388d418436ab95604a13/pdf/GOVPUB-T22-fa6021c1f704388d418436ab95604a13-2.pdf#page=714) | 21 | 61,047,550 |
| 1995 | [Rev. Proc. 95-36](https://www.irs.gov/pub/irs-irbs/cb95-02.pdf#page=402) | 40 | 16,587,142 |
| 1996 | [Rev. Proc. 96-51](https://www.irs.gov/pub/irs-irbs/irb96-47.pdf#page=10) | 38 | 6,331,018 |
| 1997 | [Rev. Proc. 97-42](https://www.irs.gov/pub/irs-irbs/irb97-33.pdf#page=57) | 36 | 4,140,413 |
| 1998 | [Rev. Proc. 98-45](https://www.irs.gov/pub/irs-irbs/irb98-34.pdf#page=8) | 41 | 1,276,815 |
| 1999 | [Rev. Proc. 99-33](https://www.irs.gov/pub/irs-irbs/irb99-34.pdf#page=54) | 37 | 652,282 |
| 2000 | [Rev. Proc. 2000-36](https://www.irs.gov/pub/irs-irbs/irb00-37.pdf#page=6) | 37 | 1,177,768 |
| 2001 | [Rev. Proc. 2001-44](https://www.irs.gov/pub/irs-irbs/irb01-35.pdf#page=14) | 19 | 896,929 |
| 2002 | [Rev. Proc. 2002-56](https://www.irs.gov/pub/irs-irbs/irb02-36.pdf#page=7) | 35 | 356,207 |
| 2003 | [Rev. Proc. 2003-67](https://www.irs.gov/irb/2003-34_IRB) | 27 | 6,000,002 |
| 2004 | [Rev. Proc. 2004-52](https://www.irs.gov/irb/2004-34_IRB) | 32 | 6,090,001 |
| 2005 | [Rev. Proc. 2005-36](https://www.irs.gov/irb/2005-28_IRB) | 36 | 6,090,002 |
| 2006 | [Rev. Proc. 2006-38](https://www.irs.gov/irb/2006-39_IRB) | 31 | 6,225,000 |
| 2007 | [Rev. Proc. 2007-55](https://www.irs.gov/irb/2007-33_IRB) | 40 | 6,375,000 |
| 2008 | [Rev. Proc. 2008-57](https://www.irs.gov/irb/2008-41_IRB) | 28 | 4,157,583 |
| 2009 | [Rev. Proc. 2009-40](https://www.irs.gov/irb/2009-39_IRB) | 29 | 4,610,000 |
| 2010 | [Notice 2010-74](https://www.irs.gov/irb/2010-46_IRB) | 0 | 0 |
| 2011 | [Rev. Proc. 2011-57](https://www.irs.gov/irb/2011-49_IRB) | 28 | 3,656,882 |
| 2012 | [Rev. Proc. 2012-42](https://www.irs.gov/irb/2012-46_IRB) | 35 | 2,429,999 |
| 2013 | [Rev. Proc. 2013-31](https://www.irs.gov/irb/2013-38_IRB) | 32 | 2,455,999 |
| 2014 | [Rev. Proc. 2014-52](https://www.irs.gov/irb/2014-38_IRB) | 36 | 2,590,000 |
| 2015 | [Rev. Proc. 2015-49](https://www.irs.gov/irb/2015-41_IRB) | 31 | 2,590,001 |
| 2016 | [Rev. Proc. 2016-52](https://www.irs.gov/irb/2016-42_IRB) | 34 | 2,635,002 |
| 2017 | [Rev. Proc. 2017-54](https://www.irs.gov/irb/2017-42_IRB) | 32 | 2,746,525 |
