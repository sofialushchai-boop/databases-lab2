"""Підключення до бази даних PostgreSQL через SQLAlchemy.
Параметри беруться з файлу .env, щоб пароль не потрапив у код і на GitHub."""
import os

from dotenv import load_dotenv
from sqlalchemy import URL, create_engine
from sqlalchemy.orm import sessionmaker

load_dotenv()


def get_engine():
    # "postgresql+psycopg" - SQLAlchemy працює з PostgreSQL через той самий драйвер psycopg 3, що й у РГР
    url = URL.create(
        "postgresql+psycopg",
        host=os.getenv("DB_HOST", "localhost"),
        port=int(os.getenv("DB_PORT", "5432")),
        database=os.getenv("DB_NAME", "festival"),
        username=os.getenv("DB_USER", "postgres"),
        password=os.getenv("DB_PASSWORD", ""),
    )
    return create_engine(url)


def get_session_factory(engine):
    # Фабрика сесій: кожен виклик SessionLocal() дає нову сесію (Session)
    return sessionmaker(bind=engine)
