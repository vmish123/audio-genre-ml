from collections.abc import Callable
from dataclasses import dataclass
from functools import wraps
from typing import ParamSpec

from flask import current_app, flash, redirect, session, url_for
from flask.typing import ResponseReturnValue

from audio_genre_ml.domain import AudioFileStorage, AudioTagEditor
from audio_genre_ml.services import (
    AudioTaggingService,
    AuthService,
    PredictionHistoryService,
)

P = ParamSpec("P")

MIME_BY_EXT: dict[str, str] = {
    ".mp3": "audio/mpeg",
    ".wav": "audio/wav",
    ".flac": "audio/flac",
    ".ogg": "audio/ogg",
}


@dataclass(slots=True)
class WebServices:
    """Контейнер зависимостей, внедряемых во Flask-приложение."""

    auth_service: AuthService
    history_service: PredictionHistoryService
    tagging_service: AudioTaggingService
    file_storage: AudioFileStorage
    tag_editor: AudioTagEditor


def get_web_services() -> WebServices:
    """Извлекает контейнер сервисов из текущего Flask-приложения."""
    services = current_app.extensions.get("web_services")
    if not isinstance(services, WebServices):
        raise RuntimeError("Веб-сервисы не инициализированы в app.extensions.")
    return services


def get_current_user_id() -> int | None:
    """Возвращает ID авторизованного пользователя из сессии или None."""
    raw = session.get("user_id")
    return raw if isinstance(raw, int) else None


def login_required[**P](func: Callable[P, ResponseReturnValue]) -> Callable[P, ResponseReturnValue]:
    """Декоратор защиты маршрутов, требующих авторизации."""

    @wraps(func)
    def wrapper(*args: P.args, **kwargs: P.kwargs) -> ResponseReturnValue:
        if get_current_user_id() is None:
            flash("Для доступа к этой странице необходимо войти в систему.", "warning")
            return redirect(url_for("auth.login"))
        return func(*args, **kwargs)

    return wrapper
