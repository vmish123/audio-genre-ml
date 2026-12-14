from datetime import UTC, datetime

from audio_genre_ml.domain import (
    AudioClipInput,
    AudioMetadata,
    GenrePrediction,
    LogEntry,
    ModelInfo,
    PredictionRecord,
    User,
)


class FakeUserRepository:
    """Хранилище пользователей для модульных тестов."""

    def __init__(self) -> None:
        self._users: dict[int, User] = {}
        self._next_id: int = 1

    def get_by_id(self, user_id: int) -> User | None:
        return self._users.get(user_id)

    def get_by_username(self, username: str) -> User | None:
        for user in self._users.values():
            if user.username == username:
                return user
        return None

    def create(self, username: str, hashed_password: str) -> User:
        user = User(
            id=self._next_id,
            username=username,
            hashed_password=hashed_password,
            created_at=datetime.now(UTC),
        )
        self._users[self._next_id] = user
        self._next_id += 1
        return user

    def set_admin(self, username: str, is_admin: bool) -> User | None:
        user = self.get_by_username(username)
        if user is None:
            return None
        user.is_admin = is_admin
        return user

    def list_all(self) -> list[User]:
        return [self._users[uid] for uid in sorted(self._users)]


class FakePasswordHasher:
    """Хэшер паролей для тестов."""

    def hash(self, raw_password: str) -> str:
        return f"hashed:{raw_password}"

    def verify(self, raw_password: str, hashed_password: str) -> bool:
        return hashed_password == f"hashed:{raw_password}"


class FakePredictionRepository:
    """Хранилище истории предсказаний."""

    def __init__(self, should_fail_on_create: bool = False) -> None:
        self._records: dict[int, PredictionRecord] = {}
        self._next_id: int = 1
        self.should_fail_on_create = should_fail_on_create

    def create(self, record: PredictionRecord) -> PredictionRecord:
        if self.should_fail_on_create:
            raise RuntimeError("Имитация сбоя записи в БД")
        record.id = self._next_id
        self._records[self._next_id] = record
        self._next_id += 1
        return record

    def get_by_id(self, record_id: int) -> PredictionRecord | None:
        return self._records.get(record_id)

    def list_by_user_id(self, user_id: int) -> list[PredictionRecord]:
        return [rec for rec in self._records.values() if rec.user_id == user_id]


class FakeAudioClassifier:
    """Заглушка ML-классификатора."""

    def __init__(
        self, prediction: GenrePrediction | None = None, error: Exception | None = None
    ) -> None:
        self._prediction = prediction or GenrePrediction(
            predicted_genre="rock",
            confidence=0.88,
            top_scores={"rock": 0.88, "metal": 0.08, "pop": 0.04},
        )
        self._error = error

    def predict(self, clip: AudioClipInput) -> GenrePrediction:
        if self._error is not None:
            raise self._error
        return self._prediction

    def get_model_info(self) -> ModelInfo:
        return ModelInfo(
            model_name="fake/distilhubert-test",
            version="1.0.0",
            task="audio-classification",
            target_sample_rate=16000,
            classes=["blues", "classical", "rock"],
            feature_schema={"audio_base64": "string"},
        )


class FakeMLApiClient:
    """Заглушка HTTP-клиента ML API."""

    def __init__(
        self,
        prediction: GenrePrediction | None = None,
        error: Exception | None = None,
        healthy: bool = True,
    ) -> None:
        self._prediction = prediction or GenrePrediction(
            predicted_genre="jazz",
            confidence=0.91,
            top_scores={"jazz": 0.91, "blues": 0.06, "classical": 0.03},
        )
        self._error = error
        self._healthy = healthy

    def predict(self, clip: AudioClipInput) -> GenrePrediction:
        if self._error is not None:
            raise self._error
        return self._prediction

    def health_check(self) -> bool:
        return self._healthy

    def get_model_info(self) -> ModelInfo:
        return FakeAudioClassifier().get_model_info()


class FakeAudioFileStorage:
    """In-memory хранилище байтов загруженных аудиофайлов."""

    def __init__(self) -> None:
        self.files: dict[str, bytes] = {}
        self._counter: int = 1

    def save(self, user_id: int, filename: str, data: bytes) -> str:
        key = f"{user_id}/{self._counter}_{filename}"
        self._counter += 1
        self.files[key] = data
        return key

    def load(self, file_key: str) -> bytes:
        return self.files[file_key]

    def exists(self, file_key: str) -> bool:
        return file_key in self.files

    def delete(self, file_key: str) -> None:
        self.files.pop(file_key, None)


class FakeAudioTagEditor:
    """Заглушка редактора метаданных аудиофайлов."""

    def __init__(self, initial_metadata: AudioMetadata | None = None) -> None:
        self._initial_metadata = initial_metadata or AudioMetadata()
        self.last_written_metadata: AudioMetadata | None = None

    def read_tags(self, audio_bytes: bytes, filename: str) -> AudioMetadata:
        return AudioMetadata(
            title=self._initial_metadata.title,
            artist=self._initial_metadata.artist,
            album=self._initial_metadata.album,
            year=self._initial_metadata.year,
            genre=self._initial_metadata.genre,
        )

    def write_tags(self, audio_bytes: bytes, filename: str, metadata: AudioMetadata) -> bytes:
        self.last_written_metadata = metadata
        return audio_bytes + f"|genre={metadata.genre}".encode()


class FakeLogReader:
    def __init__(self, entries: list[LogEntry] | None = None) -> None:
        self._entries = entries or []

    def read_logs(
        self,
        service: str | None = None,
        level: str | None = None,
        user_id: int | None = None,
        limit: int = 200,
    ) -> list[LogEntry]:
        result = self._entries
        if service:
            result = [item for item in result if item.service == service]
        if level:
            result = [item for item in result if item.level == level]
        if user_id is not None:
            result = [item for item in result if item.user_id == user_id]
        return result[:limit]
