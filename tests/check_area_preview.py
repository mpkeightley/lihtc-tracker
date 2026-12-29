"""Offline UI checks with the real ZIP index and artificial HUD and address data."""
from pathlib import Path
from math import pi, log, tan, radians
import json
from playwright.sync_api import sync_playwright, expect

WEB = Path("web")
ROOT = "https://tracker.invalid/"
layers = {"qct": {"GEOID":"01001000100","NAME":"Test tract"},
          "dda": {"DDA_TYPE":"SA","ZCTA5":"00001","DDA_NAME":"Test market","DDA_CODE":"M"}}

def fixture(key, west):
    x = 6378137*radians(west)
    y = 6378137*log(tan(pi/4+radians(39)/2))
    ring = [[x+i,y+j] for i,j in [(0,-500),(1000,-500),(1000,500),(0,500),(0,-500)]]
    return dict(crs={"properties":{"name":"EPSG:3857"}}, features=[dict(properties=layers[key],
                geometry=dict(type="Polygon", coordinates=[ring]))])

def serve(route):
    url = route.request.url
    if url.startswith("https://geocoding.geo.census.gov/"):
        addresses = [dict(matchedAddress="Test "+str(x), coordinates={"x":x,"y":39})
                     for x in [-99.999,-98.999,-95]]
        if "404" in url:
            addresses = []
        return route.fulfill(content_type="application/javascript",
                             body="censusResult("+json.dumps({"result":{"addressMatches":addresses}})+")")
    if not url.startswith(ROOT):
        return route.abort()
    path = WEB / url[len(ROOT):].split("?")[0]
    if path.name == "area-releases.js":
        entry = dict(counts={"qct":1,"dda":1},excludesQct=True,
                     gaps=[dict(zip="04429",title="Test gap",text="Missing area",url="https://example.org")],notice="https://example.org")
        return route.fulfill(content_type="text/javascript",
              body="window.areaReleases="+json.dumps({"2027":entry,"2026":entry}))
    if path.suffix == ".geojson":
        west = -100 if path.stem=="qct" else -99
        if "2026" in url:
            west = -100
        return route.fulfill(json=fixture(path.stem,west))
    return route.fulfill(path=path) if path.is_file() else route.fulfill(status=404)

def test_layout(browser, width):
    p = browser.new_page(viewport={"width":width,"height":810},has_touch=width<730)
    errors = []
    p.on("pageerror",lambda error: errors.append(str(error)))
    p.route("**/*",serve)
    p.goto(ROOT+"areas-2027.html")
    p.set_default_timeout(4500)
    def open_menu():
        if width<730 and not p.locator("aside").is_visible():
            p.click("#toggle")
    def search(text):
        open_menu()
        p.fill("#address",text)
        p.press("#address","Enter")
    open_menu()
    expect(p.locator("#go")).to_be_enabled()
    expect(p.locator("h1")).to_have_text("2027 QCT & DDA Explorer")
    expect(p.locator(".intro")).to_contain_text("does not map individual LIHTC properties")
    expect(p.locator("#address-warning")).to_be_hidden()
    p.locator('[aria-controls="layer-info"]').hover()
    expect(p.locator("#gaps")).to_be_visible()
    p.keyboard.press("Escape")
    expect(p.locator("#gaps")).to_be_hidden()
    info = p.locator('[aria-controls="address-warning"]')
    if width<730:
        info.tap()
        expect(p.locator("#address-warning")).to_be_visible()
        info.tap()
        expect(p.locator("#address-warning")).to_be_hidden()
    info.press("Enter")
    expect(p.locator("#address-warning")).to_be_visible()
    expect(p.locator("#address-warning")).to_contain_text("opposite sides")
    p.keyboard.press("Escape")
    expect(p.locator("#address-warning")).to_be_hidden()
    p.fill("#search","04429")
    expect(p.locator("#results")).to_contain_text("Missing area")
    p.fill("#search","00000")
    expect(p.locator("#results")).to_contain_text("No mapped location")
    p.fill("#search","22039")
    expect(p.locator("#results button")).to_have_count(1)
    expect(p.locator("#results")).to_contain_text("Fairfax Station, VA")
    p.press("#search","Enter")
    expect(p.locator(".leaflet-popup-content").last).to_contain_text("ZIP 22039")
    expect(p.locator("#place")).to_have_value("")
    # Visible map tiles must cover Fairfax Station at a local zoom.
    p.wait_for_function("""() => [...document.querySelectorAll('img.leaflet-tile')].some(tile=>{
      const [z,x,y]=tile.src.split('/').slice(-3).map(v=>parseInt(v));
      const n=2**z, lat=38.756*Math.PI/180;
      return z>=9 && x===Math.floor((180-77.31)/360*n)
        && y===Math.floor((1-Math.asinh(Math.tan(lat))/Math.PI)*n/2);
    })""")
    p.click("#reset")
    open_menu()
    expect(p.locator("#search")).to_have_value("")
    p.fill("#search","00501")
    p.locator("#results button").first.click()
    expect(p.locator(".leaflet-popup-content").last).to_contain_text("approximate")
    search("22039-1234")
    expect(p.locator(".leaflet-popup-content").last).to_contain_text("Fairfax Station")
    p.click("#reset")
    open_menu()
    expect(p.locator("#place")).to_have_value("United States")
    p.fill("#search","Fairfax")
    p.locator("#results button").filter(has_text="Fairfax County, VA").wait_for()
    expect(p.locator("#results")).to_contain_text("Fairfax city, VA")
    p.locator("#results button").filter(has_text="Fairfax County, VA").click()
    expect(p.locator("#outline-name")).to_have_text("Fairfax County, VA")
    paths=p.locator(".leaflet-reference-pane path")
    expect(paths).to_have_count(2)
    expect(paths.last).to_have_attribute("fill","none")
    expect(paths.last).to_have_attribute("stroke-dasharray","8 5")
    open_menu()
    p.uncheck("#sa")
    p.fill("#search","VA-11")
    p.press("#search","Enter")
    expect(p.locator("#outline-name")).to_contain_text("VA-11 · 119th Congress")
    expect(paths).to_have_count(2)
    expect(p.locator("#sa")).not_to_be_checked()
    p.click("#remove-outline")
    expect(paths).to_have_count(0)
    open_menu()
    p.fill("#search","Virginia 1")
    p.press("#search","Enter")
    expect(p.locator("#outline-name")).to_contain_text("VA-01")
    p.click("#reset")
    expect(p.locator("#outline")).to_be_hidden()
    expect(paths).to_have_count(0)
    open_menu()
    for name in ("qct","sa","nm"):
        expect(p.locator("#"+name)).to_be_checked()
        p.uncheck("#"+name)
    search("404 Test Street")
    expect(p.locator("#matches")).to_contain_text("No address matched")
    for i,label in enumerate(["In a QCT","In a metro DDA","No QCT or DDA shown"]):
        search("100 Test St")
        p.locator("#matches button").nth(i).click()
        expect(p.locator(".leaflet-popup-content").last).to_contain_text(label)
        expect(p.locator(".leaflet-popup-content small").last).to_contain_text("Estimated pin")
        expect(p.locator("#matches")).to_contain_text("Test ")
        p.click("#reset")
        expect(p.locator(".leaflet-marker-icon")).to_have_count(0)
        expect(p.locator("#place")).to_have_value("United States")
        expect(p.locator("#address")).to_have_value("")
        expect(p.locator("input:checked")).to_have_count(3)
    open_menu()
    p.select_option("#year","2026")
    expect(p.locator("h1")).to_have_text("2026 QCT & DDA Explorer")
    expect(p.locator("#download-dda")).to_have_attribute("href","data/hud-2026/dda.geojson")
    search("100 Test St")
    p.locator("#matches button").first.click()
    expect(p.locator(".leaflet-popup-content").last).to_contain_text("2026 · In a QCT")
    assert not errors,errors
    p.close()

def test_navigation(browser, width):
    p = browser.new_page(viewport={"width":width,"height":810})
    p.route("**/*",serve)
    p.set_default_timeout(6000)
    def open_nav():
        expect(p.locator("#tracker-links a:not(#tracker-github)")).to_have_text(
            ["Property Map","State Credit Authority","QCT & DDA Explorer","Data Notes"])
        expect(p.locator("#tracker-links [aria-current]")).to_have_css("background-color","rgb(17, 45, 76)")
        expect(p.locator("#tracker-github")).to_have_attribute("href","https://github.com/mpkeightley/lihtc-tracker")
        expect(p.locator("#tracker-github")).to_be_visible()
        assert p.locator("#tracker-links").evaluate("(el)=>el.getBoundingClientRect().right<=innerWidth")
    p.goto(ROOT+"areas-2027.html")
    p.locator(".intro a[href='data-notes.html#area-explorer']").click()
    expect(p.locator("#area-explorer-heading")).to_be_in_viewport()
    expect(p.locator("#area-explorer")).to_contain_text("04429")
    expect(p.locator("#area-explorer")).to_contain_text("does not map individual LIHTC properties")
    p.locator("#area-explorer a[href='areas-2027.html']").click()
    expect(p.locator("h1")).to_have_text("2027 QCT & DDA Explorer")
    for file in ("state-credit-authority.html","data-notes.html","index.html"):
        open_nav()
        expect(p.locator("#tracker-links [aria-current]")).to_have_text("QCT & DDA Explorer")
        p.locator(f'#tracker-links [href^="{file}"]').click()
        p.wait_for_url(ROOT+file+"*")
        expect(p.locator("#tracker-links [aria-current]")).to_be_attached()
        assert p.locator("#tracker-links [aria-current]").get_attribute("href").split("?")[0]==file
        open_nav()
        p.locator('#tracker-links [href="areas-2027.html"]').click()
        expect(p.locator(".intro p")).to_contain_text("Qualified Census Tracts")
    p.close()

if __name__=="__main__":
    with sync_playwright() as pw:
        browser=pw.chromium.launch(chromium_sandbox=True)
        for width in [1280,375]:
            test_layout(browser,width)
            print("Passed",width)
        for width in [1280,931,375]:
            test_navigation(browser,width)
            print("Navigation passed",width)
        browser.close()
