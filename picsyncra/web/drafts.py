"""Private WEB drafts. The database is outside all public file roots."""
import json
import sqlite3
import time
import uuid
from pathlib import Path

from fastapi import HTTPException, Request

from ..sqlite_store import continuity_db


def owner(user):
    return str(user.get("id") or user["username"])


def completed(root, form):
    if form.get("_draft_owner") and form.get("draft_revision"):
        with continuity_db(root) as db:
            db.execute("DELETE FROM drafts WHERE owner=? AND id=? AND revision=?",
                       (form.get("_draft_owner"), form.get("draft_id"), form.get("draft_revision")))


def register(app, web):
    def context(request):
        user = web._current_user_payload(request)
        options = web._processing_settings()
        if not options.get("drafts_enabled"):
            raise HTTPException(403, "Szkice są wyłączone.")
        return user, options

    def database(options):
        return continuity_db(web.settings.AC, draft_days=options["draft_days"])

    def product(fields):
        key = fields.get("product_id")
        return web.find_entry_by_identity(product_id=key) if key else None

    @app.get("/api/drafts")
    def list_drafts(request: Request):
        user, options = context(request)
        with database(options) as db:
            items = db.execute("SELECT id, revision, updated, title FROM drafts WHERE owner=? "
                               "ORDER BY updated DESC", (owner(user),))
            return {"items": [dict(row) for row in items]}

    @app.put("/api/drafts/{key}")
    def save(request: Request, key: str, body: dict):
        user, options = context(request)
        uid = owner(user)
        revision = uuid.uuid4().hex
        fields, slots = body.get("fields"), body.get("slots")
        if not isinstance(fields, dict) or not isinstance(slots, list) or len(key) > 80:
            raise HTTPException(400, "Niepoprawny szkic.")
        base = product(fields)
        if body.get("original") and base and any(
            str(base.get(k) or "") != str(v or "") for k, v in body["original"].items() if k in base
        ):
            raise HTTPException(409, "Produkt ma nowszą wersję.")
        files = []
        paths = {}
        for i, slot in enumerate(slots):
            if not isinstance(slot, dict) or not isinstance(slot.get("prefix"), str):
                raise HTTPException(400, "Niepoprawny slot.")
            for group in ("file", "photo", "deleted"):
                item = slot.get(group)
                if item is None:
                    continue
                if not isinstance(item, dict):
                    raise HTTPException(400, "Niepoprawne zdjęcie.")
                for attr in ("token", "ftp_token"):
                    token = item.pop(attr, "")
                    if not token:
                        continue
                    path = Path(web._path_from_file_token(token))
                    ref = f"{i}:{group}:{attr}"
                    if group == "deleted" or web._path_is_under_root(str(path), web.settings.l):
                        paths[ref] = [str(path), web._file_version(str(path))]
                    if group != "deleted":
                        files.append((ref, path))
        data = json.dumps(dict(fields=fields, slots=slots, base=base, paths=paths), default=str)
        size = len(data.encode()) + sum(p.stat().st_size for _, p in files)
        try:
            with database(options) as db:
                old = db.execute("SELECT revision FROM drafts WHERE owner=? AND id=?", (uid, key)).fetchone()
                if (old[0] if old else "") != body.get("revision", ""):
                    raise HTTPException(409, "Szkic ma nowszą wersję lub został usunięty.")
                db.execute("DELETE FROM drafts WHERE owner=? AND id=?", (uid, key))
                used = db.execute("SELECT coalesce(sum(size),0) FROM drafts").fetchone()[0]
                if used + size > options["draft_mb"] * 1024**2:
                    raise HTTPException(507, "Brak miejsca na szkice.")
                db.execute("INSERT INTO drafts VALUES (?,?,?,?,?,?,?)",
                           (uid, key, revision, time.time(), fields.get("name") or "Bez nazwy", data, size))
                for ref, path in files:
                    db.execute("INSERT INTO draft_files VALUES (?,?,?,?)",
                               (revision, ref, path.suffix, path.read_bytes()))
        except (OSError, sqlite3.Error) as exc:
            raise HTTPException(507, "Nie udało się zapisać szkicu. Sprawdź wolne miejsce.") from exc
        return {"revision": revision}

    @app.get("/api/drafts/{key}")
    def restore(request: Request, key: str):
        user, options = context(request)
        cache = Path(web._upload_cache_dir(web._user_cache_scope(request, user["username"])))
        with database(options) as db:
            row = db.execute("SELECT revision, data FROM drafts WHERE owner=? AND id=?",
                             (owner(user), key)).fetchone()
            if not row:
                raise HTTPException(404, "Brak szkicu.")
            data = json.loads(row["data"])
            paths = data.pop("paths")
            if product(data["fields"]) != data["base"] or any(
                web._file_version(p) != version for p, version in paths.values()
            ):
                raise HTTPException(409, "Produkt lub zdjęcie ma nowszą wersję. Szkic zachowano.")
            for ref, (path, _) in paths.items():
                i, group, attr = ref.split(":")
                if group == "deleted":
                    data["slots"][int(i)][group][attr] = web._file_token(path)
            cache.mkdir(parents=True, exist_ok=True)
            for ref, ext, content in db.execute("SELECT ref,ext,content FROM draft_files WHERE revision=?",
                                                (row["revision"],)):
                i, group, attr = ref.split(":")
                item = data["slots"][int(i)][group]
                path = cache / (uuid.uuid4().hex + ext)
                path.write_bytes(content)
                token = web._file_token(str(path))
                item[attr] = token
                prefix = "ftp_" if attr == "ftp_token" else ""
                item[prefix + "url"] = "/api/file?token=" + token
                item[prefix + "thumb_url"] = "/api/thumbnail?token=" + token
            return dict(data, revision=row["revision"])

    @app.delete("/api/drafts/{key}")
    def discard(request: Request, key: str, revision: str = ""):
        user, options = context(request)
        with database(options) as db:
            row = db.execute("SELECT revision FROM drafts WHERE owner=? AND id=?",
                             (owner(user), key)).fetchone()
            if not row:
                raise HTTPException(404, "Brak szkicu.")
            if revision and revision != row[0]:
                raise HTTPException(409, "Szkic ma nowszą wersję.")
            db.execute("DELETE FROM drafts WHERE owner=? AND id=?", (owner(user), key))
        return {"ok": True}
