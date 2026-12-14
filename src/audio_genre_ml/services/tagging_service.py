import logging

from audio_genre_ml.domain import (
    AudioClipInput,
    AudioFileStorage,
    AudioMetadata,
    AudioNotFoundError,
    AudioTagEditor,
    PredictionRecord,
    PredictionRepository,
    TrackEditingContext,
)


class AudioTaggingService:
    """Сервис работы с черновиками, редактирования метаданных и экспорта аудио."""

    def __init__(
        self,
        tag_editor: AudioTagEditor,
        file_storage: AudioFileStorage,
        prediction_repo: PredictionRepository,
        logger: logging.Logger | None = None,
    ) -> None:
        self._tag_editor = tag_editor
        self._file_storage = file_storage
        self._prediction_repo = prediction_repo
        self._logger = logger or logging.getLogger(__name__)

    def save_draft(
        self,
        user_id: int,
        filename: str,
        audio_bytes: bytes,
        previous_draft_key: str | None = None,
    ) -> str:
        """Валидирует загруженный аудиофайл, заменяет прошлый черновик и возвращает ключ."""
        clip = AudioClipInput(filename=filename, audio_bytes=audio_bytes)
        if previous_draft_key:
            self._file_storage.delete(previous_draft_key)
        draft_key = self._file_storage.save(user_id, clip.filename, clip.audio_bytes)
        self._logger.info("Файл '%s' загружен в черновик (user_id=%s).", clip.filename, user_id)
        return draft_key

    def get_draft_for_workspace(self, draft_key: str, filename: str) -> AudioMetadata:
        """Возвращает текущие метаданные и длительность черновика для выбора фрагмента."""
        audio_bytes = self._file_storage.load(draft_key)
        return self._tag_editor.read_tags(audio_bytes, filename)

    def get_draft_bytes(self, draft_key: str) -> bytes:
        """Возвращает байты черновика для прослушивания в браузере."""
        return self._file_storage.load(draft_key)

    def _get_owned_record_and_key(
        self, user_id: int, record_id: int
    ) -> tuple[PredictionRecord, str]:
        record = self._prediction_repo.get_by_id(record_id)
        if record is None or record.user_id != user_id:
            raise AudioNotFoundError("Запись о треке не найдена.")
        if not record.file_key or not self._file_storage.exists(record.file_key):
            raise AudioNotFoundError("Аудиофайл для этой записи недоступен или был удалён.")
        return record, record.file_key

    def get_track_for_editing(self, user_id: int, record_id: int) -> TrackEditingContext:
        """Возвращает контекст трека: запись, теги и флаг доступности аудиофайла."""
        record = self._prediction_repo.get_by_id(record_id)
        if record is None or record.user_id != user_id:
            raise AudioNotFoundError("Запись о треке не найдена.")

        if not record.file_key or not self._file_storage.exists(record.file_key):
            return TrackEditingContext(
                record=record,
                metadata=AudioMetadata(genre=record.suggested_genre_tag),
                has_audio=False,
            )

        audio_bytes = self._file_storage.load(record.file_key)
        metadata = self._tag_editor.read_tags(audio_bytes, record.filename)
        if not metadata.genre:
            metadata.genre = record.suggested_genre_tag
        return TrackEditingContext(record=record, metadata=metadata, has_audio=True)

    def get_audio_bytes(self, user_id: int, record_id: int) -> tuple[str, bytes]:
        """Возвращает имя файла и его байты для прослушивания в браузере."""
        record, file_key = self._get_owned_record_and_key(user_id, record_id)
        return record.filename, self._file_storage.load(file_key)

    def apply_tags_and_export(
        self, user_id: int, record_id: int, metadata: AudioMetadata
    ) -> tuple[str, bytes]:
        """Записывает обновлённые теги в копию файла и возвращает его для скачивания."""
        record, file_key = self._get_owned_record_and_key(user_id, record_id)
        audio_bytes = self._file_storage.load(file_key)

        updated_bytes = self._tag_editor.write_tags(audio_bytes, record.filename, metadata)
        self._logger.info(
            "Теги записаны для record_id=%s (user_id=%s, жанр='%s').",
            record_id,
            user_id,
            metadata.genre,
        )
        export_name = f"tagged_{record.filename}"
        return export_name, updated_bytes
