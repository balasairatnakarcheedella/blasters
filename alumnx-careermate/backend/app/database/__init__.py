import os
import re
import sqlite3
from contextlib import contextmanager
from datetime import datetime
from pathlib import Path
from typing import Iterator, Sequence

import psycopg
from psycopg.rows import dict_row


DATABASE_URL = os.getenv("DATABASE_URL", "")
IS_POSTGRES = DATABASE_URL.startswith(("postgres://", "postgresql://"))
if DATABASE_URL.startswith("postgres://"):
    DATABASE_URL = DATABASE_URL.replace("postgres://", "postgresql://", 1)

_default_db_path = Path(__file__).resolve().parents[2] / "careermate.db"
if os.getenv("CAREERMATE_DB_PATH"):
    DB_PATH = Path(os.environ["CAREERMATE_DB_PATH"])
elif DATABASE_URL.startswith("sqlite:///"):
    DB_PATH = Path(DATABASE_URL.removeprefix("sqlite:///"))
else:
    DB_PATH = _default_db_path


class PostgresCursor:
    def __init__(self, cursor: psycopg.Cursor):
        self._cursor = cursor

    @staticmethod
    def _normalize_row(row: dict) -> dict:
        return {
            key: value.isoformat(sep=" ") if isinstance(value, datetime) else value
            for key, value in row.items()
        }

    def fetchone(self) -> dict | None:
        row = self._cursor.fetchone()
        return self._normalize_row(row) if row is not None else None

    def fetchall(self) -> list[dict]:
        return [self._normalize_row(row) for row in self._cursor.fetchall()]

    @property
    def rowcount(self) -> int:
        return self._cursor.rowcount


class PostgresConnection:
    def __init__(self, connection: psycopg.Connection):
        self._connection = connection

    def execute(
        self, query: str, parameters: Sequence[object] = ()
    ) -> PostgresCursor:
        ignore_conflicts = bool(
            re.match(r"\s*INSERT\s+OR\s+IGNORE\s+INTO\b", query, flags=re.IGNORECASE)
        )
        query = re.sub(
            r"\s*INSERT\s+OR\s+IGNORE\s+INTO\b",
            "INSERT INTO",
            query,
            count=1,
            flags=re.IGNORECASE,
        ).replace("?", "%s")
        if ignore_conflicts:
            query = query.rstrip().removesuffix(";") + " ON CONFLICT DO NOTHING"
        return PostgresCursor(self._connection.execute(query, parameters))

    def executescript(self, script: str) -> None:
        for statement in script.split(";"):
            if statement.strip():
                self.execute(statement)

    def commit(self) -> None:
        self._connection.commit()

    def rollback(self) -> None:
        self._connection.rollback()

    def close(self) -> None:
        self._connection.close()


DatabaseConnection = sqlite3.Connection | PostgresConnection


@contextmanager
def get_connection() -> Iterator[DatabaseConnection]:
    if IS_POSTGRES:
        connection: DatabaseConnection = PostgresConnection(
            psycopg.connect(DATABASE_URL, row_factory=dict_row)
        )
    else:
        DB_PATH.parent.mkdir(parents=True, exist_ok=True)
        sqlite_connection = sqlite3.connect(DB_PATH)
        sqlite_connection.row_factory = sqlite3.Row
        connection = sqlite_connection
    try:
        yield connection
        connection.commit()
    except Exception:
        connection.rollback()
        raise
    finally:
        connection.close()


def is_integrity_error(error: Exception) -> bool:
    return isinstance(error, (sqlite3.IntegrityError, psycopg.IntegrityError))


def initialize_database() -> None:
    if not IS_POSTGRES:
        DB_PATH.parent.mkdir(parents=True, exist_ok=True)
    schema = """
        CREATE TABLE IF NOT EXISTS conversations (
            id TEXT PRIMARY KEY,
            user_id TEXT,
            title TEXT NOT NULL DEFAULT 'New conversation',
            created_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP,
            updated_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP
        );

        CREATE TABLE IF NOT EXISTS messages (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            conversation_id TEXT NOT NULL,
            role TEXT NOT NULL,
            content TEXT NOT NULL,
            source TEXT,
            input_tokens INTEGER NOT NULL DEFAULT 0,
            output_tokens INTEGER NOT NULL DEFAULT 0,
            estimated_cost_usd REAL NOT NULL DEFAULT 0,
            created_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP,
            FOREIGN KEY(conversation_id) REFERENCES conversations(id) ON DELETE CASCADE
        );

        CREATE TABLE IF NOT EXISTS resume_analyses (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            user_id TEXT,
            filename TEXT NOT NULL,
            name TEXT,
            email TEXT,
            phone TEXT,
            analysis_json TEXT NOT NULL,
            created_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP
        );

        CREATE TABLE IF NOT EXISTS users (
            id TEXT PRIMARY KEY,
            email TEXT NOT NULL,
            password_hash TEXT NOT NULL,
            role TEXT NOT NULL DEFAULT 'user',
            display_name TEXT,
            created_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP
        );

        CREATE TABLE IF NOT EXISTS feedback (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            conversation_id TEXT,
            user_id TEXT,
            rating TEXT NOT NULL,
            human_comment TEXT,
            ai_sentiment TEXT,
            ai_sentiment_reason TEXT,
            created_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP
        );

        CREATE TABLE IF NOT EXISTS ai_usage (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            operation_name TEXT NOT NULL,
            conversation_id TEXT,
            model TEXT,
            input_tokens INTEGER NOT NULL DEFAULT 0,
            output_tokens INTEGER NOT NULL DEFAULT 0,
            estimated_cost_usd REAL NOT NULL DEFAULT 0,
            usage_source TEXT NOT NULL,
            cost_status TEXT NOT NULL,
            created_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP
        );
    """
    if IS_POSTGRES:
        schema = schema.replace(
            "INTEGER PRIMARY KEY AUTOINCREMENT", "BIGSERIAL PRIMARY KEY"
        )
        schema = re.sub(
            r"\b(created_at|updated_at) TEXT NOT NULL",
            r"\1 TIMESTAMP WITH TIME ZONE NOT NULL",
            schema,
        )

    with get_connection() as connection:
        connection.executescript(schema)
        migrations = {
            "conversations": {"user_id": "TEXT"},
            "resume_analyses": {"user_id": "TEXT"},
            "users": {
                "password_hash": "TEXT",
                "role": "TEXT NOT NULL DEFAULT 'user'",
                "display_name": "TEXT",
            },
            "feedback": {"user_id": "TEXT"},
        }
        for table, columns in migrations.items():
            if IS_POSTGRES:
                existing_columns = {
                    row["name"]
                    for row in connection.execute(
                        "SELECT column_name AS name FROM information_schema.columns "
                        "WHERE table_schema = current_schema() AND table_name = ?",
                        (table,),
                    ).fetchall()
                }
            else:
                existing_columns = {
                    row["name"]
                    for row in connection.execute(
                        f"PRAGMA table_info({table})"
                    ).fetchall()
                }
            for column, definition in columns.items():
                if column not in existing_columns:
                    connection.execute(
                        f"ALTER TABLE {table} ADD COLUMN {column} {definition}"
                    )
        connection.execute(
            "CREATE UNIQUE INDEX IF NOT EXISTS idx_users_email_nocase "
            "ON users(LOWER(email))"
        )
