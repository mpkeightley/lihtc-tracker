"""From the repo root, run python tests/check_csv_export.py with Playwright
and its Chromium browser installed. No server, internet or HUD data needed.
"""
import csv
import io
from pathlib import Path
from urllib.parse import urlsplit

from playwright.sync_api import expect, sync_playwright

WEB = Path.cwd() / "web"
FILES = {"/": "index.html", "/src/styles.css": "src/styles.css",
         "/src/utils.js": "src/utils.js", "/src/csv-export.js": "src/csv-export.js"}
FIELDS = ("id,name,address,city,state,county,district,tract,lat,lon,units,adjustedUnits,liUnits,adjustedLiUnits,"
          "yrPis,yrPisUnknown,yrAlloc,yrAllocUnknown,credit,constructionType,"
          "locationApproximate,nearMiss,"
          "locationStatus,locationReason,locationSource,locationReviewed,hudLat,hudLon,hudState,hudAddress,hudCity,hudZip").split(",")


def offline(route):
    # Use the actual controls and scripts. No map, other scripts or external requests.
    url = urlsplit(route.request.url)
    if url.hostname == "tracker.invalid" and url.path in FILES:
        route.fulfill(path=WEB / FILES[url.path])
    else:
        route.abort()


def select_rows(page, ids, years=(1987, 2024), credits=()):
    page.evaluate("""([ids, years, credits]) => {
        const rows = ids.map((id, i) => i === 0
            ? {id, units:220, adjustedUnits:330, liUnits:330, adjustedLiUnits:330}
            : {id, units:null, adjustedUnits:30, liUnits:0, adjustedLiUnits:30});
        const state = {placeKey: 'demo', placeLabel: 'Demo',
                       yearMin: years[0], yearMax: years[1], credits};
        window.dispatchEvent(new CustomEvent('lihtc:filterschange',
            {detail: {combined: rows, yearCredit: rows, state}}));
    }""", [ids, years, credits])


def load(page):
    page.goto("https://tracker.invalid/")
    page.evaluate("""() => window.dispatchEvent(new CustomEvent('lihtc:dataloaded',
        {detail: {meta: {minYrPis: 1987, maxYrPis: 2024}}}))""")
    select_rows(page, ["A1", "B2"])


def download(page, year_note="Unrestricted", credit_note="Unrestricted"):
    with page.expect_download() as event:
        page.locator("#csv-export-btn").click()
    data = event.value.path().read_bytes().decode("utf-8")
    notes, table = data.split("\r\n#\r\n", 1)
    header, *rows = csv.reader(io.StringIO(table))
    lines = notes.splitlines()
    assert f"# Properties in this export: {len(rows)}" in lines
    assert "# Dataset placed-in-service years: 1987-2024" in lines
    assert f"# Placed-in-service year filter: {year_note}" in lines
    assert f"# Credit type filter: {credit_note}" in lines
    assert "adjustedUnits = HUD-adjusted (N_UNITSR, tracker default)" in notes
    assert "liUnits = reported (LI_UNITS, tracker default)" in notes
    print(f"Downloaded {len(header)} fields and {len(rows)} rows")
    return header, rows


def run(page):
    page.set_default_timeout(5000)
    page.route("**/*", offline)
    load(page)
    toggle = page.locator("#csv-columns-toggle-btn")
    button = page.locator("#csv-export-btn")
    message = page.get_by_text("Select at least one variable to download.", exact=True)
    property_id = page.get_by_label("Property ID", exact=True)

    def check_empty():
        expect(toggle).to_be_enabled()
        expect(button).to_be_disabled()
        expect(message).to_be_visible()

    toggle.click()
    page.get_by_role("button", name="None", exact=True).click()
    check_empty()
    page.keyboard.press("Escape")
    check_empty()
    load(page)
    check_empty()
    toggle.click()
    property_id.check()
    expect(message).not_to_be_visible()
    page.keyboard.press("Escape")
    assert download(page) == (["id"], [["A1"], ["B2"]])

    # The real filter controls supply both the selected rows and the filter values.
    select_rows(page, ["A1"], years=(2020, 2020), credits=["9%"])
    assert download(page, "2020", "9%") == (["id"], [["A1"]])
    select_rows(page, ["A1", "B2"], years=(1990, 2021), credits=["4%", "9%"])
    assert download(page, "1990-2021", "4% | 9%") == (["id"], [["A1"], ["B2"]])
    # Selecting every named type still excludes records with unreported credit.
    select_rows(page, ["B2"], credits=["9%", "4%", "Both", "TCEP"])
    assert download(page, credit_note="9% | 4% | Both | TCEP") == (["id"], [["B2"]])
    select_rows(page, [], years=(2019, 2019))
    assert download(page, "2019") == (["id"], [])
    select_rows(page, ["A1", "B2"])

    toggle.click()
    property_id.uncheck()
    check_empty()
    page.get_by_role("button", name="All", exact=True).click()
    page.keyboard.press("Escape")
    expect(message).not_to_be_visible()
    header, rows = download(page)
    assert header == FIELDS
    assert [r[10:14] for r in rows] == [["220", "330", "330", "330"], ["", "30", "0", "30"]]
    assert [row[0] for row in rows] == ["A1", "B2"]
    select_rows(page, [])
    assert download(page) == (FIELDS, [])
    print("CSV export checks passed")


if __name__ == "__main__":
    with sync_playwright() as pw:
        browser = pw.chromium.launch(chromium_sandbox=True)
        run(browser.new_page())
        browser.close()
