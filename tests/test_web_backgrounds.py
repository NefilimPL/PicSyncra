"""Personal backgrounds must stay private and leave slot surfaces alone."""
import base64
from io import BytesIO
from pathlib import Path
import subprocess

from PIL import Image
import pytest

from tests.test_web_preferences import URL, client


def picture(fmt="PNG", size=(10, 10)):
    stream = BytesIO()
    Image.new("RGB", size).save(stream, fmt)
    return base64.b64encode(stream.getvalue()).decode()


@pytest.mark.parametrize("fmt", ["JPEG", "PNG", "WEBP"])
def test_background_only_returned_to_owner(client, fmt):
    image = picture(fmt)
    assert client.put(URL, json={"background": "image", "image": image}).status_code == 200
    response = client.get(URL)
    assert response.headers["cache-control"] == "no-store"
    assert response.json()["image"] == image
    assert client.get(URL, headers={"test-user": "b"}).json()["image"] == ""
    client.put(URL, json={})
    assert client.get(URL).json()["image"] == ""


def test_reject_unsafe_preferences(client):
    for image in ("", "garbage", picture("GIF"), picture(size=(5000, 1)), "A" * 2800000):
        assert client.put(URL, json={"background": "image", "image": image}).status_code in (413, 422)
    for invalid in ({"color": "url(foo)"}, {"intensity": 101}, {"motion": "false"}):
        assert client.put(URL, json=invalid).status_code == 422


def test_background_layer_and_motion():
    script = Path("picsyncra/web/static/backgrounds.js")
    subprocess.run(["node", "-e", """
const assert = require("node:assert/strict");
const layer = {style: {setProperty() {}}, dataset: {}};
const media = {matches: false, addEventListener(_, fn) { this.change = fn; }};
global.window = {matchMedia: () => media};
global.document = {
  hidden: false,
  querySelector(selector) { assert.equal(selector, "#personalBackground"); return layer; },
  addEventListener(_, fn) { this.change = fn; }
};
require("./picsyncra/web/static/backgrounds.js");
const paint = window.PicSyncra.paintBackground;
paint({background: "waves", motion: false});
assert.equal(layer.dataset.running, "false");
paint({background: "waves", motion: true});
assert.equal(layer.dataset.running, "true");
document.hidden = true;
document.change();
assert.equal(layer.dataset.running, "false");
document.hidden = false;
media.matches = true;
media.change();
assert.equal(layer.dataset.running, "false");
"""], check=True)
    css = (script.parent / "app.css").read_text(encoding="utf-8")
    assert "background: var(--surface-2)" in css.split(".slot-preview {\n  position: relative;")[1].split("}")[0]


def test_preferences_browser():
    import os

    channel = os.environ.get("PICSYNCRA_TEST_BROWSER")
    if not channel:
        pytest.skip("Set PICSYNCRA_TEST_BROWSER to msedge or chrome for the browser test")
    playwright = pytest.importorskip("playwright.sync_api")
    static = Path("picsyncra/web/static")

    def serve(route):
        path = route.request.url.split("?")[0].removeprefix("http://localhost/")
        if path.startswith("static/") or not path:
            route.fulfill(path=static / (Path(path).name or "index.html"))
        elif path == "api/bootstrap":
            route.fulfill(json={"auth_enabled": True, "current_user": {"id": "a", "role": "user"},
                                "slots": [{"prefix": str(i), "label": "Foto"} for i in range(12)]})
        elif path == "api/me/preferences":
            route.fulfill(json={"background": "aurora", "configured": True})
        else:
            route.fulfill(json={})

    with playwright.sync_playwright() as pw:
        browser = pw.chromium.launch(channel=channel)
        context = browser.new_context()
        context.route("**/*", serve)
        first, second = context.new_page(), context.new_page()
        for page in [first, second]:
            page.set_default_timeout(5000)
            page.goto("http://localhost/")
            page.wait_for_function("personalBackground.dataset.mode === 'aurora'")
        first.evaluate("productForm.elements.name.value = 'Produkt '.repeat(60)")
        for width in [1920, round(1366 / 1.25), 375]:
            first.set_viewport_size({"width": width, "height": 900})
            assert first.evaluate("document.documentElement.scrollWidth <= innerWidth")
            if width == 1920:
                assert first.evaluate("workspaceView.offsetWidth > 1540")
        first.set_viewport_size({"width": 1366, "height": 900})
        first.click("#preferencesButton")
        assert not first.locator('[name="picture"]').is_visible()
        slot = first.locator(".slot-preview").first
        color = slot.evaluate("e => getComputedStyle(e).backgroundColor")
        first.select_option('[name="background"]', "particles")
        assert slot.evaluate("e => getComputedStyle(e).backgroundColor") == color
        first.uncheck('[name="motion"]')
        assert first.evaluate("personalBackground.getAnimations({subtree:true}).length") == 0
        second.click("#logoutButton")
        first.wait_for_function("personalBackground.dataset.mode === 'default' && !preferencesDialog.open")
        browser.close()
