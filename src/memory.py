import json
import sqlite3

from contextlib import contextmanager

from langgraph.checkpoint.sqlite import SqliteSaver
from langgraph.checkpoint.serde.jsonplus import (
    JsonPlusSerializer
)

from src.config import (
    BASE_DIR,
    REGULATORY_VERSION
)


VERSION_IDENTIFIER = REGULATORY_VERSION.replace(
    "-", "_"
)

MEMORY_DB_PATH = (
    BASE_DIR / f"governai_{VERSION_IDENTIFIER}.db"
)


@contextmanager
def get_checkpointer():

    serializer = JsonPlusSerializer(
        allowed_msgpack_modules=[
            ("src.schemas", "RiskAssessment")
        ]
    )

    with SqliteSaver.from_conn_string(
        str(MEMORY_DB_PATH)
    ) as checkpointer:

        checkpointer.serde = serializer

        yield checkpointer


@contextmanager
def get_history_connection():

    connection = sqlite3.connect(
        str(MEMORY_DB_PATH),
        timeout=30
    )

    try:

        with connection:

            connection.execute("""
                CREATE TABLE IF NOT EXISTS
                confirmed_user_history (
                    thread_id TEXT PRIMARY KEY,
                    history_json TEXT NOT NULL,
                    updated_at TEXT NOT NULL
                        DEFAULT CURRENT_TIMESTAMP
                )
            """)

            yield connection

    finally:

        connection.close()


def load_confirmed_history(thread_id: str):

    with get_history_connection() as connection:

        row = connection.execute(
            """
            SELECT history_json
            FROM confirmed_user_history
            WHERE thread_id = ?
            """,
            (thread_id,)
        ).fetchone()

    if row is None:

        return []

    return json.loads(row[0])


def save_confirmed_history(
    thread_id: str,
    history: list
):

    validated_history = []

    for message in history:

        if (
            message.get("role") != "user"
            or not isinstance(
                message.get("content"), str
            )
            or not message["content"].strip()
        ):

            raise ValueError(
                "Confirmed history must contain "
                "non-empty user messages only."
            )

        validated_history.append({
            "role": "user",
            "content": message["content"]
        })

    history_json = json.dumps(
        validated_history,
        ensure_ascii=False
    )

    with get_history_connection() as connection:

        connection.execute(
            """
            INSERT INTO confirmed_user_history (
                thread_id,
                history_json
            )
            VALUES (?, ?)

            ON CONFLICT(thread_id)
            DO UPDATE SET
                history_json = excluded.history_json,
                updated_at = CURRENT_TIMESTAMP
            """,
            (thread_id, history_json)
        )