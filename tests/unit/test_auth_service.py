import pytest

from audio_genre_ml.domain import (
    InvalidCredentialsError,
    InvalidUsernameError,
    UserAlreadyExistsError,
    ValidationError,
)
from audio_genre_ml.services import AuthService
from tests.unit.fakes import FakePasswordHasher, FakeUserRepository


def test_register_and_authenticate_success() -> None:
    repo = FakeUserRepository()
    service = AuthService(user_repo=repo, password_hasher=FakePasswordHasher())

    created = service.register("user", "password")
    assert created.id == 1
    assert created.username == "user"
    assert created.hashed_password == "hashed:password"

    authenticated = service.authenticate("user", "password")
    assert authenticated.id == created.id


def test_register_rejects_short_password() -> None:
    service = AuthService(user_repo=FakeUserRepository(), password_hasher=FakePasswordHasher())
    with pytest.raises(ValidationError):
        service.register("user", "123")


def test_register_rejects_duplicate_username() -> None:
    service = AuthService(user_repo=FakeUserRepository(), password_hasher=FakePasswordHasher())
    service.register("user", "password")

    with pytest.raises(UserAlreadyExistsError):
        service.register("user", "another456")


def test_register_rejects_invalid_username() -> None:
    service = AuthService(user_repo=FakeUserRepository(), password_hasher=FakePasswordHasher())
    with pytest.raises(InvalidUsernameError):
        service.register("x", "password")


def test_authenticate_rejects_wrong_password_or_unknown_user() -> None:
    service = AuthService(user_repo=FakeUserRepository(), password_hasher=FakePasswordHasher())
    service.register("user", "password")

    with pytest.raises(InvalidCredentialsError):
        service.authenticate("user", "wrongpass")

    with pytest.raises(InvalidCredentialsError):
        service.authenticate("unknown", "password")
