import uuid
from pathlib import Path

from audio_genre_ml.domain import AudioNotFoundError


class LocalAudioFileStorage:
    """Реализация AudioFileStorage на базе локальной директории."""

    def __init__(self, base_dir: Path | str) -> None:
        self._base_dir = Path(base_dir).resolve()
        self._base_dir.mkdir(parents=True, exist_ok=True)

    def _resolve_safe_path(self, file_key: str) -> Path:
        target = (self._base_dir / file_key).resolve()
        if not target.is_relative_to(self._base_dir):
            raise AudioNotFoundError("Некорректный ключ файла.")
        return target

    def save(self, user_id: int, filename: str, data: bytes) -> str:
        """Сохраняет байты аудиофайла и возвращает уникальный file_key."""
        safe_name = Path(filename).name
        file_key = f"{user_id}/{uuid.uuid4().hex}_{safe_name}"
        target = self._resolve_safe_path(file_key)
        target.parent.mkdir(parents=True, exist_ok=True)
        target.write_bytes(data)
        return file_key

    def load(self, file_key: str) -> bytes:
        """Считывает байты аудиофайла по ключу."""
        target = self._resolve_safe_path(file_key)
        if not target.is_file():
            raise AudioNotFoundError(f"Файл '{file_key}' не найден в хранилище.")
        return target.read_bytes()

    def exists(self, file_key: str) -> bool:
        """Проверяет наличие файла в хранилище."""
        try:
            target = self._resolve_safe_path(file_key)
        except AudioNotFoundError:
            return False
        return target.is_file()

    def delete(self, file_key: str) -> None:
        """Удаляет файл из хранилища при откате операции."""
        try:
            target = self._resolve_safe_path(file_key)
        except AudioNotFoundError:
            return
        if target.is_file():
            target.unlink(missing_ok=True)
