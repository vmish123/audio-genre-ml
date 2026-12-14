from typing import Protocol

from audio_genre_ml.domain.entities import (
    AudioClipInput,
    AudioMetadata,
    GenrePrediction,
    LogEntry,
    ModelInfo,
    PredictionRecord,
    User,
)


class UserRepository(Protocol):
    """Абстракция хранилища пользователей."""

    def get_by_id(self, user_id: int) -> User | None: ...

    def get_by_username(self, username: str) -> User | None: ...

    def list_all(self) -> list[User]: ...

    def create(self, username: str, hashed_password: str) -> User: ...

    def set_admin(self, username: str, is_admin: bool) -> User | None: ...


class PredictionRepository(Protocol):
    """Абстракция хранилища истории."""

    def create(self, record: PredictionRecord) -> PredictionRecord: ...

    def list_by_user_id(self, user_id: int) -> list[PredictionRecord]: ...

    def get_by_id(self, record_id: int) -> PredictionRecord | None: ...


class PasswordHasher(Protocol):
    """Абстракция для хэширования и проверки паролей."""

    def hash(self, raw_password: str) -> str: ...

    def verify(self, raw_password: str, hashed_password: str) -> bool: ...


class AudioClassifier(Protocol):
    """Абстракция ML-модели классификации аудио."""

    def predict(self, clip: AudioClipInput) -> GenrePrediction: ...

    def get_model_info(self) -> ModelInfo: ...


class MLApiClient(Protocol):
    """Абстракция HTTP-клиента для взаимодействия с ML API."""

    def predict(self, clip: AudioClipInput) -> GenrePrediction: ...

    def health_check(self) -> bool: ...

    def get_model_info(self) -> ModelInfo: ...


class AudioTagEditor(Protocol):
    """Абстракция для чтения и записи метаданных аудиофайла."""

    def read_tags(self, audio_bytes: bytes, filename: str) -> AudioMetadata: ...

    def write_tags(self, audio_bytes: bytes, filename: str, metadata: AudioMetadata) -> bytes: ...


class AudioFileStorage(Protocol):
    """Абстракция временного хранилища загруженных аудиофайлов."""

    def save(self, user_id: int, filename: str, data: bytes) -> str: ...

    def load(self, file_key: str) -> bytes: ...

    def exists(self, file_key: str) -> bool: ...

    def delete(self, file_key: str) -> None: ...


class LogReader(Protocol):
    """Абстракция чтения логов сервисов."""

    def read_logs(
        self,
        service: str | None = None,
        level: str | None = None,
        user_id: int | None = None,
        limit: int = 200,
    ) -> list[LogEntry]: ...


class AsyncDatabaseHealthChecker(Protocol):
    """Абстракция асинхронной проверки доступности базы данных."""

    async def is_healthy(self) -> bool: ...
