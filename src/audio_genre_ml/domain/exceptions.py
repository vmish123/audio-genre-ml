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


class AudioNotFoundError(DomainError):
    """Запрошенный аудиофайл не найден или недоступен пользователю."""


class TaggingError(DomainError):
    """Ошибка при чтении или записи метаданных аудиофайла."""


class PermissionDeniedError(DomainError):
    """Недостаточно прав для выполнения операции."""
