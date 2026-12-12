import bcrypt

from audio_genre_ml.domain import ValidationError

MAX_BCRYPT_BYTES: int = 72


class BcryptPasswordHasher:
    """Реализация PasswordHasher с использованием алгоритма bcrypt."""

    def __init__(self, rounds: int = 12) -> None:
        self._rounds = rounds

    def hash(self, raw_password: str) -> str:
        """Возвращает bcrypt-хэш пароля."""
        password_bytes = raw_password.encode("utf-8")
        if len(password_bytes) > MAX_BCRYPT_BYTES:
            raise ValidationError(f"Пароль не должен превышать {MAX_BCRYPT_BYTES} байт.")
        salt = bcrypt.gensalt(rounds=self._rounds)
        return bcrypt.hashpw(password_bytes, salt).decode("utf-8")

    def verify(self, raw_password: str, hashed_password: str) -> bool:
        """Проверяет соответствие пароля сохранённому bcrypt-хэшу."""
        password_bytes = raw_password.encode("utf-8")
        if len(password_bytes) > MAX_BCRYPT_BYTES:
            return False
        try:
            return bcrypt.checkpw(password_bytes, hashed_password.encode("utf-8"))
        except ValueError:
            return False
