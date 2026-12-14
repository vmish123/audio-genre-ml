from pathlib import Path

import pytest

from audio_genre_ml.domain import PermissionDeniedError, ValidationError
from audio_genre_ml.infrastructure.logs.file_log_reader import FileLogReader
from audio_genre_ml.services.admin_service import AdminLogService
from tests.unit.fakes import FakeLogReader, FakeUserRepository


def test_file_log_reader_filters_by_service_and_level(tmp_path: Path) -> None:
    (tmp_path / "flask-web-app.log").write_text(
        "2026-12-13 10:00:00 | INFO: [flask-web-app]  app - Вход выполнен\n"
        "2026-12-13 10:01:00 | ERROR: [flask-web-app]  app - Ошибка формы\n",
        encoding="utf-8",
    )
    (tmp_path / "fastapi-ml-api.log").write_text(
        "2026-12-13 10:02:00 | INFO: [fastapi-ml-api]  api - Модель загружена\n",
        encoding="utf-8",
    )

    reader = FileLogReader(tmp_path)
    all_entries = reader.read_logs()
    assert len(all_entries) == 3
    assert all_entries[0].service == "fastapi"  # самая новая запись сверху

    errors_only = reader.read_logs(level="ERROR")
    assert len(errors_only) == 1
    assert errors_only[0].service == "flask"

    flask_only = reader.read_logs(service="flask")
    assert len(flask_only) == 2


def test_admin_log_service_checks_admin_permissions() -> None:
    user_repo = FakeUserRepository()
    regular = user_repo.create("regular", "hash")
    admin = user_repo.create("admin", "hash")
    user_repo.set_admin("admin", True)
    assert regular.id is not None
    assert admin.id is not None

    service = AdminLogService(log_reader=FakeLogReader(), user_repo=user_repo)
    with pytest.raises(PermissionDeniedError):
        service.get_logs(actor_user_id=regular.id)

    assert service.get_logs(actor_user_id=admin.id) == []


def test_file_log_reader_filters_by_exact_user_id(tmp_path: Path) -> None:
    (tmp_path / "flask-web-app.log").write_text(
        "2026-12-13 10:00:00 | INFO | [flask-web-app] app - Вход (user_id=1)\n"
        "2026-12-13 10:01:00 | INFO | [flask-web-app] app - Запрос (user_id=10)\n"
        "2026-12-13 10:02:00 | INFO | [flask-web-app] app - Системное событие\n",
        encoding="utf-8",
    )

    reader = FileLogReader(tmp_path)
    user1_logs = reader.read_logs(user_id=1)
    assert len(user1_logs) == 1
    assert user1_logs[0].user_id == 1
    assert "user_id=1)" in user1_logs[0].raw_line

    user10_logs = reader.read_logs(user_id=10)
    assert len(user10_logs) == 1
    assert user10_logs[0].user_id == 10


def test_admin_log_service_rejects_non_positive_user_id() -> None:
    user_repo = FakeUserRepository()
    admin = user_repo.create("admin", "hash")
    user_repo.set_admin("admin", True)
    assert admin.id is not None

    service = AdminLogService(log_reader=FakeLogReader(), user_repo=user_repo)
    with pytest.raises(ValidationError):
        service.get_logs(actor_user_id=admin.id, user_id=0)
