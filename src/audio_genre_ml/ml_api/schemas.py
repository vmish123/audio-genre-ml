from pydantic import BaseModel, Field


class PredictRequest(BaseModel):
    """JSON-схема входного запроса на классификацию аудио."""

    filename: str = Field(..., min_length=1, max_length=255, examples=["track.mp3"])
    audio_base64: str = Field(..., min_length=1)
    clip_offset_sec: float = Field(default=0.0, ge=0.0)
    clip_duration_sec: float = Field(default=10.0, ge=1.0, le=30.0)


class PredictResponse(BaseModel):
    """JSON-схема ответа ML-сервиса с жанром и вероятностями."""

    predicted_genre: str
    confidence: float
    top_scores: dict[str, float]


class HealthResponse(BaseModel):
    """JSON-схема состояния работоспособности ML-сервиса и БД."""

    status: str
    model_loaded: bool
    database: str


class ModelInfoResponse(BaseModel):
    """JSON-схема метаинформации о загруженной модели и признаках."""

    model_name: str
    version: str
    task: str
    target_sample_rate: int
    classes: list[str]
    feature_schema: dict[str, str]
