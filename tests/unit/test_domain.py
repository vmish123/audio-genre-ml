from datetime import UTC, datetime

import pytest

from audio_genre_ml.domain import (
    AudioClipInput,
    AudioMetadata,
    GenrePrediction,
    InvalidAudioError,
    InvalidUsernameError,
    User,
    ValidationError,
)


def test_user_validates_username_and_strips_spaces() -> None:
    user = User(id=1, username="  user  ", hashed_password="pass", created_at=datetime.now(UTC))
    assert user.username == "user"


@pytest.mark.parametrize("bad_name", ["ab", "a" * 51, "john doe", "   "])
def test_user_rejects_invalid_username(bad_name: str) -> None:
    with pytest.raises(InvalidUsernameError):
        User(id=None, username=bad_name, hashed_password="pass", created_at=datetime.now(UTC))


def test_audio_clip_input_valid() -> None:
    clip = AudioClipInput(
        filename="song.MP3",
        audio_bytes=b"fake-mp3-bytes",
        clip_offset_sec=5.0,
        clip_duration_sec=15.0,
    )
    assert clip.file_extension == ".mp3"
    assert clip.file_size_kb == 1


@pytest.mark.parametrize(
    ("filename", "data", "offset", "duration"),
    [
        ("", b"123", 0.0, 15.0),
        ("track.txt", b"123", 0.0, 15.0),
        ("track.mp3", b"", 0.0, 15.0),
        ("track.wav", b"123", -1.0, 15.0),
        ("track.flac", b"123", 0.0, 0.5),
        ("track.ogg", b"123", 0.0, 31.0),
    ],
)
def test_audio_clip_input_rejects_invalid_params(
    filename: str, data: bytes, offset: float, duration: float
) -> None:
    with pytest.raises(InvalidAudioError):
        AudioClipInput(
            filename=filename,
            audio_bytes=data,
            clip_offset_sec=offset,
            clip_duration_sec=duration,
        )


def test_genre_prediction_rejects_invalid_confidence() -> None:
    with pytest.raises(ValidationError):
        GenrePrediction(predicted_genre="rock", confidence=1.2, top_scores={"rock": 1.2})


def test_audio_metadata_validates_year() -> None:
    meta = AudioMetadata(title=" Track ", artist=" Band ", year=2024, genre=" Rock ")
    assert meta.title == "Track"
    assert meta.artist == "Band"
    assert meta.genre == "Rock"

    with pytest.raises(ValidationError):
        AudioMetadata(year=999)
