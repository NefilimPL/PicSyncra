import sqlite3

from picsyncra.sqlite_store import SqliteStore


def test_upgrade_copy_and_restore(tmp_path):
    old = tmp_path / "old.db"
    copy = tmp_path / "copy.db"
    with sqlite3.connect(old) as source, sqlite3.connect(copy) as target:
        source.execute("CREATE TABLE legacy_marker(value TEXT)")
        source.execute("INSERT INTO legacy_marker VALUES ('ok')")
        source.commit()
        source.backup(target)
        SqliteStore(str(copy)).initialize()
        assert target.execute("SELECT * FROM legacy_marker").fetchone() == ("ok",)
        assert not target.execute("SELECT * FROM web_notifications").fetchall()
        source.backup(target)
        assert target.execute("SELECT * FROM legacy_marker").fetchone() == ("ok",)
        assert not target.execute("SELECT 1 FROM sqlite_master WHERE name='web_notifications'").fetchone()


def test_job_result_survives_restart_owner_only_grouped_and_read(tmp_path):
    from picsyncra.web.user_notifications import Notifications

    path = str(tmp_path / "jobs.db")
    inbox = Notifications(SqliteStore(path))
    job = dict(id="one", owner_id="a", status="completed", entry={"product_id": "P1"},
               result={"ftp": {"error": "secret"}, "sql": {"error": "internal"}})
    inbox.record(job)
    inbox = Notifications(SqliteStore(path))
    assert inbox.list("b") == []
    inbox.read("b", "one")
    item, = inbox.list("a")
    assert item["product_id"] == "P1" and not item["read"]
    assert "FTP" in item["message"] and "SQL" in item["message"]
    assert "secret" not in str(item) and "internal" not in str(item)
    inbox.read("a", "one")
    inbox.record(job)
    assert inbox.list("a") == [dict(item, read=True)]


def test_terminal_snapshot_and_accounts_via_api(tmp_path, monkeypatch):
    from fastapi.testclient import TestClient
    from picsyncra.web import app as web

    account = dict(id="a", enabled=True, username="operator")
    monkeypatch.setattr(web, "_current_user_payload", lambda request: account)
    monkeypatch.setattr(web, "_require_user", lambda request: account["username"])
    monkeypatch.setattr(web, "_persist_process_job", lambda job: None)
    security = dict(web_notifications=True, web_retry=True, editing_mode="warning")
    monkeypatch.setattr(web, "_security_settings", lambda: security)
    monkeypatch.setattr(web, "observability_store", lambda: SqliteStore(str(tmp_path / "web.db")))
    monkeypatch.setattr(web, "find_entry_by_identity", lambda product_id: dict(name="new"))
    job = dict(id="failed", status="failed", owner_id="a", error="internal path")
    web._persist_process_job_snapshot(job, force=True, forget=True)
    client = TestClient(web.create_app())
    url = "/api/me/notifications"
    account["id"] = "b"
    assert client.get(url).json()["items"] == []
    account["id"] = "a"
    response = client.get(url)
    assert response.headers["cache-control"] == "no-store"
    assert "internal" not in response.text
    assert response.json()["items"][0]["job_id"] == "failed"
    assert client.post(url + "/failed/read").is_success
    assert client.get(url).json()["items"][0]["read"]
    security["web_notifications"] = False
    assert client.get(url).status_code == 403
    entry = dict(product_id="P1", name="old")
    assert client.post("/api/me/editing", json=entry).json()["changed"]
    security["editing_mode"] = "off"
    assert not client.post("/api/me/editing", json=entry).json()["changed"]
