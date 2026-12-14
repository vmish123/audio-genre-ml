import re
import tempfile
from pathlib import Path
from typing import Any

import mutagen
from mutagen import id3 as mutagen_id3
from mutagen.flac import FLAC, Picture
from mutagen.id3 import APIC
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

    @staticmethod
    def _detect_image_mime(image_bytes: bytes) -> str:
        return "image/png" if image_bytes.startswith(b"\x89PNG") else "image/jpeg"

    def read_tags(self, audio_bytes: bytes, filename: str) -> AudioMetadata:
        """Считывает существующие теги, длительность и обложку из байтов аудиофайла."""
        ext = Path(filename).suffix.lower()
        tmp_path: Path | None = None
        try:
            with tempfile.NamedTemporaryFile(suffix=ext, delete=False) as tmp:
                tmp.write(audio_bytes)
                tmp_path = Path(tmp.name)

            audio = mutagen.File(str(tmp_path))
            if audio is None:
                return AudioMetadata()

            audio_info: Any = getattr(audio, "info", None)
            duration_sec = round(float(getattr(audio_info, "length", 0.0)), 1)
            if not audio.tags:
                return AudioMetadata(duration_sec=duration_sec)

            tags: Any = audio.tags
            cover_data: bytes | None = None
            cover_mime: str | None = None

            if isinstance(audio, (MP3, WAVE)):
                title = str(tags["TIT2"].text[0]) if "TIT2" in tags else ""
                artist = str(tags["TPE1"].text[0]) if "TPE1" in tags else ""
                album = str(tags["TALB"].text[0]) if "TALB" in tags else ""
                genre = (
                    ", ".join(str(g).strip() for g in tags["TCON"].text if str(g).strip())
                    if "TCON" in tags
                    else ""
                )
                raw_year = ""
                if "TDRC" in tags:
                    raw_year = str(tags["TDRC"].text[0])
                elif "TYER" in tags:
                    raw_year = str(tags["TYER"].text[0])

                for tag in tags.values():
                    if isinstance(tag, APIC):
                        raw_pic = getattr(tag, "data", None)
                        raw_mime = getattr(tag, "mime", None)
                        if isinstance(raw_pic, (bytes, bytearray)):
                            cover_data = bytes(raw_pic)
                            cover_mime = str(raw_mime) if raw_mime else "image/jpeg"
                        break

                return AudioMetadata(
                    title=title,
                    artist=artist,
                    album=album,
                    year=self._extract_year(raw_year),
                    genre=genre,
                    duration_sec=duration_sec,
                    cover_data=cover_data,
                    cover_mime=cover_mime,
                )

            if isinstance(audio, (FLAC, OggVorbis)):
                if isinstance(audio, FLAC):
                    pictures: list[Any] = list(getattr(audio, "pictures", []))
                    if pictures:
                        raw_pic = getattr(pictures[0], "data", None)
                        raw_mime = getattr(pictures[0], "mime", None)
                        if isinstance(raw_pic, (bytes, bytearray)):
                            cover_data = bytes(raw_pic)
                            cover_mime = str(raw_mime) if raw_mime else "image/jpeg"

                return AudioMetadata(
                    title=str(tags.get("title", [""])[0]),
                    artist=str(tags.get("artist", [""])[0]),
                    album=str(tags.get("album", [""])[0]),
                    year=self._extract_year(str(tags.get("date", [""])[0])),
                    genre=", ".join(
                        str(g).strip() for g in tags.get("genre", []) if str(g).strip()
                    ),
                    duration_sec=duration_sec,
                    cover_data=cover_data,
                    cover_mime=cover_mime,
                )

            return AudioMetadata(duration_sec=duration_sec)
        except Exception as exc:
            raise TaggingError(f"Ошибка при чтении тегов файла '{filename}': {exc}") from exc
        finally:
            if tmp_path is not None and tmp_path.exists():
                tmp_path.unlink(missing_ok=True)

    def write_tags(self, audio_bytes: bytes, filename: str, metadata: AudioMetadata) -> bytes:
        """Записывает обновлённые теги и обложку в аудиофайл."""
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
            genres_list = self._split_genres(metadata.genre)
            if isinstance(audio, (MP3, WAVE)):
                if audio_obj.tags is None:
                    audio_obj.add_tags()
                id3_mod: Any = mutagen_id3
                tags: Any = audio_obj.tags
                tags.add(id3_mod.TIT2(encoding=3, text=metadata.title))
                tags.add(id3_mod.TPE1(encoding=3, text=metadata.artist))
                tags.add(id3_mod.TALB(encoding=3, text=metadata.album))
                tags.add(id3_mod.TCON(encoding=3, text=genres_list or [""]))
                if metadata.year is not None:
                    tags.add(id3_mod.TDRC(encoding=3, text=str(metadata.year)))

                if metadata.cover_data is not None:
                    mime = metadata.cover_mime or self._detect_image_mime(metadata.cover_data)
                    tags.delall("APIC")
                    tags.add(
                        id3_mod.APIC(
                            encoding=3,
                            mime=mime,
                            type=3,
                            desc="Cover",
                            data=metadata.cover_data,
                        )
                    )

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
                tags["genre"] = genres_list or [""]
                if metadata.year is not None:
                    tags["date"] = str(metadata.year)

                if isinstance(audio, FLAC) and metadata.cover_data is not None:
                    pic_cls: Any = Picture
                    pic = pic_cls()
                    pic.type = 3
                    pic.mime = metadata.cover_mime or self._detect_image_mime(metadata.cover_data)
                    pic.desc = "Front Cover"
                    pic.data = metadata.cover_data
                    audio_obj.clear_pictures()
                    audio_obj.add_picture(pic)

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

    @staticmethod
    def _split_genres(raw_genre: str) -> list[str]:
        return [item.strip() for item in re.split(r"[,;]+", raw_genre) if item.strip()]
