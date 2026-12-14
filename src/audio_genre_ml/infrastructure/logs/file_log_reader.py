import re
from pathlib import Path

from audio_genre_ml.domain import LogEntry

ANSI_ESCAPE_RE = re.compile(r"\x1b\[[0-9;]*[mK]")
USER_ID_RE = re.compile(r"\buser_id=(\d+)\b")
TIMESTAMP_RE = re.compile(r"^(\d{4}-\d{2}-\d{2}\s+\d{2}:\d{2}:\d{2})\s*\|\s*(.+)$")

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

    @staticmethod
    def _extract_user_id(line: str) -> int | None:
        match = USER_ID_RE.search(line)
        return int(match.group(1)) if match else None

    @staticmethod
    def _extract_display_parts(line: str) -> tuple[str, str]:
        match = TIMESTAMP_RE.match(line)
        if not match:
            return "", line
        timestamp = match.group(1)
        rest = match.group(2)
        if " - " in rest:
            _, message = rest.split(" - ", maxsplit=1)
            return timestamp, message.strip()
        return timestamp, rest.strip()

    def read_logs(
        self,
        service: str | None = None,
        level: str | None = None,
        user_id: int | None = None,
        limit: int = 200,
    ) -> list[LogEntry]:
        """Считывает последние записи логов с фильтрацией по сервису, уровню и user_id."""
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
                detected_user_id = self._extract_user_id(clean_line)
                if user_id is not None and detected_user_id != user_id:
                    continue
                timestamp, message = self._extract_display_parts(clean_line)
                entries.append(
                    LogEntry(
                        service=svc_name,
                        level=detected_level,
                        raw_line=clean_line,
                        user_id=detected_user_id,
                        timestamp=timestamp,
                        message=message,
                    )
                )

        entries.sort(key=lambda item: item.raw_line[:19], reverse=True)
        return entries[:limit]
