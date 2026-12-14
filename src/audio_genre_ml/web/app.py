import logging
from pathlib import Path

from flask import Flask, Response, flash, g, redirect, request, url_for
from flask.typing import ResponseReturnValue
from flask_wtf.csrf import CSRFProtect

from audio_genre_ml.config import Settings
from audio_genre_ml.infrastructure.audio.file_storage import LocalAudioFileStorage
from audio_genre_ml.infrastructure.audio.tag_editor import MutagenAudioTagEditor
from audio_genre_ml.infrastructure.clients.ml_api_client import HttpxMLApiClient
from audio_genre_ml.infrastructure.db import (
    SqlAlchemyPredictionRepository,
    SqlAlchemyUserRepository,
    create_sync_engine,
    create_sync_session_factory,
)
from audio_genre_ml.infrastructure.logs import FileLogReader
from audio_genre_ml.infrastructure.security import BcryptPasswordHasher
from audio_genre_ml.logging_config import get_log_user_id, set_log_user_id, setup_logging
from audio_genre_ml.services import (
    AdminLogService,
    AudioTaggingService,
    AuthService,
    PredictionHistoryService,
)
from audio_genre_ml.web.dependencies import WebServices, get_current_user_id
from audio_genre_ml.web.routes import register_blueprints


def create_web_app(
    services: WebServices | None = None,
    settings: Settings | None = None,
    enable_csrf: bool = True,
) -> Flask:
    """Создаёт и настраивает Flask-приложение."""
    app_settings = settings or Settings()
    logger = setup_logging("flask-web-app", log_dir=app_settings.logs_dir or None)

    template_dir = Path(__file__).parent / "templates"
    app = Flask(__name__, template_folder=str(template_dir))
    app.config["SECRET_KEY"] = app_settings.require_flask_secret_key()
    app.config["MAX_CONTENT_LENGTH"] = 60 * 1024 * 1024  # 60 МБ
    app.config["WTF_CSRF_ENABLED"] = enable_csrf

    CSRFProtect(app)

    if services is not None:
        app.extensions["web_services"] = services
    else:
        engine = create_sync_engine(app_settings.require_database_url())
        session_factory = create_sync_session_factory(engine)

        user_repo = SqlAlchemyUserRepository(session_factory)
        pred_repo = SqlAlchemyPredictionRepository(session_factory)
        hasher = BcryptPasswordHasher()
        ml_client = HttpxMLApiClient(base_url=app_settings.ml_api_url)
        file_storage = LocalAudioFileStorage(base_dir=app_settings.uploads_dir)
        tag_editor = MutagenAudioTagEditor()

        app.extensions["web_services"] = WebServices(
            auth_service=AuthService(user_repo, hasher, logger=logger),
            history_service=PredictionHistoryService(
                ml_client, pred_repo, file_storage, logger=logger
            ),
            tagging_service=AudioTaggingService(tag_editor, file_storage, pred_repo, logger=logger),
            admin_log_service=AdminLogService(
                FileLogReader(app_settings.logs_dir), user_repo, logger=logger
            ),
        )

    @app.errorhandler(413)
    def request_entity_too_large(_err: object) -> ResponseReturnValue:
        flash("Файл слишком большой (максимальный размер: 50 МБ).", "danger")
        return redirect(url_for("predict.index"))

    # Отключаем дублирующие INFO-логи werkzeug без user_id
    logging.getLogger("werkzeug").setLevel(logging.WARNING)
    http_logger = logging.getLogger("audio_genre_ml.web.http")

    @app.before_request
    def _bind_log_user_context() -> None:
        g._log_prev_user_id = get_log_user_id()
        set_log_user_id(get_current_user_id())

    @app.after_request
    def _log_http_request(response: Response) -> Response:
        current_uid = get_current_user_id()
        if current_uid is not None:
            # Если пользователь только что вошёл в /login, обновляем user_id для лога
            set_log_user_id(current_uid)
        if request.path != "/favicon.ico":
            http_logger.info(
                "HTTP %s %s -> статус %s (IP: %s)",
                request.method,
                request.full_path.rstrip("?"),
                response.status_code,
                request.remote_addr or "-",
            )
        return response

    @app.teardown_request
    def _unbind_log_user_context(_exc: BaseException | None) -> None:
        raw_prev = g.pop("_log_prev_user_id", None)
        set_log_user_id(raw_prev if isinstance(raw_prev, int) else None)

    register_blueprints(app)
    return app
