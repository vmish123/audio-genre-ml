from werkzeug.security import check_password_hash, generate_password_hash


class WerkzeugPasswordHasher:
    """Реализация PasswordHasher."""

    def hash(self, raw_password: str) -> str:
        """Возвращает безопасный хэш пароля."""
        return generate_password_hash(raw_password)

    def verify(self, raw_password: str, hashed_password: str) -> bool:
        """Проверяет соответствие пароля сохранённому хэшу."""
        return check_password_hash(hashed_password, raw_password)
