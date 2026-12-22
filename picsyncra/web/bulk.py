"""Bounded read-only catalog operations on a frozen set of product versions."""

import json
import logging
import re
import time
import uuid
from pathlib import Path
from zipfile import ZipFile

from fastapi import HTTPException
from openpyxl import Workbook

from .. import web_data as data

ACTIONS = {"check": "", "export": ".xlsx", "download": ".zip"}
FIELDS = ("product_id", "name", "ean", "type_name", "model", "color1", "color2", "color3", "extra")
MAX_BYTES = 64 * 1024 * 1024
INSTANCE = uuid.uuid4().hex


def allowed(owner, action):
    user = data.find_user_by_id(owner)
    grants = user.get("catalog_permissions", []) if user else []
    return (data.config.CONFIG.get("web_catalog") is True and user and user.get("enabled") and not user.get("locked")
            and (user.get("role") == "admin" or ("read" in grants and action in grants)))


def root():
    return Path(data.settings.AC) / "web_catalog_batches"


def save(job):
    data.config._write_json_atomic(root() / (job["id"] + ".json"), job)


def artifact(job):
    return root() / (job["id"] + ACTIONS[job["action"]])


def read(owner, job_id):
    if re.fullmatch("[a-f0-9]{32}", job_id):
        try:
            job = json.loads((root() / (job_id + ".json")).read_text(encoding="utf-8"))
        except (OSError, ValueError):
            job = None
        if job and job["owner"] == owner and job["id"] == job_id:
            if job["instance"] != INSTANCE and job["status"] in ("queued", "running"):
                job["status"] = "interrupted"
            return job
    raise HTTPException(404, "Brak partii.")


def prepare(owner, action, scope):
    if action not in ACTIONS or not isinstance(scope, dict) or not 1 <= len(scope) <= 100:
        raise HTTPException(422, "Wybierz operację i od 1 do 100 produktów.")
    if any(not pid or len(pid) > 256 or not isinstance(v, str) or not re.fullmatch("[0-9a-f]{64}", v)
           for pid, v in scope.items()):
        raise HTTPException(422, "Niepoprawny identyfikator lub wersja.")
    for path in root().glob("*"):
        if re.fullmatch(r"[a-f0-9]{32}\.(json|xlsx|zip)", path.name):
            try:
                if path.stat().st_mtime < time.time() - 86400:
                    path.unlink()
            except OSError:
                continue
    job = dict(id=uuid.uuid4().hex, instance=INSTANCE, owner=owner, action=action,
               scope=dict(scope), status="queued", results={}, missing={})
    save(job)
    return job


def failed(job):
    return {pid: version for pid, version in job["scope"].items()
            if job["results"].get(pid) == "error"}


def add_files(archive, number, files):
    if not files:
        raise FileNotFoundError
    paths = [data.catalog_local_file(path) for path in files.values()]
    if archive.fp.tell() + sum(path.stat().st_size for path in paths) > MAX_BYTES:
        raise ValueError("ZIP limit")
    for path in paths:
        archive.write(path, f"{number:03}/{path.name}")


def run(job, cancel):
    action = job["action"]
    archive = None
    try:
        job["status"] = "running"
        save(job)
        if action == "export":
            book = Workbook()
            book.active.append(list(FIELDS))
        elif action == "download":
            archive = ZipFile(artifact(job), "w")
        index = data._get_file_index(start=True) if action != "export" else None
        for number, (pid, version) in enumerate(job["scope"].items(), 1):
            if cancel.is_set():
                job["status"] = "cancelled"
                return
            if not allowed(job["owner"], action):
                job["status"] = "denied"
                return
            try:
                entry = data.find_entry_by_identity(product_id=pid)
                files = data.catalog_files(entry, index) if entry and action != "export" else None
                if not entry or data.catalog_version(entry, files) != version:
                    job["results"][pid] = "conflict"
                else:
                    if action == "export":
                        sheet = book.active
                        sheet.append([entry.get(key, "") for key in FIELDS])
                        for cell in sheet[sheet.max_row]:
                            cell.data_type = "s"
                    else:
                        if files is None:
                            raise FileNotFoundError
                        if action == "download":
                            add_files(archive, number, files)
                        else:
                            present = {key for key, path in files.items() if data.catalog_local_file(path)}
                            job["missing"][pid] = sorted(data.catalog_slots() - present)
                    job["results"][pid] = "ok"
            except (OSError, ValueError):
                job["results"][pid] = "error"
            save(job)
        if action == "export":
            book.save(artifact(job))
        if archive:
            archive.close()
        if cancel.is_set():
            job["status"] = "cancelled"
        elif not allowed(job["owner"], action):
            job["status"] = "denied"
        else:
            job["status"] = "done"
    except Exception:
        logging.getLogger(__name__).exception("Catalog batch %s failed", job["id"])
        job["status"] = "error"
        for pid in job["scope"]:
            job["results"].setdefault(pid, "error")
    finally:
        if archive:
            archive.close()
        if action != "check" and job["status"] != "done":
            artifact(job).unlink(missing_ok=True)
        save(job)
