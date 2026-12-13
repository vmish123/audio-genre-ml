import base64
import io
import logging
from pathlib import Path

from flask import Blueprint, flash, redirect, render_template, send_file, url_for
from flask.typing import ResponseReturnValue
from werkzeug.datastructures import FileStorage

from audio_genre_ml.domain import (
    AudioMetadata,
    AudioNotFoundError,
    DomainError,
    PredictionRecord,
)
from audio_genre_ml.web.dependencies import (
    MIME_BY_EXT,
    get_current_user_id,
    get_web_services,
    login_required,
)
from audio_genre_ml.web.forms import EditTagsForm

logger = logging.getLogger(__name__)
tracks_bp = Blueprint("tracks", __name__)


def _compute_relative_top_scores(top_scores: dict[str, float]) -> dict[str, float]:
    """Вычисляет относительные доли среди предсказанных жанров."""
    total = sum(top_scores.values())
    if total <= 0:
        return {genre: 0.0 for genre in top_scores}
    return {genre: round((score / total) * 100.0, 1) for genre, score in top_scores.items()}


def _compute_history_stats(records: list[PredictionRecord]) -> dict[str, str | int | float]:
    if not records:
        return {"total": 0, "top_genre": "—", "avg_confidence": 0.0}
    counts: dict[str, int] = {}
    for rec in records:
        counts[rec.predicted_genre] = counts.get(rec.predicted_genre, 0) + 1
    top_genre = max(counts.items(), key=lambda item: item[1])[0]
    avg_conf = round((sum(rec.confidence for rec in records) / len(records)) * 100.0, 1)
    return {"total": len(records), "top_genre": top_genre, "avg_confidence": avg_conf}


@tracks_bp.route("/tracks/<int:record_id>", methods=["GET"])
@login_required
def track_detail(record_id: int) -> ResponseReturnValue:
    """Страница результата классификации и редактора метаданных трека."""
    user_id = get_current_user_id()
    assert user_id is not None

    services = get_web_services()
    try:
        record, metadata = services.tagging_service.get_track_for_editing(user_id, record_id)
    except AudioNotFoundError as exc:
        flash(str(exc), "warning")
        return redirect(url_for("tracks.history"))

    form = EditTagsForm(
        title=metadata.title,
        artist=metadata.artist,
        album=metadata.album,
        year=metadata.year,
        genre=metadata.genre,
    )
    has_audio = bool(record.file_key and services.file_storage.exists(record.file_key))
    relative_scores = _compute_relative_top_scores(record.top_scores)
    cover_data_uri: str | None = None
    if metadata.cover_data:
        mime = metadata.cover_mime or "image/jpeg"
        b64_cover = base64.b64encode(metadata.cover_data).decode("ascii")
        cover_data_uri = f"data:{mime};base64,{b64_cover}"

    return render_template(
        "result.html",
        record=record,
        form=form,
        has_audio=has_audio,
        relative_scores=relative_scores,
        cover_data_uri=cover_data_uri,
    )


@tracks_bp.route("/tracks/<int:record_id>/audio", methods=["GET"])
@login_required
def stream_track(record_id: int) -> ResponseReturnValue:
    """Стриминг сохранённого трека в плеер на странице результата."""
    user_id = get_current_user_id()
    assert user_id is not None

    services = get_web_services()
    try:
        filename, audio_bytes = services.tagging_service.get_audio_bytes(user_id, record_id)
    except AudioNotFoundError:
        return ("Файл не найден", 404)

    ext = Path(filename).suffix.lower()
    mime = MIME_BY_EXT.get(ext, "application/octet-stream")
    return send_file(io.BytesIO(audio_bytes), mimetype=mime, conditional=True)


@tracks_bp.route("/tracks/<int:record_id>/tag", methods=["POST"])
@login_required
def save_tags_and_download(record_id: int) -> ResponseReturnValue:
    """Записывает отредактированные теги в файл и отдаёт его на скачивание."""
    user_id = get_current_user_id()
    assert user_id is not None

    form = EditTagsForm()
    if not form.validate_on_submit():
        flash("Проверьте корректность введённых тегов.", "danger")
        return redirect(url_for("tracks.track_detail", record_id=record_id))

    services = get_web_services()
    cover_bytes: bytes | None = None
    cover_mime: str | None = None
    uploaded_cover = form.cover_file.data
    if isinstance(uploaded_cover, FileStorage) and uploaded_cover.filename:
        raw_cover = uploaded_cover.read()
        if raw_cover:
            cover_bytes = raw_cover
            cover_mime = "image/png" if raw_cover.startswith(b"\x89PNG") else "image/jpeg"

    services = get_web_services()
    try:
        metadata = AudioMetadata(
            title=str(form.title.data or ""),
            artist=str(form.artist.data or ""),
            album=str(form.album.data or ""),
            year=form.year.data,
            genre=str(form.genre.data or ""),
            cover_data=cover_bytes,
            cover_mime=cover_mime,
        )
        export_name, updated_bytes = services.tagging_service.apply_tags_and_export(
            user_id=user_id,
            record_id=record_id,
            metadata=metadata,
        )
    except DomainError as exc:
        logger.error("Ошибка записи тегов record_id=%s: %s", record_id, exc)
        flash(str(exc), "danger")
        return redirect(url_for("tracks.track_detail", record_id=record_id))

    ext = Path(export_name).suffix.lower()
    mime = MIME_BY_EXT.get(ext, "application/octet-stream")
    return send_file(
        io.BytesIO(updated_bytes),
        mimetype=mime,
        as_attachment=True,
        download_name=export_name,
    )


@tracks_bp.route("/history", methods=["GET"])
@login_required
def history() -> ResponseReturnValue:
    """Страница истории классификаций текущего пользователя."""
    user_id = get_current_user_id()
    assert user_id is not None

    services = get_web_services()
    records = services.history_service.get_user_history(user_id)
    stats = _compute_history_stats(records)
    return render_template("history.html", records=records, stats=stats)
