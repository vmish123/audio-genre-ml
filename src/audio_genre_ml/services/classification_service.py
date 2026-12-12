import logging

from audio_genre_ml.domain import (
    AudioClassifier,
    AudioClipInput,
    DomainError,
    GenrePrediction,
    ModelInfo,
    PredictionServiceError,
)


class GenreClassificationService:
    """Сервис оркестрации ML-модели."""

    def __init__(self, classifier: AudioClassifier, logger: logging.Logger | None = None) -> None:
        self._classifier = classifier
        self._logger = logger or logging.getLogger(__name__)

    def classify(self, clip: AudioClipInput) -> GenrePrediction:
        """Выполняет классификацию музыкального жанра для переданного аудиофрагмента."""
        self._logger.info(
            "Запуск классификации '%s' (смещение=%.1f с, длительность=%.1f с).",
            clip.filename,
            clip.clip_offset_sec,
            clip.clip_duration_sec,
        )
        try:
            prediction = self._classifier.predict(clip)
        except DomainError as exc:
            self._logger.error(
                "Доменная ошибка при классификации '%s': %s",
                clip.filename,
                exc,
            )
            raise
        except Exception as exc:
            self._logger.exception(
                "Непредвиденная ошибка ML для файла '%s'.",
                clip.filename,
            )
            raise PredictionServiceError("Ошибка при выполнении классификации аудио.") from exc

        self._logger.info(
            "Файл '%s' классифицирован: жанр='%s', уверенность=%.3f.",
            clip.filename,
            prediction.predicted_genre,
            prediction.confidence,
        )
        return prediction

    def get_model_info(self) -> ModelInfo:
        """Возвращает метаинформацию о загруженной модели."""
        return self._classifier.get_model_info()
