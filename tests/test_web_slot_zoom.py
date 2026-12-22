from test_web_slot_undo import panel


def test_slot_source_buttons_fit_below_filename(panel):
    panel.evaluate("""() => {
      state.loadedPhotos.set("01", {local:true, token:"A", ftp:true, ftp_filename:"a.png",
        sql:true, sql_value:"a.png", filename:"a.png"});
      renderSlots();
    }""")
    buttons = panel.locator('[data-slot-prefix="01"] button.slot-badge')
    assert buttons.count() == 3
    assert buttons.evaluate_all("""buttons => buttons.every(button => {
      const area = button.closest(".slot-meta").getBoundingClientRect();
      const bounds = button.getBoundingClientRect();
      return bounds.height >= 24 && bounds.height <= 28 &&
        bounds.left >= area.left + 2 && bounds.bottom <= area.bottom - 2;
    })""")


def test_zoom_cancel_discards_changes(panel):
    panel.evaluate("personalPreferences.load(false)")
    assert not panel.locator(".slots-section #slotZoomEnabled").count()
    panel.click("#preferencesButton")
    assert panel.is_disabled("#slotZoomDelay")
    panel.check("#slotZoomEnabled")
    panel.select_option("#slotZoomScale", "4")
    panel.click("#preferencesCancel")
    panel.click("#preferencesButton")
    assert not panel.is_checked("#slotZoomEnabled")
    assert panel.is_disabled("#slotZoomScale")
    assert panel.input_value("#slotZoomScale") == "2"


def test_zoom_discards_late_preview_and_clamps_to_viewport(panel):
    panel.evaluate("""() => {
      state.loadedPhotos.set("01",{ftp:true, ftp_filename:"a.png",is_image:true});
      state.loadedPhotos.set("02",{local:true,token:"B",url:"/large-b",thumb_url:"/thumb",is_image:true});
      renderSlots();
      window.requests = 0;
      requestJson = () => new Promise(resolve => {
        requests++;
        window.finishFtp = () => resolve({url:"/large-a",token:"A"});
      });
    }""")
    panel.route("**/large-*", lambda route: route.fulfill(
        body='<svg xmlns="http://www.w3.org/2000/svg" width="600" height="600"/>',
        content_type="image/svg+xml"))
    a = panel.locator('[data-slot-prefix="01"] .slot-preview')
    b = panel.locator('[data-slot-prefix="02"] .slot-preview')
    a.hover()
    panel.wait_for_timeout(600)
    assert panel.evaluate("requests") == 0
    assert panel.locator("#slotZoomEnabled").count() == 1
    panel.evaluate("personalPreferences.load(false)")
    panel.click("#preferencesButton", timeout=2500)
    panel.locator("#slotZoomEnabled").check()
    panel.select_option("#slotZoomDelay", "150")
    panel.click("#preferencesForm [type=submit]")
    a.hover()
    assert panel.evaluate("requests") == 0
    for _ in range(5):
        a.dispatch_event("mousemove", {"clientX": 35, "clientY": 40})
        panel.wait_for_timeout(45)
    assert panel.evaluate("requests") == 0
    panel.wait_for_function("requests === 1", timeout=2500)
    b.hover()
    lens = panel.locator(".slot-zoom-lens")
    lens.wait_for(state="visible", timeout=2500)
    panel.evaluate("finishFtp()")
    assert lens.evaluate('el => el.src.endsWith("/large-b")')
    for x, y in [(1, 1), (1279, 1), (1, 719), (1279, 719)]:
        b.dispatch_event("mousemove", {"clientX": x, "clientY": y})
        box = lens.bounding_box()
        assert 0 <= box["x"] <= 1280 - box["width"]
        assert 0 <= box["y"] <= 720 - box["height"]
    b.dispatch_event("dragover", {"dataTransfer": panel.evaluate_handle("new DataTransfer()")})
    assert not lens.is_visible()
    panel.evaluate('state.loadedPhotos.get("02").url="/missing";renderSlot("02")')
    a.hover()
    b.hover()
    panel.wait_for_timeout(300)
    assert not lens.is_visible()


def test_zoom_keeps_accounts_separate_after_reload(panel):
    panel.evaluate('state.currentUser={id:"operator",role:"operator"};renderSlots()')
    panel.evaluate("personalPreferences.load(false)")
    panel.click("#preferencesButton", timeout=2500)
    panel.locator("#slotZoomEnabled").check()
    panel.select_option("#slotZoomScale", "4")
    panel.click("#preferencesForm [type=submit]")
    panel.evaluate('state.currentUser={id:"admin",role:"admin"};renderSlots()')
    assert not panel.is_checked("#slotZoomEnabled")
    panel.reload()
    panel.evaluate('state.currentUser={id:"operator",role:"operator"};renderSlots([])')
    assert panel.is_checked("#slotZoomEnabled")
    assert panel.input_value("#slotZoomScale") == "4"
