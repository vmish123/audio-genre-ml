import base64
import binascii
import logging
from typing import Annotated

from fastapi import APIRouter, Depends, HTTPException, Request, status
from fastapi.concurrency import run_in_threadpool
from sqlalchemy import text
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker

from audio_genre_ml.domain import (
    AudioClipInput,
    InvalidAudioError,
    PredictionServiceError,
    ValidationError,
)
from audio_genre_ml.ml_api.schemas import (
    HealthResponse,
    ModelInfoResponse,
    PredictRequest,
    PredictResponse,
)
from audio_genre_ml.services import GenreClassificationService

logger = logging.getLogger(__name__)
router = APIRouter()


def get_classification_service(request: Request) -> GenreClassificationService:
    """Извлекает сервис классификации из состояния приложения."""
    service = getattr(request.app.state, "classification_service", None)
    if not isinstance(service, GenreClassificationService):
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail="ML-сервис ещё не инициализирован.",
        )
    return service


ClassificationServiceDep = Annotated[
    GenreClassificationService, Depends(get_classification_service)
]


@router.get("/health", response_model=HealthResponse, tags=["System"])
async def health_check(request: Request) -> HealthResponse:
    """Проверка работоспособности ML API, загруженной модели и PostgreSQL."""
    service = getattr(request.app.state, "classification_service", None)
    model_loaded = isinstance(service, GenreClassificationService)
    if not model_loaded:
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail="ML-модель не загружена.",
        )

    db_status = "not_configured"
    session_factory: async_sessionmaker[AsyncSession] | None = getattr(
        request.app.state, "async_session_factory", None
    )
    if session_factory is not None:
        try:
            async with session_factory() as session:
                await session.execute(text("SELECT 1"))
            db_status = "ok"
        except Exception as exc:
            logger.error("Ошибка проверки соединения с PostgreSQL: %s", exc)
            db_status = "unavailable"

    return HealthResponse(
        status="ok" if db_status in {"ok", "not_configured"} else "degraded",
        model_loaded=model_loaded,
        database=db_status,
    )


@router.get("/model-info", response_model=ModelInfoResponse, tags=["Model"])
async def get_model_info(service: ClassificationServiceDep) -> ModelInfoResponse:
    """Возвращает информацию о модели, её версии, классах и типах признаков."""
    info = service.get_model_info()
    return ModelInfoResponse(
        model_name=info.model_name,
        version=info.version,
        task=info.task,
        target_sample_rate=info.target_sample_rate,
        classes=info.classes,
        feature_schema=info.feature_schema,
    )


@router.post("/predict", response_model=PredictResponse, tags=["Model"])
async def predict_genre(
    payload: PredictRequest, service: ClassificationServiceDep
) -> PredictResponse:
    """Принимает JSON с base64-аудио и параметрами фрагмента, возвращает предсказание."""
    try:
        audio_bytes = base64.b64decode(payload.audio_base64, validate=True)
    except (binascii.Error, ValueError) as exc:
        logger.error("Получена некорректная base64-строка для файла '%s'.", payload.filename)
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_CONTENT,
            detail="Некорректная строка audio_base64.",
        ) from exc

    try:
        clip = AudioClipInput(
            filename=payload.filename,
            audio_bytes=audio_bytes,
            clip_offset_sec=payload.clip_offset_sec,
            clip_duration_sec=payload.clip_duration_sec,
        )
        prediction = await run_in_threadpool(service.classify, clip)
    except (InvalidAudioError, ValidationError) as exc:
        logger.error("Ошибка валидации входного аудио '%s': %s", payload.filename, exc)
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=str(exc),
        ) from exc
    except PredictionServiceError as exc:
        logger.error("Внутренняя ошибка ML-классификации '%s': %s", payload.filename, exc)
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=str(exc),
        ) from exc

    return PredictResponse(
        predicted_genre=prediction.predicted_genre,
        confidence=prediction.confidence,
        top_scores=prediction.top_scores,
    )
