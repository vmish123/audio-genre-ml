import logging

from audio_genre_ml.domain import (
    LogEntry,
    LogReader,
    PermissionDeniedError,
    User,
    UserRepository,
    ValidationError,
)


class AdminLogService:
    """Сервис просмотра логов и управления правами администратора."""

    def __init__(
        self,
        log_reader: LogReader,
        user_repo: UserRepository,
        logger: logging.Logger | None = None,
    ) -> None:
        self._log_reader = log_reader
        self._user_repo = user_repo
        self._logger = logger or logging.getLogger(__name__)

    def get_logs(
        self,
        actor_user_id: int,
        service: str | None = None,
        level: str | None = None,
        user_id: int | None = None,
        limit: int = 200,
    ) -> list[LogEntry]:
        """Возвращает логи сервисов, проверяя права администратора."""
        actor = self._user_repo.get_by_id(actor_user_id)
        if actor is None or not actor.is_admin:
            self._logger.info(
                "Отказано в доступе к логам (user_id=%s).",
                actor_user_id,
            )
            raise PermissionDeniedError("Просмотр логов доступен только администраторам.")

        if user_id is not None and user_id <= 0:
            raise ValidationError("Идентификатор пользователя должен быть неотрицательным.")

        return self._log_reader.read_logs(
            service=service,
            level=level,
            user_id=user_id,
            limit=limit,
        )

    def promote_user(self, username: str) -> User | None:
        """Назначает пользователя администратором по имени."""
        return self._user_repo.set_admin(username.strip(), True)

    def list_users(self, actor_user_id: int) -> list[User]:
        """Возвращает список пользователей для фильтра логов."""
        actor = self._user_repo.get_by_id(actor_user_id)
        if actor is None or not actor.is_admin:
            raise PermissionDeniedError("Список пользователей доступен только администраторам.")
        return self._user_repo.list_all()
