import logging
import sys


def setup_logging(service_name: str, level: int = logging.INFO) -> logging.Logger:
    """Настраивает и возвращает корневой логгер сервиса."""
    root_logger = logging.getLogger()
    root_logger.setLevel(level)

    if not root_logger.handlers:
        handler = logging.StreamHandler(sys.stdout)
        formatter = logging.Formatter(
            fmt=f"%(asctime)s | %(levelname)s: [{service_name}]  %(name)s - %(message)s",
            datefmt="%Y-%m-%d %H:%M:%S",
        )
        handler.setFormatter(formatter)
        root_logger.addHandler(handler)

    return logging.getLogger(service_name)
