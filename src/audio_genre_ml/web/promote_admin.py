import sys

from audio_genre_ml.config import Settings
from audio_genre_ml.infrastructure.db import (
    SqlAlchemyUserRepository,
    create_sync_engine,
    create_sync_session_factory,
)


def main() -> None:
    """Назначает зарегистрированного пользователя администратором по username."""
    if len(sys.argv) != 2:
        print("Использование: uv run python -m audio_genre_ml.web.promote_admin <username>")
        raise SystemExit(1)

    username = sys.argv[1].strip()
    settings = Settings()
    engine = create_sync_engine(settings.require_database_url())
    session_factory = create_sync_session_factory(engine)
    repo = SqlAlchemyUserRepository(session_factory)

    updated = repo.set_admin(username, True)
    engine.dispose()

    if updated is None:
        print(f"Пользователь '{username}' не найден.")
        raise SystemExit(1)
    print(f"Пользователь '{updated.username}' назначен администратором.")


if __name__ == "__main__":
    main()
