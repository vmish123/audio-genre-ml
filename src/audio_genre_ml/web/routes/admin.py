from flask import Blueprint, flash, render_template, request
from flask.typing import ResponseReturnValue

from audio_genre_ml.domain import PermissionDeniedError, ValidationError
from audio_genre_ml.web.dependencies import (
    admin_required,
    get_web_services,
    require_current_user_id,
)

admin_bp = Blueprint("admin", __name__, url_prefix="/admin")


@admin_bp.route("/logs", methods=["GET"])
@admin_required
def logs() -> ResponseReturnValue:
    """Страница просмотра логов сервисов Flask и FastAPI для администратора."""
    user_id = require_current_user_id()

    service_filter = request.args.get("service", "").strip().lower()
    level_filter = request.args.get("level", "").strip().upper()
    user_id_raw = request.args.get("user_id", "").strip()

    user_id_filter: int | None = None
    if user_id_raw:
        try:
            user_id_filter = int(user_id_raw)
        except ValueError:
            flash("ID пользователя должен быть целым числом.", "warning")

    services = get_web_services()
    try:
        users = services.admin_log_service.list_users(actor_user_id=user_id)
        entries = services.admin_log_service.get_logs(
            actor_user_id=user_id,
            service=service_filter or None,
            level=level_filter or None,
            user_id=user_id_filter,
            limit=200,
        )
    except ValidationError as exc:
        flash(str(exc), "warning")
        users = services.admin_log_service.list_users(actor_user_id=user_id)
        entries = []
    except PermissionDeniedError:
        return ("Доступ запрещён", 403)

    return render_template(
        "admin_logs.html",
        entries=entries,
        users=users,
        selected_service=service_filter,
        selected_level=level_filter,
        selected_user_id=user_id_raw,
    )
