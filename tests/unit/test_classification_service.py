import pytest

from audio_genre_ml.domain import AudioClipInput, InvalidAudioError, PredictionServiceError
from audio_genre_ml.services import GenreClassificationService
from tests.unit.fakes import FakeAudioClassifier


def test_classify_returns_prediction() -> None:
    classifier = FakeAudioClassifier()
    service = GenreClassificationService(classifier=classifier)
    clip = AudioClipInput(filename="demo.mp3", audio_bytes=b"audio-bytes")

    result = service.classify(clip)
    assert result.predicted_genre == "rock"
    assert result.confidence == 0.88


def test_classify_propagates_domain_error() -> None:
    classifier = FakeAudioClassifier(error=InvalidAudioError("Битый поток"))
    service = GenreClassificationService(classifier=classifier)
    clip = AudioClipInput(filename="demo.mp3", audio_bytes=b"audio-bytes")

    with pytest.raises(InvalidAudioError):
        service.classify(clip)


def test_classify_wraps_unexpected_error() -> None:
    classifier = FakeAudioClassifier(error=RuntimeError("CUDA out of memory"))
    service = GenreClassificationService(classifier=classifier)
    clip = AudioClipInput(filename="demo.mp3", audio_bytes=b"audio-bytes")

    with pytest.raises(PredictionServiceError):
        service.classify(clip)


def test_get_model_info() -> None:
    service = GenreClassificationService(classifier=FakeAudioClassifier())
    info = service.get_model_info()
    assert info.target_sample_rate == 16000
    assert "rock" in info.classes
