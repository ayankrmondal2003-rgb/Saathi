"""The /admin look: the app's Inter font served locally, Google Maps instead of Leaflet, and an exact CSP."""
import pytest

from app.admin_page import FONT_PATH
from tests.test_moving_geofence import world  # noqa: F401  (fixture)

pytestmark = pytest.mark.asyncio

# Exactly these directives: Firebase (SRI-pinned), the Google Maps JavaScript API and its tiles, fonts and workers.
EXPECTED_CSP = {
    "default-src": "'none'",
    "script-src": "'self' 'unsafe-inline' 'wasm-unsafe-eval' https://www.gstatic.com https://apis.google.com "
                  "https://maps.googleapis.com",
    "style-src": "'unsafe-inline' https://fonts.googleapis.com",
    "img-src": "data: blob: https://*.googleapis.com https://*.gstatic.com https://*.google.com https://*.ggpht.com",
    "font-src": "'self' https://fonts.gstatic.com",
    "connect-src": "'self' https://*.googleapis.com https://*.google.com https://www.gstatic.com",
    "worker-src": "blob:",
    "base-uri": "'none'",
    "form-action": "'none'",
}


async def test_font_route_serves_the_apps_inter(world):
    call, _, _ = world
    font = await call("anyone", "GET", "/.." + FONT_PATH)
    assert font.status_code == 200
    assert font.headers["content-type"] == "font/ttf"
    assert "max-age=31536000" in font.headers["cache-control"] and "immutable" in font.headers["cache-control"]
    assert font.content[:4] == b"\x00\x01\x00\x00"  # TrueType
    page = await call("anyone", "GET", "/../admin")
    assert f'url({FONT_PATH}) format("truetype")' in page.text


async def test_csp_is_exactly_firebase_and_google_maps(world):
    call, _, settings = world
    settings.firebase_web_api_key = "public-web-key"
    page = await call("anyone", "GET", "/../admin")
    csp = dict(part.strip().split(" ", 1) for part in page.headers["Content-Security-Policy"].split(";"))
    frame = csp.pop("frame-src")
    assert csp == EXPECTED_CSP
    assert frame.endswith("https://accounts.google.com") and frame.startswith("https://")
    assert page.headers["X-Frame-Options"] == "DENY" and "noindex" in page.headers["X-Robots-Tag"]
    # The only static third-party scripts are Firebase's, SRI-pinned; Maps is loaded by the page itself on first use.
    assert page.text.count('src="https://') == page.text.count('integrity="sha384-') == 2
    for gone in ("leaflet", "unpkg", "openstreetmap.org/{z}", "tile.openstreetmap"):
        assert gone not in page.text.lower()
    assert page.headers["Referrer-Policy"] == "strict-origin"  # Maps browser keys are checked against the origin


async def test_map_unavailable_without_a_key_and_key_injection(world):
    call, _, settings = world
    page = await call("anyone", "GET", "/../admin")
    assert '"key": "", "mapId": ""' in page.text and "Map unavailable – Google Maps key not set" in page.text
    settings.google_maps_browser_key = "browser-key-<x>"
    settings.google_maps_map_id = "map123"
    page = (await call("anyone", "GET", "/../admin")).text
    assert '"key": "browser-key-\\u003cx>", "mapId": "map123"' in page  # can't close the script tag
    assert "libraries=marker&loading=async&callback=__maitriMapsReady" in page


async def test_theme_switch_and_app_artwork(world):
    call, _, _ = world
    page = (await call("anyone", "GET", "/../admin")).text
    for theme in ("system", "light", "dark"):
        assert f"data-theme={theme}" in page
    assert "maitri-admin-theme" in page and "localStorage" in page
    assert "#FFF9FA" in page and "#19151B" in page and "#B82055" in page and "#FF9CBE" in page
    assert 'aria-current' in page and "prefers-reduced-motion" in page


async def test_rail_is_a_floating_card_without_a_divider_line(world):
    call, _, _ = world
    page = (await call("anyone", "GET", "/../admin")).text
    css = page.split("<style>", 1)[1].split("</style>", 1)[0]
    wide = css.split("@media (min-width:900px){", 1)[1].split("@media (max-width:899.98px)", 1)[0]
    assert "border-right" not in wide and "linear-gradient(var(--divider)" not in css
    assert "border-radius:24px" in wide and "background:var(--surface)" in wide and "margin:12px" in wide
    assert "position:sticky" in wide and "calc(100vh - 24px)" in wide
    # The phone bottom bar keeps its look (top line included).
    phone = css.split("@media (max-width:899.98px){", 1)[1]
    assert "position:fixed" in phone and "border-top:1px solid var(--divider)" in phone
