import logging
from collections.abc import AsyncIterator, Awaitable, Callable
from contextlib import asynccontextmanager

from fastapi import FastAPI, Request, Response
from sqlalchemy.ext.asyncio import AsyncEngine

from audio_genre_ml.config import Settings
from audio_genre_ml.domain import AsyncDatabaseHealthChecker
from audio_genre_ml.infrastructure.db import (
    SqlAlchemyAsyncHealthChecker,
    create_async_db_engine,
    create_async_session_factory,
)
from audio_genre_ml.infrastructure.ml.classifier import HuggingFaceAudioClassifier
from audio_genre_ml.logging_config import reset_log_user_id, set_log_user_id, setup_logging
from audio_genre_ml.ml_api.router import router
from audio_genre_ml.services import GenreClassificationService


def create_app(
    classification_service: GenreClassificationService | None = None,
    db_health_checker: AsyncDatabaseHealthChecker | None = None,
    settings: Settings | None = None,
) -> FastAPI:
    """Создаёт и настраивает экземпляр FastAPI."""
    app_settings = settings or Settings()

    @asynccontextmanager
    async def lifespan(fastapi_app: FastAPI) -> AsyncIterator[None]:
        logger = setup_logging("fastapi-ml-api", log_dir=app_settings.logs_dir or None)
        engine: AsyncEngine | None = None

        if classification_service is not None:
            fastapi_app.state.classification_service = classification_service
        else:
            logger.info("Инициализация ML-классификатора '%s'...", app_settings.model_name)
            classifier = HuggingFaceAudioClassifier(
                model_name=app_settings.model_name,
                logger=logger,
            )
            fastapi_app.state.classification_service = GenreClassificationService(
                classifier=classifier,
                logger=logger,
            )

        if db_health_checker is not None:
            fastapi_app.state.db_health_checker = db_health_checker
        elif app_settings.async_database_url.strip():
            engine = create_async_db_engine(app_settings.require_async_database_url())
            session_factory = create_async_session_factory(engine)
            fastapi_app.state.db_health_checker = SqlAlchemyAsyncHealthChecker(session_factory)
        else:
            fastapi_app.state.db_health_checker = None

        yield

        if engine is not None:
            await engine.dispose()

    app = FastAPI(
        title="AudioGenre ML API",
        version="1.0.0",
        description="Сервис классификации музыкальных жанров.",
        lifespan=lifespan,
    )
    http_logger = logging.getLogger("audio_genre_ml.ml_api.http")

    @app.middleware("http")
    async def bind_user_context_and_log(
        request: Request,
        call_next: Callable[[Request], Awaitable[Response]],
    ) -> Response:
        raw_uid = request.headers.get("X-User-Id", "").strip()
        uid = int(raw_uid) if raw_uid.isdigit() else None
        token = set_log_user_id(uid)
        try:
            response = await call_next(request)
            http_logger.info(
                "ML API %s %s -> статус %s",
                request.method,
                request.url.path,
                response.status_code,
            )
            return response
        finally:
            reset_log_user_id(token)

    app.include_router(router)
    return app
