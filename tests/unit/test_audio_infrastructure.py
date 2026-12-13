import io
import struct
import wave
from pathlib import Path

import pytest

from audio_genre_ml.domain import AudioMetadata, AudioNotFoundError
from audio_genre_ml.infrastructure.audio.file_storage import LocalAudioFileStorage
from audio_genre_ml.infrastructure.audio.tag_editor import MutagenAudioTagEditor


def _make_wav_bytes() -> bytes:
    buf = io.BytesIO()
    with wave.open(buf, "wb") as wav_file:
        wav_file.setnchannels(1)
        wav_file.setsampwidth(2)
        wav_file.setframerate(16000)
        wav_file.writeframes(struct.pack("<h", 0) * 1600)
    return buf.getvalue()


def test_local_audio_file_storage_crud_and_traversal_protection(tmp_path: Path) -> None:
    storage = LocalAudioFileStorage(tmp_path)
    key = storage.save(user_id=5, filename="song.mp3", data=b"audio-payload")

    assert storage.exists(key)
    assert storage.load(key) == b"audio-payload"

    storage.delete(key)
    assert not storage.exists(key)

    with pytest.raises(AudioNotFoundError):
        storage.load("../outside.txt")


def test_mutagen_tag_editor_reads_and_writes_wav_tags() -> None:
    editor = MutagenAudioTagEditor()
    raw_wav = _make_wav_bytes()

    initial = editor.read_tags(raw_wav, "sample.wav")
    assert initial.title == ""
    fake_png = b"\x89PNG\r\n\x1a\n" + b"0" * 64

    new_meta = AudioMetadata(
        title="Sample Song",
        artist="Test Band",
        album="Demo EP",
        year=2026,
        genre="Rock",
        cover_data=fake_png,
        cover_mime="image/png",
    )
    updated_bytes = editor.write_tags(raw_wav, "sample.wav", new_meta)
    reread = editor.read_tags(updated_bytes, "sample.wav")

    assert reread.title == "Sample Song"
    assert reread.artist == "Test Band"
    assert reread.album == "Demo EP"
    assert reread.year == 2026
    assert reread.genre == "Rock"
    assert reread.cover_data == fake_png
    assert reread.cover_mime == "image/png"
