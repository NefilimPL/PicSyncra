import shutil
from pathlib import Path

import pytest

STATIC = Path(__file__).parents[1] / "picsyncra/web/static"


@pytest.fixture
def panel():
    playwright = pytest.importorskip("playwright.sync_api")
    chrome = shutil.which("chromium") or shutil.which("google-chrome")
    if Path("C:/Program Files/Google/Chrome/Application/chrome.exe").exists():
        chrome = "C:/Program Files/Google/Chrome/Application/chrome.exe"
    with playwright.sync_playwright() as pw:
        if not chrome and not Path(pw.chromium.executable_path).exists():
            pytest.skip("Chrome or Playwright Chromium is required")
        browser = pw.chromium.launch(executable_path=chrome)
        page = browser.new_page()
        errors = []
        page.on("pageerror", lambda error: errors.append(str(error)))

        def serve(route):
            name = route.request.url.split("?")[0].split("/")[-1] or "index.html"
            if name == "app.js":
                js = (STATIC / name).read_text(encoding="utf-8").rsplit("loadBootstrap().catch", 1)[0]
                route.fulfill(body=js, content_type="application/javascript")
            elif (STATIC / name).is_file():
                route.fulfill(path=STATIC / name)
            else:
                route.fulfill(json={})

        page.route("**/*", serve)
        page.goto("http://192.0.2.1/")
        assert not errors
        page.evaluate("""() => {
          state.settings = {web_display:{}};
          state.slots = ["01","02","03"].map(prefix => ({prefix,label:prefix}));
          renderSlots();
        }""")
        yield page
        browser.close()
        assert not errors


def test_swap_and_late_upload(panel):
    panel.evaluate("""() => {
      state.loadedPhotos.set("01",{token:"A"});
      state.loadedPhotos.set("02",{token:"B"});
      moveSlotContent("01","02");
    }""")
    assert panel.evaluate('state.loadedPhotos.get("01").token') == "B"
    undo = panel.locator('[data-slot-prefix="01"] .slot-undo-button')
    assert undo.count() == 1
    undo.evaluate("el => el.click()")
    assert panel.evaluate('[...["01","02"].map(p=>state.loadedPhotos.get(p).token), state.deletedSlots.size]') == ["A", "B", 0]
    panel.evaluate("""() => {
      window.XMLHttpRequest = class extends EventTarget {
        upload = new EventTarget()
        open() {}
        setRequestHeader() {}
        send() { window.pending = this }
      };
      setSlotFile("01",new File(["x"],"a.png",{type:"image/png"}));
      renderSlot("01");
    }""")
    panel.wait_for_function("!!window.pending", timeout=3000)
    undo.evaluate("el => el.click()")
    panel.evaluate('Object.assign(pending,{status:200,response:{token:"late"}}).dispatchEvent(new Event("load"))')
    assert panel.evaluate('[state.loadedPhotos.get("01").token,state.files.size]') == ["A", 0]


def test_history_limit_dependencies_and_cleanup(panel):
    panel.evaluate("""() => {
      state.settings.web_display.slot_undo_limit = 2;
      state.loadedPhotos.set("01",{token:"A"});
      state.loadedPhotos.set("02",{token:"B"});
      moveSlotContent("01","02");
      moveSlotContent("02","03");
    }""")
    first = panel.locator('[data-slot-prefix="01"] .slot-undo-button')
    assert first.is_disabled()
    panel.locator('[data-slot-prefix="03"] .slot-undo-button').evaluate("el => el.click()")
    assert first.is_enabled()
    clear = panel.locator('[data-slot-prefix="02"] .slot-clear-button')
    clear.evaluate("el => el.click()")
    assert panel.locator('[data-slot-prefix="02"] .slot-undo-button').count() == 1
    panel.evaluate('handleProductSubmitError(new Error("offline"))')
    panel.locator('[data-slot-prefix="02"] .slot-undo-button').evaluate("el => el.click()")
    assert panel.evaluate('state.loadedPhotos.get("02").token') == "A"
    panel.evaluate('moveSlotContent("02","03")')
    panel.locator('[data-slot-prefix="03"] .slot-clear-button').evaluate("el => el.click()")
    assert first.count() == 0
    panel.evaluate('fillForm({product_id:"new"});renderSlots()')
    assert panel.locator(".slot-undo-button").count() == 0
    panel.evaluate('moveSlotContent("01","02");resetCurrentDraft()')
    assert panel.locator(".slot-undo-button").count() == 0
    panel.evaluate('state.settings.web_display.slot_undo_limit=0;state.loadedPhotos.set("01",{token:"A"});moveSlotContent("01","02")')
    assert panel.locator(".slot-undo-button").count() == 0


def test_late_product_photo_relocates_undo_with_upload(panel):
    panel.evaluate("""() => {
      state.photosLoading = true;
      setSlotFile("01",new File(["x"],"a.png",{type:"image/png"}));
      applyPhotoPayload([{prefix:"01",local:true,token:"saved"}]);
    }""")
    assert panel.evaluate('state.files.has("02")')
    panel.locator(".slot-undo-button").first.evaluate("button => button.click()")
    assert panel.evaluate('[state.loadedPhotos.get("01")?.token,state.files.size]') == ["saved", 0]


def test_batch_stops_after_product_switch(panel):
    panel.evaluate("""async () => {
      state.webImages = [{url:"one"},{url:"two"}];
      state.webImageSelected = new Set([0,1]);
      cachedWebImagePayload = async image => {
        if (image.url === "one") state.photoLoadRequestId++;
        return {token:"web"};
      };
      await addSelectedWebImagesToSlots();
    }""")
    assert panel.evaluate("state.files.size") == 0


def test_undo_similar_acceptance(panel):
    panel.evaluate("""() => {
      state.similarCandidates.set("01",{id:"s", source_prefix:"01",token:"similar",filename:"abc.png"});
      acceptSimilarCandidate("01");
    }""")
    panel.locator(".slot-undo-button").click()
    assert panel.evaluate('[state.files.size,similarCandidateForSlot("01")?.token]') == [0, "similar"]
