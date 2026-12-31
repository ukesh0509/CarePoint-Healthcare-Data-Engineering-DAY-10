import os
from functools import lru_cache
from pathlib import Path

import pandas as pd
from dotenv import load_dotenv
from sqlalchemy import create_engine, text
from sqlalchemy.exc import SQLAlchemyError
from sqlalchemy.engine import URL


load_dotenv(Path(__file__).resolve().parents[1] / ".env")


@lru_cache(maxsize=1)
def get_engine():
    host = os.getenv("DB_HOST")
    port = os.getenv("DB_PORT", "3306")
    database = os.getenv("DB_NAME")
    user = os.getenv("DB_USER")
    password = os.getenv("DB_PASSWORD")

    missing = [
        name
        for name, value in {
            "DB_HOST": host,
            "DB_NAME": database,
            "DB_USER": user,
            "DB_PASSWORD": password,
        }.items()
        if not value
    ]
    if missing:
        raise RuntimeError(f"Missing database configuration: {', '.join(missing)}")

    url = URL.create(
        "mysql+mysqlconnector",
        username=user,
        password=password,
        host=host,
        port=int(port),
        database=database,
    )
    return create_engine(
        url,
        pool_pre_ping=True,
    )


def run_query(query, params=None):
    try:
        with get_engine().connect() as connection:
            return pd.read_sql(text(query), connection, params=params or {})
    except SQLAlchemyError as error:
        raise RuntimeError(f"MySQL query failed: {error}") from error
