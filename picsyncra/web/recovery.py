"""Local WEB photo archive. No FTP, SQL or PIM writes during recovery."""
import hashlib
import json
import os
import sqlite3
import tempfile
import threading
import time
import uuid
from pathlib import Path

from fastapi import HTTPException, Request

from ..sqlite_store import continuity_db

local_changes = threading.RLock()


def version(path):
    if not path.exists():
        return "missing"
    with path.open("rb") as stream:
        return f"{path.stat().st_mtime_ns}:" + hashlib.file_digest(stream, "sha256").hexdigest()


def database(web):
    options = web._processing_settings()
    if not options.get("recovery_enabled"):
        raise HTTPException(403, "Kosz jest wyłączony.")
    return continuity_db(web.settings.AC, recovery_days=options["recovery_days"])


def target(web, relative):
    root = Path(web.settings.l).resolve()
    path = root / relative
    if not path.resolve().is_relative_to(root) or path.is_symlink():
        raise ValueError("Ścieżka poza katalogiem zdjęć.")
    return path


def archive(web, changes, operation, username, product_id):
    root = Path(web.settings.l).resolve()
    with database(web) as db:
        limit = web._processing_settings()["recovery_mb"] * 1024**2
        used = db.execute("SELECT coalesce(sum(length(content)),0) FROM archive").fetchone()[0]
        for slot, path, replacement in changes:
            relative = str((path.parent.resolve() / path.name).relative_to(root))
            path = target(web, relative)
            if not path.exists():
                continue
            used += path.stat().st_size
            if used > limit:
                raise ValueError("Brak miejsca w koszu. Zatrzymano zmianę zdjęć.")
            before = version(path)
            after = version(replacement) if replacement else "missing"
            key = uuid.uuid4().hex
            db.execute("INSERT INTO archive VALUES (?,?,?,?,?,?,?,?,?,?)",
                       (key, operation, username, product_id, slot, relative, time.time(),
                        before, after, path.read_bytes()))
            copy = db.execute("SELECT content FROM archive WHERE id=?", (key,)).fetchone()
            if not copy or not before.endswith(hashlib.sha256(copy[0]).hexdigest()) or version(path) != before:
                raise ValueError("Błąd weryfikacji kopii. Zatrzymano zmianę zdjęć.")


def protector(web, operation, username, product_id, deletes, existing, explicit):
    """Called after staging all outputs, before the first destructive write."""
    def protect(outputs):
        changes = {Path(path).resolve(): (slot, Path(path), Path(source)) for slot, path, source in outputs}
        for item in deletes:
            if item.get("local_path"):
                path = Path(item["local_path"])
                changes.setdefault(path.resolve(), (item["prefix"], path, None))
        for slot in explicit:
            previous = existing.get(slot, {}).get("path")
            if previous:
                path = Path(previous)
                changes.setdefault(path.resolve(), (slot, path, None))
        try:
            archive(web, changes.values(), operation or uuid.uuid4().hex, username, product_id)
        except (OSError, sqlite3.Error) as exc:
            raise ValueError("Brak zweryfikowanej kopii. Zatrzymano zmianę zdjęć.") from exc
    return protect


def lookup(db, key):
    row = db.execute("SELECT * FROM archive WHERE id=?", (key,)).fetchone()
    if not row:
        raise HTTPException(404, "Brak kopii lub minął czas przechowania.")
    return row


def restore(web, key, username, checkpoint=None):
    with local_changes:
        with database(web) as db:
            row = lookup(db, key)
        path = target(web, row["path"])
        if version(path) != row["expected"]:
            raise HTTPException(409, "Konflikt wersji. Plik został zmieniony.")
        if not row["version"].endswith(hashlib.sha256(row["content"]).hexdigest()):
            raise HTTPException(409, "Kopia jest uszkodzona.")
        path.parent.mkdir(parents=True, exist_ok=True)
        with tempfile.NamedTemporaryFile(dir=path.parent, delete=False) as stream:
            staged = Path(stream.name)
        try:
            staged.write_bytes(row["content"])
            if not row["version"].endswith(version(staged).split(":")[1]):
                raise HTTPException(507, "Błąd zapisu zdjęcia.")
            archive(web, [(row["slot"], path, staged)], uuid.uuid4().hex, username, row["product_id"])
            if version(path) != row["expected"]:
                raise HTTPException(409, "Konflikt wersji.")
            if checkpoint:
                checkpoint(version(staged))
            os.replace(staged, path)
        finally:
            staged.unlink(missing_ok=True)
    return {"id": key, "file": path.name, "local": "restored",
            "ftp": "not_requested", "sql": "not_requested", "pim": "not_requested"}


def register(app, web):
    @app.get("/api/recovery")
    def history(request: Request):
        web._require_admin(request)
        with database(web) as db:
            rows = db.execute("SELECT id,operation,username,product_id,slot,path,created,version "
                              "FROM archive ORDER BY created DESC")
            return {"items": [dict(row) for row in rows]}

    @app.post("/api/recovery/{key}/restore")
    def single(request: Request, key: str):
        user = web._require_admin(request)
        try:
            result = restore(web, key, user["username"])
        except (sqlite3.Error, OSError, ValueError) as exc:
            raise HTTPException(507, "Nie udało się zabezpieczyć lub odtworzyć pliku.") from exc
        web.refresh_file_index()
        return result

    @app.get("/api/recovery/batches")
    def batches(request: Request):
        web._require_admin(request)
        with database(web) as db:
            rows = db.execute("SELECT report FROM recovery_batches ORDER BY created DESC")
            return {"items": [json.loads(row[0]) for row in rows]}

    @app.post("/api/recovery/batches")
    def preview(request: Request, body: dict):
        web._require_admin(request)
        ids = body.get("ids")
        if not isinstance(ids, list) or not ids or not all(isinstance(k, str) for k in ids):
            raise HTTPException(400, "Wybierz kopie.")
        items = []
        paths = set()
        with database(web) as db:
            for key in dict.fromkeys(ids):
                row = lookup(db, key)
                if row["path"] in paths:
                    raise HTTPException(400, "Wybierz tylko jedną wersję każdego pliku.")
                paths.add(row["path"])
                current = version(target(web, row["path"]))
                items.append(dict(id=key, file=row["path"], product_id=row["product_id"],
                                  local="ready" if current == row["expected"] else "conflict",
                                  ftp="not_requested", sql="not_requested", pim="not_requested"))
            report = dict(id=uuid.uuid4().hex, items=items, created=time.time(),
                          remaining=sum(item["local"] == "ready" for item in items))
            db.execute("INSERT INTO recovery_batches VALUES (?,?,?)",
                       (report["id"], report["created"], json.dumps(report)))
        return report

    @app.post("/api/recovery/batches/{batch}/next")
    def advance(request: Request, batch: str):
        user = web._require_admin(request)
        with local_changes:
            with database(web) as db:
                row = db.execute("SELECT report FROM recovery_batches WHERE id=?", (batch,)).fetchone()
                if not row:
                    raise HTTPException(404, "Brak partii.")
                report = json.loads(row[0])
            if not report["remaining"]:
                return report
            item = next(i for i in report["items"] if i["local"] == "ready")

            def persist():
                with database(web) as db:
                    db.execute("UPDATE recovery_batches SET report=? WHERE id=?", (json.dumps(report), batch))

            def checkpoint(planned):
                # If the server stops after replace, the next request can recognize our write.
                item["planned"] = planned
                persist()

            try:
                if item.get("planned") != version(target(web, item["file"])):
                    restore(web, item["id"], user["username"], checkpoint)
                item["local"] = "restored"
            except HTTPException as exc:
                if exc.status_code == 403:
                    raise
                item["local"] = "conflict" if exc.status_code == 409 else "error"
                item["detail"] = exc.detail
            except (OSError, sqlite3.Error, ValueError):
                item.update(local="error", detail="Błąd zabezpieczenia lub zapisu pliku.")
            item.pop("planned", None)
            report["remaining"] -= 1
            persist()
        if item["local"] == "restored":
            web.refresh_file_index()
        return report
