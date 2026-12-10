"""The /admin restyle: the app's Inter font is served locally, and the CSP gained only font-src 'self'."""
import pytest

from app.admin_page import FONT_PATH
from tests.test_moving_geofence import world  # noqa: F401  (fixture)

pytestmark = pytest.mark.asyncio

# The directives /admin had before the restyle (PR #16), plus font-src 'self' and nothing else.
EXPECTED_CSP = {
    "default-src": "'none'",
    "script-src": "'self' 'unsafe-inline' https://www.gstatic.com https://apis.google.com https://unpkg.com",
    "style-src": "'unsafe-inline' https://unpkg.com",
    "img-src": "data: https://tile.openstreetmap.org",
    "font-src": "'self'",
    "connect-src": "'self' https://*.googleapis.com",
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


async def test_csp_gained_only_font_src(world):
    call, _, settings = world
    settings.firebase_web_api_key = "public-web-key"
    page = await call("anyone", "GET", "/../admin")
    csp = dict(part.strip().split(" ", 1) for part in page.headers["Content-Security-Policy"].split(";"))
    frame = csp.pop("frame-src")
    assert csp == EXPECTED_CSP
    assert frame.endswith("https://accounts.google.com") and frame.startswith("https://")
    assert page.headers["X-Frame-Options"] == "DENY" and "noindex" in page.headers["X-Robots-Tag"]
    # Every CDN script and stylesheet keeps its SRI hash; no other third-party script was added.
    assert page.text.count('src="https://') == page.text.count('integrity="sha') - 1 == 3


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
