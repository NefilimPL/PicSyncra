"""Account-scoped, operator-safe process results."""
import time

from ..sqlite_store import SqliteStore


def messages(job):
    if job["status"] == "failed":
        stages = job.get("timing_stages") or [{}]
        return {stages[-1].get("key") or "process": "Nie udało się zakończyć zadania."}
    if job["status"] == "cancelled":
        return {"process": "Anulowano zadanie."}
    result = job.get("result") or {}
    problems = {}
    if (result.get("ftp") or {}).get("error"):
        problems["ftp"] = "Nie potwierdzono synchronizacji FTP."
    if (result.get("sql") or {}).get("error"):
        problems["sql"] = "Nie udało się zaktualizować SQL."
    if (result.get("local_delete") or {}).get("errors"):
        problems["local_delete"] = "Nie usunięto części plików lokalnych."
    if result.get("skipped_slots"):
        problems["slots"] = "Pominięto część zdjęć."
    return problems or {"process": "Zakończono zadanie."}


class Notifications:
    def __init__(self, store: SqliteStore):
        self.store = store
        store.initialize()

    def record(self, job):
        result = job.get("result") or {}
        product_id = (result.get("entry") or {}).get("product_id") or (job.get("entry") or {}).get("product_id") or ""
        created = job.get("finished_at") or time.time()
        with self.store.connection() as conn:
            for stage, message in messages(job).items():
                conn.execute("""
                    INSERT OR IGNORE INTO web_notifications
                    (owner_id,job_id,stage,product_id,message,created) VALUES (?,?,?,?,?,?)
                """, (job["owner_id"], job["id"], stage, product_id, message, created))

    def list(self, owner):
        with self.store.connection() as conn:
            rows = conn.execute("""
                SELECT job_id, product_id, created, MIN(seen) AS seen,
                       GROUP_CONCAT(message, ' ') AS message
                FROM web_notifications WHERE owner_id=?
                GROUP BY job_id ORDER BY seen, created DESC LIMIT 50
            """, (owner,))
            return [dict(job_id=r["job_id"], product_id=r["product_id"], created=r["created"],
                         message=r["message"], read=bool(r["seen"])) for r in rows]

    def read(self, owner, job_id):
        with self.store.connection() as conn:
            conn.execute("UPDATE web_notifications SET seen=1 WHERE owner_id=? AND job_id=?",
                         (owner, job_id))
