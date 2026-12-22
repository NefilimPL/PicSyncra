from PIL import Image
from test_web_slot_undo import panel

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


def test_duplicate_pairs_share_one_compact_warning(panel):
    panel.evaluate("""async () => {
      state.settings.photo_checks = {duplicates:true};
      for (const prefix of ["01","02","03"]) state.files.set(prefix, {token:prefix});
      requestJson = async () => Object.fromEntries(["01","02","03"].map(prefix =>
        [prefix, ["01","02","03"].filter(other => other !== prefix).map(other => ({other,label:"Duplikat"}))]));
      await refreshPhotoChecks();
    }""")
    first = panel.locator('[data-slot-prefix="01"]')
    assert first.locator(".photo-warning").count() == 1
    first.locator("summary").click()
    first.get_by_text("Zostaw oba").first.click()
    assert panel.locator('[data-slot-prefix="02"] .photo-warning').count() == 1
    assert "03" in first.locator(".photo-warning").inner_text()
    third = panel.locator('[data-slot-prefix="03"]')
    third.locator("summary").click()
    third.get_by_text("Zostaw wszystkie").click()
    assert panel.locator(".photo-warning").count() == 0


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
        page.evaluate("""async () => {
            slotGrid.insertAdjacentHTML("beforeend", '<article data-slot-prefix="02"></article>');
            state.settings.photo_checks.duplicates = true;
            state.slots.push({prefix:"02"});
            state.files.set("02", {token:"other"});
            window.requestJson = async () => ({
                "01":[{other:"02", label:"Duplikat"}], "02":[{other:"01", label:"Duplikat"}]
            });
            await change("e");
        }""")
        page.get_by_text("Zostaw oba").first.click(timeout=2000)
        assert not page.locator("button").count()
        browser.close()


def test_expired_slot_does_not_hide_valid_warnings(tmp_path, monkeypatch):
    from picsyncra.web import app as api

    path = tmp_path / "small.png"
    Image.new("RGB", (10, 10)).save(path)
    def resolve(token):
        if token == "expired":
            raise api.HTTPException(403)
        return str(path)

    monkeypatch.setattr(api, "_require_user", lambda request: "tester")
    monkeypatch.setattr(api, "_path_from_file_token", resolve)
    monkeypatch.setattr(api, "slot_definitions_from_config", lambda cfg: [{"prefix":"01"}, {"prefix":"02"}])
    monkeypatch.setitem(api.config.CONFIG, "photo_checks", {"slots":{"01":{"width":20}, "02":{"width":20}}})
    endpoint = next(r.endpoint for r in api.app.routes if r.path == "/api/photo-checks")
    result = endpoint(None, {"slot_tokens":{"01":"expired", "02":"valid"}})
    assert "odczytać" in result["01"][0]
    assert "20 px" in result["02"][0]


def test_panel_save_does_not_wait_for_photo_checks():
    import os
    from pathlib import Path
    from urllib.parse import urlparse
    import pytest

    if not os.getenv("PICSYNCRA_TEST_EDGE"):
        pytest.skip("Set PICSYNCRA_TEST_EDGE=1 for the Edge browser test")
    sync_playwright = pytest.importorskip("playwright.sync_api").sync_playwright
    static = Path("picsyncra/web/static")

    def serve(route):
        path = urlparse(route.request.url).path
        if path == "/":
            route.fulfill(path=static / "index.html")
        elif path.startswith("/static/") and (static / Path(path).name).is_file():
            route.fulfill(path=static / Path(path).name)
        elif path == "/api/upload-cache":
            route.fulfill(json={"token":"dropped", "name":"demo.png"})
        elif path == "/api/bootstrap":
            route.fulfill(json={"slots":[{"prefix":"01","label":"A"}],
                                "current_user":{"username":"operator"},
                                "photo_checks":{"variants":True,"slots":{}}, "ftp_enabled":False})
        else:
            route.fulfill(json={})

    with sync_playwright() as pw:
        browser = pw.chromium.launch(channel="msedge")
        page = browser.new_page()
        page.route("**/*", serve)
        page.goto("http://panel.test/")
        page.wait_for_selector("#slotGrid .slot-card", timeout=5000)
        assert page.locator("#variantsButton").is_visible()
        page.evaluate("""() => {
            state.lists[fieldListKey.name] = ["Szafa"];
            state.lists[fieldListKey.color1] = ["Biały"];
        }""")
        for field, value in (("name", "Szafa"), ("color1", "Biały")):
            control = page.locator(f'#productForm [name="{field}"]')
            control.click(timeout=3000)
            control.fill(value[:2], timeout=3000)
            control.press("ArrowDown")
            control.press("Enter")
            assert control.input_value() == value
        page.evaluate("""() => {
            resetCurrentDraft();
            state.settings.similar_file_detection = {enabled:true, slot_prefixes:["01"]};
            state.similarCandidates.set("01",{source_color:"Test", filename:"demo.png", token:"candidate"});
            renderSlot("01");
        }""")
        assert "Test" in page.locator(".slot-card").inner_text()
        page.evaluate("""() => {
            state.settings.similar_file_detection.enabled = false;
            resetCurrentDraft();
            const dataTransfer = new DataTransfer();
            dataTransfer.items.add(new File(["test"], "demo.png", {type:"image/png"}));
            slotGrid.querySelector(".slot-preview").dispatchEvent(
                new DragEvent("drop", {bubbles:true, cancelable:true, dataTransfer}));
        }""")
        page.wait_for_function('state.files.get("01")?.token === "dropped"', timeout=4000)
        page.evaluate("resetCurrentDraft()")
        times = page.evaluate("""async () => {
            ensureProductListValues = async () => {};
            trackProcessJob = showQueuedProcess = () => {};
            const times = [];
            for (const enabled of [false, true]) {
                let finished = false, saved = false, started = false;
                requestJson = async url => {
                    if (url === "/api/photo-checks") {
                        started = true;
                        await new Promise(resolve => setTimeout(resolve, 1500));
                        finished = true;
                    }
                    if (url === "/api/process/background") saved = true;
                    return {};
                };
                state.settings.photo_checks.slots = enabled ? {"01":{width:30}} : {};
                state.files.set("01",{token:"token",name:"file.jpg"});
                const pending = refreshPhotoChecks();
                const start = performance.now();
                await submitProductForm();
                times.push(performance.now()-start);
                if (started !== enabled || finished || !saved) throw Error("Save or analysis failed");
                await pending;
            }
            return times;
        }""")
        print("Save dispatch ms (off, delayed)", times)
        page.evaluate("""() => {
            state.settings.slots = state.slots;
            state.currentUser = {username:"admin", role:"admin"};
            settingsSaveButton = (form, build) => {
                window.collectRules = () => build(new FormData(form)).photo_checks;
            };
            renderSettingsSlots();
        }""")
        rules = page.evaluate("""() => {
            settingsOutput.querySelector('[name="duplicates"]').checked = true;
            settingsOutput.querySelector('details [name="height"]').value = 500;
            return collectRules();
        }""")
        assert rules["duplicates"] and rules["slots"]["01"]["height"] == 500
        browser.close()


def test_checks_survive_config_reload():
    from copy import deepcopy
    from unittest.mock import patch
    from picsyncra import config, common

    data = deepcopy(common.DEFAULT_CONFIG)
    data["photo_checks"] = {"slots":{"01":{"width":120, "brightness":True}},
                            "duplicates":True, "variants":True, "last_photo":True}
    with patch.object(config, "_active_sqlite_store", return_value=None), \
         patch.object(config, "_write_json_atomic") as write:
        config.save_config(data, raw_config={})
    saved = write.call_args.args[1]
    restored = config._merge_raw_config(saved, deepcopy(common.DEFAULT_CONFIG))
    assert restored["photo_checks"] == config.normalize_photo_checks(data["photo_checks"])
    assert not restored["photo_checks"]["similarity"]
    assert config.normalize_photo_checks({"slots":{"1":{"width":10}}})["slots"] == {"01":{"width":10}}
