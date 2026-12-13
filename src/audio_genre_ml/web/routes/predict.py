import io
import logging
from pathlib import Path

from flask import Blueprint, flash, redirect, render_template, send_file, session, url_for
from flask.typing import ResponseReturnValue
from werkzeug.datastructures import FileStorage

from audio_genre_ml.domain import (
    AudioClipInput,
    AudioNotFoundError,
    DomainError,
    ModelInfo,
    PredictionServiceError,
)
from audio_genre_ml.web.dependencies import (
    MIME_BY_EXT,
    get_current_user_id,
    get_web_services,
    login_required,
)
from audio_genre_ml.web.forms import PredictSegmentForm, UploadAudioForm

logger = logging.getLogger(__name__)
predict_bp = Blueprint("predict", __name__)


@predict_bp.route("/", methods=["GET", "POST"])
@login_required
def index() -> ResponseReturnValue:
    """Главная страница."""
    user_id = get_current_user_id()
    assert user_id is not None
    ml_online = get_web_services().history_service.check_ml_health()

    form = UploadAudioForm()
    if form.validate_on_submit():
        uploaded = form.audio_file.data
        if not isinstance(uploaded, FileStorage) or not uploaded.filename:
            flash("Не удалось прочитать файл.", "danger")
            return render_template("upload.html", form=form, ml_online=ml_online)

        audio_bytes = uploaded.read()
        filename = Path(uploaded.filename).name
        try:
            AudioClipInput(filename=filename, audio_bytes=audio_bytes)
        except DomainError as exc:
            flash(str(exc), "danger")
            return render_template("upload.html", form=form, ml_online=ml_online)

        services = get_web_services()
        old_draft = session.get("draft_file_key")
        if isinstance(old_draft, str):
            services.file_storage.delete(old_draft)

        draft_key = services.file_storage.save(user_id, filename, audio_bytes)
        session["draft_file_key"] = draft_key
        session["draft_filename"] = filename
        logger.info("Файл '%s' загружен в черновик (user_id=%s).", filename, user_id)
        return redirect(url_for("predict.workspace"))

    return render_template("upload.html", form=form, ml_online=ml_online)


@predict_bp.route("/workspace", methods=["GET"])
@login_required
def workspace() -> ResponseReturnValue:
    """Страница прослушивания загруженного трека и визуального выбора фрагмента."""
    draft_key = session.get("draft_file_key")
    draft_filename = session.get("draft_filename")
    if not isinstance(draft_key, str) or not isinstance(draft_filename, str):
        flash("Сначала загрузите аудиофайл.", "info")
        return redirect(url_for("predict.index"))

    services = get_web_services()
    try:
        audio_bytes = services.file_storage.load(draft_key)
        metadata = services.tag_editor.read_tags(audio_bytes, draft_filename)
    except DomainError as exc:
        logger.error("Ошибка загрузки черновика '%s': %s", draft_key, exc)
        session.pop("draft_file_key", None)
        session.pop("draft_filename", None)
        flash("Черновик файла недоступен. Загрузите файл заново.", "warning")
        return redirect(url_for("predict.index"))

    duration_sec = metadata.duration_sec
    max_offset = max(0, int(duration_sec - 1)) if duration_sec > 1 else 300
    default_duration = min(10.0, max(1.0, duration_sec)) if duration_sec > 0 else 10.0

    form = PredictSegmentForm(clip_offset_sec=0.0, clip_duration_sec=default_duration)
    return render_template(
        "workspace.html",
        form=form,
        filename=draft_filename,
        metadata=metadata,
        duration_sec=duration_sec,
        max_offset=max_offset,
    )


@predict_bp.route("/workspace/audio", methods=["GET"])
@login_required
def stream_draft() -> ResponseReturnValue:
    """Стриминг загруженного черновика в плеер."""
    draft_key = session.get("draft_file_key")
    draft_filename = session.get("draft_filename")
    if not isinstance(draft_key, str) or not isinstance(draft_filename, str):
        return ("Файл не найден", 404)

    services = get_web_services()
    try:
        audio_bytes = services.file_storage.load(draft_key)
    except AudioNotFoundError:
        return ("Файл не найден", 404)

    ext = Path(draft_filename).suffix.lower()
    mime = MIME_BY_EXT.get(ext, "application/octet-stream")
    return send_file(io.BytesIO(audio_bytes), mimetype=mime, conditional=True)


@predict_bp.route("/predict", methods=["POST"])
@login_required
def predict() -> ResponseReturnValue:
    """Отправка выбранного фрагмента в ML API и сохранение результата."""
    user_id = get_current_user_id()
    assert user_id is not None

    draft_key = session.get("draft_file_key")
    draft_filename = session.get("draft_filename")
    if not isinstance(draft_key, str) or not isinstance(draft_filename, str):
        flash("Сначала загрузите аудиофайл.", "warning")
        return redirect(url_for("predict.index"))

    form = PredictSegmentForm()
    if not form.validate_on_submit():
        flash("Проверьте параметры выбранного фрагмента.", "danger")
        return redirect(url_for("predict.workspace"))

    services = get_web_services()
    try:
        audio_bytes = services.file_storage.load(draft_key)
        clip = AudioClipInput(
            filename=draft_filename,
            audio_bytes=audio_bytes,
            clip_offset_sec=float(form.clip_offset_sec.data or 0.0),
            clip_duration_sec=float(form.clip_duration_sec.data or 10.0),
        )
        record = services.history_service.predict_and_save(user_id=user_id, clip=clip)
    except DomainError as exc:
        logger.error("Ошибка классификации для user_id=%s: %s", user_id, exc)
        flash(str(exc), "danger")
        return redirect(url_for("predict.workspace"))

    services.file_storage.delete(draft_key)
    session.pop("draft_file_key", None)
    session.pop("draft_filename", None)

    flash(f"Жанр определён: {record.predicted_genre}.", "success")
    return redirect(url_for("tracks.track_detail", record_id=record.id))


@predict_bp.route("/model", methods=["GET"])
@login_required
def model_info() -> ResponseReturnValue:
    """Страница статуса ML API и информации о модели."""
    services = get_web_services()
    is_healthy = services.history_service.check_ml_health()
    info: ModelInfo | None = None
    try:
        info = services.history_service.get_model_info()
    except PredictionServiceError as exc:
        logger.error("Не удалось получить информацию о модели из ML API: %s", exc)
        flash(str(exc), "warning")

    return render_template(
        "model_info.html",
        is_healthy=is_healthy,
        model_info=info,
    )
