from pathlib import Path

from fastapi.testclient import TestClient

from picsyncra.web import app as web


def test_private_drafts_restart(tmp_path, monkeypatch):
    monkeypatch.setenv("PICSYNCRA_WEB_AUTH", "0")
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
    assert client.get("/api/file", params={"token": token}).status_code == 403
    assert client.get("/api/thumbnail", params={"token": token}).status_code == 403
    assert client.get("/api/drafts/first").status_code == 404
    assert client.delete("/api/drafts/first").status_code == 404
    user["id"] = "1"
    options["drafts_enabled"] = False
    assert client.get("/api/drafts/first").status_code == 403
    options["drafts_enabled"] = True
    assert client.delete("/api/drafts/first").status_code == 200
    assert client.get("/api/drafts/first").status_code == 404

def test_original_identity_and_worker_conflict(tmp_path, monkeypatch):
    from picsyncra.web import drafts
    import pytest
    monkeypatch.setattr(web.settings, "AC", str(tmp_path))
    monkeypatch.setattr(web.settings, "l", str(tmp_path / "photos"))
    path = tmp_path / "photos" / "photo.jpg"
    path.parent.mkdir()
    path.write_bytes(b"old")
    product = {"product_id": "p1", "name": "old"}
    monkeypatch.setattr(web, "find_entry_by_identity", lambda **kw: product)
    monkeypatch.setattr(web, "_current_user_payload", lambda request: {"username": "abc"})
    monkeypatch.setattr(web, "_processing_settings", lambda: dict(drafts_enabled=True, draft_days=7, draft_mb=1))
    client = TestClient(web.create_app())
    body = {"fields": product, "slots": [{"prefix": "01", "photo": {"token": web._file_token(str(path))}}]}
    rev = client.put("/api/drafts/x", json=body).json()["revision"]
    photo = client.get("/api/drafts/x").json()["slots"][0]["photo"]
    assert Path(web._path_from_file_token(photo["token"])) == path
    form = {"_draft_owner": "abc", "draft_id": "x", "draft_revision": rev}
    drafts.check_version(web, form)
    product["name"] = "new"
    with pytest.raises(ValueError):
        drafts.check_version(web, form)
    assert client.get("/api/drafts/x").status_code == 409
    drafts.completed(tmp_path, form)
    assert client.get("/api/drafts/x").status_code == 404

def test_fast_submit_persists_latest_revision_before_queue():
    import shutil
    import subprocess
    import pytest
    node = shutil.which("node")
    if not node:
        pytest.skip("Node.js")
    script = """
    const assert = require("node:assert/strict");
    const document = {getElementById: () => ({close(){}, replaceChildren(){}})};
    const state = {currentUser:{id:1}, processing:{drafts_enabled:true, draft_delay:1},
                   slots:[], files:new Map(), csrfToken:"session"};
    const formPayload = () => ({name:"desk"});
    const hasPendingUserChanges = () => true;
    const setInterval = fn => {globalThis.observe = fn; return 1;};
    let saves = 0;
    async function requestJson(path, options) {
      if (path === "/api/drafts") {
        assert.equal(options.headers["X-PicSyncra-CSRF"], "session");
        return {items:[]};
      }
      saves++;
      return {revision:"saved"};
    }
    eval(require("node:fs").readFileSync("picsyncra/web/static/drafts.js", "utf8"));
    (async () => {
      webDrafts.start();
      observe();
      const data = new Map();
      await webDrafts.attach(data);
      assert.equal(data.get("draft_revision"), "saved");
      observe();
      await new Promise(resolve => setTimeout(resolve, 1100));
      assert.equal(saves, 1);
    })();
    """
    subprocess.run([node, "-e", script], check=True, cwd=Path(__file__).resolve().parents[1])
