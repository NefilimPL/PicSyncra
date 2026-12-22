from PIL import Image

from picsyncra.web.photo_checks import check_photos


def test_minimum_is_per_slot(tmp_path):
    path = tmp_path / "small.png"
    Image.new("RGB", (20, 40)).save(path)
    rules = {"slots": {"01": {"width": 30, "height": 50, "min_ratio": 1,
                              "formats": "JPEG", "max_kb": 0.01}}}
    result = check_photos({"01": path, "02": path}, rules)
    assert len(result["01"]) == 5
    assert "02" not in result
    assert check_photos({"01": path}, {}) == {}


def test_read_error(tmp_path):
    path = tmp_path / "broken.jpg"
    path.write_bytes(b"bad")
    assert "odczytać" in check_photos({"01": path}, {"slots": {"01": {"width": 10}}})["01"][0]


def test_acceptance_and_late_result():
    import os
    import pytest

    if not os.getenv("PICSYNCRA_TEST_EDGE"):
        pytest.skip("Set PICSYNCRA_TEST_EDGE=1 for the Edge browser test")
    from pathlib import Path
    sync_playwright = pytest.importorskip("playwright.sync_api").sync_playwright

    with sync_playwright() as pw:
        try:
            browser = pw.chromium.launch(channel="msedge")
        except Exception as exc:
            pytest.skip(str(exc))
        page = browser.new_page()
        page.set_content('<section id="grid"><article data-slot-prefix="01"></article></section>')
        page.add_script_tag(path=str(Path("picsyncra/web/static/slot-ui.js")))
        page.evaluate("""() => {
            window.slotGrid = document.querySelector("#grid");
            window.state = {settings:{photo_checks:{slots:{"01":{width:30}}}},
                slots:[{prefix:"01"}], files:new Map(), deletedSlots:new Set(), slotRevisions:new Map()};
            window.change = token => {state.files.set("01",{token}); return refreshPhotoChecks()};
            window.requestJson = async () => ({"01":["Mały obraz"]});
            return change("a");
        }""")
        page.locator("button").click()
        page.evaluate("refreshPhotoChecks()")
        assert not page.locator("button").count()
        page.evaluate("change('b')")
        assert page.locator("button").count()
        page.evaluate("""async () => {
            window.requestJson = () => new Promise(resolve => window.finish = resolve);
            const pending = change("c");
            window.requestJson = async () => ({});
            await change("d");
            finish({"01":["Stary wynik"]});
            await pending;
        }""")
        assert not page.locator("button").count()
        browser.close()
