from flask import Flask

from audio_genre_ml.web.routes.admin import admin_bp
from audio_genre_ml.web.routes.auth import auth_bp
from audio_genre_ml.web.routes.predict import predict_bp
from audio_genre_ml.web.routes.tracks import tracks_bp


def register_blueprints(app: Flask) -> None:
    """Регистрирует все маршруты Flask-приложения."""
    app.register_blueprint(auth_bp)
    app.register_blueprint(predict_bp)
    app.register_blueprint(tracks_bp)
    app.register_blueprint(admin_bp)


__all__ = ["auth_bp", "predict_bp", "register_blueprints", "tracks_bp"]
