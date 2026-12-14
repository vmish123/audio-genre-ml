from sqlalchemy import select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session, sessionmaker

from audio_genre_ml.domain import PredictionRecord, User, UserAlreadyExistsError
from audio_genre_ml.infrastructure.db.models import PredictionModel, UserModel


class SqlAlchemyUserRepository:
    """Реализация UserRepository поверх PostgreSQL/SQLAlchemy."""

    def __init__(self, session_factory: sessionmaker[Session]) -> None:
        self._session_factory = session_factory

    @staticmethod
    def _to_domain(model: UserModel) -> User:
        return User(
            id=model.id,
            username=model.username,
            hashed_password=model.hashed_password,
            created_at=model.created_at,
            is_admin=bool(model.is_admin),
        )

    def get_by_id(self, user_id: int) -> User | None:
        """Возвращает пользователя по ID или None."""
        stmt = select(UserModel).where(UserModel.id == user_id)
        with self._session_factory() as session:
            model = session.scalar(stmt)
            return self._to_domain(model) if model is not None else None

    def get_by_username(self, username: str) -> User | None:
        """Возвращает пользователя по логину или None."""
        stmt = select(UserModel).where(UserModel.username == username)
        with self._session_factory() as session:
            model = session.scalar(stmt)
            return self._to_domain(model) if model is not None else None

    def create(self, username: str, hashed_password: str) -> User:
        """Создаёт нового пользователя в базе данных."""
        model = UserModel(username=username, hashed_password=hashed_password)
        with self._session_factory() as session:
            session.add(model)
            try:
                session.commit()
            except IntegrityError as exc:
                session.rollback()
                raise UserAlreadyExistsError(f"Пользователь '{username}' уже существует.") from exc
            session.refresh(model)
            return self._to_domain(model)

    def set_admin(self, username: str, is_admin: bool) -> User | None:
        """Назначает или снимает права администратора для пользователя."""
        stmt = select(UserModel).where(UserModel.username == username)
        with self._session_factory() as session:
            model = session.scalar(stmt)
            if model is None:
                return None
            model.is_admin = is_admin
            session.commit()
            session.refresh(model)
            return self._to_domain(model)

    def list_all(self) -> list[User]:
        """Возвращает всех пользователей с сортировкой по ID."""
        stmt = select(UserModel).order_by(UserModel.id.asc())
        with self._session_factory() as session:
            models = session.scalars(stmt).all()
            return [self._to_domain(model) for model in models]


class SqlAlchemyPredictionRepository:
    """Реализация PredictionRepository поверх PostgreSQL/SQLAlchemy."""

    def __init__(self, session_factory: sessionmaker[Session]) -> None:
        self._session_factory = session_factory

    @staticmethod
    def _to_domain(model: PredictionModel) -> PredictionRecord:
        input_data = model.input_data
        pred_data = model.prediction
        raw_scores = pred_data.get("top_scores", {})
        top_scores = (
            dict(
                sorted(
                    ((str(k), float(v)) for k, v in raw_scores.items()),
                    key=lambda item: item[1],
                    reverse=True,
                )
            )
            if isinstance(raw_scores, dict)
            else {}
        )
        file_key_raw = input_data.get("file_key")
        file_key = str(file_key_raw) if file_key_raw is not None else None

        return PredictionRecord(
            id=model.id,
            user_id=model.user_id,
            filename=str(input_data.get("filename", "")),
            file_size_kb=int(input_data.get("file_size_kb", 0)),
            clip_offset_sec=float(input_data.get("clip_offset_sec", 0.0)),
            clip_duration_sec=float(input_data.get("clip_duration_sec", 15.0)),
            predicted_genre=str(pred_data.get("predicted_genre", "")),
            confidence=float(pred_data.get("confidence", 0.0)),
            top_scores=top_scores,
            created_at=model.created_at,
            file_key=file_key,
        )

    def create(self, record: PredictionRecord) -> PredictionRecord:
        """Сохраняет запись о классификации в таблицу predictions."""
        model = PredictionModel(
            user_id=record.user_id,
            input_data={
                "filename": record.filename,
                "file_size_kb": record.file_size_kb,
                "clip_offset_sec": record.clip_offset_sec,
                "clip_duration_sec": record.clip_duration_sec,
                "file_key": record.file_key,
            },
            prediction={
                "predicted_genre": record.predicted_genre,
                "confidence": record.confidence,
                "top_scores": record.top_scores,
            },
            created_at=record.created_at,
        )
        with self._session_factory() as session:
            session.add(model)
            session.commit()
            session.refresh(model)
            return self._to_domain(model)

    def get_by_id(self, record_id: int) -> PredictionRecord | None:
        """Возвращает запись о предсказании по ID."""
        stmt = select(PredictionModel).where(PredictionModel.id == record_id)
        with self._session_factory() as session:
            model = session.scalar(stmt)
            return self._to_domain(model) if model is not None else None

    def list_by_user_id(self, user_id: int) -> list[PredictionRecord]:
        """Возвращает историю предсказаний пользователя от новых к старым."""
        stmt = (
            select(PredictionModel)
            .where(PredictionModel.user_id == user_id)
            .order_by(PredictionModel.created_at.desc(), PredictionModel.id.desc())
        )
        with self._session_factory() as session:
            models = session.scalars(stmt).all()
            return [self._to_domain(model) for model in models]
