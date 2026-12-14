import io
import struct
import wave
from collections.abc import Iterator
from pathlib import Path

import pytest
from flask import Flask
from flask.testing import FlaskClient

from audio_genre_ml.config import Settings
from audio_genre_ml.domain import GenrePrediction
from audio_genre_ml.infrastructure.audio.file_storage import LocalAudioFileStorage
from audio_genre_ml.infrastructure.audio.tag_editor import MutagenAudioTagEditor
from audio_genre_ml.infrastructure.logs import FileLogReader
from audio_genre_ml.infrastructure.security import BcryptPasswordHasher
from audio_genre_ml.services import (
    AdminLogService,
    AudioTaggingService,
    AuthService,
    PredictionHistoryService,
)
from audio_genre_ml.web.app import create_web_app
from audio_genre_ml.web.dependencies import WebServices
from tests.unit.fakes import (
    FakeMLApiClient,
    FakePredictionRepository,
    FakeUserRepository,
)


def _make_wav_bytes() -> bytes:
    buf = io.BytesIO()
    with wave.open(buf, "wb") as wav_file:
        wav_file.setnchannels(1)
        wav_file.setsampwidth(2)
        wav_file.setframerate(16000)
        wav_file.writeframes(struct.pack("<h", 0) * 16000)
    return buf.getvalue()


def _build_test_app(tmp_path: Path, enable_csrf: bool = False) -> Flask:
    user_repo = FakeUserRepository()
    pred_repo = FakePredictionRepository()
    hasher = BcryptPasswordHasher(rounds=4)
    file_storage = LocalAudioFileStorage(tmp_path)
    tag_editor = MutagenAudioTagEditor()
    ml_client = FakeMLApiClient(
        prediction=GenrePrediction(
            predicted_genre="Rock",
            confidence=0.84,
            top_scores={"Rock": 0.84, "Electronic": 0.10, "Pop": 0.06},
        )
    )
    services = WebServices(
        auth_service=AuthService(user_repo, hasher),
        history_service=PredictionHistoryService(ml_client, pred_repo, file_storage),
        tagging_service=AudioTaggingService(tag_editor, file_storage, pred_repo),
        admin_log_service=AdminLogService(FileLogReader(tmp_path), user_repo),
    )
    return create_web_app(
        services=services,
        settings=Settings(flask_secret_key="test-secret-key", logs_dir=""),
        enable_csrf=enable_csrf,
    )


@pytest.fixture()
def web_client(tmp_path: Path) -> Iterator[FlaskClient]:
    app = _build_test_app(tmp_path, enable_csrf=False)
    with app.test_client() as client:
        yield client


def test_protected_routes_redirect_anonymous_user(web_client: FlaskClient) -> None:
    resp_index = web_client.get("/")
    assert resp_index.status_code == 302
    assert "/login" in resp_index.headers["Location"]

    resp_history = web_client.get("/history")
    assert resp_history.status_code == 302
    assert "/login" in resp_history.headers["Location"]


def test_full_user_journey_register_upload_predict_tag_history(
    web_client: FlaskClient,
) -> None:
    # 1. Регистрация
    reg_resp = web_client.post(
        "/register",
        data={
            "username": "user",
            "password": "secret123",
            "confirm_password": "secret123",
        },
        follow_redirects=True,
    )
    assert reg_resp.status_code == 200
    assert "Регистрация успешна" in reg_resp.get_data(as_text=True)

    # 2. Вход
    login_resp = web_client.post(
        "/login",
        data={"username": "user", "password": "secret123"},
        follow_redirects=True,
    )
    assert login_resp.status_code == 200
    assert "user" in login_resp.get_data(as_text=True)

    # 3. Загрузка аудио в черновик
    upload_resp = web_client.post(
        "/",
        data={"audio_file": (io.BytesIO(_make_wav_bytes()), "demo_rock.wav")},
        content_type="multipart/form-data",
        follow_redirects=True,
    )
    assert upload_resp.status_code == 200
    assert "Выбор фрагмента для анализа" in upload_resp.get_data(as_text=True)
    assert "/workspace/audio" in upload_resp.get_data(as_text=True)

    # 4. Предсказание через ML API (замоканный FakeMLApiClient)
    predict_resp = web_client.post(
        "/predict",
        data={"clip_offset_sec": "0", "clip_duration_sec": "1"},
        follow_redirects=True,
    )
    assert predict_resp.status_code == 200
    html = predict_resp.get_data(as_text=True)
    assert "Rock" in html
    assert "Редактор метаданных" in html

    # 5. Запись тегов через mutagen и скачивание файла
    tag_resp = web_client.post(
        "/tracks/1/tag",
        data={
            "title": "Test",
            "artist": "Test Band",
            "album": "Test EP",
            "year": "2026",
            "genre": "Rock",
        },
    )
    assert tag_resp.status_code == 200
    assert "attachment" in tag_resp.headers["Content-Disposition"]
    assert "tagged_demo_rock.wav" in tag_resp.headers["Content-Disposition"]

    # 6. Проверка истории
    history_resp = web_client.get("/history")
    assert history_resp.status_code == 200
    hist_html = history_resp.get_data(as_text=True)
    assert "demo_rock.wav" in hist_html
    assert "Rock" in hist_html

    # 7. Выход
    logout_resp = web_client.post("/logout", follow_redirects=False)
    assert logout_resp.status_code == 302
    assert web_client.get("/history").status_code == 302


def test_user_cannot_access_another_users_track(tmp_path: Path) -> None:
    app = _build_test_app(tmp_path, enable_csrf=False)
    with app.test_client() as client:
        # Пользователь 1 загружает и классифицирует трек
        client.post(
            "/register",
            data={"username": "userone", "password": "secret123", "confirm_password": "secret123"},
        )
        client.post("/login", data={"username": "userone", "password": "secret123"})
        client.post(
            "/",
            data={"audio_file": (io.BytesIO(_make_wav_bytes()), "private.wav")},
            content_type="multipart/form-data",
        )
        client.post("/predict", data={"clip_offset_sec": "0", "clip_duration_sec": "1"})
        client.post("/logout")

        # Пользователь 2 пытается открыть чужой трек #1
        client.post(
            "/register",
            data={"username": "usertwo", "password": "secret123", "confirm_password": "secret123"},
        )
        client.post("/login", data={"username": "usertwo", "password": "secret123"})

        detail_resp = client.get("/tracks/1", follow_redirects=True)
        assert "Запись о треке не найдена" in detail_resp.get_data(as_text=True)
        assert client.get("/tracks/1/audio").status_code == 404


def test_csrf_protection_blocks_post_without_token(tmp_path: Path) -> None:
    app = _build_test_app(tmp_path, enable_csrf=True)
    with app.test_client() as client:
        resp = client.post("/login", data={"username": "user", "password": "secret123"})
        assert resp.status_code == 400


def test_admin_logs_route_requires_admin_role(tmp_path: Path) -> None:
    logs_dir = tmp_path / "logs"
    logs_dir.mkdir()
    (logs_dir / "flask-web-app.log").write_text(
        "2026-12-13 12:00:00 | ERROR: [flask-web-app]  test - Тестовая ошибка\n"
        "2026-12-13 12:00:00 | ERROR: [flask-web-app]  test - Ошибка юзера (user_id=1)\n"
        "2026-12-13 12:01:00 | INFO: [flask-web-app]  test - Действие второго (user_id=2)\n",
        encoding="utf-8",
    )

    user_repo = FakeUserRepository()
    pred_repo = FakePredictionRepository()
    hasher = BcryptPasswordHasher(rounds=4)
    file_storage = LocalAudioFileStorage(tmp_path)
    tag_editor = MutagenAudioTagEditor()
    services = WebServices(
        auth_service=AuthService(user_repo, hasher),
        history_service=PredictionHistoryService(FakeMLApiClient(), pred_repo, file_storage),
        tagging_service=AudioTaggingService(tag_editor, file_storage, pred_repo),
        admin_log_service=AdminLogService(FileLogReader(logs_dir), user_repo),
    )
    app = create_web_app(
        services=services,
        settings=Settings(flask_secret_key="test-secret-key", logs_dir=""),
        enable_csrf=False,
    )

    with app.test_client() as client:
        client.post(
            "/register",
            data={"username": "user1", "password": "secret123", "confirm_password": "secret123"},
        )
        client.post("/login", data={"username": "user1", "password": "secret123"})
        assert client.get("/admin/logs").status_code == 403

        user_repo.set_admin("user1", True)
        resp = client.get("/admin/logs")
        assert resp.status_code == 200
        assert "Ошибка юзера" in resp.get_data(as_text=True)

        filtered_resp = client.get("/admin/logs?user_id=2")
        assert filtered_resp.status_code == 200
        filtered_html = filtered_resp.get_data(as_text=True)
        assert "Действие второго" in filtered_html
        assert "Ошибка юзера" not in filtered_html
        assert resp.status_code == 200
        assert "Тестовая ошибка" in resp.get_data(as_text=True)
        assert "1 - user1 (admin)" in resp.get_data(as_text=True)


def test_http_requests_are_logged_with_user_id(tmp_path: Path) -> None:
    logs_dir = tmp_path / "logs"
    user_repo = FakeUserRepository()
    pred_repo = FakePredictionRepository()
    hasher = BcryptPasswordHasher(rounds=4)
    file_storage = LocalAudioFileStorage(tmp_path)
    tag_editor = MutagenAudioTagEditor()
    services = WebServices(
        auth_service=AuthService(user_repo, hasher),
        history_service=PredictionHistoryService(FakeMLApiClient(), pred_repo, file_storage),
        tagging_service=AudioTaggingService(tag_editor, file_storage, pred_repo),
        admin_log_service=AdminLogService(FileLogReader(logs_dir), user_repo),
    )
    app = create_web_app(
        services=services,
        settings=Settings(flask_secret_key="test-secret-key", logs_dir=str(logs_dir)),
        enable_csrf=False,
    )

    with app.test_client() as client:
        client.post(
            "/register",
            data={"username": "user", "password": "secret123", "confirm_password": "secret123"},
        )
        client.post("/login", data={"username": "user", "password": "secret123"})
        client.get("/history")

    reader = FileLogReader(logs_dir)
    user1_entries = reader.read_logs(user_id=1)
    assert any("HTTP GET /history -> статус 200" in entry.message for entry in user1_entries)
    assert any("HTTP POST /login -> статус 302" in entry.message for entry in user1_entries)
