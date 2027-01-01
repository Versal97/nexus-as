import sqlite3

from .config import DB_PATH, TURSO_AUTH_TOKEN, TURSO_DATABASE_URL


def using_turso():
    return bool(TURSO_DATABASE_URL and TURSO_AUTH_TOKEN)


class _ManagedConnection:
    """Give every database context a deterministic commit/rollback and close."""

    def __init__(self, connection):
        object.__setattr__(self, "_connection", connection)

    def __getattr__(self, name):
        return getattr(self._connection, name)

    def __setattr__(self, name, value):
        if name == "_connection":
            object.__setattr__(self, name, value)
        else:
            setattr(self._connection, name, value)

    def __enter__(self):
        return self

    def __exit__(self, exc_type, exc_value, traceback):
        try:
            return self._connection.__exit__(exc_type, exc_value, traceback)
        finally:
            # Both sqlite3 and turso_serverless leave connection closure to
            # the caller; their context managers only finish the transaction.
            self._connection.close()


def connect():
    if using_turso():
        import turso_serverless

        db = turso_serverless.connect(
            TURSO_DATABASE_URL,
            auth_token=TURSO_AUTH_TOKEN,
        )
        db.row_factory = turso_serverless.Row
        return _ManagedConnection(db)

    if TURSO_DATABASE_URL or TURSO_AUTH_TOKEN:
        raise RuntimeError(
            "Both TURSO_DATABASE_URL and TURSO_AUTH_TOKEN must be configured."
        )

    db = sqlite3.connect(DB_PATH, timeout=30)
    db.row_factory = sqlite3.Row
    db.execute("PRAGMA busy_timeout = 30000")
    db.execute("PRAGMA foreign_keys = ON")
    db.execute("PRAGMA synchronous = FULL")
    return _ManagedConnection(db)


def init_db():
    with connect() as db:
        if not using_turso():
            db.execute("PRAGMA journal_mode = WAL")
        db.execute("CREATE TABLE IF NOT EXISTS memories (id INTEGER PRIMARY KEY AUTOINCREMENT, session_id TEXT NOT NULL DEFAULT 'legacy', content TEXT NOT NULL, created_at DATETIME DEFAULT CURRENT_TIMESTAMP)")
        memory_columns = {row["name"] for row in db.execute("PRAGMA table_info(memories)")}
        if "session_id" not in memory_columns:
            db.execute("ALTER TABLE memories ADD COLUMN session_id TEXT NOT NULL DEFAULT 'legacy'")
        db.execute("CREATE TABLE IF NOT EXISTS feedback (id INTEGER PRIMARY KEY AUTOINCREMENT, session_id TEXT NOT NULL DEFAULT 'legacy', message_id TEXT NOT NULL, rating INTEGER NOT NULL CHECK(rating BETWEEN 1 AND 5), preference TEXT, comment TEXT DEFAULT '', created_at DATETIME DEFAULT CURRENT_TIMESTAMP)")
        feedback_columns = {row["name"] for row in db.execute("PRAGMA table_info(feedback)")}
        if "session_id" not in feedback_columns:
            db.execute("ALTER TABLE feedback ADD COLUMN session_id TEXT NOT NULL DEFAULT 'legacy'")
        if "preference" not in feedback_columns:
            db.execute("ALTER TABLE feedback ADD COLUMN preference TEXT")
        db.execute("CREATE TABLE IF NOT EXISTS chat_messages (id INTEGER PRIMARY KEY AUTOINCREMENT, session_id TEXT NOT NULL, role TEXT NOT NULL CHECK(role IN ('user', 'assistant')), content TEXT NOT NULL, message_id TEXT, created_at DATETIME DEFAULT CURRENT_TIMESTAMP)")
        message_columns = {row["name"] for row in db.execute("PRAGMA table_info(chat_messages)")}
        if "message_id" not in message_columns:
            db.execute("ALTER TABLE chat_messages ADD COLUMN message_id TEXT")
        db.execute("CREATE INDEX IF NOT EXISTS chat_messages_session_id_id ON chat_messages(session_id, id)")
        db.execute("CREATE INDEX IF NOT EXISTS memories_session_id_id ON memories(session_id, id)")
        db.execute("CREATE INDEX IF NOT EXISTS feedback_session_id_id ON feedback(session_id, id)")
