import re
from dataclasses import dataclass
from datetime import datetime
from pathlib import Path

from audio_genre_ml.domain.exceptions import (
    InvalidAudioError,
    InvalidUsernameError,
    ValidationError,
)

ALLOWED_AUDIO_EXTENSIONS: frozenset[str] = frozenset({".mp3", ".wav", ".flac", ".ogg"})
MAX_AUDIO_SIZE_BYTES: int = 50 * 1024 * 1024  # 50 МБ
MIN_CLIP_DURATION_SEC: float = 1.0
MAX_CLIP_DURATION_SEC: float = 30.0
MIN_USERNAME_LEN: int = 3
MAX_USERNAME_LEN: int = 50
USERNAME_PATTERN: re.Pattern[str] = re.compile(r"^[A-Za-z0-9_]+$")
MIN_RELEASE_YEAR: int = 1000
MAX_RELEASE_YEAR: int = 2026
MAX_COVER_SIZE_BYTES: int = 10 * 1024 * 1024  # 10 МБ
AUTO_GENRE_MAX_DIFF: float = 0.15
AUTO_GENRE_MIN_RATIO: float = 0.5
AUTO_GENRE_LIMIT: int = 3


@dataclass(slots=True)
class User:
    """Доменная сущность пользователя."""

    id: int | None
    username: str
    hashed_password: str
    created_at: datetime
    is_admin: bool = False

    def __post_init__(self) -> None:
        cleaned = self.username.strip()
        if not (MIN_USERNAME_LEN <= len(cleaned) <= MAX_USERNAME_LEN):
            raise InvalidUsernameError(
                f"Имя пользователя должно содержать от {MIN_USERNAME_LEN} "
                f"до {MAX_USERNAME_LEN} символов."
            )
        if not USERNAME_PATTERN.fullmatch(cleaned):
            raise InvalidUsernameError(
                "Логин может содержать только латинские буквы, цифры и знак '_'."
            )
        self.username = cleaned


@dataclass(frozen=True, slots=True)
class AudioClipInput:
    """Входной аудиофрагмент и параметры его анализа."""

    filename: str
    audio_bytes: bytes
    clip_offset_sec: float = 0.0
    clip_duration_sec: float = 15.0

    def __post_init__(self) -> None:
        if not self.filename.strip():
            raise InvalidAudioError("Имя файла не может быть пустым.")

        ext = Path(self.filename).suffix.lower()
        if ext not in ALLOWED_AUDIO_EXTENSIONS:
            allowed = ", ".join(sorted(ALLOWED_AUDIO_EXTENSIONS))
            raise InvalidAudioError(f"Неподдерживаемый формат '{ext}'. Допустимы: {allowed}.")

        if not self.audio_bytes:
            raise InvalidAudioError("Аудиофайл пустой.")

        if len(self.audio_bytes) > MAX_AUDIO_SIZE_BYTES:
            max_mb = MAX_AUDIO_SIZE_BYTES // (1024 * 1024)
            raise InvalidAudioError(f"Размер файла превышает допустимые {max_mb} МБ.")

        if self.clip_offset_sec < 0.0:
            raise InvalidAudioError("Смещение начала фрагмента не может быть отрицательным.")

        if not (MIN_CLIP_DURATION_SEC <= self.clip_duration_sec <= MAX_CLIP_DURATION_SEC):
            raise InvalidAudioError(
                f"Длительность фрагмента должна быть от {MIN_CLIP_DURATION_SEC} "
                f"до {MAX_CLIP_DURATION_SEC} сек."
            )

    @property
    def file_extension(self) -> str:
        """Возвращает расширение файла с точкой в нижнем регистре."""
        return Path(self.filename).suffix.lower()

    @property
    def file_size_kb(self) -> int:
        """Возвращает размер файла в килобайтах."""
        return max(1, len(self.audio_bytes) // 1024)


@dataclass(frozen=True, slots=True)
class GenrePrediction:
    """Результат предсказания жанра аудиофайла."""

    predicted_genre: str
    confidence: float
    top_scores: dict[str, float]

    def __post_init__(self) -> None:
        if not self.predicted_genre.strip():
            raise ValidationError("Предсказанный жанр не может быть пустым.")
        if not (0.0 <= self.confidence <= 1.0):
            raise ValidationError("Уверенность модели должна быть в диапазоне от 0.0 до 1.0.")


@dataclass(frozen=True, slots=True)
class ModelInfo:
    """Метаданные загруженной ML-модели."""

    model_name: str
    version: str
    task: str
    target_sample_rate: int
    classes: list[str]
    feature_schema: dict[str, str]


@dataclass(slots=True)
class PredictionRecord:
    """Запись истории классификации пользователя."""

    id: int | None
    user_id: int
    filename: str
    file_size_kb: int
    clip_offset_sec: float
    clip_duration_sec: float
    predicted_genre: str
    confidence: float
    top_scores: dict[str, float]
    created_at: datetime
    file_key: str | None = None

    @property
    def relative_top_scores(self) -> dict[str, float]:
        """Возвращает относительные доли среди предсказанных жанров."""
        total = sum(self.top_scores.values())
        if total <= 0:
            return {genre: 0.0 for genre in self.top_scores}
        return {
            genre: round((score / total) * 100.0, 1) for genre, score in self.top_scores.items()
        }

    @property
    def relative_confidence(self) -> float:
        """Возвращает относительную уверенность лидирующего жанра."""
        rel_scores = self.relative_top_scores
        if self.predicted_genre in rel_scores:
            return rel_scores[self.predicted_genre]
        if rel_scores:
            return max(rel_scores.values())
        return round(self.confidence * 100.0, 1)

    @property
    def suggested_genres(self) -> list[str]:
        """Возвращает один или несколько жанров, близких по уверенности к лидеру."""
        if not self.top_scores:
            return [self.predicted_genre]

        sorted_scores = sorted(
            self.top_scores.items(),
            key=lambda item: item[1],
            reverse=True,
        )
        _, top_score = sorted_scores[0]
        selected = [
            genre
            for genre, score in sorted_scores
            if (top_score - score) <= AUTO_GENRE_MAX_DIFF
            and score >= (top_score * AUTO_GENRE_MIN_RATIO)
        ]
        return selected[:AUTO_GENRE_LIMIT] or [self.predicted_genre]

    @property
    def suggested_genre_tag(self) -> str:
        """Возвращает строку рекомендованных жанров через запятую."""
        return ", ".join(self.suggested_genres)


@dataclass(slots=True)
class AudioMetadata:
    """Метаданные (ID3/Vorbis теги) аудиофайла."""

    title: str = ""
    artist: str = ""
    album: str = ""
    year: int | None = None
    genre: str = ""
    duration_sec: float = 0.0
    cover_data: bytes | None = None
    cover_mime: str | None = None

    def __post_init__(self) -> None:
        self.title = self.title.strip()
        self.artist = self.artist.strip()
        self.album = self.album.strip()
        self.genre = self.genre.strip()
        if self.year is not None and not (MIN_RELEASE_YEAR <= self.year <= MAX_RELEASE_YEAR):
            raise ValidationError(
                f"Год выпуска должен быть в диапазоне от {MIN_RELEASE_YEAR} до {MAX_RELEASE_YEAR}."
            )
        if self.cover_data is not None and len(self.cover_data) > MAX_COVER_SIZE_BYTES:
            max_mb = MAX_COVER_SIZE_BYTES // (1024 * 1024)
            raise ValidationError(f"Размер обложки превышает допустимые {max_mb} МБ.")


@dataclass(frozen=True, slots=True)
class LogEntry:
    """Запись из журнала логов сервиса."""

    service: str
    level: str
    raw_line: str
    user_id: int | None = None
    timestamp: str = ""
    message: str = ""


@dataclass(frozen=True, slots=True)
class HistoryStats:
    """Сводная статистика истории классификаций пользователя."""

    total: int
    top_genre: str
    avg_confidence: float


@dataclass(frozen=True, slots=True)
class TrackEditingContext:
    """Контекст трека для отображения результата и редактирования метаданных."""

    record: PredictionRecord
    metadata: AudioMetadata
    has_audio: bool
