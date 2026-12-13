import logging
import sys
from logging.handlers import RotatingFileHandler
from pathlib import Path


def setup_logging(
    service_name: str, level: int = logging.INFO, log_dir: str | Path | None = None
) -> logging.Logger:
    """Настраивает логгер сервиса."""
    root_logger = logging.getLogger()
    root_logger.setLevel(level)

    formatter = logging.Formatter(
        fmt=f"%(asctime)s | %(levelname)s: [{service_name}]  %(name)s - %(message)s",
        datefmt="%Y-%m-%d %H:%M:%S",
    )

    has_stream = any(type(handler) is logging.StreamHandler for handler in root_logger.handlers)
    if not has_stream:
        stream_handler = logging.StreamHandler(sys.stdout)
        stream_handler.setFormatter(formatter)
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
            root_logger.addHandler(file_handler)

    return logging.getLogger(service_name)
