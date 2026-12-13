import re
from pathlib import Path

from audio_genre_ml.domain import LogEntry

ANSI_ESCAPE_RE = re.compile(r"\x1b\[[0-9;]*[mK]")

LOG_FILES_BY_SERVICE: dict[str, str] = {
    "flask": "flask-web-app.log",
    "fastapi": "fastapi-ml-api.log",
}


class FileLogReader:
    """Реализация LogReader для чтения логов Flask и FastAPI из файлов."""

    def __init__(self, logs_dir: Path | str) -> None:
        self._logs_dir = Path(logs_dir)

    @staticmethod
    def _detect_level(line: str) -> str:
        if " | ERROR" in line or "| ERROR:" in line:
            return "ERROR"
        if " | WARNING" in line or "| WARNING:" in line:
            return "WARNING"
        if " | INFO" in line or "| INFO:" in line:
            return "INFO"
        return "OTHER"

    def read_logs(
        self,
        service: str | None = None,
        level: str | None = None,
        limit: int = 200,
    ) -> list[LogEntry]:
        """Считывает последние записи логов с фильтрацией по сервису и уровню."""
        if service in LOG_FILES_BY_SERVICE:
            targets = [(service, LOG_FILES_BY_SERVICE[service])]
        else:
            targets = list(LOG_FILES_BY_SERVICE.items())

        entries: list[LogEntry] = []
        target_level = level.upper() if level else None

        for svc_name, filename in targets:
            path = self._logs_dir / filename
            if not path.is_file():
                continue
            lines = path.read_text(encoding="utf-8", errors="replace").splitlines()
            for raw_line in lines:
                clean_line = ANSI_ESCAPE_RE.sub("", raw_line).strip()
                if not clean_line:
                    continue
                detected_level = self._detect_level(clean_line)
                if target_level and detected_level != target_level:
                    continue
                entries.append(
                    LogEntry(service=svc_name, level=detected_level, raw_line=clean_line)
                )

        entries.sort(key=lambda item: item.raw_line[:19], reverse=True)
        return entries[:limit]
