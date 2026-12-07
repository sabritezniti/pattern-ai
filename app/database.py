"""
Database setup with SQLModel + SQLite
Designed for easy migration to PostgreSQL later.
"""
from sqlmodel import SQLModel, create_engine, Session
from app.config import settings

# SQLite with check_same_thread=False for FastAPI
DATABASE_URL = f"sqlite:///{settings.DB_PATH}"

engine = create_engine(
    DATABASE_URL,
    echo=False,  # Set True for SQL debugging
    connect_args={"check_same_thread": False}
)


def create_db_and_tables():
    """Create all tables. Safe to call multiple times."""
    SQLModel.metadata.create_all(engine)
    print(f"[DB] Tables created / verified at {settings.DB_PATH}")


def get_session():
    """Dependency for FastAPI routes."""
    with Session(engine) as session:
        yield session


def get_session_direct() -> Session:
    """Direct session for scripts / services."""
    return Session(engine)