"""Local WEB photo archive. No FTP, SQL or PIM writes during recovery."""
import hashlib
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
            relative = str(path.absolute().relative_to(root))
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
        changes = {Path(path): (slot, Path(path), Path(source)) for slot, path, source in outputs}
        for item in deletes:
            if item.get("local_path"):
                path = Path(item["local_path"])
                changes.setdefault(path, (item["prefix"], path, None))
        for slot in explicit:
            previous = existing.get(slot, {}).get("path")
            if previous:
                path = Path(previous)
                changes.setdefault(path, (slot, path, None))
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


def restore(web, key, username):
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
