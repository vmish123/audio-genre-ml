class DomainError(Exception):
    """Базовое исключение доменного слоя."""


class ValidationError(DomainError):
    """Ошибка нарушения правил валидации данных."""


class InvalidUsernameError(ValidationError):
    """Некорректное имя пользователя."""


class InvalidAudioError(ValidationError):
    """Некорректный аудиофайл или параметры фрагмента."""


class UserAlreadyExistsError(DomainError):
    """Пользователь с таким именем уже зарегистрирован."""


class InvalidCredentialsError(DomainError):
    """Неверный логин или пароль."""


class PredictionServiceError(DomainError):
    """Ошибка при обращении к сервису классификации аудио."""
