"""Offline browser check for unit count explanations. Run from the repository root."""
from pathlib import Path
from urllib.parse import urlsplit

from playwright.sync_api import expect, sync_playwright

WEB = Path("web")


def serve(route):
    url = urlsplit(route.request.url)
    if url.hostname == "tracker.invalid" and url.path in (
        "/index.html", "/src/styles.css", "/src/filters.js", "/src/utils.js"
    ):
        route.fulfill(path=WEB / url.path[1:])
    else:
        route.abort()


def run(page):
    page.route("**/*", serve)
    page.goto("https://tracker.invalid/index.html")
    # Exercise the real summary and filtering logic without map tiles or a network.
    page.evaluate("""() => {
        window.LihtcMap = {setFilteredProperties() {}, getViewState() {}, resetView() {}};
        window.LihtcChoropleth = {applyPropertyFilter() {}, getShadeBy() {}};
        window.LihtcUrlState = {read: () => ({credits: []}), write() {}};
        const properties = [
            {state: "CA", adjustedUnits: 100, liUnits: 0},
            {state: "CT", adjustedUnits: 40, liUnits: null},
            {state: "CT", adjustedUnits: null, liUnits: null}
        ];
        const features = ["CA","CT"].map(state => ({properties: {state, name: state}}));
        window.dispatchEvent(new CustomEvent("lihtc:dataloaded", {detail: {
            properties, meta: {minYrPis: 1987, maxYrPis: 2024}, stateGeojson: {features}
        }}));
    }""")
    total = page.get_by_role("button", name="About HUD-adjusted total units")
    low = page.get_by_role("button", name="About reported low-income units")
    note = page.get_by_role("tooltip")
    expect(page.locator(".unit-measure small")).to_have_text([
        "Unit count unknown for 1 property", "Unit count unknown for 2 properties"
    ])
    total.hover()
    expect(note).to_contain_text("The map counts all 3 properties")
    expect(note).to_contain_text("covers 2 of them")
    expect(note).to_contain_text("apartments at the remaining property is unknown")
    note.hover()
    expect(note).to_be_visible()
    page.keyboard.press("Escape")
    expect(note).to_have_count(0)
    total.focus()
    page.keyboard.press("Tab")
    expect(low).to_be_focused()
    expect(note).to_contain_text("covers 1 of them")
    expect(note).to_contain_text("low-income apartments at the remaining 2 properties is unknown")
    expect(note).to_contain_text("reported zero")
    page.keyboard.press("Escape")
    tip = page.locator("#map-tip")
    expect(tip).to_be_visible()
    page.locator("#map-tip-search").click()
    search = page.get_by_role("combobox", name="Search state, county, or district")
    expect(search).to_be_focused()
    page.locator("#map-tip-search").press("Enter")
    expect(search).to_be_focused()
    search.fill("C")
    expect(search).to_have_attribute("aria-expanded", "true")
    search.press("ArrowDown")
    expect(search).to_have_attribute("aria-activedescendant", "place-option-0")
    expect(page.locator("#place-option-0")).to_have_attribute("aria-selected", "true")
    search.press("ArrowDown")
    expect(search).to_have_attribute("aria-activedescendant", "place-option-1")
    expect(page.locator("#place-option-0")).to_have_attribute("aria-selected", "false")
    search.press("Escape")
    expect(search).to_have_attribute("aria-expanded", "false")
    assert search.get_attribute("aria-activedescendant") is None
    expect(search).to_be_visible()
    search.press("Escape")
    toggle = page.locator("#filters-toggle-btn")
    expect(toggle).to_be_focused()
    expect(toggle).to_have_attribute("aria-expanded", "false")
    page.evaluate("LihtcFilters.selectPlace('state:CA')")
    toggle.click()
    close = page.get_by_role("button", name="Close filters and keep selections")
    expect(close).to_have_attribute("title", "Close filters and keep selections (Esc)")
    close.tap()
    expect(toggle).to_be_focused()
    expect(page.locator("#filter-controls")).to_be_hidden()
    expect(page.locator("#selection-summary-place")).to_have_text("CA")
    expect(tip).to_be_visible()
    expect(note).to_have_count(0)
    low.tap()
    expect(note).to_contain_text("includes every selected property")
    low.tap()
    expect(note).to_have_count(0)
    page.evaluate("LihtcFilters.selectPlace('state:CT')")
    page.set_viewport_size({"width": 375, "height": 812})
    low.tap()
    expect(note).to_contain_text("unknown for both properties")
    expect(note).to_contain_text("The unit total is unavailable")
    box = note.bounding_box()
    assert box["x"] >= 0 and box["x"] + box["width"] <= 375
    page.locator("#app-header").tap()
    expect(note).to_have_count(0)
    print("Unit explanations passed hover, keyboard, tap and filter checks")


if __name__ == "__main__":
    with sync_playwright() as pw:
        browser = pw.chromium.launch(chromium_sandbox=True)
        run(browser.new_page(has_touch=True))
        browser.close()
