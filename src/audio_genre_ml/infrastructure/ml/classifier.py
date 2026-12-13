import logging
import tempfile
from pathlib import Path
from typing import Any

import librosa
import numpy as np
import torch
from numpy.typing import NDArray
from transformers import AutoFeatureExtractor, AutoModelForAudioClassification

from audio_genre_ml.domain import (
    AudioClipInput,
    GenrePrediction,
    InvalidAudioError,
    ModelInfo,
)
from audio_genre_ml.infrastructure.ml.genres import AUDIOSET_GENRE_LABELS

DEFAULT_MODEL_VERSION: str = "1.0.0"
TOP_K_SCORES: int = 5
WINDOW_DURATION_SEC: float = 10.0


def split_audio_windows(
    waveform: NDArray[np.float32],
    window_samples: int,
) -> list[NDArray[np.float32]]:
    """Разбивает аудиосигнал на окна фиксированной длины)."""
    total = int(waveform.size)
    if total <= window_samples:
        return [waveform]

    min_tail_samples = max(1, window_samples // 10)
    chunks: list[NDArray[np.float32]] = []
    for start in range(0, total, window_samples):
        end = start + window_samples
        if end <= total:
            chunks.append(waveform[start:end])
        elif (total - start) >= min_tail_samples:
            # Выравнивание последнего окна по концу фрагмента, чтобы избежать дополнения тишиной
            chunks.append(waveform[total - window_samples : total])
            break
    return chunks


class HuggingFaceAudioClassifier:
    """Реализация AudioClassifier поверх PyTorch и модели MIT/ast-finetuned-audioset."""

    def __init__(
        self, model_name: str, temperature: float = 0.5, logger: logging.Logger | None = None
    ) -> None:
        if temperature <= 0.0:
            raise ValueError("Температура softmax должна быть больше 0.")
        self._model_name = model_name
        self._temperature = temperature
        self._logger = logger or logging.getLogger(__name__)
        self._device = torch.device("cuda" if torch.cuda.is_available() else "cpu")

        self._logger.info(
            "Загрузка модели '%s' на устройство '%s'...",
            self._model_name,
            self._device,
        )
        self._feature_extractor: Any = AutoFeatureExtractor.from_pretrained(self._model_name)
        self._model: Any = AutoModelForAudioClassification.from_pretrained(self._model_name)
        self._model.to(self._device)
        self._model.eval()

        self._target_sample_rate = int(getattr(self._feature_extractor, "sampling_rate", 16000))
        self._window_samples = int(WINDOW_DURATION_SEC * self._target_sample_rate)

        raw_id2label: dict[Any, Any] = getattr(self._model.config, "id2label", {})
        full_id2label: dict[int, str] = {int(k): str(v) for k, v in raw_id2label.items()}

        model_type = str(getattr(self._model.config, "model_type", ""))
        if model_type == "audio-spectrogram-transformer" and len(full_id2label) == 527:
            self._active_labels: dict[int, str] = {
                idx: label for idx, label in AUDIOSET_GENRE_LABELS.items() if idx in full_id2label
            }
        else:
            self._active_labels = full_id2label

        self._active_indices: list[int] = sorted(self._active_labels)
        self._logger.info("Модель '%s' загружена.", self._model_name)

    def _decode_audio(self, clip: AudioClipInput) -> NDArray[np.float32]:
        """Декодирует выбранный фрагмент аудио в моно-сигнал с целевой частотой."""
        tmp_path: Path | None = None
        try:
            with tempfile.NamedTemporaryFile(suffix=clip.file_extension, delete=False) as tmp:
                tmp.write(clip.audio_bytes)
                tmp_path = Path(tmp.name)

            raw_waveform, _ = librosa.load(
                str(tmp_path),
                sr=self._target_sample_rate,
                mono=True,
                offset=clip.clip_offset_sec,
                duration=clip.clip_duration_sec,
            )
            waveform: NDArray[np.float32] = np.asarray(raw_waveform, dtype=np.float32)
        except Exception as exc:
            raise InvalidAudioError(f"Не удалось декодировать аудиофайл: {exc}") from exc
        finally:
            if tmp_path is not None and tmp_path.exists():
                tmp_path.unlink(missing_ok=True)

        if waveform.size == 0:
            raise InvalidAudioError("Выбранный фрагмент аудио оказался пустым.")
        return waveform

    def predict(self, clip: AudioClipInput) -> GenrePrediction:
        """Выполняет батчевый инференс по окнам (до 30 сек) с фильтрацией по жанрам."""
        waveform = self._decode_audio(clip)
        windows = split_audio_windows(waveform, window_samples=self._window_samples)

        raw_inputs: dict[str, torch.Tensor] = self._feature_extractor(
            windows,
            sampling_rate=self._target_sample_rate,
            return_tensors="pt",
        )
        tensor_inputs: dict[str, torch.Tensor] = {
            key: value.to(self._device) for key, value in raw_inputs.items()
        }

        with torch.no_grad():
            outputs = self._model(**tensor_inputs)
            logits: torch.Tensor = outputs.logits.mean(dim=0)
            genre_logits = logits[self._active_indices]
            probs = torch.softmax(genre_logits / self._temperature, dim=-1)

        probs_list: list[float] = [float(val) for val in probs.detach().cpu().tolist()]
        scored = sorted(
            (
                (self._active_labels[idx], score)
                for idx, score in zip(self._active_indices, probs_list, strict=True)
            ),
            key=lambda item: item[1],
            reverse=True,
        )

        top_genre, raw_top_conf = scored[0]
        confidence = min(1.0, max(0.0, round(raw_top_conf, 4)))
        top_scores = {
            genre: min(1.0, max(0.0, round(score, 4))) for genre, score in scored[:TOP_K_SCORES]
        }
        return GenrePrediction(
            predicted_genre=top_genre,
            confidence=confidence,
            top_scores=top_scores,
        )

    def get_model_info(self) -> ModelInfo:
        """Возвращает метаинформацию о модели, поддерживаемых жанрах и признаках."""
        classes = [self._active_labels[idx] for idx in self._active_indices]
        return ModelInfo(
            model_name=self._model_name,
            version=DEFAULT_MODEL_VERSION,
            task="audio-classification",
            target_sample_rate=self._target_sample_rate,
            classes=classes,
            feature_schema={
                "filename": "string (имя файла с расширением .mp3/.wav/.flac/.ogg)",
                "audio_base64": "string (аудиофайл в кодировке base64)",
                "clip_offset_sec": "float (смещение начала фрагмента в сек)",
                "clip_duration_sec": "float (длительность фрагмента в сек)",
            },
        )
