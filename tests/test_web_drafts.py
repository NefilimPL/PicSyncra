from fastapi.testclient import TestClient

from picsyncra.web import app as web


def test_private_drafts_restart(tmp_path, monkeypatch):
    user = {"id": "1", "username": "ala"}
    options = dict(drafts_enabled=True, draft_days=7, draft_mb=1)
    monkeypatch.setattr(web.settings, "AC", str(tmp_path))
    monkeypatch.setattr(web, "_processing_settings", lambda: options)
    monkeypatch.setattr(web, "_current_user_payload", lambda request: user)
    client = TestClient(web.create_app())
    resolve = web._path_from_file_token
    for key in ("first", "second"):
        path = tmp_path / (key + ".jpg")
        path.write_bytes(key.encode())
        monkeypatch.setattr(web, "_path_from_file_token", lambda token: str(path))
        body = {"fields": {"name": key, "ean": ""}, "slots": [
            {"prefix": "02"}, {"prefix": "01", "file": {"token": key, "name": path.name}}]}
        assert client.put("/api/drafts/" + key, json=body).status_code == 200
        path.unlink()
    monkeypatch.setattr(web, "_path_from_file_token", resolve)
    client = TestClient(web.create_app())
    assert len(client.get("/api/drafts").json()["items"]) == 2
    for key in ("first", "second"):
        draft = client.get("/api/drafts/" + key).json()
        assert draft["fields"]["name"] == key
        assert draft["slots"][0] == {"prefix": "02"}
        token = draft["slots"][1]["file"]["token"]
        assert client.get("/api/file", params={"token": token}).content == key.encode()
    options["draft_mb"] = 0
    body = {"fields": {}, "slots": [], "revision": draft["revision"]}
    assert client.put("/api/drafts/second", json=body).status_code == 507
    assert client.get("/api/drafts/second").json()["revision"] == draft["revision"]
    options["draft_mb"] = 1
    assert client.put("/api/drafts/second", json=body).status_code == 200
    assert client.put("/api/drafts/second", json=body).status_code == 409
    from picsyncra.web import drafts
    drafts.completed(tmp_path, {"_draft_owner": "1", "draft_id": "second",
                                "draft_revision": draft["revision"]})
    assert client.get("/api/drafts/second").status_code == 200
    user["id"] = "2"
    assert client.get("/api/drafts").json()["items"] == []
    assert client.get("/api/drafts/first").status_code == 404
    assert client.delete("/api/drafts/first").status_code == 404
    user["id"] = "1"
    options["drafts_enabled"] = False
    assert client.get("/api/drafts/first").status_code == 403
    options["drafts_enabled"] = True
    assert client.delete("/api/drafts/first").status_code == 200
    assert client.get("/api/drafts/first").status_code == 404
