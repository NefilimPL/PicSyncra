from fastapi import FastAPI
from fastapi.testclient import TestClient
from unittest.mock import AsyncMock, Mock


def test_process_router_delegates_job_queries_and_cancellation() -> None:
    from picsyncra.web.process_api import ProcessApiDependencies, build_process_router

    app = FastAPI()
    app.include_router(
        build_process_router(
            ProcessApiDependencies(
                current_user=lambda _request: "alice",
                jobs_for_user=lambda username, limit: [{"id": "one", "owner": username, "limit": limit}],
                active_jobs=lambda: {"jobs": [{"id": "one"}]},
                job_for_user=lambda job_id, username: {"id": job_id, "owner": username},
                cancel_job=lambda job_id, username: {"id": job_id, "owner": username},
            )
        )
    )
    client = TestClient(app)

    assert client.get("/api/process-jobs?limit=5").json() == {
        "jobs": [{"id": "one", "owner": "alice", "limit": 5}]
    }
    assert client.get("/api/process-jobs/active").json() == {"jobs": [{"id": "one"}]}
    assert client.get("/api/process-jobs/one").json() == {"id": "one", "owner": "alice"}
    assert client.delete("/api/process-jobs/one").json() == {
        "cancelled": True,
        "job": {"id": "one", "owner": "alice"},
    }


def test_process_router_reserves_capacity_before_staging_a_background_upload() -> None:
    """Catches extracted upload routes that stage files before reserving queue capacity."""
    from picsyncra.web.process_api import ProcessApiDependencies, build_process_router

    reservation = Mock()
    queue = Mock()
    queue.reserve.return_value = reservation
    stage_form = AsyncMock(return_value=Mock())
    job_store = Mock(return_value={"job_id": "job-1"})
    app = FastAPI()
    app.include_router(
        build_process_router(
            ProcessApiDependencies(
                queue=queue,
                stage_form=stage_form,
                current_user=lambda _request: "alice",
                cache_scope=lambda _request, _username: "scope-a",
                job_store=job_store,
            )
        )
    )

    response = TestClient(app).post(
        "/api/process/background",
        data={"ean": "5901234567890", "name": "ALFA"},
        files={"slot_1": ("photo.jpg", b"photo", "image/jpeg")},
    )

    assert response.status_code == 200
    assert response.json() == {"queued": True, "job": {"job_id": "job-1"}}
    queue.reserve.assert_called_once_with("scope-a")


def test_retry_one_missing_file_once_and_recheck_source(tmp_path):
    import threading
    from picsyncra.sqlite_store import SqliteStore
    from picsyncra.web.user_notifications import Notifications
    from picsyncra.web.process_retry import RetryService, build_manifest, transfer_version
    from picsyncra.web.process_api import ProcessApiDependencies, build_process_router

    product = dict(product_id="P1", ean="5901234567890", name="A")
    cfg = {"ftp": {"host": "test"}}
    files = []
    for slot in ("01", "02", "03"):
        name = f"5901234567890_{slot}_A.jpg"
        path = tmp_path / name
        path.write_bytes(b"photo")
        files.append(dict(prefix=slot, filename=name, path=str(path)))
    ftp = dict(error="network", upload_outcomes={files[0]["filename"]: "uploaded",
               files[1]["filename"]: "unknown", files[2]["filename"]: "pending"})
    ftp["input_version"] = transfer_version([f["path"] for f in files], cfg, "ftp")
    inbox = Notifications(SqliteStore(str(tmp_path / "jobs.db")))
    result = dict(entry=product, saved_files=files, ftp=ftp)
    manifest = build_manifest(product, result, cfg)
    inbox.record(dict(owner_id="alice", id="j", status="completed", result=result), manifest)
    queue = Mock()
    sent = []
    allowed = [True]
    service = RetryService(inbox, lambda: cfg, lambda pid: product, lambda owner: allowed[0],
                           lambda: tmp_path, lambda cfg: {"5901234567890_02.jpg"},
                           lambda cfg, folder, names: sent.extend(names) or dict(uploaded=len(names)),
                           Mock())
    owner = ["alice"]
    app = FastAPI()
    app.include_router(build_process_router(ProcessApiDependencies(
        current_user=lambda req: owner[0], queue=queue, cache_scope=lambda req, user: user,
        retry_service=lambda request: (owner[0], service))))
    client = TestClient(app)
    url = "/api/process-jobs/j/retry/ftp"
    owner[0] = "bob"
    assert client.post(url).status_code == 404
    owner[0] = "alice"
    allowed[0] = False
    assert client.post(url).status_code == 403
    allowed[0] = True
    product["name"] = "B"
    assert client.post(url).status_code == 409
    product["name"] = "A"
    first = client.post(url)
    assert first.status_code == 200 and client.post(url).json() == first.json()
    queue.submit.assert_called_once()
    _, job_id, run = queue.submit.call_args.args
    run(job_id, threading.Event())
    assert sent == [files[2]["filename"]]
    assert inbox.list("alice")[0]["job_id"] == job_id
    inbox.record(dict(owner_id="alice", id="k", status="completed", result=result), manifest)
    path.unlink()
    assert client.post(url.replace("/j/", "/k/")).status_code == 409


def test_ftp_loss_after_stor_does_not_confirm_failure(tmp_path, monkeypatch):
    from picsyncra.services import ftp_service

    ftp = Mock()
    ftp.storbinary.side_effect = [None, TimeoutError()]
    monkeypatch.setattr(ftp_service.AB, "FTP", lambda: ftp)
    names = [f"5901234567890_0{n}_A.jpg" for n in (1, 2, 3)]
    for name in names:
        (tmp_path / name).write_bytes(b"photo")
    config = {"host": "test", "port": 21, "user": "test", "pass": "test"}
    result = ftp_service.sync_remote_files(config, tmp_path, names, [], set())
    assert result["error"]
    assert list(result["upload_outcomes"].values()) == ["uploaded", "unknown", "pending"]


def test_changed_during_original_transfer_cannot_become_retry_source(tmp_path):
    from picsyncra.web.process_retry import build_manifest, transfer_version

    product = dict(product_id="P1", ean="5901234567890")
    name = "5901234567890_01_A.jpg"
    path = tmp_path / name
    path.write_bytes(b"old")
    config = {"ftp": {"host": "test"}}
    original = transfer_version([path], config, "ftp")
    failed = dict(error="unknown", upload_outcomes={name: "unknown"}, input_version=original)
    result = dict(saved_files=[dict(path=str(path), filename=name, prefix="01")], ftp=failed)
    assert "ftp" in build_manifest(product, result, config)
    path.write_bytes(b"new content")
    assert not build_manifest(product, result, config)


def test_sql_before_write_only_and_worker_rechecks_permissions(tmp_path):
    import threading
    from picsyncra.sqlite_store import SqliteStore
    from picsyncra.web.user_notifications import Notifications
    from picsyncra.web.process_retry import RetryService, build_manifest, transfer_version

    product = dict(product_id="P1", ean="5901234567890")
    path = tmp_path / "5901234567890_01_A.jpg"
    path.write_bytes(b"photo")
    sql = dict(error="unknown", input_version=transfer_version([path], {}, "sql"))
    result = dict(saved_files=[dict(path=str(path), filename=path.name, prefix="01")], sql=sql)
    assert not build_manifest(product, result, {})
    sql["before_write"] = True
    manifest = build_manifest(product, result, {})
    inbox = Notifications(SqliteStore(str(tmp_path / "sql.db")))
    allowed = [True]
    update = Mock(return_value=dict(updated=1))
    service = RetryService(inbox, lambda: {}, lambda pid: product, lambda owner: allowed[0],
                           lambda: tmp_path, Mock(), Mock(), update)
    for index, can_run in enumerate([False, True]):
        allowed[0] = True
        key = str(index)
        inbox.record(dict(owner_id="a", id=key, status="completed", result=result), manifest)
        queue = Mock()
        service.submit("a", key, "sql", queue, Mock())
        _, job_id, run = queue.submit.call_args.args
        allowed[0] = can_run
        run(job_id, threading.Event())
        assert update.call_count == index


def test_retry_restart_and_change_between_transfers(tmp_path):
    import threading
    from picsyncra.sqlite_store import SqliteStore
    from picsyncra.web.user_notifications import Notifications
    from picsyncra.web.process_retry import RetryService, build_manifest, transfer_version

    product = dict(product_id="P1", ean="5901234567890")
    paths = [tmp_path / f"5901234567890_0{n}_A.jpg" for n in (1, 2)]
    for path in paths:
        path.write_bytes(b"photo")
    config = {"ftp": {"host": "test"}}
    ftp = dict(error="unknown", upload_outcomes={p.name:"unknown" for p in paths},
               input_version=transfer_version(paths, config, "ftp"))
    result = dict(saved_files=[dict(path=str(p), filename=p.name, prefix=p.name.split("_")[1])
                               for p in paths], ftp=ftp)
    manifest = build_manifest(product, result, config)
    remote = set()
    sent = []

    def upload(cfg, folder, names):
        sent.extend(names)
        remote.add("5901234567890_02.jpg")
        return {"uploaded": len(names)}

    def service():
        inbox = Notifications(SqliteStore(str(tmp_path / "jobs.db")))
        return RetryService(inbox, lambda: config, lambda pid: product, lambda owner: True,
                            lambda: tmp_path, lambda cfg: remote, upload, Mock())

    first = service()
    queue = Mock()
    first.inbox.record(dict(owner_id="a", id="j", status="completed", result=result), manifest)
    accepted = first.submit("a", "j", "ftp", queue, Mock())
    restarted = service()
    queue = Mock()
    restarted.restore(queue)
    _, identifier, run = queue.submit.call_args.args
    assert identifier == accepted["job_id"]
    run(identifier, threading.Event())
    assert sent == [paths[0].name]
    assert restarted.inbox.list("a")[0]["job_id"] == identifier
    queue = Mock()
    service().restore(queue)
    queue.submit.assert_not_called()

    # An interrupted external write must not run again on restart.
    restored = service()
    restored.inbox.record(dict(owner_id="a", id="k", status="completed", result=result), manifest)
    interrupted = restored.submit("a", "k", "ftp", queue, Mock())["job_id"]
    _, _, stale = queue.submit.call_args.args
    with restored.inbox.store.connection() as conn:
        conn.execute("UPDATE web_retry_queue SET started=1 WHERE retry_id=?", (interrupted,))
    queue = Mock()
    service().restore(queue)
    queue.submit.assert_not_called()
    stale(interrupted, threading.Event())
    assert sent == [paths[0].name]
    assert "Nie potwierdzono" in restored.inbox.list("a")[0]["message"]
