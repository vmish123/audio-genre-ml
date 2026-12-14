# AudioGenre ML
**AudioGenre ML** - веб-сервис для определения музыкального жанра аудиозаписей с помощью предобученной PyTorch-модели, а также редактирования метаданных.

## Реализованный функционал
- [x] **Аутентификация и безопасность:** регистрация, вход/выход на сессиях, хэширование паролей с помощью `bcrypt`, защита форм от CSRF, разделение прав обычного пользователя и администратора.
- [x] **Визуальный выбор фрагмента:** встроенный HTML5-плеер и ползунки выбора начала и длительности анализируемого отрывка на основе реальной длительности трека.
- [x] **Классификация на PyTorch:** батчевый анализ фрагментов до 30 секунд со скользящим окном и калибровка вероятностей.
- [x] **Редактирование метаданных:** чтение и запись ID3/Vorbis-тегов и изображений обложек для `.mp3`, `.wav`, `.flac`, `.ogg` со скачиванием готового файла.
- [x] **История:** хранение запросов в PostgreSQL, сводная статистика пользователя и быстрый возврат к любому треку.
- [x] **Администрирование:** страница статуса модели и защищённый журнал логов обоих сервисов.


## Архитектура

### Взаимодействие сервисов
```text
                Пользователь (браузер)
                          │
                          ▼
                   [Flask Web App] ◄── порт 5000
                     │         │
        SQLAlchemy   │         │ HTTP (внутренняя сеть Docker)
        + Alembic    │         ▼
                     │   [FastAPI ML API] ◄── порт 8000
                     │         │
                     │         │ SQLAlchemy + asyncpg
                     ▼         ▼
                   [PostgreSQL DB] ◄── порт 5432
```
| Сервис | Порт | Описание |
|---|---|---|
| **Flask Web App** | 5000 | Веб-интерфейс, сессии, работа с тегами и обращение к ML API. |
| **FastAPI ML API** | 8000 | Сервис машинного обучения с эндпоинтами `POST /predict`, `GET /health` и `GET /model-info`. |
| **PostgreSQL DB** | 5432 | Таблицы `users` и `predictions`. Миграции управляются через **Alembic**. |

### Слои приложения
Код разделён на независимые слои:
- **`domain/`** — бизнес-сущности, правила валидации, доменные исключения и абстракции не зависит от фреймворков.
- **`services/`** — оркестрация сценариев с явным внедрением зависимостей через конструктор.
- **`infrastructure/`** — реализации протоколов.
- **`ml_api/` и `web/`** — внешний слой HTTP-обработчиков.

### Файловая структура
```text
audio-genre-ml/
├── .dockerignore                             # Исключения для сборки Docker-образов
├── .env.example                              # Шаблон переменных окружения
├── .gitignore                                # Исключения для Git
├── .pre-commit-config.yaml                   # Хуки ruff, mypy и commitizen
├── .python-version                           # Версия Python для uv
├── alembic.ini                               # Конфигурация Alembic
├── docker-compose.yml                        # Оркестрация контейнеров db, fastapi и flask
├── Dockerfile.fastapi                        # Образ ML-сервиса
├── Dockerfile.flask                          # Образ веб-приложения и миграций Alembic
├── pyproject.toml                            # Зависимости uv (web/ml/db/dev), настройки ruff и mypy
├── uv.lock                                   # Версии всех пакетов
│
├── alembic/                                  # Миграции базы данных PostgreSQL
│   ├── env.py
│   ├── script.py.mako
│   └── versions/
│       ├── 87b4cdee4632_init_users_and_predictions_tables.py
│       └── 1e87be520c3a_add_is_admin_to_users.py
│
├── src/
│   └── audio_genre_ml/
│       ├── __init__.py
│       ├── config.py                         # Настройки из .env через pydantic-settings
│       ├── logging_config.py                 # Настройка логирования
│       │
│       ├── domain/                           # Бизнес-сущности, правила и протоколы
│       │   ├── __init__.py
│       │   ├── entities.py                   # User, AudioClipInput, GenrePrediction, AudioMetadata, LogEntry и др.
│       │   ├── exceptions.py                 # Доменные исключения
│       │   └── interfaces.py                 # Protocol-интерфейсы
│       │
│       ├── services/                         # Сценарии использования
│       │   ├── __init__.py
│       │   ├── admin_service.py              # AdminLogService - логи для админа
│       │   ├── auth_service.py               # AuthService - регистрация и вход
│       │   ├── classification_service.py     # GenreClassificationService - оркестрация ML-инференса
│       │   ├── history_service.py            # PredictionHistoryService - запрос в ML API, история, статистика
│       │   └── tagging_service.py            # AudioTaggingService - черновики, чтение/запись тегов и экспорт
│       │
│       ├── infrastructure/                   # Реализации протоколов
│       │   ├── __init__.py
│       │   ├── security.py                   # BcryptPasswordHasher - хэширование паролей
│       │   ├── audio/
│       │   │   ├── __init__.py
│       │   │   ├── file_storage.py           # LocalAudioFileStorage - хранилище аудиофайлов
│       │   │   └── tag_editor.py             # MutagenAudioTagEditor - теги и обложки через mutagen
│       │   ├── clients/
│       │   │   ├── __init__.py
│       │   │   └── ml_api_client.py          # HttpxMLApiClient - HTTP-клиент Flask -> FastAPI
│       │   ├── db/
│       │   │   ├── __init__.py
│       │   │   ├── models.py                 # ORM-модели UserModel и PredictionModel
│       │   │   ├── repositories.py           # SQLAlchemy-репозитории
│       │   │   └── session.py                # Sync/Async движки и SqlAlchemyAsyncHealthChecker
│       │   ├── logs/
│       │   │   ├── __init__.py
│       │   │   └── file_log_reader.py        # FileLogReader - парсинг, очистка ANSI и фильтрация логов
│       │   └── ml/
│       │       ├── __init__.py
│       │       ├── classifier.py             # HuggingFaceAudioClassifier - PyTorch, скользящее окно
│       │       └── genres.py                 # Словарь жанров
│       │
│       ├── ml_api/                           # FastAPI ML API (порт 8000)
│       │   ├── __init__.py
│       │   ├── app.py                        # Фабрика create_app, lifespan и HTTP-middleware
│       │   ├── main.py                       # Точка входа для uvicorn
│       │   ├── router.py                     # Эндпоинты /predict, /health, /model-info
│       │   └── schemas.py                    # Pydantic-схемы запросов и ответов
│       │
│       └── web/                              # Flask Web App (порт 5000)
│           ├── __init__.py
│           ├── app.py                        # Фабрика create_web_app, CSRFProtect, контекст логов
│           ├── dependencies.py               # WebServices, login_required, admin_required
│           ├── forms.py                      # Формы Flask-WTF - регистрация, вход, загрузка, теги
│           ├── main.py                       # Точка входа веб-приложения
│           ├── promote_admin.py              # CLI-скрипт назначения администратора
│           ├── routes/
│           │   ├── __init__.py               # Регистрация всех Blueprint
│           │   ├── admin.py                  # /admin/logs
│           │   ├── auth.py                   # /register, /login, /logout
│           │   ├── predict.py                # /, /workspace, /workspace/audio, /predict, /model
│           │   └── tracks.py                 # /tracks/<id>, /tracks/<id>/audio, /tracks/<id>/tag, /history
│           └── templates/                    # Шаблоны
│               ├── admin_logs.html
│               ├── base.html
│               ├── history.html
│               ├── login.html
│               ├── model_info.html
│               ├── register.html
│               ├── result.html
│               ├── upload.html
│               └── workspace.html
│
└── tests/                                    # Тесты pytest
    ├── __init__.py
    ├── unit/                                 # Модульные тесты
    │   ├── __init__.py
    │   ├── fakes.py
    │   ├── test_admin_logs.py
    │   ├── test_audio_infrastructure.py
    │   ├── test_audio_windows.py
    │   ├── test_auth_service.py
    │   ├── test_classification_service.py
    │   ├── test_domain.py
    │   └── test_history_and_tagging_services.py
    └── integration/                          # Интеграционные тесты БД, ML API и Web
        ├── __init__.py
        ├── test_repositories.py
        ├── test_ml_api.py
        └── test_web.py
```

## Переменные окружения

Секретные ключи и пароли хранятся в `.env`:

| Переменная | Назначение |
|---|---|
| `POSTGRES_USER` | Логин PostgreSQL |
| `POSTGRES_PASSWORD` | Пароль PostgreSQL |
| `POSTGRES_DB` | Имя базы данных |
| `POSTGRES_HOST_PORT` | Порт PostgreSQL на хост-машине |
| `FLASK_SECRET_KEY` | Секретный ключ сессий и CSRF Flask |
| `MODEL_NAME` | Идентификатор PyTorch-модели |
| `MAX_CLIP_DURATION_SEC` | Максимальная длительность фрагмента |
| `DATABASE_URL` | Sync URL БД |
| `ASYNC_DATABASE_URL` | Async URL БД |
| `ML_API_URL` | URL Flask ML API |


## Инструкция по запуску

### Запуск приложения

1. Склонируйте репозиторий и перейдите в директорию проекта:
   ```bash
   git clone https://github.com/vmish123/audio-genre-ml
   cd audio-genre-ml
   ```
2. Создайте файл переменных окружения:
   ```bash
   cp .env.example .env
   ```
3. Соберите образы и запустите сервисы:
   ```bash
   docker compose up --build
   ```
   *(При первом старте `fastapi` скачает веса модели ~346 МБ в том `hf_cache`, а `flask` автоматически применит миграции Alembic).*
4. Веб-приложение будет доступно по адресу http://127.0.0.1:5000
5. Остановка контейнеров:
   ```bash
   docker compose down
   ```

### Назначение администратора
Для регистрации пользователя в качестве администратора необходимо:
1. Зарегистрировать пользователя через веб-интерфейс.
2. Выполнить в терминале:
   ```bash
   docker compose exec flask python -m audio_genre_ml.web.promote_admin <username>
   ```
   где `<username>` - логин созданного пользователя


## Страницы интерфейса

### 1. Вход в систему (`/login`)
Авторизация пользователя по логину и паролю с защитой от CSRF и сохранением состояния в сессии Flask. При попытке открыть защищённые страницы без входа неавторизованный пользователь автоматически перенаправляется сюда.

<p align="center">
  <img src="images/01.png" alt="Страница входа" width="720"><br>
  <em>Страница входа в систему</em>
</p>

### 2. Регистрация (`/register`)
Создание новой учётной записи с валидацией логина, пароля и подтверждением пароля. Пароль сохраняется в PostgreSQL в виде хэша `bcrypt`.

<p align="center">
  <img src="images/02.png" alt="Страница регистрации" width="720"><br>
  <em>Страница регистрации нового пользователя</em>
</p>

### 3. Загрузка аудио (`/`)
Главная страница. Отображает индикатор состояния ML-сервиса и форму загрузки аудиофайлов.

<p align="center">
  <img src="images/03.png" alt="Страница загрузки аудио" width="720"><br>
  <em>Главная страница загрузки аудиофайла</em>
</p>

### 4. Выбор фрагмента для анализа (`/workspace`)
Рабочая область перед отправкой в ML API. Показывает длительность и исходные теги, встроенный HTML5-плеер для прослушивания и два ползунка начала и сдвига.

<p align="center">
  <img src="images/04.png" alt="Выбор фрагмента" width="720"><br>
  <em>Выбор фрагмента трека</em>
</p>

### 5. Результат классификации и редактор метаданных (`/tracks/<id>`)
Доступна только владельцу записи. Слева выводится предсказанный жанр, аудиоплеер, автоподбор жанров для тега и список наиболее вероятных жанров. Справа расположен редактор тегов аудиофайла, а также кнопка для его скачивания.

<p align="center">
  <img src="images/05.png" alt="Результат классификации" width="720"><br>
  <em>Карточка результата и редактор метаданных</em>
</p>

### 6. История запросов (`/history`)
Содержит сводные карточки аналитики и таблицу всех прошлых запросов пользователя.

<p align="center">
  <img src="images/06.png" alt="История запросов" width="720"><br>
  <em>История запросов</em>
</p>

### 7. Информация о ML-сервисе и модели (`/model`)
Отображает состояние `GET /health` и подробные метаданные модели из `GET /model-info`, схему JSON-признаков для `POST /predict` и полный перечень поддерживаемых жанров.

<p align="center">
  <img src="images/07.png" alt="Информация о модели" width="720"><br>
  <em>Информация о модели</em>
</p>

### 8. Журнал логов администратора (`/admin/logs`)
Страница, доступная только пользователям с правами администратора. Позволяет просматривать объединённые логи контейнеров `flask` и `fastapi` с фильтрацией по сервису, уровню важности и ID инициировавшего пользователя.

<p align="center">
  <img src="images/08.png" alt="Журнал логов администратора" width="720"><br>
  <em>Панель просмотра логов администратора</em>
</p>


## Примеры обработки ошибок и валидации

### 1. Валидация при регистрации
На уровне формы и доменной сущности `User` запрещены спецсимволы, слишком короткие логины/пароли, несовпадение паролей и повторная регистрация уже занятого логина.

<p align="center">
  <img src="images/09.png" alt="Ошибка валидации регистрации" width="720"><br>
  <em>Ошибка валидации регистрации</em>
</p>

### 2. Ошибка авторизации и защита закрытых маршрутов
При вводе неверного логина или пароля выводится Flash-сообщение с ошибкой, а при попытке неавторизованного пользователя открыть защищённые страницы (`/`, `/history`, `/model`) выполняется перенаправление на форму входа.

<p align="center">
  <img src="images/10.png" alt="Ошибка авторизации" width="720"><br>
  <em>Flash-сообщение доступе без входа</em>
</p>

### 3. Валидация загружаемого файла
Форма проверяет расширение файла (допустимы только `.mp3`, `.wav`, `.flac`, `.ogg`), пустые файлы и превышение максимального размера (включая обработку ошибки HTTP `413` во Flask и доменную валидацию `AudioClipInput`).

<p align="center">
  <img src="images/11.png" alt="Ошибка валидации файла" width="720"><br>
  <em>Отклонение файла неподдерживаемого формата или превышающего лимит размера</em>
</p>

### 4. Разграничение прав доступа
Обычный пользователь без флага `is_admin = True` при попытке открыть `/admin/logs` получает ответ **`Доступ запрещён`**, а при попытке открыть чужую запись по прямому URL `/tracks/<id>` - предупреждение *«Запись о треке не найдена»* и редирект в историю.

<p align="center">
  <img src="images/12.png" alt="Ограничение прав доступа" width="720"><br>
  <em>Ограничение прав доступа</em>
</p>

### 5. Устойчивость при недоступности ML API
Если контейнер `fastapi` остановлен или перезагружается, веб-приложение `flask` не падает: на странице загрузки отображается красный индикатор `ML API недоступен`, на `/model` выводится предупреждение о сбое `GET /health`, а попытка анализа возвращает Flash-сообщение с сохранением лога `ERROR`.

<p align="center">
  <img src="images/13.png" alt="Недоступность ML API" width="720"><br>
  <em>Недоступность ML API</em>
</p>

<p align="center">
  <img src="images/14.png" alt="Недоступность ML API" width="720"><br>
  <em>Недоступность ML API</em>
</p>

<p align="center">
  <img src="images/15.png" alt="Недоступность ML API" width="720"><br>
  <em>Недоступность ML API</em>
</p>