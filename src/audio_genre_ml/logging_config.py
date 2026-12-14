import logging
import sys
from contextvars import ContextVar, Token
from logging.handlers import RotatingFileHandler
from pathlib import Path

_log_user_id: ContextVar[int | None] = ContextVar("log_user_id", default=None)


def get_log_user_id() -> int | None:
    """Возвращает user_id из контекста текущего запроса."""
    return _log_user_id.get()


def set_log_user_id(user_id: int | None) -> Token[int | None]:
    """Устанавливает user_id в контекст текущего потока или async-задачи."""
    return _log_user_id.set(user_id)


def reset_log_user_id(token: Token[int | None]) -> None:
    """Сбрасывает user_id после завершения обработки запроса."""
    _log_user_id.reset(token)


class UserContextLogFilter(logging.Filter):
    """Добавляет метку [user_id=...] во все записи лога внутри запроса."""

    def filter(self, record: logging.LogRecord) -> bool:
        uid = _log_user_id.get()
        record.user_tag = f" [user_id={uid}]" if uid is not None else ""
        return True


def setup_logging(
    service_name: str,
    level: int = logging.INFO,
    log_dir: str | Path | None = None,
) -> logging.Logger:
    """Настраивает логгер сервиса."""
    root_logger = logging.getLogger()
    root_logger.setLevel(level)

    formatter = logging.Formatter(
        fmt=f"%(asctime)s | %(levelname)s: [{service_name}]  %(name)s%(user_tag)s - %(message)s",
        datefmt="%Y-%m-%d %H:%M:%S",
    )
    user_filter = UserContextLogFilter()

    has_stream = any(type(handler) is logging.StreamHandler for handler in root_logger.handlers)
    if not has_stream:
        stream_handler = logging.StreamHandler(sys.stdout)
        stream_handler.setFormatter(formatter)
        stream_handler.addFilter(user_filter)
        root_logger.addHandler(stream_handler)

    if log_dir:
        base_dir = Path(log_dir)
        base_dir.mkdir(parents=True, exist_ok=True)
        log_file = (base_dir / f"{service_name}.log").resolve()
        has_file = any(
            isinstance(handler, RotatingFileHandler)
            and Path(handler.baseFilename).resolve() == log_file
            for handler in root_logger.handlers
        )
        if not has_file:
            file_handler = RotatingFileHandler(
                log_file,
                maxBytes=2 * 1024 * 1024,
                backupCount=3,
                encoding="utf-8",
            )
            file_handler.setFormatter(formatter)
            file_handler.addFilter(user_filter)
            root_logger.addHandler(file_handler)

    logging.getLogger("httpx").setLevel(logging.WARNING)
    logging.getLogger("httpcore").setLevel(logging.WARNING)

    return logging.getLogger(service_name)
