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
