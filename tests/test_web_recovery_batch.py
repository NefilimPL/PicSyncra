from fastapi.testclient import TestClient

from picsyncra.web import app as web, recovery


def test_preview_conflict_restart_permissions(tmp_path, monkeypatch):
    user = {"role": "admin", "username": "ada"}
    options = dict(recovery_enabled=True, recovery_days=30, recovery_mb=1)
    monkeypatch.setattr(web.settings, "AC", str(tmp_path))
    monkeypatch.setattr(web.settings, "l", str(tmp_path / "photos"))
    monkeypatch.setattr(web, "_processing_settings", lambda: options)
    monkeypatch.setattr(web, "_current_user_payload", lambda request: user)
    monkeypatch.setattr(web, "refresh_file_index", lambda: {})
    client = TestClient(web.create_app())
    root = tmp_path / "photos"
    root.mkdir()
    for product in ("a", "b"):
        path = root / product
        path.write_bytes(b"old")
        new = tmp_path / "new"
        new.write_bytes(b"new")
        recovery.archive(web, [("01", path, new)], product, "ala", product)
        new.replace(path)
    api = "/api/recovery/batches"
    ids = [row["id"] for row in client.get("/api/recovery").json()["items"]]
    payload = {"ids": ids}
    user["role"] = "operator"
    assert client.post(api, json=payload).status_code == 403
    user["role"] = "admin"
    batch = client.post(api, json=payload).json()
    assert [row["local"] for row in batch["items"]] == ["ready", "ready"]
    (root / "a").write_bytes(b"external")
    step = api + "/" + batch["id"] + "/next"
    assert client.post(step).json()["remaining"] == 1
    client = TestClient(web.create_app())
    user["role"] = "operator"
    assert client.post(step).status_code == 403
    user["role"] = "admin"
    assert client.get(api).json()["items"][0]["id"] == batch["id"]
    result = client.post(step).json()
    assert result["remaining"] == 0
    assert {row["local"] for row in result["items"]} == {"conflict", "restored"}
    assert all(row[k] == "not_requested" for row in result["items"] for k in ("ftp","sql","pim"))
    assert (root / "a").read_bytes() == b"external"
    assert (root / "b").read_bytes() == b"old"
    assert client.post(step).json() == result
    assert len(client.get("/api/recovery").json()["items"]) == 3
