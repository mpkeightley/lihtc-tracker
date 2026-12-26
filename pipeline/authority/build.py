"""Rebuild the checked-in authority CSV and annual checks from archived extracts."""
import csv
from decimal import Decimal
from pathlib import Path

HERE = Path(__file__).resolve().parent
YEARS = range(1987, 2027)
TAX_RULE = "https://www.govinfo.gov/content/pkg/CFR-2024-title26-vol1/xhtml/CFR-2024-title26-vol1-sec1-42-1T.html"
POOL_START = "https://www.govinfo.gov/content/pkg/GOVPUB-T22-ef1df1a16d70d7731bd1a17696f722e7/pdf/GOVPUB-T22-ef1df1a16d70d7731bd1a17696f722e7-1.pdf"
SPECIAL_RULES = {
    1990: "https://www.govinfo.gov/content/pkg/STATUTE-104/pdf/STATUTE-104-Pg1388.pdf#page=475",
    1992: "https://www.govinfo.gov/content/pkg/GOVPUB-T22-ead415109da2009feda00f43f5903456/pdf/GOVPUB-T22-ead415109da2009feda00f43f5903456-1.pdf#page=14",
}
STATE_CODE = {
    "Alabama": "AL",
    "Alaska": "AK",
    "American Samoa": "AS",
    "Arizona": "AZ",
    "Arkansas": "AR",
    "California": "CA",
    "Colorado": "CO",
    "Connecticut": "CT",
    "Delaware": "DE",
    "District of Columbia": "DC",
    "Florida": "FL",
    "Georgia": "GA",
    "Guam": "GU",
    "Hawaii": "HI",
    "Idaho": "ID",
    "Illinois": "IL",
    "Indiana": "IN",
    "Iowa": "IA",
    "Kansas": "KS",
    "Kentucky": "KY",
    "Louisiana": "LA",
    "Maine": "ME",
    "Maryland": "MD",
    "Massachusetts": "MA",
    "Michigan": "MI",
    "Minnesota": "MN",
    "Mississippi": "MS",
    "Missouri": "MO",
    "Montana": "MT",
    "Nebraska": "NE",
    "Nevada": "NV",
    "New Hampshire": "NH",
    "New Jersey": "NJ",
    "New Mexico": "NM",
    "New York": "NY",
    "North Carolina": "NC",
    "North Dakota": "ND",
    "Northern Mariana Islands": "MP",
    "Ohio": "OH",
    "Oklahoma": "OK",
    "Oregon": "OR",
    "Pennsylvania": "PA",
    "Puerto Rico": "PR",
    "Rhode Island": "RI",
    "South Carolina": "SC",
    "South Dakota": "SD",
    "Tennessee": "TN",
    "Texas": "TX",
    "Utah": "UT",
    "Vermont": "VT",
    "Virginia": "VA",
    "Virgin Islands, U.S.": "VI",
    "Washington": "WA",
    "West Virginia": "WV",
    "Wisconsin": "WI",
    "Wyoming": "WY",
}


def require(condition, key):
    if not condition:
        raise ValueError(f"Invalid or unexpected research input at {key}")


def read(path):
    rows = {}
    with (HERE / path).open(encoding="utf-8-sig", newline="") as handle:
        for row in csv.DictReader(handle):
            k = (int(row["calendar_year"]), row["jurisdiction"])
            require(k not in rows, (path, k))
            rows[k] = row
    return rows


def save(path, rows):
    with (HERE / path).open("w", newline="", encoding="utf8") as handle:
        writer = csv.DictWriter(handle, fieldnames=list(rows[0]), lineterminator="\n")
        writer.writeheader()
        writer.writerows(rows)


def build():
    recent = read("lihtc-authority-2018-2026.csv")
    early = read("early-census.csv")
    base, pool = read("base.csv"), read("pool.csv")
    names = sorted(name for y, name in recent if y == 2026)
    code = STATE_CODE
    require(set(code) == set(names) and len(set(code.values())) == 56, "state codes")
    types = {name: recent[2026, name]["jurisdiction_type"] for name in names}
    require([code[n] for n in names if types[n] == "territory"] == ["AS", "GU", "MP", "PR", "VI"],
            "territories")
    states = [name for name in names if types[name] != "territory"]
    for rows, start, end, all_from in [(early, 1987, 1990, 1994), (base, 1991, 2017, 1994),
                                       (pool, 1992, 2017, 1992), (recent, 2018, 2026, 2018)]:
        require(set(rows) == {(y, n) for y in range(start, end + 1)
                             for n in (states if y < all_from else names)}, (start, end))
    base.update(recent)
    pool.update(recent)
    panel, checks = [], []
    for year in YEARS:
        year_rows = []
        for name in names:
            key = (year, name)
            rule = SPECIAL_RULES.get(year, TAX_RULE)
            if year < 1991:
                record = early.get(key, {})
                pop = record.get("census_population", "")
                source = record.get("census_source", "")
                status = "census_reconstruction"
                if year == 1989:
                    status = "census_indirect"
                if year == 1988 and name in ("Hawaii", "Massachusetts"):
                    status = "census_conflict"
                rate, floor = "1.25", ""
            else:
                record = base.get(key, {})
                pop = record.get("irs_population", "")
                source = record.get("population_and_rate_source", "")
                rate, floor = record.get("dollars_per_person", "1.25"), record.get("minimum_dollars", "")
                status = "irs_table"
                if year <= 2017:
                    rule = SPECIAL_RULES.get(year, f"https://www.irs.gov/pub/irs-prior/f8610--{year}.pdf")
                else:
                    rule = source
            require(bool(floor) == (year >= 2001), key)
            amount = branch = ""
            if pop:
                require(int(pop) > 0 and source.startswith("https://"), key)
                product = int(pop) * Decimal(rate)
                amount = max(product, Decimal(floor or 0))
                branch = "minimum" if amount > product else "population"
                if key in base:
                    require(amount == Decimal(record["base_annual_credit_dollars_unrounded"])
                            and record["formula_branch"] == branch
                            and record["jurisdiction_type"] == types[name], key)
            else:
                require(types[name] == "territory" and year < 1994, key)
                status = "unknown_population"
            if year < 1992:
                receipt, pstatus, psource = "", "not_applicable", POOL_START
            else:
                receipt = int(pool[key]["national_pool_credit_dollars"])
                psource = pool[key]["pool_source"]
                require(receipt >= 0 and psource.startswith("https://"), key)
                pstatus = "irs_recipient" if receipt else "not_listed"
                if year == 2010:
                    require(receipt == 0, key)
                    pstatus = "no_pool_available"
            year_rows.append(dict(
                calendar_year=year, state_code=code[name], jurisdiction=name, jurisdiction_type=types[name],
                population=pop, dollars_per_person=rate, minimum_dollars=floor, formula_branch=branch,
                base_annual_credit_dollars_unrounded=amount, base_status=status,
                national_pool_credit_dollars=receipt, pool_status=pstatus,
                population_source=source, formula_source=rule, pool_source=psource))
        require(len({(r["dollars_per_person"], r["minimum_dollars"]) for r in year_rows}) == 1, year)
        values = [r["base_annual_credit_dollars_unrounded"] for r in year_rows if r["state_code"] not in
                  ("AS", "GU", "MP", "PR", "VI")]
        all_amounts = [r["base_annual_credit_dollars_unrounded"] for r in year_rows
                       if r["base_status"] != "unknown_population"]
        receipts = [r["national_pool_credit_dollars"] for r in year_rows if r["pool_status"] != "not_applicable"]
        checks.append(dict(calendar_year=year, dollars_per_person=rate, minimum_dollars=floor,
                           base_rows=len(all_amounts), base_states_dc=sum(values),
                           base_all_56=sum(all_amounts) if len(all_amounts) == 56 else "",
                           pool_recipients=sum(x > 0 for x in receipts) if receipts else "",
                           pool_all_56=sum(receipts) if receipts else "",
                           states_dc_source="IRS" if year >= 1991 else
                           ("Census indirect" if year == 1989 else
                            "Census with two conflicts" if year == 1988 else "Census")))
        panel.extend(year_rows)
    for a, b in [(1990, 1991), (1995, 1996)]:
        for name in states:
            require((early[a, name]["census_population"] if a == 1990 else base[a, name]["irs_population"])
                    == base[b, name]["irs_population"], (name, a, b))
    require(checks[-1]["base_all_56"] == Decimal("1203448750.672"), 2026)
    require(checks[-1]["pool_all_56"] == 7200808, "2026 pool")
    require(len(panel) == 2240 and sum(c["base_rows"] for c in checks) == 2205, "coverage")
    return panel, checks


if __name__ == "__main__":
    panel, checks = build()
    save("../../web/data/authority.csv", panel)
    save("annual-checks.csv", checks)
    save("../../web/data/annual-checks.csv", checks)
    print(f"{len(panel)} jurisdiction-years checked. {len(checks)} annual summaries.")
