"""Run python tests/check_csv_filenames.py with the same setup as check_csv_export.py."""
from playwright.sync_api import expect, sync_playwright

from check_csv_export import load, offline


def check_file(page, slug, ids, selection="Nationwide", map_only=False):
    today = page.evaluate("new Date().toISOString().slice(0, 10)")
    label = "property" if len(ids) == 1 else "properties"
    expect(page.locator("#csv-export-btn")).to_have_text(f"Download CSV ({len(ids)} {label})")
    with page.expect_download() as event:
        page.locator("#csv-export-btn").click()
    file = event.value
    assert file.suggested_filename == f"lihtc-properties-{slug}-{today}.csv", file.suggested_filename
    notes, table = file.path().read_bytes().decode("utf-8").split("\r\n#\r\n", 1)
    assert f"# Properties in this export: {len(ids)}" in notes.splitlines()
    assert f"# Selection: {selection}" in notes.splitlines()
    area = "Current map view only" if map_only else "Full selection"
    assert f"# Export area: {area}" in notes.splitlines()
    assert table.splitlines() == ["id", *ids]
    print(file.suggested_filename, ids)


def run(page):
    page.set_default_timeout(5000)
    page.route("**/*", offline)
    load(page)
    page.locator("#csv-columns-toggle-btn").click()
    page.get_by_role("button", name="None", exact=True).click()
    page.get_by_label("Property ID", exact=True).check()
    page.keyboard.press("Escape")

    limit = page.get_by_label("Limit CSV to current map view")
    expect(limit).not_to_be_checked()
    # A and C are in bounds. Only A and B belong to the selected state.
    page.evaluate("""() => {
        window.L = {latLng: (lat, lng) => ({lat, lng})};
        window.LihtcMap = {getBounds: () => ({contains: p => p.lat < 2})};
        window.selectArea = (placeKey, placeLabel) => {
            const rows = [{id:'A', lat:1, lon:1}, {id:'B', lat:5, lon:5}];
            const all = [...rows, {id:'C', lat:1, lon:2}];
            const state = {placeKey, placeLabel, yearMin:1987, yearMax:2024, credits:[]};
            window.dispatchEvent(new CustomEvent('lihtc:filterschange',
                {detail:{combined:placeKey ? rows : all, yearCredit:all, state}}));
        };
        selectArea('state:NY', 'New York');
    }""")
    check_file(page, "new-york", ["A", "B"], "New York")
    limit.check()
    check_file(page, "new-york-map-view", ["A"], "New York", map_only=True)
    limit.uncheck()
    page.evaluate("selectArea(null, 'Nationwide')")
    check_file(page, "nationwide", ["A", "B", "C"])
    limit.check()
    check_file(page, "map-view", ["A", "C"], map_only=True)
    page.evaluate("""() => {
        window.LihtcMap.getBounds = () => ({contains: () => false});
        window.dispatchEvent(new CustomEvent('lihtc:moveend'));
    }""")
    check_file(page, "map-view", [], map_only=True)
    limit.uncheck()
    check_file(page, "nationwide", ["A", "B", "C"])
    limit.check()
    load(page)
    expect(limit).not_to_be_checked()


if __name__ == "__main__":
    with sync_playwright() as pw:
        browser = pw.chromium.launch(chromium_sandbox=True)
        run(browser.new_page())
        browser.close()
