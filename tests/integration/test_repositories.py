from collections.abc import Iterator
from datetime import UTC, datetime, timedelta

import pytest
from sqlalchemy import create_engine
from sqlalchemy.orm import Session, sessionmaker

from audio_genre_ml.domain import PredictionRecord, UserAlreadyExistsError
from audio_genre_ml.infrastructure.db import (
    Base,
    SqlAlchemyPredictionRepository,
    SqlAlchemyUserRepository,
    create_sync_session_factory,
)
from audio_genre_ml.infrastructure.security import BcryptPasswordHasher


@pytest.fixture()
def session_factory() -> Iterator[sessionmaker[Session]]:
    """Создаёт изолированную БД со всеми таблицами."""
    engine = create_engine("sqlite:///:memory:")
    Base.metadata.create_all(engine)
    yield create_sync_session_factory(engine)
    Base.metadata.drop_all(engine)
    engine.dispose()


def test_user_repository_create_and_fetch(session_factory: sessionmaker[Session]) -> None:
    repo = SqlAlchemyUserRepository(session_factory)

    created = repo.create(username="user", hashed_password="hashed_value")
    assert created.id is not None
    assert created.username == "user"
    assert created.hashed_password == "hashed_value"
    assert created.is_admin is False

    by_id = repo.get_by_id(created.id)
    assert by_id is not None
    assert by_id.username == "user"

    by_name = repo.get_by_username("user")
    assert by_name is not None
    assert by_name.id == created.id

    assert repo.get_by_id(9999) is None
    assert repo.get_by_username("nonexistent") is None

    promoted = repo.set_admin("user", True)
    assert promoted is not None and promoted.is_admin is True


def test_user_repository_rejects_duplicate_username(
    session_factory: sessionmaker[Session],
) -> None:
    repo = SqlAlchemyUserRepository(session_factory)
    repo.create(username="user", hashed_password="h1")

    with pytest.raises(UserAlreadyExistsError):
        repo.create(username="user", hashed_password="h2")


def test_prediction_repository_create_get_and_list_order(
    session_factory: sessionmaker[Session],
) -> None:
    user_repo = SqlAlchemyUserRepository(session_factory)
    pred_repo = SqlAlchemyPredictionRepository(session_factory)

    user1 = user_repo.create(username="alice", hashed_password="h1")
    user2 = user_repo.create(username="bob", hashed_password="h2")
    assert user1.id is not None
    assert user2.id is not None

    now = datetime.now(UTC)
    first = pred_repo.create(
        PredictionRecord(
            id=None,
            user_id=user1.id,
            filename="test.mp3",
            file_size_kb=3200,
            clip_offset_sec=0.0,
            clip_duration_sec=15.0,
            predicted_genre="rock",
            confidence=0.81,
            top_scores={"rock": 0.81, "pop": 0.12},
            created_at=now,
            file_key="1/def_test.mp3",
        )
    )
    second = pred_repo.create(
        PredictionRecord(
            id=None,
            user_id=user1.id,
            filename="test2.flac",
            file_size_kb=12500,
            clip_offset_sec=10.5,
            clip_duration_sec=20.0,
            predicted_genre="electronic",
            confidence=0.92,
            top_scores={"electronic": 0.92, "trance": 0.05},
            created_at=now + timedelta(seconds=10),
            file_key="1/def_test2.flac",
        )
    )
    pred_repo.create(
        PredictionRecord(
            id=None,
            user_id=user2.id,
            filename="bob_rock.wav",
            file_size_kb=5000,
            clip_offset_sec=0.0,
            clip_duration_sec=10.0,
            predicted_genre="rock",
            confidence=0.77,
            top_scores={"rock": 0.77},
            created_at=now,
            file_key=None,
        )
    )

    assert first.id is not None
    assert second.id is not None

    fetched = pred_repo.get_by_id(second.id)
    assert fetched is not None
    assert fetched.filename == "test2.flac"
    assert fetched.clip_offset_sec == 10.5
    assert fetched.top_scores == {"electronic": 0.92, "trance": 0.05}
    assert fetched.file_key == "1/def_test2.flac"
    assert pred_repo.get_by_id(9999) is None

    alice_history = pred_repo.list_by_user_id(user1.id)
    assert [rec.filename for rec in alice_history] == ["test2.flac", "test.mp3"]

    bob_history = pred_repo.list_by_user_id(user2.id)
    assert len(bob_history) == 1
    assert bob_history[0].predicted_genre == "rock"


def test_bcrypt_password_hasher() -> None:
    hasher = BcryptPasswordHasher(rounds=4)
    hashed = hasher.hash("SuperSecret123")

    assert hashed != "SuperSecret123"
    assert hashed.startswith("$2b$")
    assert hasher.verify("SuperSecret123", hashed) is True
    assert hasher.verify("WrongPassword", hashed) is False
