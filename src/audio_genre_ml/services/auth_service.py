import logging
from datetime import UTC, datetime

from audio_genre_ml.domain import (
    InvalidCredentialsError,
    PasswordHasher,
    User,
    UserAlreadyExistsError,
    UserRepository,
    ValidationError,
)

MIN_PASSWORD_LEN: int = 8


class AuthService:
    """Сервис регистрации и аутентификации пользователей."""

    def __init__(
        self,
        user_repo: UserRepository,
        password_hasher: PasswordHasher,
        logger: logging.Logger | None = None,
    ) -> None:
        self._user_repo = user_repo
        self._password_hasher = password_hasher
        self._logger = logger or logging.getLogger(__name__)

    def register(self, username: str, raw_password: str) -> User:
        """Регистрирует нового пользователя после валидации и хэширования пароля."""
        if len(raw_password) < MIN_PASSWORD_LEN:
            raise ValidationError(f"Пароль должен содержать не менее {MIN_PASSWORD_LEN} символов.")

        # Валидация бизнес-правил имени пользователя через доменную сущность
        candidate = User(
            id=None,
            username=username,
            hashed_password="",
            created_at=datetime.now(UTC),
        )

        existing = self._user_repo.get_by_username(candidate.username)
        if existing is not None:
            self._logger.info(
                "Попытка повторной регистрации существующего пользователя '%s'.",
                candidate.username,
            )
            raise UserAlreadyExistsError(f"Пользователь '{candidate.username}' уже существует.")

        hashed_password = self._password_hasher.hash(raw_password)
        created_user = self._user_repo.create(candidate.username, hashed_password)
        self._logger.info(
            "Зарегистрирован новый пользователь '%s' (user_id=%s).",
            created_user.username,
            created_user.id,
        )
        return created_user

    def authenticate(self, username: str, raw_password: str) -> User:
        """Проверяет учётные данные и возвращает пользователя."""
        cleaned_username = username.strip()
        user = self._user_repo.get_by_username(cleaned_username)

        if user is None or not self._password_hasher.verify(raw_password, user.hashed_password):
            self._logger.info(
                "Неудачная попытка входа для пользователя '%s'.",
                cleaned_username,
            )
            raise InvalidCredentialsError("Неверный логин или пароль.")

        self._logger.info(
            "Пользователь '%s' успешно авторизовался (user_id=%s).",
            user.username,
            user.id,
        )
        return user

    def get_user_by_id(self, user_id: int) -> User | None:
        """Возвращает пользователя по идентификатору."""
        return self._user_repo.get_by_id(user_id)
