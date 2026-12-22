from fastapi.testclient import TestClient
import pytest

from picsyncra.web import app as web


def test_recovery(tmp_path, monkeypatch):
    from picsyncra.web import recovery

    user = {"role": "admin", "username": "ada"}
    options = dict(recovery_enabled=True, recovery_days=30, recovery_mb=1)
    monkeypatch.setattr(web.settings, "AC", str(tmp_path))
    monkeypatch.setattr(web.settings, "l", str(tmp_path / "photos"))
    monkeypatch.setattr(web, "_processing_settings", lambda: options)
    monkeypatch.setattr(web, "_current_user_payload", lambda request: user)
    monkeypatch.setattr(web, "refresh_file_index", lambda: {})
    client = TestClient(web.create_app())
    path = tmp_path / "photos" / "old.jpg"
    path.parent.mkdir()
    path.write_bytes(b"old")
    new = tmp_path / "new.jpg"
    new.write_bytes(b"new")
    protect = recovery.protector(web, "op", "ada", "p1", [], {}, set())
    options["recovery_mb"] = 0
    with pytest.raises(ValueError):
        protect([("01", path, new)])
    assert path.read_bytes() == b"old"
    options["recovery_mb"] = 1
    protect([("01", path, new)])
    new.replace(path)
    item = client.get("/api/recovery").json()["items"][0]
    endpoint = "/api/recovery/" + item["id"] + "/restore"
    user["role"] = "operator"
    assert client.get("/api/recovery").status_code == 403
    assert client.post(endpoint).status_code == 403
    user["role"] = "admin"
    assert client.post(endpoint).status_code == 200
    assert path.read_bytes() == b"old"
    assert len(client.get("/api/recovery").json()["items"]) == 2
    assert client.post(endpoint).status_code == 409
    options["recovery_enabled"] = False
    assert client.get("/api/recovery").status_code == 403
