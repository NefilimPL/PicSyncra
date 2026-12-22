from pathlib import Path
from urllib.parse import urlsplit

import pytest

from picsyncra import config
from picsyncra.sqlite_store import SqliteStore
from picsyncra.config import normalize_web_display_settings


STATIC = Path(__file__).resolve().parents[1] / "picsyncra/web/static"


def test_help_settings_keep_only_public_text():
    settings = normalize_web_display_settings({"help": {
        "enabled": False, "secret": "private",
        "slots": {"A": {"hint": " Front ", "example": "x" * 300, "secret": "private"}},
    }})
    assert settings["help"] == {
        "enabled": False,
        "slots": {"A": {"hint": "Front", "example": "x" * 240}},
    }
    assert normalize_web_display_settings(settings) == settings


def test_help_uses_canonical_slot_ids():
    display = normalize_web_display_settings({"help": {"slots": {"1": {"hint": "Front"}}}})
    assert display["help"]["slots"] == {"01": {"hint": "Front"}}


def test_help_survives_sqlite_reload(tmp_path, monkeypatch):
    path = tmp_path / "panel.sqlite"
    store = SqliteStore(path)
    monkeypatch.setattr(config, "_active_sqlite_store", lambda: store)
    display = {"time_zone": "UTC", "help": {"enabled": False, "slots": {"01": {"hint": "Front"}}}}
    store.save_config({"web_display": display})
    loaded = config.load_config(interactive=False)
    config.save_config(loaded)
    store = SqliteStore(path)
    assert config.load_config(interactive=False)["web_display"] == display


@pytest.fixture(scope="module")
def browser():
    api = pytest.importorskip("playwright.sync_api")
    with api.sync_playwright() as driver:
        try:
            instance = driver.chromium.launch()
        except api.Error:
            try:
                instance = driver.chromium.launch(channel="msedge")
            except api.Error:
                pytest.skip("Install Playwright Chromium or Edge")
        yield instance
        instance.close()


@pytest.mark.parametrize("role", ["user", "admin"])
def test_help_search_and_read_only_tour(browser, role):
    page = browser.new_page()
    page.set_default_timeout(10000)
    writes = []
    saved = []
    configuration_reads = []
    errors = []
    page.on("pageerror", lambda error: errors.append(str(error)))
    payload = {
        "current_user": {"role": role, "username": "demo"},
        "slots": [{"prefix": "A", "label": "Front"}],
        "similar_file_detection": {"enabled": False},
        "pimcore": {"enabled": False},
        "web_display": {"help": {"slots": {"A": {"hint": "<b>Test</b>", "example": "Foto 1"}}}},
    }

    def respond(route):
        path = urlsplit(route.request.url).path
        if path == "/" or path.startswith("/static/"):
            return route.fulfill(path=STATIC / (Path(path).name or "index.html"))
        if route.request.method != "GET":
            writes.append(path)
        if path.startswith("/api/settings") and route.request.method == "GET":
            configuration_reads.append(path)
        if path == "/api/settings" and route.request.method == "POST":
            saved.append(route.request.post_data_json)
            payload.update(saved[-1])
        route.fulfill(json=payload if path in ("/api/bootstrap", "/api/settings") else {})

    page.route("**/*", respond)
    page.goto("http://panel.test/")
    page.wait_for_selector(".slot-card")
    assert not errors
    page.locator('[name="name"]').first.evaluate("input => input.value = 'Demo'")
    page.evaluate("state.files.set('A', new File(['test'], 'front.jpg')); renderSlots()")
    snapshot = """() => [Array.from(new FormData(productForm)), state.files.get('A')?.name,
                          [...state.files.keys()], [...state.slotSources], [...state.deletedSlots]]"""
    before = page.evaluate(snapshot)
    writes.clear()
    assert page.locator("#helpButton").is_visible()
    page.click("#helpButton")
    results = page.locator("#helpResults")
    assert ("Ustawienia" in results.inner_text()) == (role == "admin")
    assert "PODOBNE" not in results.inner_text()
    assert "PIM" not in results.inner_text()
    for language, phrase in [("en", "without EAN"), ("uk", "без EAN"), ("pl", "bez EAN")]:
        page.select_option("#helpLanguage", language)
        page.fill("#helpSearch", phrase.lower())
        assert phrase in results.inner_text()
        assert "Aktualizuj" in results.inner_text()
        assert "Foto 1" not in results.inner_text()
    page.fill("#helpSearch", "foto")
    assert "<b>Test</b>" in results.inner_text()
    page.click("#helpStart")
    page.click("#helpNext")
    page.click("#helpSkip")
    assert not page.locator("#helpDialog").is_visible()
    assert before == page.evaluate(snapshot)
    assert not writes
    assert not errors
    page.click(".slot-help")
    assert "Foto 1" in results.inner_text()
    page.click("#helpSkip")
    assert page.locator('.topnav button', has_text="ustawienia").count() == 1
    page.click("#preferencesButton")
    assert page.locator("#preferencesForm #slotZoomEnabled").is_visible()
    assert page.locator('[data-modal="settings"]').is_visible() == (role == "admin")
    assert not configuration_reads
    if role == "admin":
        page.check("#slotZoomEnabled")
        page.click('[data-modal="settings"]')
        page.click("#showPersonalSettings")
        assert page.is_checked("#slotZoomEnabled")
        assert page.locator("#preferencesDialog").is_visible()
        page.click('[data-modal="settings"]')
        page.click('[data-settings-tab="slots"]')
        page.click(".slot-help-fields summary")
        page.fill('[name="slot_hint"]', "New")
        page.uncheck('[name="help_enabled"]')
        page.click('#settingsOutput button[type="submit"]')
        page.wait_for_selector("#helpButton", state="hidden")
        assert configuration_reads.count("/api/settings") == 1
        assert saved[-1]["web_display"]["help"] == {
            "enabled": False, "slots": {"A": {"hint": "New", "example": "Foto 1"}}
        }
    else:
        payload["web_display"]["help"]["enabled"] = False
    page.reload()
    page.wait_for_selector(".slot-card")
    assert not page.locator("#helpButton").is_visible()
    assert not page.locator(".slot-help").count()
    payload["web_display"]["help"]["enabled"] = True
    payload["similar_file_detection"] = {"enabled": True, "slot_prefixes": ["A"]}
    payload["pimcore"] = {"enabled": True}
    payload["product_fields"] = {"ean": {"enabled": False}}
    page.reload()
    page.click("#helpButton")
    assert "PODOBNE" in results.inner_text()
    assert "PIM" not in results.inner_text()
    assert "Zostaw pole EAN" not in results.inner_text()
    assert not errors
    payload["product_fields"] = {"ean": {"enabled": True, "required": True}}
    page.reload()
    page.click("#helpButton")
    assert "PIM" in results.inner_text()
    assert "bez ean" not in results.inner_text().lower()
    assert "Aktualizuj" in results.inner_text()
    page.close()
