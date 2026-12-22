import threading
import zipfile

import pytest
from fastapi import HTTPException
from openpyxl import load_workbook

from picsyncra.web import bulk
from picsyncra import web_data as data


@pytest.fixture
def batch(tmp_path, monkeypatch):
    entries = {pid: dict(product_id=pid, name="=1+1", ean="") for pid in ("a", "b")}
    monkeypatch.setattr(data.settings, "AC", str(tmp_path))
    monkeypatch.setattr(data.settings, "l", str(tmp_path))
    monkeypatch.setattr(data, "find_entry_by_identity", lambda product_id: entries.get(product_id))
    monkeypatch.setattr(data, "_get_file_index", lambda **kw: None)
    monkeypatch.setattr(data, "catalog_files", lambda entry, index: {"01": tmp_path / "01.jpg"})
    monkeypatch.setattr(data, "catalog_slots", lambda: {"01", "02"})
    monkeypatch.setattr(bulk, "allowed", lambda *args: True)
    (tmp_path / "01.jpg").write_bytes(b"photo")
    return entries, {pid: data.catalog_version(entry) for pid, entry in entries.items()}


def test_locked_account_and_retry(monkeypatch):
    monkeypatch.setitem(data.config.CONFIG, "web_catalog", True)
    monkeypatch.setattr(data, "find_user_by_id", lambda _: dict(enabled=True, locked=True, role="admin"))
    assert not bulk.allowed("owner", "export")
    assert bulk.failed(dict(scope={"a": "x", "b": "y"}, status="error",
                            results={"a": "ok", "b": "error"})) == {"b": "y"}


def test_photo_version(batch, tmp_path):
    entries, _ = batch
    files = {"01": tmp_path / "01.jpg"}
    version = data.catalog_version(entries["a"], files)
    files["01"].write_bytes(b"replacement")
    assert version != data.catalog_version(entries["a"], files)


def test_restart_does_not_repeat_interrupted_work(batch, monkeypatch):
    _, scope = batch
    job = bulk.prepare("owner", "check", scope)
    monkeypatch.setattr(bulk, "INSTANCE", "next-process")
    restored = bulk.read("owner", job["id"])
    assert restored["status"] == "interrupted"
    assert restored["scope"] == scope


def test_frozen_scope_and_conflict(batch, tmp_path):
    entries, scope = batch
    job = bulk.prepare("owner", "export", scope)
    entries["c"] = dict(product_id="c")
    entries["b"]["name"] = "changed"
    bulk.run(job, threading.Event())
    assert job["results"] == {"a": "ok", "b": "conflict"}
    assert bulk.read("owner", job["id"])["scope"] == scope
    book = load_workbook(bulk.artifact(job))
    assert book.active["B2"].data_type == "s"
    assert book.active.max_row == 2


def test_revocation_and_cancel(batch, monkeypatch):
    entries, _ = batch
    scope = {pid: data.catalog_version(entry, data.catalog_files(entry, None)) for pid, entry in entries.items()}
    job = bulk.prepare("owner", "download", scope)
    monkeypatch.setattr(bulk, "allowed", lambda *args: not job["results"])
    bulk.run(job, threading.Event())
    assert job["status"] == "denied"
    assert list(job["results"]) == ["a"]
    assert not bulk.artifact(job).exists()
    cancel = threading.Event()
    cancel.set()
    job = bulk.prepare("owner", "check", scope)
    bulk.run(job, cancel)
    assert job["status"] == "cancelled" and not job["results"]


def test_limits_retry_and_zip(batch, monkeypatch, tmp_path):
    entries, scope = batch
    for invalid in ({}, {str(i): "v" for i in range(101)}):
        with pytest.raises(HTTPException):
            bulk.prepare("owner", "check", invalid)
    monkeypatch.setattr(data, "catalog_files", lambda entry, index:
                        {"01": tmp_path / "01.jpg"} if entry["product_id"] == "a" else {})
    scope["a"] = data.catalog_version(entries["a"], data.catalog_files(entries["a"], None))
    job = bulk.prepare("owner", "download", scope)
    bulk.run(job, threading.Event())
    with zipfile.ZipFile(bulk.artifact(job)) as archive:
        assert len(archive.namelist()) == 1
    assert bulk.failed(job) == {"b": scope["b"]}
    with pytest.raises(HTTPException):
        bulk.read("other", job["id"])
    job = bulk.prepare("owner", "check", {"a": scope["a"]})
    bulk.run(job, threading.Event())
    assert job["missing"]["a"] == ["02"]
