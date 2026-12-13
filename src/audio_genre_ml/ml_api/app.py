from collections.abc import AsyncIterator
from contextlib import asynccontextmanager

from fastapi import FastAPI
from sqlalchemy.ext.asyncio import AsyncEngine

from audio_genre_ml.config import Settings
from audio_genre_ml.domain import AsyncDatabaseHealthChecker
from audio_genre_ml.infrastructure.db import (
    SqlAlchemyAsyncHealthChecker,
    create_async_db_engine,
    create_async_session_factory,
)
from audio_genre_ml.infrastructure.ml.classifier import HuggingFaceAudioClassifier
from audio_genre_ml.logging_config import setup_logging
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
    app.include_router(router)
    return app
