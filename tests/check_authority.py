"""Offline checks for the authority page, using the repository's actual web assets."""

import csv
import io
from pathlib import Path
from urllib.parse import parse_qs, urlsplit

from playwright.sync_api import expect, sync_playwright

WEB = Path(__file__).resolve().parents[1] / "web"
URL = "https://tracker.invalid/state-credit-authority.html"


def serve(route):
    url = urlsplit(route.request.url)
    path = (WEB / url.path.lstrip("/")).resolve()
    if url.hostname == "tracker.invalid" and WEB in path.parents and path.is_file():
        route.fulfill(path=path)
    else:
        route.abort()


def run(page):
    errors = []
    requests = []
    page.on("pageerror", lambda e: errors.append(str(e)))
    page.on("request", lambda r: requests.append(r.url))
    page.route("**/*", serve)
    page.goto(URL)
    q = page.locator
    year = q("#authority-year")
    place = q("#trend-place")
    expect(place).to_have_accessible_name("Select a state, territory or national total")
    expect(q("#view-0")).to_have_attribute("aria-selected", "true")
    expect(place.locator("option").first).to_have_text("50 states + DC + territories")
    expect(place.locator("option").nth(1)).to_have_text("50 states + DC")
    expect(place).to_have_value("ALL")
    expect(q(".big").first).to_have_text("$1,203,448,751")
    expect(q("#compare-from")).to_have_value("1994")
    assert not any("properties.json" in url or "leaflet" in url for url in requests)
    assert q(".drawing svg").is_visible()
    expect(q("#reconstruction")).to_have_count(0)
    q('[data-span="all"]').click()
    expect(q(".range-note")).to_contain_text("50 states + DC")
    expect(q(".range-note")).to_contain_text("1987–1990")
    expect(q(".range-note .history-toggle button")).to_be_visible()
    expect(q(".history")).to_be_visible()
    assert "L" in q('g[data-series="US"] path[stroke-dasharray="4 4"]').get_attribute("d")
    expect(q('g[data-series="ALL"]')).to_have_count(1)
    q(".scrub").press("Home")
    expect(q(".headline")).to_contain_text("50 states + DC only")
    expect(q(".headline")).to_contain_text("Estimated credit authority")
    expect(q(".headline .big")).to_have_text("$301,345,000")
    expect(q(".scrub")).to_have_attribute("aria-valuetext", "1987 · 50 states + DC only $301,345,000 · Estimated credit authority")
    year.select_option("1994")
    expect(q(".headline .delta")).to_have_count(0)
    q(".tabulate").click()
    expect(q("tbody tr").last.locator("td").first).to_have_text("Unavailable")
    expect(q("tbody tr").last.locator("td").nth(1)).to_have_text("$301,345,000")
    with page.expect_download() as download:
        q(".download").click()
    national = list(csv.DictReader(io.StringIO(download.value.path().read_text(encoding="utf8"))))
    assert len(national) == 40
    assert national[-1]["base_annual_credit_dollars_unrounded"] == ""
    assert float(national[-1]["states_dc_reference_dollars"]) == 301345000
    assert national[-1]["states_dc_reference_status"] == "census_reconstruction"
    assert national[0]["states_dc_reference_dollars"] == ""
    q(".tabulate").click()
    q("#compare-from").select_option("1991")
    expect(q(".history-toggle button")).to_be_hidden()
    year.select_option("1991")
    expect(q(".headline")).to_contain_text("50 states + DC only")
    place.select_option("US")
    year.select_option("2026")
    page.reload()
    expect(place).to_have_value("US")
    expect(q(".big").first).to_have_text("$1,176,754,954")
    expect(q("#compare-from")).to_have_value("1991")
    expect(q("#compare-to")).to_have_value("2026")
    expect(q(".trend-summary .measure-label")).to_have_text("2026 regular formula authority")
    expect(q(".history")).to_be_hidden()
    year.select_option("1991")
    expect(q(".headline")).to_contain_text("vs. 1990 estimate")
    expect(q(".history")).to_be_visible()
    q("#view-1").click()
    expect(q(".pick")).to_be_hidden()
    expect(q(".profiles .delta")).to_have_count(2)
    expect(q(".profiles .delta").last).to_contain_text("vs. 1990 estimate")
    q("#view-0").click()
    year.select_option("2026")
    for span in (5, 10, 20):
        q(f'[data-span="{span}"]').click()
        expect(q(".scrub")).to_have_attribute("min", str(2027 - span))
        expect(q(".scrub")).to_have_attribute("max", "2026")
    q('[data-span="all"]').click()
    expect(q(".range-note")).to_contain_text("dashed line")
    assert "L" in q('.drawing path[stroke-dasharray="4 4"]').get_attribute("d")
    help_button = q(".history-toggle button")
    help_note = q("#estimate-help")
    help_button.hover()
    expect(help_note).to_contain_text("$1.25 per resident")
    expect(help_note).to_be_visible()
    help_note.hover()
    expect(help_note).to_be_visible()
    page.keyboard.press("Escape")
    expect(help_note).to_be_hidden()
    help_button.focus()
    expect(help_note).to_be_visible()
    page.keyboard.press("Escape")
    expect(help_note).to_be_hidden()
    expect(q("#compare-from")).to_have_value("1987")
    expect(q("#compare-to")).to_have_value("2026")
    q("#view-1").click()
    expect(q(".rangeTitle")).to_contain_text("2017–2026")
    expect(q(".drawing rect[data-year]")).to_have_count(20)
    start = q("#compare-from")
    end = q("#compare-to")
    for span in (5, 20, 10):
        q(f'[data-span="{span}"]').click()
        expect(start).to_have_value(str(2027 - span))
        expect(end).to_have_value("2026")
        expect(q(".drawing rect[data-year]")).to_have_count(2 * span)
        expect(q(".periods [aria-pressed=true]")).to_have_text(f"{span}Y")
    q('[data-span="all"]').click()
    expect(q(".rangeTitle")).to_contain_text("1987–2026")
    expect(q(".drawing rect[data-year]")).to_have_count(80)
    expect(q('.drawing rect[data-year="1987"]')).to_have_count(2)
    expect(year).to_have_value("2026")
    expect(q("#compare-0")).to_have_value("CA")
    expect(q("#compare-1")).to_have_value("TX")
    page.reload()
    expect(q(".drawing rect[data-year]")).to_have_count(80)
    q(".scrub").press("Home")
    expect(year).to_have_value("1987")
    q(".tabulate").click()
    expect(q("tbody tr")).to_have_count(40)
    q(".tabulate").click()
    year.select_option("2026")
    end.select_option("1989")
    expect(q(".rangeTitle")).to_contain_text("1987–1989")
    expect(q(".drawing rect[data-year]")).to_have_count(6)
    expect(q(".range-note")).to_contain_text("1987–1989")
    expect(year).to_have_value("2026")
    expect(q(".drawing svg")).not_to_contain_text("2026")
    start.select_option("2000")
    expect(end).to_have_value("2000")
    expect(q(".drawing rect[data-year]")).to_have_count(2)
    q(".scrub").press("Enter")
    expect(year).to_have_value("2000")
    end.select_option("1995")
    expect(start).to_have_value("1995")
    q(".scrub").click()
    expect(year).to_have_value("1995")
    start.select_option("1991")
    year.select_option("2026")
    q("#view-0").click()
    expect(start).to_have_value("1987")
    expect(end).to_have_value("2026")
    end.select_option("1990")
    expect(year).to_have_value("2026")
    expect(q(".drawing circle")).to_have_count(0)
    q(".tabulate").click()
    expect(q("tbody tr")).to_have_count(4)
    expect(q("caption")).to_contain_text("Credit authority estimated from Census Bureau population figures")
    source = q('[data-source-year="1989"]')
    source.press("Enter")
    expect(q("#sources-title")).to_have_text("1989 sources")
    expect(q(".evidence")).to_contain_text("Credit authority estimated from Census Bureau population figures")
    assert "census.gov" in q(".source-links a").first.get_attribute("href")
    page.keyboard.press("Escape")
    expect(source).to_be_focused()
    expect(year).to_have_value("2026")
    with page.expect_download() as event:
        q(".download").click()
    rows = list(csv.DictReader(io.StringIO(event.value.path().read_text(encoding="utf8"))))
    assert [row["calendar_year"] for row in rows] == ["1990", "1989", "1988", "1987"]
    q(".tabulate").click()
    start.select_option("1990")
    expect(q(".drawing circle")).to_have_count(1)
    assert "NaN" not in q(".drawing").inner_html()
    q(".scrub").click()
    expect(year).to_have_value("1990")
    year.select_option("2026")
    start.select_option("1991")
    end.select_option("2026")
    expect(start).to_have_value("1991")
    expect(end).to_have_value("2026")
    q("#view-1").click()
    expect(q(".rangeTitle")).to_contain_text("1991–1995")
    expect(q(".range-note")).to_contain_text("2026")
    expect(q(".profiles .big")).to_have_text(["$134,437,736", "$108,320,749"])
    expect(q(".periods [aria-pressed=true]")).to_have_count(0)
    q("#view-0").click()
    place.select_option("ALL")
    expect(q(".trend-summary .measure-label + .amount .big")).to_have_text("$1,203,448,751")
    expect(q(".facts")).to_contain_text("$7,200,808")
    q('[data-code="CA"]').click()
    expect(q(".headline")).to_contain_text("$134,437,736")
    expect(q(".facts")).to_contain_text("$1,170,974")
    year.select_option("2016")
    q("#view-1").click()
    q("#compare-1").select_option("RI")
    expect(q(".profiles .basis strong")).to_have_text(["Population formula", "State minimum"])
    expect(q(".profiles .big")).to_have_text(["$91,990,322", "$2,690,000"])
    q("#view-0").click()
    year.select_option("2026")
    place.select_option("AK")
    expect(q(".headline .basis strong")).to_have_text("State minimum")
    year.select_option("2000")
    expect(q(".trend-summary .measure-label")).to_have_text("2000 regular formula authority")
    expect(q(".facts")).to_contain_text("No state minimum")
    expect(q(".facts")).to_contain_text("First applied in 2001")
    q("#view-1").click()
    expect(q(".profiles")).to_contain_text("No state minimum before 2001")
    q("#view-0").click()
    expect(q(".headline")).to_contain_text("$774,375")
    q(".scrub").press("ArrowRight")
    expect(q(".headline")).to_contain_text("$2,000,000")
    expect(year).to_have_value("2001")
    q("#view-0").press("ArrowRight")
    expect(q("#view-1")).to_be_focused()
    expect(q("#compare-0")).to_have_value("AK")
    expect(year).to_have_value("2001")
    q("#compare-1").select_option("CA")
    year.select_option("2010")
    expect(q(".profiles")).to_contain_text("No pool available")
    start.select_option("2004")
    end.select_option("2012")
    expect(q(".rangeTitle")).to_contain_text("2004–2012")
    q(".tabulate").click()
    expect(q("tbody tr")).to_have_count(9)
    q('[data-source-year="2009"]').click()
    expect(q("#sources-title")).to_have_text("2009 sources")
    expect(q(".evidence p")).to_have_count(2)
    expect(q(".source-links")).to_contain_text("National Pool")
    q("#year-sources button").click()
    expect(year).to_have_value("2010")
    page.reload()
    expect(q("#view-1")).to_have_attribute("aria-selected", "true")
    expect(q(".chosen")).to_contain_text("2010")
    expect(start).to_have_value("2004")
    expect(end).to_have_value("2012")
    with page.expect_download() as event:
        q(".download").click()
    rows = list(csv.DictReader(io.StringIO(event.value.path().read_text(encoding="utf8"))))
    assert event.value.suggested_filename.endswith("2004-2012.csv")
    assert len(rows) == 18
    with (WEB / "data/authority.csv").open(encoding="utf8") as f:
        source = [r for r in csv.DictReader(f) if r["state_code"] in ("AK", "CA")
                  and 2004 <= int(r["calendar_year"]) <= 2012]
    assert rows == sorted(source, key=lambda r: r["calendar_year"], reverse=True)
    # Leaving the table and returning through navigation restores the chart
    # while preserving both jurisdictions and the selected years.
    expect(q("#tracker-github")).to_have_attribute("target", "_blank")
    expect(q("#tracker-github svg")).to_be_visible()
    q('#tracker-links a[href="data-notes.html"]').click()
    q("#tracker-links a").nth(1).click()
    expect(q(".tabulate")).to_have_text("View table")
    expect(q(".drawing rect[data-year]")).to_have_count(18)
    expect(q(".records")).to_be_hidden()
    expect(q("#compare-0")).to_have_value("AK")
    expect(q("#compare-1")).to_have_value("CA")
    expect(year).to_have_value("2010")
    expect(start).to_have_value("2004")
    expect(end).to_have_value("2012")
    q(".tabulate").click()
    q('[data-jump="1"]').click()
    expect(place).to_have_value("CA")
    expect(year).to_have_value("2010")
    place.select_option("PR")
    year.select_option("1993")
    expect(q(".headline")).to_contain_text("Unavailable")
    expect(q(".facts")).to_contain_text("$0")
    year.select_option("1991")
    expect(q(".facts")).to_contain_text("Not applicable")
    end.select_option("1993")
    expect(q(".empty-range")).to_contain_text("1994 or later")
    end.select_option("1994")
    expect(q(".drawing circle")).to_have_count(1)
    q('[data-span="all"]').click()
    year.select_option("1988")
    place.select_option("HI")
    expect(q(".range-note")).to_be_visible()
    expect(q(".headline")).to_contain_text("Estimated credit authority")
    year.select_option("1991")
    q('[data-span="10"]').click()
    expect(year).to_have_value("1991")
    for width in [1280, 768, 390, 320]:
        page.set_viewport_size({"width": width, "height": 840})
        for view in [0, 1]:
            q(f"#view-{view}").click()
            assert page.evaluate("document.documentElement.scrollWidth <= innerWidth")
            assert q(".drawing svg").is_visible()
            assert q(f"#view-{view}").bounding_box()["height"] >= 44
    q('[data-span="all"]').tap()
    expect(q(".range-note")).to_contain_text("1987–1990")
    help_button.tap()
    expect(help_note).to_be_visible()
    box = help_note.bounding_box()
    assert box["x"] >= 0 and box["x"] + box["width"] <= 320
    help_button.tap()
    expect(help_note).to_be_hidden()
    expect(q("#tracker-github svg")).to_be_visible()
    expect(q("#tracker-links [aria-current]")).to_have_text("State Credit Authority")
    q('#tracker-links a[href="data-notes.html"]').click()
    repo = "https://github.com/mpkeightley/lihtc-tracker"
    expect(q("#disclaimer + #software-version")).to_be_visible()
    expect(q("#software-version a")).to_have_count(3)
    expect(q("#software-version a[href*='github.com']")).to_have_attribute("href", repo)
    expect(q("#tracker-github")).to_have_attribute("href", repo)
    expect(q("#authority-notes")).to_contain_text("$2 million")
    expect(q("#authority-notes")).to_contain_text("Estimated credit authority for 1987–90")
    expect(q("#authority-sources")).to_contain_text("Annual checks")
    expect(q("#location-review")).to_contain_text("13 properties")
    q("#tracker-links a").nth(1).click()
    expect(q("#view-1")).to_have_attribute("aria-selected", "true")
    assert parse_qs(urlsplit(page.url).query)["year"] == ["1991"]
    expect(start).to_have_value("1987")
    page.goto(URL + "?view=compare&from=2014&to=1997&year=1995")
    expect(start).to_have_value("1997")
    expect(end).to_have_value("2014")
    expect(q("#place-notice")).to_be_visible()
    page.goto(URL + "?view=compare&first=PR&second=GU&from=1987&to=1993")
    expect(q(".range-note")).to_contain_text("unavailable before 1994")
    expect(q(".drawing rect[data-year]")).to_have_count(0)
    expect(q(".empty-range")).to_contain_text("1994 or later")
    expect(q(".scrub")).to_be_hidden()
    end.select_option("1994")
    expect(q(".drawing rect[data-year]")).to_have_count(2)
    expect(q(".scrub")).to_be_visible()
    expect(q(".drawing svg")).not_to_contain_text("NaN")
    page.goto(URL + "?early=1")
    expect(place).to_have_value("US")
    expect(start).to_have_value("1987")
    expect(q("#reconstruction")).to_have_count(0)
    page.goto(URL + "?parent=AZ")
    expect(place).to_have_value("ALL")
    expect(q("#place-notice")).to_be_hidden()
    assert "parent" not in parse_qs(urlsplit(page.url).query)
    place.select_option("TX")
    page.route("**/data/authority.csv", lambda r: r.fulfill(status=503))
    page.goto(URL)
    expect(q("#authority-status")).to_contain_text("could not be loaded")
    page.set_viewport_size({"width": 1400, "height": 900})
    map_url = "https://tracker.invalid/index.html"
    page.goto(map_url + "?place=district:AZ-01")
    expect(q("#selection-property-count")).to_have_text("23 properties", timeout=15000)
    authority_link = q("#tracker-links a").nth(1)
    target = parse_qs(urlsplit(authority_link.get_attribute("href")).query)
    assert "parent" not in target and target["state"] == ["TX"]
    page.evaluate("LihtcFilters.selectPlace('state:AZ')")
    assert parse_qs(urlsplit(authority_link.get_attribute("href")).query)["state"] == ["AZ"]
    page.goto(map_url)
    expect(q("#selection-property-count")).to_have_text("55,345 properties", timeout=15000)
    expect(q("#app-header")).not_to_contain_text("55,345")
    expect(page.locator("#tracker-links a:not(#tracker-github)")).to_have_text(
        ["Property Map", "State Credit Authority", "QCT & DDA Explorer", "Data Notes"]
    )
    # The standalone Explorer must never add a property comparison to the map.
    # Unversioned URLs may still return the retired experimental preview.
    for script in ("choropleth", "url-state", "results-list", "detail-panel", "map", "filters"):
        assert any("/src/" + script + ".js?v=" in url for url in requests), script
        assert not any(url.endswith("/src/" + script + ".js") for url in requests), script
    page.evaluate("LihtcDetailPanel.show({name:'Map check', id:'AZA20240004'})")
    expect(q("#detail-panel-content")).to_contain_text("Map check")
    for label in ("QCT", "DDA", "Increase in Basis", "Geographic designations"):
        expect(q("#detail-panel-content")).not_to_contain_text(label)
    page.evaluate("LihtcDetailPanel.hide()")
    assert not any(part in url for url in requests for part in (
        "/designations/", "/designations.js", "/area-map.js", "/data/hud-"))
    # Both coasts and the Keys should fit, with the lower 48 filling at
    # least 90% of one dimension on both desktop and phone.
    national_fit = """(padding = 0) => {
        const map = window.__lihtcMapDebug;
        const nw = map.latLngToContainerPoint([49.38, -124.73]);
        const se = map.latLngToContainerPoint([24.55, -66.95]);
        const size = map.getSize();
        return nw.x >= 0 && nw.y >= 0 && se.x <= size.x && se.y <= size.y &&
            Math.max((se.x - nw.x) / (size.x - padding), (se.y - nw.y) / (size.y - padding)) >= 0.9 &&
            window.__lihtcChoroplethDebug.getActiveTier() === "state";
    }"""
    # Short laptop windows and phones fit the country below zoom 4.
    # Keep all state bubbles on the map, scaled down to limit overlap.
    def bubble_radii():
        return page.evaluate("""() => {
            const radii = [];
            __lihtcMapDebug.eachLayer(layer => {
                if (layer instanceof L.CircleMarker) radii.push(layer.getRadius());
            });
            return radii;
        }""")

    page.wait_for_function(national_fit)
    # On a short window, measure the available space inside the map's
    # 12-pixel margins. Toolbar height varies with the system fonts.
    page.set_viewport_size({"width": 1280, "height": 540})
    page.wait_for_function("() => __lihtcMapDebug.getSize().x === 1280")
    page.wait_for_function(national_fit, arg=24)
    assert page.evaluate("LihtcMap.getViewState().zoom") < 4
    laptop = bubble_radii()
    assert len(laptop) == 56 and 0 < min(laptop) < max(laptop) < 24
    page.set_viewport_size({"width": 390, "height": 844})
    page.wait_for_function("() => __lihtcMapDebug.getSize().x === 390")
    page.wait_for_function(national_fit)
    phone = bubble_radii()
    assert len(phone) == len(laptop) and 0 < min(phone) < max(phone) < max(laptop)
    page.evaluate("LihtcMap.setViewState(40, -75, 7.3)")
    page.wait_for_function("() => new URLSearchParams(location.search).get('z') === '7.3'")
    assert not bubble_radii()
    page.reload()
    page.wait_for_function("() => Math.abs(LihtcMap.getViewState().zoom - 7.3) < 0.001")
    page.set_viewport_size({"width": 1400, "height": 900})
    page.wait_for_function("() => __lihtcMapDebug.getSize().x === 1400")
    assert abs(page.evaluate("LihtcMap.getViewState().zoom") - 7.3) < 0.001
    page.get_by_role("button", name="Reset map to the nationwide view").click()
    page.wait_for_function(national_fit)
    desktop = bubble_radii()
    assert len(desktop) == len(laptop) and max(desktop) == 24
    assert not errors, errors
    print("Authority page checks passed")


if __name__ == "__main__":
    with sync_playwright() as pw:
        browser = pw.chromium.launch(chromium_sandbox=True)
        run(browser.new_page(has_touch=True))
        browser.close()
