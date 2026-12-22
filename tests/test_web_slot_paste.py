from test_web_slot_undo import panel


def test_paste_only_into_focused_slot(panel):
    assert not panel.evaluate("isSecureContext")
    panel.evaluate("""() => {
      state.loadedPhotos.set("01",{token:"original"});
      renderSlots();
      window.pasteImages = count => {
        const data = new DataTransfer();
        const canvas = document.createElement("canvas");
        const bytes = Uint8Array.from(atob(canvas.toDataURL().split(",")[1]), c=>c.charCodeAt(0));
        for (let i=0; i<count; i++) data.items.add(new File([bytes], "screen"+i+".png",{type:"image/png"}));
        return document.activeElement.dispatchEvent(new ClipboardEvent("paste",{clipboardData:data,bubbles:true,cancelable:true}));
      };
      productForm.elements.name.focus();
    }""")
    assert panel.evaluate("pasteImages(1)")
    panel.keyboard.insert_text("Nazwa")
    assert panel.evaluate("productForm.elements.name.value") == "Nazwa"
    assert panel.evaluate("state.files.size") == 0
    panel.locator('[data-slot-prefix="01"] .slot-preview').click()
    panel.evaluate('renderSlots();renderSlot("01")')
    assert not panel.evaluate("pasteImages(2)")
    assert panel.evaluate("state.files.size") == 0
    assert not panel.evaluate("pasteImages(1)")
    assert panel.evaluate('state.files.get("01").file.type') == "image/png"
    panel.locator(".slot-undo-button").click()
    assert panel.evaluate('state.loadedPhotos.get("01").token') == "original"


def test_drop_still_works_with_paste_disabled(panel):
    panel.evaluate("""() => {
      state.settings.web_display.slot_paste = false;
      renderSlots();
      const card = slotGrid.firstElementChild;
      const data = new DataTransfer();
      data.items.add(new File(["x"],"photo.png",{type:"image/png"}));
      card.dispatchEvent(new ClipboardEvent("paste",{clipboardData:data,bubbles:true}));
      if (state.files.size) throw Error("paste was enabled");
      card.dispatchEvent(new DragEvent("drop",{dataTransfer:data,bubbles:true,cancelable:true}));
    }""")
    assert panel.evaluate('state.files.get("01").name') == "photo.png"


def test_enter_in_text_fields_still_accepts_suggestions(panel):
    panel.evaluate("""() => {
      state.lists = {names:["Kubek"],colors:["Zielony"]};
      window.submitted = false;
      productForm.addEventListener("submit", () => { submitted = true; });
    }""")
    for field, value in [("name", "Kubek"), ("color1", "Zielony")]:
        control = panel.locator(f'#productForm input[name="{field}"]')
        control.click()
        control.fill(value[:2], timeout=3000)
        control.press("ArrowDown")
        control.press("Enter")
        assert control.input_value() == value
    assert not panel.evaluate("submitted")
