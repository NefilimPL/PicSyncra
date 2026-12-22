from picsyncra import web_data as data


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


def test_catalog_history_and_slots(monkeypatch):
    monkeypatch.setattr(data, "catalog_entries", lambda: iter([dict(product_id="a", name="A", ean="123")]))
    monkeypatch.setattr(data, "_load_history_records", lambda: [
        dict(product_id="a", user="Adam", time="2026-12-22 12:00", details={"ftp_error": "timeout"})])
    monkeypatch.setattr(data, "catalog_files", lambda entry, index: {})
    monkeypatch.setitem(data.config.CONFIG, data.SLOT_DEFS_KEY, [{"prefix": "01"}])
    assert data.catalog_page(author="adam", date="2026-12-22", missing=True, errors=True)["total"] == 1
    assert data.catalog_page(author="Jan")["total"] == 0
