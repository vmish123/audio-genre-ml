from flask_wtf import FlaskForm
from flask_wtf.file import FileAllowed, FileField, FileRequired
from wtforms import FloatField, IntegerField, PasswordField, StringField, SubmitField
from wtforms.validators import DataRequired, EqualTo, Length, NumberRange, Optional, Regexp


class RegisterForm(FlaskForm):
    """Форма регистрации нового пользователя."""

    username = StringField(
        "Логин",
        validators=[
            DataRequired(message="Введите логин."),
            Length(min=3, max=50, message="Логин должен быть от 3 до 50 символов."),
            Regexp(
                r"^[A-Za-z0-9_]+$",
                message="Логин может содержать только латинские буквы, цифры и знак '_'.",
            ),
        ],
    )
    password = PasswordField(
        "Пароль",
        validators=[
            DataRequired(message="Введите пароль."),
            Length(min=8, max=72, message="Пароль должен быть от 8 до 72 символов."),
        ],
    )
    confirm_password = PasswordField(
        "Повтор пароля",
        validators=[
            DataRequired(message="Повторите пароль."),
            EqualTo("password", message="Пароли не совпадают."),
        ],
    )
    submit = SubmitField("Зарегистрироваться")


class LoginForm(FlaskForm):
    """Форма входа пользователя."""

    username = StringField("Логин", validators=[DataRequired(message="Введите логин.")])
    password = PasswordField("Пароль", validators=[DataRequired(message="Введите пароль.")])
    submit = SubmitField("Войти")


class UploadAudioForm(FlaskForm):
    """Форма загрузки аудиофайла."""

    audio_file = FileField(
        "Аудиофайл (.mp3, .wav, .flac, .ogg)",
        validators=[
            FileRequired(message="Выберите аудиофайл."),
            FileAllowed(
                ["mp3", "wav", "flac", "ogg"],
                message="Допустимы только форматы: mp3, wav, flac, ogg.",
            ),
        ],
    )
    submit = SubmitField("Загрузить файл")


class PredictSegmentForm(FlaskForm):
    """Форма параметров выбранного фрагмента для отправки в ML API."""

    clip_offset_sec = FloatField(
        "Начало фрагмента",
        default=0.0,
        validators=[NumberRange(min=0.0, message="Смещение не может быть отрицательным.")],
    )
    clip_duration_sec = FloatField(
        "Длительность анализа",
        default=10.0,
        validators=[
            NumberRange(min=1.0, max=30.0, message="Длительность должна быть от 1 до 30 сек.")
        ],
    )
    submit = SubmitField("Подтвердить")


class EditTagsForm(FlaskForm):
    """Форма редактирования метаданных и скачивания файла."""

    title = StringField("Название трека", validators=[Optional(), Length(max=200)])
    artist = StringField("Исполнитель", validators=[Optional(), Length(max=200)])
    album = StringField("Альбом", validators=[Optional(), Length(max=200)])
    year = IntegerField(
        "Год выпуска",
        validators=[
            Optional(),
            NumberRange(min=1000, max=2026, message="Укажите год."),
        ],
    )
    genre = StringField("Жанр", validators=[Optional(), Length(max=100)])
    cover_file = FileField(
        "Новая обложка",
        validators=[
            Optional(),
            FileAllowed(
                ["jpg", "jpeg", "png"],
                message="Для обложки допустимы только JPG и PNG.",
            ),
        ],
    )
    submit = SubmitField("Скачать файл")
