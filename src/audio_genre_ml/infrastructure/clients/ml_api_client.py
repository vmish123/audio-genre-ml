import base64

import httpx

from audio_genre_ml.domain import (
    AudioClipInput,
    GenrePrediction,
    ModelInfo,
    PredictionServiceError,
)
from audio_genre_ml.logging_config import get_log_user_id


class HttpxMLApiClient:
    """Реализация MLApiClient для обращения Flask к FastAPI."""

    def __init__(self, base_url: str, timeout_sec: float = 60.0) -> None:
        self._base_url = base_url.rstrip("/")
        self._timeout_sec = timeout_sec

    def predict(self, clip: AudioClipInput) -> GenrePrediction:
        """Отправляет JSON с base64-аудио и параметрами в POST /predict."""
        payload = {
            "filename": clip.filename,
            "audio_base64": base64.b64encode(clip.audio_bytes).decode("ascii"),
            "clip_offset_sec": clip.clip_offset_sec,
            "clip_duration_sec": clip.clip_duration_sec,
        }
        try:
            with httpx.Client(base_url=self._base_url, timeout=self._timeout_sec) as client:
                response = client.post("/predict", json=payload, headers=self._user_headers())
        except httpx.HTTPError as exc:
            raise PredictionServiceError(
                f"Не удалось связаться с ML API ({self._base_url}): {exc}"
            ) from exc

        if response.status_code >= 400:
            detail = response.text
            try:
                body = response.json()
                if isinstance(body, dict) and "detail" in body:
                    detail = str(body["detail"])
            except ValueError:
                pass
            raise PredictionServiceError(f"ML API вернул ошибку ({response.status_code}): {detail}")

        data = response.json()
        raw_scores = data.get("top_scores", {})
        top_scores = (
            {str(k): float(v) for k, v in raw_scores.items()}
            if isinstance(raw_scores, dict)
            else {}
        )
        return GenrePrediction(
            predicted_genre=str(data["predicted_genre"]),
            confidence=float(data["confidence"]),
            top_scores=top_scores,
        )

    def health_check(self) -> bool:
        """Проверяет доступность ML API через GET /health."""
        try:
            with httpx.Client(base_url=self._base_url, timeout=3.0) as client:
                response = client.get("/health", headers=self._user_headers())
                return response.status_code == 200
        except httpx.HTTPError:
            return False

    def get_model_info(self) -> ModelInfo:
        """Запрашивает метаинформацию о модели через GET /model-info."""
        try:
            with httpx.Client(base_url=self._base_url, timeout=5.0) as client:
                response = client.get("/model-info", headers=self._user_headers())
                response.raise_for_status()
        except httpx.HTTPError as exc:
            raise PredictionServiceError(f"Не удалось получить /model-info: {exc}") from exc

        data = response.json()
        return ModelInfo(
            model_name=str(data["model_name"]),
            version=str(data["version"]),
            task=str(data["task"]),
            target_sample_rate=int(data["target_sample_rate"]),
            classes=[str(item) for item in data.get("classes", [])],
            feature_schema={
                str(k): str(v) for k, v in dict(data.get("feature_schema", {})).items()
            },
        )

    @staticmethod
    def _user_headers() -> dict[str, str]:
        uid = get_log_user_id()
        return {"X-User-Id": str(uid)} if uid is not None else {}
