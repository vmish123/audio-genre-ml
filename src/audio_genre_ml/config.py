from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    """Конфигурация сервисов, загружаемая из переменных окружения."""

    model_config = SettingsConfigDict(
        env_file=".env",
        env_file_encoding="utf-8",
        extra="ignore",
    )

    database_url: str = ""
    async_database_url: str = ""
    flask_secret_key: str = ""
    ml_api_url: str = "http://localhost:8000"
    model_name: str = "MIT/ast-finetuned-audioset-10-10-0.4593"
    max_clip_duration_sec: float = 30.0
    uploads_dir: str = "uploads"
    logs_dir: str = "logs"

    def require_database_url(self) -> str:
        """Возвращает sync URL БД или выбрасывает ошибку, если он не задан."""
        if not self.database_url.strip():
            raise RuntimeError("Не задана переменная окружения DATABASE_URL.")
        return self.database_url

    def require_async_database_url(self) -> str:
        """Возвращает async URL БД или выбрасывает ошибку, если он не задан."""
        if not self.async_database_url.strip():
            raise RuntimeError("Не задана переменная окружения ASYNC_DATABASE_URL.")
        return self.async_database_url

    def require_flask_secret_key(self) -> str:
        """Возвращает секретный ключ Flask или выбрасывает ошибку, если он не задан."""
        if not self.flask_secret_key.strip():
            raise RuntimeError("Не задана переменная окружения FLASK_SECRET_KEY.")
        return self.flask_secret_key
