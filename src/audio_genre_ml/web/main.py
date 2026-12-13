from flask import Flask

from audio_genre_ml.web.app import create_web_app

app: Flask = create_web_app()

if __name__ == "__main__":
    app.run(host="0.0.0.0", port=5000, debug=False)
