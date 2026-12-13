from fastapi import FastAPI

from audio_genre_ml.ml_api.app import create_app

app: FastAPI = create_app()
