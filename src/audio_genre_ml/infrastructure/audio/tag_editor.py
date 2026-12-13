import tempfile
from pathlib import Path
from typing import Any

import mutagen
from mutagen import id3 as mutagen_id3
from mutagen.flac import FLAC
from mutagen.mp3 import MP3
from mutagen.oggvorbis import OggVorbis
from mutagen.wave import WAVE

from audio_genre_ml.domain import AudioMetadata, TaggingError


class MutagenAudioTagEditor:
    """Реализация AudioTagEditor с использованием библиотеки mutagen."""

    @staticmethod
    def _extract_year(raw_date: str) -> int | None:
        prefix = raw_date.strip()[:4]
        if len(prefix) == 4 and prefix.isdigit():
            year = int(prefix)
            if 1000 <= year <= 2100:
                return year
        return None

    def read_tags(self, audio_bytes: bytes, filename: str) -> AudioMetadata:
        """Считывает существующие теги из байтов аудиофайла."""
        ext = Path(filename).suffix.lower()
        tmp_path: Path | None = None
        try:
            with tempfile.NamedTemporaryFile(suffix=ext, delete=False) as tmp:
                tmp.write(audio_bytes)
                tmp_path = Path(tmp.name)

            audio = mutagen.File(str(tmp_path))
            if audio is None or not audio.tags:
                return AudioMetadata()

            tags: Any = audio.tags
            audio_info: Any = getattr(audio, "info", None)
            duration_sec = round(float(getattr(audio_info, "length", 0.0)), 1)

            if isinstance(audio, (MP3, WAVE)):
                title = str(tags["TIT2"].text[0]) if "TIT2" in tags else ""
                artist = str(tags["TPE1"].text[0]) if "TPE1" in tags else ""
                album = str(tags["TALB"].text[0]) if "TALB" in tags else ""
                genre = str(tags["TCON"].text[0]) if "TCON" in tags else ""
                raw_year = ""
                if "TDRC" in tags:
                    raw_year = str(tags["TDRC"].text[0])
                elif "TYER" in tags:
                    raw_year = str(tags["TYER"].text[0])
                return AudioMetadata(
                    title=title,
                    artist=artist,
                    album=album,
                    year=self._extract_year(raw_year),
                    genre=genre,
                    duration_sec=duration_sec,
                )

            if isinstance(audio, (FLAC, OggVorbis)):
                return AudioMetadata(
                    title=str(tags.get("title", [""])[0]),
                    artist=str(tags.get("artist", [""])[0]),
                    album=str(tags.get("album", [""])[0]),
                    year=self._extract_year(str(tags.get("date", [""])[0])),
                    genre=str(tags.get("genre", [""])[0]),
                    duration_sec=duration_sec,
                )

            return AudioMetadata()
        except Exception as exc:
            raise TaggingError(f"Ошибка при чтении тегов файла '{filename}': {exc}") from exc
        finally:
            if tmp_path is not None and tmp_path.exists():
                tmp_path.unlink(missing_ok=True)

    def write_tags(self, audio_bytes: bytes, filename: str, metadata: AudioMetadata) -> bytes:
        """Записывает обновлённые теги в аудиофайл и возвращает обновлённые байты."""
        ext = Path(filename).suffix.lower()
        tmp_path: Path | None = None
        try:
            with tempfile.NamedTemporaryFile(suffix=ext, delete=False) as tmp:
                tmp.write(audio_bytes)
                tmp_path = Path(tmp.name)

            audio = mutagen.File(str(tmp_path))
            if audio is None:
                raise TaggingError(f"Неподдерживаемый аудиоформат для записи тегов: '{ext}'.")

            audio_obj: Any = audio
            if isinstance(audio, (MP3, WAVE)):
                if audio_obj.tags is None:
                    audio_obj.add_tags()
                id3_mod: Any = mutagen_id3
                tags: Any = audio_obj.tags
                tags.add(id3_mod.TIT2(encoding=3, text=metadata.title))
                tags.add(id3_mod.TPE1(encoding=3, text=metadata.artist))
                tags.add(id3_mod.TALB(encoding=3, text=metadata.album))
                tags.add(id3_mod.TCON(encoding=3, text=metadata.genre))
                if metadata.year is not None:
                    tags.add(id3_mod.TDRC(encoding=3, text=str(metadata.year)))
                if isinstance(audio, MP3):
                    audio_obj.save(v2_version=3)
                else:
                    audio_obj.save()
            elif isinstance(audio, (FLAC, OggVorbis)):
                if audio_obj.tags is None:
                    audio_obj.add_tags()
                tags = audio_obj.tags
                tags["title"] = metadata.title
                tags["artist"] = metadata.artist
                tags["album"] = metadata.album
                tags["genre"] = metadata.genre
                if metadata.year is not None:
                    tags["date"] = str(metadata.year)
                audio_obj.save()
            else:
                raise TaggingError(f"Запись тегов не поддерживается для формата '{ext}'.")

            return tmp_path.read_bytes()
        except TaggingError:
            raise
        except Exception as exc:
            raise TaggingError(f"Ошибка при записи тегов файла '{filename}': {exc}") from exc
        finally:
            if tmp_path is not None and tmp_path.exists():
                tmp_path.unlink(missing_ok=True)
