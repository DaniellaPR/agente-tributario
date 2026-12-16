from contextlib import contextmanager
from typing import Any, Generator

import psycopg
from psycopg.rows import dict_row

from app.config import settings


def get_database_url() -> str:
    if not settings.database_url:
        raise RuntimeError("DATABASE_URL no está configurada")
    return settings.database_url


@contextmanager
def get_conn() -> Generator[psycopg.Connection[dict[str, Any]], None, None]:
    conn = psycopg.connect(get_database_url(), row_factory=dict_row)
    try:
        yield conn
        conn.commit()
    except Exception:
        conn.rollback()
        raise
    finally:
        conn.close()


def db_ping() -> bool:
    with get_conn() as conn:
        with conn.cursor() as cur:
            cur.execute("SELECT 1 AS ok")
            row = cur.fetchone()
            return bool(row and row["ok"] == 1)
