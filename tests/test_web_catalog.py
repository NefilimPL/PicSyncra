from picsyncra import web_data as data


def test_catalog_sqlite_thumbnail_and_api_grants(tmp_path, monkeypatch):
    from pathlib import Path
    from PIL import Image
    from fastapi.testclient import TestClient
    from picsyncra.web import app as api
    from picsyncra.sqlite_store import SqliteStore

    store = SqliteStore(str(tmp_path / "products.sqlite"))
    monkeypatch.setattr(data, "_active_sqlite_store", lambda: store)
    monkeypatch.setattr(data, "get_active_store", lambda: store)
    monkeypatch.setattr(data.settings, "AC", str(tmp_path))
    monkeypatch.setattr(data.settings, "l", str(tmp_path))
    monkeypatch.setattr(api, "_require_user", lambda request: "operator")
    monkeypatch.setitem(data.config.CONFIG, "web_catalog", True)
    monkeypatch.setitem(data.config.CONFIG, data.SLOT_DEFS_KEY, [{"prefix": "01"}])
    data.add_user("operator", "example")
    store.save_product_entry({data.NAME_HEADER: "A", data.MODEL_HEADER: "M",
                              data.TYPE_HEADER: "T", data.COLOR1_HEADER: "RED",
                              data.EAN_HEADER: "BRAK-EAN"})
    folder = Path(data.build_product_directory(str(tmp_path), "A", "T", "M", ["RED", "", ""], "NO-LED"))
    folder.mkdir(parents=True)
    Image.new("RGB", (40, 30)).save(folder / "BRAK-EAN_01.jpg")
    index = data.LocalFileIndex(str(tmp_path), str(tmp_path / "files.json"))
    index.refresh_sync()
    monkeypatch.setattr(data, "_get_file_index", lambda **kw: index)
    client = TestClient(api.app)
    assert client.get("/api/products").status_code == 403
    data.update_user("operator", catalog_permissions=["read"])
    row, = client.get("/api/products?no_ean=true").json()["items"]
    assert row["thumbnail"] and row["missing"] == []
    params = {"product_id": row["product_id"]}
    assert client.get("/api/products/thumbnail", params=params).content.startswith(b"\xff\xd8")
    scope = {row["product_id"]: row["version"]}
    for action in ("download", "export", "check"):
        assert client.post("/api/products/bulk?action=" + action, json=scope).status_code == 403
    assert client.post("/api/products/bulk?action=delete", json=scope).status_code == 422
    data.update_user("operator", catalog_permissions=[])
    assert client.get("/api/products/thumbnail", params=params).status_code == 403
    monkeypatch.setattr(api, "_require_user", lambda request: "admin")
    assert set(client.get("/api/products/access").json()["permissions"]) == set(data.CATALOG_PERMISSIONS)
    monkeypatch.setitem(data.config.CONFIG, "web_catalog", False)
    assert client.get("/api/products").status_code == 403



def test_catalog_no_ean_and_paging(monkeypatch):
    entries = [{"product_id": str(i), "name": "Łódź", "ean": "BRAK-EAN" if i % 2 else ""}
               for i in reversed(range(3000))]
    entries.append({"product_id": "x", "name": "Łódź", "ean": "123"})
    monkeypatch.setattr(data, "catalog_entries", lambda: iter(entries))
    monkeypatch.setattr(data, "_load_history_records", lambda: [])
    monkeypatch.setattr(data, "_get_file_index", lambda **kw: None)
    filters = dict(q="łódź", no_ean=True, size=2)
    assert data.catalog_page(**filters)["total"] == 3000
    assert [r["product_id"] for r in data.catalog_page(page=2, **filters)["items"]] == ["10", "100"]
    entries.clear()
    assert data.catalog_page(**filters)["total"] == 0


def test_slot_labels(monkeypatch):
    monkeypatch.setitem(data.config.CONFIG, data.SLOT_DEFS_KEY, [{"prefix": "FRONT"}])
    assert data.catalog_slots() == {"FRONT"}


def test_catalog_history_and_slots(monkeypatch):
    monkeypatch.setattr(data, "catalog_entries", lambda: iter([dict(product_id="a", name="A", ean="123")]))
    monkeypatch.setattr(data, "_load_history_records", lambda: [
        dict(product_id="a", user="Adam", time="2026-12-22 12:00", details={"ftp_error": "timeout"})])
    monkeypatch.setattr(data, "catalog_files", lambda entry, index: {})
    monkeypatch.setitem(data.config.CONFIG, data.SLOT_DEFS_KEY, [{"prefix": "01"}])
    assert data.catalog_page(author="adam", date="2026-12-22", missing=True, errors=True)["total"] == 1
    assert data.catalog_page(author="Jan")["total"] == 0
