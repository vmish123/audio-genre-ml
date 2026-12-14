import logging

from flask import Blueprint, flash, redirect, render_template, session, url_for
from flask.typing import ResponseReturnValue

from audio_genre_ml.domain import DomainError
from audio_genre_ml.web.dependencies import get_current_user_id, get_web_services
from audio_genre_ml.web.forms import LoginForm, RegisterForm

logger = logging.getLogger(__name__)
auth_bp = Blueprint("auth", __name__)


@auth_bp.route("/register", methods=["GET", "POST"])
def register() -> ResponseReturnValue:
    """Регистрация нового пользователя."""
    if get_current_user_id() is not None:
        return redirect(url_for("predict.index"))

    form = RegisterForm()
    if form.validate_on_submit():
        services = get_web_services()
        try:
            services.auth_service.register(
                username=str(form.username.data or ""),
                raw_password=str(form.password.data or ""),
            )
            flash("Регистрация успешна. Войдите в систему.", "success")
            return redirect(url_for("auth.login"))
        except DomainError as exc:
            flash(str(exc), "danger")

    return render_template("register.html", form=form)


@auth_bp.route("/login", methods=["GET", "POST"])
def login() -> ResponseReturnValue:
    """Аутентификация пользователя с сохранением в сессию."""
    if get_current_user_id() is not None:
        return redirect(url_for("predict.index"))

    form = LoginForm()
    if form.validate_on_submit():
        services = get_web_services()
        try:
            user = services.auth_service.authenticate(
                username=str(form.username.data or ""),
                raw_password=str(form.password.data or ""),
            )
            session.clear()
            session["user_id"] = user.id
            session["username"] = user.username
            session["is_admin"] = user.is_admin
            flash(f"Добро пожаловать, {user.username}.", "success")
            return redirect(url_for("predict.index"))
        except DomainError as exc:
            flash(str(exc), "danger")

    return render_template("login.html", form=form)


@auth_bp.route("/logout", methods=["POST"])
def logout() -> ResponseReturnValue:
    """Выход из системы и очистка сессии."""
    user_id = get_current_user_id()
    username = session.get("username")
    session.clear()
    if username:
        logger.info(
            "Пользователь '%s' вышел из системы (user_id=%s).",
            username,
            user_id,
        )
    flash("Вы вышли из системы.", "info")
    return redirect(url_for("auth.login"))
