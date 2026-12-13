import base64
import io
import struct
import wave
from collections.abc import Iterator

import pytest
from fastapi.testclient import TestClient

from audio_genre_ml.config import Settings
from audio_genre_ml.domain import GenrePrediction
from audio_genre_ml.ml_api.app import create_app
from audio_genre_ml.services import GenreClassificationService
from tests.unit.fakes import FakeAudioClassifier


def _make_base64_wav() -> str:
    buf = io.BytesIO()
    with wave.open(buf, "wb") as wav_file:
        wav_file.setnchannels(1)
        wav_file.setsampwidth(2)
        wav_file.setframerate(16000)
        wav_file.writeframes(struct.pack("<h", 0) * 16000)
    return base64.b64encode(buf.getvalue()).decode("ascii")


@pytest.fixture()
def client() -> Iterator[TestClient]:
    fake_prediction = GenrePrediction(
        predicted_genre="Rock",
        confidence=0.89,
        top_scores={"Rock": 0.89, "Heavy Metal": 0.07, "Pop": 0.04},
    )
    service = GenreClassificationService(classifier=FakeAudioClassifier(prediction=fake_prediction))
    app = create_app(
        classification_service=service,
        settings=Settings(async_database_url="", logs_dir=""),
    )
    with TestClient(app) as test_client:
        yield test_client


def test_health_endpoint(client: TestClient) -> None:
    response = client.get("/health")
    assert response.status_code == 200
    body = response.json()
    assert body["status"] == "ok"
    assert body["model_loaded"] is True


def test_model_info_endpoint(client: TestClient) -> None:
    response = client.get("/model-info")
    assert response.status_code == 200
    body = response.json()
    assert body["model_name"] == "fake/distilhubert-test"
    assert body["target_sample_rate"] == 16000
    assert "rock" in body["classes"]
    assert "audio_base64" in body["feature_schema"]


def test_predict_endpoint_success(client: TestClient) -> None:
    payload = {
        "filename": "guitar_riff.wav",
        "audio_base64": _make_base64_wav(),
        "clip_offset_sec": 0.0,
        "clip_duration_sec": 10.0,
    }
    response = client.post("/predict", json=payload)
    assert response.status_code == 200
    body = response.json()
    assert body["predicted_genre"] == "Rock"
    assert body["confidence"] == 0.89
    assert body["top_scores"]["Rock"] == 0.89


def test_predict_endpoint_rejects_invalid_base64(client: TestClient) -> None:
    payload = {
        "filename": "guitar_riff.wav",
        "audio_base64": "not-valid-base64!!!",
        "clip_offset_sec": 0.0,
        "clip_duration_sec": 10.0,
    }
    response = client.post("/predict", json=payload)
    assert response.status_code == 422


def test_predict_endpoint_rejects_unsupported_extension(client: TestClient) -> None:
    payload = {
        "filename": "notes.txt",
        "audio_base64": _make_base64_wav(),
        "clip_offset_sec": 0.0,
        "clip_duration_sec": 10.0,
    }
    response = client.post("/predict", json=payload)
    assert response.status_code == 400


def test_predict_endpoint_returns_500_on_model_error() -> None:
    service = GenreClassificationService(
        classifier=FakeAudioClassifier(error=RuntimeError("Inference failed"))
    )
    app = create_app(
        classification_service=service,
        settings=Settings(async_database_url="", logs_dir=""),
    )
    with TestClient(app) as test_client:
        response = test_client.post(
            "/predict",
            json={
                "filename": "song.wav",
                "audio_base64": _make_base64_wav(),
                "clip_offset_sec": 0.0,
                "clip_duration_sec": 10.0,
            },
        )
    assert response.status_code == 500
