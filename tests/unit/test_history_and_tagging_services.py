from datetime import UTC, datetime

import pytest

from audio_genre_ml.domain import (
    AudioClipInput,
    AudioMetadata,
    AudioNotFoundError,
    GenrePrediction,
    PredictionRecord,
    PredictionServiceError,
)
from audio_genre_ml.services import AudioTaggingService, PredictionHistoryService
from tests.unit.fakes import (
    FakeAudioFileStorage,
    FakeAudioTagEditor,
    FakeMLApiClient,
    FakePredictionRepository,
)


def test_predict_and_save_stores_file_and_record() -> None:
    client = FakeMLApiClient()
    repo = FakePredictionRepository()
    storage = FakeAudioFileStorage()
    service = PredictionHistoryService(ml_client=client, prediction_repo=repo, file_storage=storage)

    clip = AudioClipInput(filename="jazz.mp3", audio_bytes=b"sound-data")
    record = service.predict_and_save(user_id=7, clip=clip)

    assert record.id == 1
    assert record.predicted_genre == "jazz"
    assert record.file_key is not None
    assert storage.exists(record.file_key)
    assert len(service.get_user_history(user_id=7)) == 1
    assert len(service.get_user_history(user_id=99)) == 0


def test_predict_and_save_does_not_store_on_ml_failure() -> None:
    client = FakeMLApiClient(error=PredictionServiceError("ML API недоступен"))
    repo = FakePredictionRepository()
    storage = FakeAudioFileStorage()
    service = PredictionHistoryService(ml_client=client, prediction_repo=repo, file_storage=storage)

    clip = AudioClipInput(filename="jazz.mp3", audio_bytes=b"sound-data")
    with pytest.raises(PredictionServiceError):
        service.predict_and_save(user_id=7, clip=clip)

    assert storage.files == {}
    assert repo.list_by_user_id(7) == []


def test_predict_and_save_cleans_up_file_if_db_fails() -> None:
    client = FakeMLApiClient()
    repo = FakePredictionRepository(should_fail_on_create=True)
    storage = FakeAudioFileStorage()
    service = PredictionHistoryService(ml_client=client, prediction_repo=repo, file_storage=storage)

    clip = AudioClipInput(filename="jazz.mp3", audio_bytes=b"sound-data")
    with pytest.raises(RuntimeError):
        service.predict_and_save(user_id=7, clip=clip)

    assert storage.files == {}


def test_tagging_service_reads_and_applies_tags_for_owner() -> None:
    repo = FakePredictionRepository()
    storage = FakeAudioFileStorage()
    editor = FakeAudioTagEditor(initial_metadata=AudioMetadata(title="Ode", artist="Beethoven"))
    file_key = storage.save(user_id=1, filename="beethoven.mp3", data=b"raw-mp3")

    record = repo.create(
        PredictionRecord(
            id=None,
            user_id=1,
            filename="beethoven.mp3",
            file_size_kb=10,
            clip_offset_sec=0.0,
            clip_duration_sec=15.0,
            predicted_genre="classical",
            confidence=0.95,
            top_scores={"classical": 0.95},
            created_at=datetime.now(UTC),
            file_key=file_key,
        )
    )
    assert record.id is not None

    tagging = AudioTaggingService(tag_editor=editor, file_storage=storage, prediction_repo=repo)
    ctx = tagging.get_track_for_editing(user_id=1, record_id=record.id)
    assert ctx.record.id == record.id
    assert ctx.has_audio is True
    assert ctx.metadata.title == "Ode"
    assert ctx.metadata.genre == "classical"

    export_name, updated_bytes = tagging.apply_tags_and_export(
        user_id=1,
        record_id=record.id,
        metadata=AudioMetadata(title="Ode to Joy", artist="Beethoven", genre="classical"),
    )
    assert export_name == "tagged_beethoven.mp3"
    assert updated_bytes.endswith(b"|genre=classical")


def test_tagging_service_blocks_access_to_other_users_track() -> None:
    repo = FakePredictionRepository()
    storage = FakeAudioFileStorage()
    editor = FakeAudioTagEditor()
    file_key = storage.save(user_id=1, filename="secret.mp3", data=b"raw-mp3")

    record = repo.create(
        PredictionRecord(
            id=None,
            user_id=1,
            filename="secret.mp3",
            file_size_kb=10,
            clip_offset_sec=0.0,
            clip_duration_sec=15.0,
            predicted_genre="pop",
            confidence=0.80,
            top_scores={"pop": 0.80},
            created_at=datetime.now(UTC),
            file_key=file_key,
        )
    )
    assert record.id is not None

    tagging = AudioTaggingService(tag_editor=editor, file_storage=storage, prediction_repo=repo)
    with pytest.raises(AudioNotFoundError):
        tagging.get_track_for_editing(user_id=2, record_id=record.id)

    with pytest.raises(AudioNotFoundError):
        tagging.get_audio_bytes(user_id=2, record_id=record.id)


def test_get_user_history_with_stats_calculates_relative_confidence() -> None:
    client = FakeMLApiClient(
        prediction=GenrePrediction(
            predicted_genre="Rock",
            confidence=0.40,
            top_scores={"Rock": 0.40, "Metal": 0.10},
        )
    )
    repo = FakePredictionRepository()
    storage = FakeAudioFileStorage()
    service = PredictionHistoryService(ml_client=client, prediction_repo=repo, file_storage=storage)

    clip = AudioClipInput(filename="riff.wav", audio_bytes=b"sound")
    rec = service.predict_and_save(user_id=3, clip=clip)
    assert rec.relative_confidence == 80.0

    records, stats = service.get_user_history_with_stats(user_id=3)
    assert len(records) == 1
    assert stats.total == 1
    assert stats.top_genre == "Rock"
    assert stats.avg_confidence == 80.0
