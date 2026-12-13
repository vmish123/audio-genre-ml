import logging
from datetime import UTC, datetime

from audio_genre_ml.domain import (
    AudioClipInput,
    AudioFileStorage,
    HistoryStats,
    MLApiClient,
    ModelInfo,
    PredictionRecord,
    PredictionRepository,
    PredictionServiceError,
)


class PredictionHistoryService:
    """Сервис отправки аудио в ML API и управления историей запросов."""

    def __init__(
        self,
        ml_client: MLApiClient,
        prediction_repo: PredictionRepository,
        file_storage: AudioFileStorage,
        logger: logging.Logger | None = None,
    ) -> None:
        self._ml_client = ml_client
        self._prediction_repo = prediction_repo
        self._file_storage = file_storage
        self._logger = logger or logging.getLogger(__name__)

    def predict_and_save(self, user_id: int, clip: AudioClipInput) -> PredictionRecord:
        """Отправляет аудио в ML API, сохраняет файл и результат в историю пользователя."""
        self._logger.info(
            "Отправка файла '%s' (user_id=%s) в ML API.",
            clip.filename,
            user_id,
        )
        try:
            prediction = self._ml_client.predict(clip)
        except PredictionServiceError as exc:
            self._logger.error(
                "Сбой ML API при обработке '%s' (user_id=%s): %s",
                clip.filename,
                user_id,
                exc,
            )
            raise

        file_key = self._file_storage.save(user_id, clip.filename, clip.audio_bytes)
        record = PredictionRecord(
            id=None,
            user_id=user_id,
            filename=clip.filename,
            file_size_kb=clip.file_size_kb,
            clip_offset_sec=clip.clip_offset_sec,
            clip_duration_sec=clip.clip_duration_sec,
            predicted_genre=prediction.predicted_genre,
            confidence=prediction.confidence,
            top_scores=prediction.top_scores,
            created_at=datetime.now(UTC),
            file_key=file_key,
        )

        try:
            saved_record = self._prediction_repo.create(record)
        except Exception:
            self._file_storage.delete(file_key)
            self._logger.exception(
                "Ошибка сохранения записи в БД (user_id=%s); файл '%s' удалён.",
                user_id,
                file_key,
            )
            raise

        self._logger.info(
            "Предсказание сохранено (record_id=%s, user_id=%s, жанр='%s').",
            saved_record.id,
            user_id,
            saved_record.predicted_genre,
        )
        return saved_record

    def get_user_history(self, user_id: int) -> list[PredictionRecord]:
        """Возвращает историю предсказаний указанного пользователя."""
        self._logger.info("Запрос истории предсказаний для user_id=%s.", user_id)
        return self._prediction_repo.list_by_user_id(user_id)

    def check_ml_health(self) -> bool:
        """Проверяет доступность ML API."""
        return self._ml_client.health_check()

    def get_model_info(self) -> ModelInfo:
        """Возвращает метаинформацию о модели из ML API."""
        return self._ml_client.get_model_info()

    def get_user_history_with_stats(
        self, user_id: int
    ) -> tuple[list[PredictionRecord], HistoryStats]:
        """Возвращает историю предсказаний пользователя и сводную статистику."""
        records = self.get_user_history(user_id)
        if not records:
            return records, HistoryStats(total=0, top_genre="—", avg_confidence=0.0)

        counts: dict[str, int] = {}
        for rec in records:
            counts[rec.predicted_genre] = counts.get(rec.predicted_genre, 0) + 1
        top_genre = max(counts.items(), key=lambda item: item[1])[0]
        avg_conf = round(sum(rec.relative_confidence for rec in records) / len(records), 1)
        return records, HistoryStats(
            total=len(records),
            top_genre=top_genre,
            avg_confidence=avg_conf,
        )

    def predict_from_draft(
        self,
        user_id: int,
        draft_key: str,
        filename: str,
        clip_offset_sec: float,
        clip_duration_sec: float,
    ) -> PredictionRecord:
        """Загружает черновик, выполняет классификацию и удаляет временный файл."""
        audio_bytes = self._file_storage.load(draft_key)
        clip = AudioClipInput(
            filename=filename,
            audio_bytes=audio_bytes,
            clip_offset_sec=clip_offset_sec,
            clip_duration_sec=clip_duration_sec,
        )
        record = self.predict_and_save(user_id=user_id, clip=clip)
        self._file_storage.delete(draft_key)
        return record
