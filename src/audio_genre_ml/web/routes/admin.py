from flask import Blueprint, render_template, request
from flask.typing import ResponseReturnValue

from audio_genre_ml.domain import PermissionDeniedError
from audio_genre_ml.web.dependencies import (
    admin_required,
    get_current_user_id,
    get_web_services,
)

admin_bp = Blueprint("admin", __name__, url_prefix="/admin")


@admin_bp.route("/logs", methods=["GET"])
@admin_required
def logs() -> ResponseReturnValue:
    """Страница просмотра логов сервисов Flask и FastAPI для администратора."""
    user_id = get_current_user_id()
    assert user_id is not None

    service_filter = request.args.get("service", "").strip().lower()
    level_filter = request.args.get("level", "").strip().upper()

    services = get_web_services()
    try:
        entries = services.admin_log_service.get_logs(
            actor_user_id=user_id,
            service=service_filter or None,
            level=level_filter or None,
            limit=200,
        )
    except PermissionDeniedError:
        return ("Доступ запрещён", 403)

    return render_template(
        "admin_logs.html",
        entries=entries,
        selected_service=service_filter,
        selected_level=level_filter,
    )
