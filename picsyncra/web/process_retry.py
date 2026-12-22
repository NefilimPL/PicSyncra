"""Replay only verified, failed transfers. Never replay a product form."""
from __future__ import annotations

import hashlib
import json
from pathlib import Path
import secrets
import shutil
import tempfile
from types import SimpleNamespace

from fastapi import HTTPException

from ..logging_utils import log_error
from ..services.ftp_service import connect_ftp
from ..workflow_utils import parse_slot_filename

FIELDS = ("product_id", "ean", "name", "type_name", "model", "color1", "color2", "color3", "extra")


def _version(data):
    return hashlib.sha256(json.dumps(data, sort_keys=True, default=str).encode()).hexdigest()


def _product(entry):
    return _version([str(entry.get(key) or "").strip() for key in FIELDS])


def _target(cfg, stage):
    keys = ("ftp",) if stage == "ftp" else ("db_type", "sql", "mysql", "sql_query", "sql_column_map")
    values = []
    for key in keys:
        value = cfg.get(key)
        if key in ("ftp", "sql", "mysql") and isinstance(value, dict):
            value = {k: value.get(k) for k in ("host", "port", "path", "server", "database", "user")}
        values.append(value)
    return _version(values)


def transfer_version(paths, cfg, stage):
    """Stamp the sources before an integration runs, without rereading images."""
    stamps = {}
    for value in paths:
        path = Path(value)
        try:
            stat = path.stat()
        except OSError:
            continue
        stamps[path.name] = (stat.st_size, stat.st_mtime_ns, stat.st_ino)
    return _version([_target(cfg, stage), stamps])


def _digest(path):
    with path.open("rb") as source:
        return hashlib.file_digest(source, "sha256").hexdigest()


def build_manifest(product, result, cfg):
    pid = product.get("product_id")
    ean = product.get("ean", "")
    if not pid or not ean.isdigit() or len(ean) != 13:
        return {}
    ftp = result.get("ftp") or {}
    sql = result.get("sql") or {}
    outcomes = ftp.get("upload_outcomes", {}) if ftp.get("error") else {}
    stages = {}
    for stage in ("ftp", "sql"):
        if stage == "sql" and not (sql.get("error") and sql.get("before_write")):
            continue
        saved_files = result.get("saved_files", [])
        if stage == "ftp" and not outcomes:
            continue
        if transfer_version([s["path"] for s in saved_files], cfg, stage) != result[stage].get("input_version"):
            continue
        files = []
        for saved in result.get("saved_files", []):
            name = saved["filename"]
            if stage == "ftp" and outcomes.get(name) not in ("unknown", "pending"):
                continue
            path = Path(saved["path"])
            parsed = parse_slot_filename(name)
            if not parsed or parsed.ean != ean or path.name != name or not parsed.extension:
                return {}
            files.append(dict(path=str(path.resolve()), prefix=saved["prefix"], filename=name,
                              remote=f"{ean}_{parsed.slot_label}{parsed.extension}",
                              digest=_digest(path)))
        if files:
            stages[stage] = dict(product_id=pid, ean=ean, version=_product(product),
                                 target=_target(cfg, stage), files=files)
    return stages


def remote_names(cfg):
    # A cached listing or an error (including 550) cannot prove absence.
    ftp = connect_ftp(cfg)
    try:
        return {Path(name).name for name in ftp.nlst()}
    finally:
        ftp.close()


class RetryService:
    def __init__(self, inbox, config, product, allowed, root, listing, upload, sql):
        self.inbox = inbox
        self.config = config
        self.product = product
        self.allowed = allowed
        self.root = root
        self.listing = listing
        self.upload = upload
        self.sql = sql

    def _verify(self, owner, stage, data):
        cfg = self.config()
        if not self.allowed(owner) or not cfg.get(f"enable_{stage}_update", True):
            raise HTTPException(403, "Ponawianie niedostępne.")
        current = self.product(data["product_id"])
        if not current or _product(current) != data["version"] or _target(cfg, stage) != data["target"]:
            raise HTTPException(409, "Produkt lub konfiguracja uległy zmianie.")
        try:
            root = Path(self.root()).resolve(strict=True)
            for item in data["files"]:
                path = Path(item["path"]).resolve(strict=True)
                if not path.is_relative_to(root) or path.name != item["filename"] or _digest(path) != item["digest"]:
                    raise HTTPException(409, "Plik uległ zmianie.")
        except OSError as exc:
            raise HTTPException(409, "Plik jest niedostępny.") from exc
        if stage == "sql":
            return data["files"]
        try:
            existing = {name.casefold() for name in self.listing(cfg["ftp"])}
        except Exception as exc:
            raise HTTPException(409, "Nie można potwierdzić stanu FTP.") from exc
        missing = [item for item in data["files"] if item["remote"].casefold() not in existing]
        if not missing:
            raise HTTPException(409, "Pliki są już na FTP. Sprawdź ich zawartość.")
        return missing

    def submit(self, owner, job_id, stage, queue, reserve, *, check=False):
        key = (owner, job_id, stage)
        where = " WHERE owner_id=? AND job_id=? AND stage=?"
        with self.inbox.store.connection() as conn:
            row = conn.execute("SELECT * FROM web_process_retries" + where, key).fetchone()
        if not row:
            raise HTTPException(404, "Brak etapu do ponowienia.")
        if row["retry_id"]:
            return {"job_id": row["retry_id"]}
        data = json.loads(row["manifest"])
        files = self._verify(owner, stage, data)
        if check:
            return {"count": len(files)}
        data = dict(data, files=files)
        retry_id = secrets.token_hex(8)
        reservation = reserve()
        try:
            with self.inbox.store.connection() as conn:
                changed = conn.execute("UPDATE web_process_retries SET retry_id=?" + where +
                                       " AND retry_id IS NULL", (retry_id, *key)).rowcount
                if not changed:
                    reservation.release()
                    return {"job_id": conn.execute("SELECT retry_id FROM web_process_retries" + where, key).fetchone()[0]}
                conn.execute("""
                    INSERT INTO web_retry_queue(retry_id,owner_id,stage,manifest)
                    VALUES (?,?,?,?)
                """, (retry_id, owner, stage, json.dumps(data)))
            self._enqueue(queue, reservation, retry_id, owner, stage, data)
        except Exception:
            reservation.release()
            with self.inbox.store.connection() as conn:
                conn.execute("DELETE FROM web_retry_queue WHERE retry_id=?", (retry_id,))
                conn.execute("UPDATE web_process_retries SET retry_id=NULL" + where +
                             " AND retry_id=?", (*key, retry_id))
            raise
        return {"job_id": retry_id}

    def _enqueue(self, queue, reservation, retry_id, owner, stage, data):
        def run(identifier, cancelled):
            self._run(owner, identifier, stage, data, cancelled)
        queue.submit(reservation, retry_id, run)

    def restore(self, queue):
        with self.inbox.store.connection() as conn:
            rows = conn.execute("SELECT * FROM web_retry_queue ORDER BY rowid").fetchall()
        for row in rows:
            identifier, owner, stage = row["retry_id"], row["owner_id"], row["stage"]
            data = json.loads(row["manifest"])
            if not row["started"]:
                reservation = None
                try:
                    reservation = queue.reserve(owner, restoring=True)
                    self._enqueue(queue, reservation, identifier, owner, stage, data)
                    continue
                except Exception as exc:
                    if reservation:
                        reservation.release()
                    log_error(f"Nie wznowiono zadania {identifier}: {exc}")
            # A started transfer may have committed before the process stopped.
            self.inbox.record(dict(id=identifier, owner_id=owner, retry_stage=stage,
                                   entry={"product_id": data["product_id"]}, status="failed"))

    def _run(self, owner, identifier, stage, data, cancelled):
        job = dict(id=identifier, owner_id=owner, retry_stage=stage,
                   entry={"product_id": data["product_id"]}, status="failed")
        try:
            with self.inbox.store.connection() as conn:
                claimed = conn.execute("""
                    UPDATE web_retry_queue SET started=1
                    WHERE retry_id=? AND owner_id=? AND started=0
                """, (identifier, owner)).rowcount
        except Exception as exc:
            log_error(f"Nie uruchomiono ponowienia {identifier}: {exc}")
            return
        if not claimed:
            return
        try:
            if cancelled.is_set():
                return
            if stage == "ftp":
                with tempfile.TemporaryDirectory() as folder:
                    for item in data["files"]:
                        source = Path(item["path"]).resolve(strict=True)
                        if not source.is_relative_to(Path(self.root()).resolve(strict=True)) or source.name != item["filename"]:
                            return
                        copy = Path(folder) / source.name
                        shutil.copyfile(source, copy)
                        if _digest(copy) != item["digest"]:
                            return
                        self._verify(owner, stage, dict(data, files=[item]))
                        if cancelled.is_set():
                            return
                        result = self.upload(self.config()["ftp"], folder, [copy.name])
                        if result.get("error") or result.get("uploaded") != 1:
                            return
            else:
                files = self._verify(owner, stage, data)
                result = self.sql(SimpleNamespace(ean=data["ean"],
                                  saved_files=[SimpleNamespace(**item) for item in files]))
                if result.get("error") or not result.get("updated"):
                    return
            job["status"] = "completed"
        except Exception as exc:
            log_error(f"Ponowienie {identifier}: {exc}")
        finally:
            try:
                self.inbox.record(job)
            except Exception as exc:
                log_error(f"Nie zapisano wyniku ponowienia {identifier}: {exc}")
