"""Account-scoped web preferences."""
import pytest
from fastapi.testclient import TestClient

from picsyncra.web import app as web

URL = "/api/me/preferences"


@pytest.fixture
def client(monkeypatch, tmp_path):
    monkeypatch.setattr(web.storage_settings, "resolve_sqlite_path", lambda: str(tmp_path / "test.db"))
    monkeypatch.setattr(web, "_auth_enabled", lambda: True)
    monkeypatch.setattr(web, "_current_user", lambda request: request.headers.get("test-user"))
    monkeypatch.setattr(web, "find_user", lambda name: {"id": name, "username": name, "role": "user"})
    monkeypatch.setattr(web, "_record_active_client", lambda *args: None)
    return TestClient(web.app, headers={"test-user": "a", "X-Requested-With": "XMLHttpRequest"})


def test_same_browser_separate_accounts_and_second_device(client):
    assert client.get(URL).json()["configured"] is False
    assert client.put(URL, json={"theme": "dark"}).status_code == 200
    client.headers["test-user"] = "b"
    assert client.get(URL).json()["theme"] == "light"
    assert client.put(URL, json={"user_id": "a", "theme": "light"}).status_code == 422
    assert client.put(URL, json={"theme": "invalid"}).status_code == 422
    assert client.get("/api/settings").status_code == 403
    device = TestClient(web.app, headers={"test-user": "a"})
    assert device.get(URL).json()["theme"] == "dark"
    client.headers["test-user"] = "a"
    assert client.put(URL, json={}).status_code == 200
    assert client.get(URL).json()["theme"] == "light"
    assert client.get(URL).json()["configured"] is True


def test_no_shared_preferences_without_auth(client, monkeypatch):
    assert TestClient(web.app).get(URL).status_code == 401
    monkeypatch.setattr(web, "_auth_enabled", lambda: False)
    assert client.get(URL).status_code == 403
    assert client.put(URL, json={}).status_code == 403


def test_migration_from_v17_keeps_product_indexes(tmp_path, monkeypatch):
    from picsyncra import sqlite_store

    path = str(tmp_path / "old.db")
    store = sqlite_store.SqliteStore(path)
    store.initialize()
    with store.connection() as conn:
        conn.execute("DROP TABLE web_preferences")
        conn.execute("DELETE FROM schema_version WHERE version > 17")
        conn.execute("INSERT OR IGNORE INTO schema_version VALUES (17, '2026-12-22')")
        conn.execute("PRAGMA user_version=17")
    monkeypatch.setattr(sqlite_store, "_migrate_product_entry_search_keys",
                        lambda conn: pytest.fail("unnecessary product migration"))
    restored = sqlite_store.SqliteStore(path)
    restored.initialize()
    with restored.connection() as conn:
        assert conn.execute("SELECT COUNT(*) FROM web_preferences").fetchone()[0] == 0
        assert conn.execute("PRAGMA integrity_check").fetchone()[0] == "ok"
