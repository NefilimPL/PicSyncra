"""Installed WEB selects the separately installed OCR runtime without changing portable."""

from __future__ import annotations

from unittest.mock import Mock

from fastapi.testclient import TestClient

from picsyncra.installation.contracts import InstallContext
from picsyncra.web import app as web_app


def test_installed_web_uses_the_verified_ocr_worker_factory(monkeypatch, tmp_path) -> None:
    """Catches installed WEB falling back to importing PaddleOCR in its own process."""

    context = InstallContext(
        installation_id="primary",
        program_root=tmp_path / "program",
        state_root=tmp_path / "state",
        config_root=tmp_path / "state" / "config",
        database_path=tmp_path / "state" / "data" / "picsyncra.sqlite",
    )
    expected = object()
    monkeypatch.setattr(web_app, "resolve_install_context", lambda _executable: context)
    monkeypatch.setattr(
        web_app, "create_installed_ocr_worker", lambda received, *, lazy: expected if received is context and lazy else None
    )

    worker = web_app._create_ocr_execution_worker({"max_cpu_percent": 35})

    assert worker is expected


def test_installed_web_without_ocr_component_does_not_start_portable_worker(
    monkeypatch, tmp_path
) -> None:
    """Catches base installed WEB silently gaining a bundled OCR dependency."""

    context = InstallContext(
        installation_id="primary",
        program_root=tmp_path / "program",
        state_root=tmp_path / "state",
        config_root=tmp_path / "state" / "config",
        database_path=tmp_path / "state" / "data" / "picsyncra.sqlite",
    )
    monkeypatch.setattr(web_app, "resolve_install_context", lambda _executable: context)
    monkeypatch.setattr(web_app, "create_installed_ocr_worker", lambda _context, **kwargs: None)
    monkeypatch.setattr(
        web_app,
        "OcrWorkerProcess",
        lambda **_kwargs: (_ for _ in ()).throw(AssertionError("portable worker started")),
    )

    assert web_app._create_ocr_execution_worker({"max_cpu_percent": 35}) is None


def test_portable_web_keeps_using_its_existing_ocr_worker(monkeypatch) -> None:
    """Catches the installed-runtime selection disabling portable deployments."""

    expected = object()
    created: dict[str, int] = {}
    monkeypatch.setattr(web_app, "resolve_install_context", lambda _executable: None)
    monkeypatch.setattr(
        web_app,
        "OcrWorkerProcess",
        lambda *, cpu_percent: created.setdefault("cpu_percent", cpu_percent) and expected,
    )

    worker = web_app._create_ocr_execution_worker({"max_cpu_percent": 27})

    assert worker is expected
    assert created == {"cpu_percent": 27}


def test_saving_model_selection_starts_and_stops_ocr_without_restarting_web(monkeypatch):
    settings = {"model_profiles": []}
    admin = {"username": "admin", "role": "admin"}
    worker = Mock()
    worker.poll_events.return_value = []
    worker.status.return_value = {"alive": False}
    create_worker = Mock(return_value=worker)
    monkeypatch.setattr(web_app, "_create_ocr_execution_worker", create_worker)
    monkeypatch.setattr(web_app, "OCR_FEATURE_ENABLED", True)
    monkeypatch.setattr(web_app, "resolve_install_context", lambda _executable: None)
    monkeypatch.setattr(web_app, "_auth_enabled", lambda: False)
    monkeypatch.setattr(web_app, "_require_admin", lambda _request: admin)
    monkeypatch.setattr(web_app, "_current_user_payload", lambda _request: admin)
    monkeypatch.setitem(web_app.config.CONFIG, "ocr", settings)
    for name in (
        "initialize_application_runtime", "_ensure_active_client_registry", "cleanup_web_ftp_cache",
        "cleanup_web_upload_cache", "_restore_pending_process_jobs", "_prune_live_events_if_due",
        "_start_backup_scheduler", "_stop_backup_scheduler", "start_notification_worker",
        "stop_notification_worker",
    ):
        monkeypatch.setattr(web_app, name, Mock())
    monkeypatch.setattr(web_app, "_RESOURCE_MONITOR", Mock())
    monkeypatch.setattr(web_app, "_ACTIVE_CLIENT_REGISTRY", Mock())

    def update_settings(payload):
        settings.update(payload["ocr"])
        return {"ocr": dict(settings)}

    monkeypatch.setattr(web_app, "update_settings", update_settings)
    with TestClient(web_app.create_app()) as client:
        create_worker.assert_not_called()
        enabled = client.post("/api/settings", json={"ocr": {"model_profiles": ["fast"]}})
        assert enabled.status_code == 200
        assert enabled.json()["ocr_runtime"]["enabled"] is True
        worker.start.assert_called_once()

        disabled = client.post("/api/settings", json={"ocr": {"model_profiles": []}})
        assert disabled.status_code == 200
        assert disabled.json()["ocr_runtime"]["enabled"] is False
        assert disabled.json()["ocr_runtime"]["queue_visible"] is False
        worker.stop.assert_called_once()
