import sqlite3
from .config import DB_PATH

def connect():
    db = sqlite3.connect(DB_PATH)
    db.row_factory = sqlite3.Row
    return db

def init_db():
    with connect() as db:
        db.execute("CREATE TABLE IF NOT EXISTS memories (id INTEGER PRIMARY KEY AUTOINCREMENT, session_id TEXT NOT NULL DEFAULT 'legacy', content TEXT NOT NULL, created_at DATETIME DEFAULT CURRENT_TIMESTAMP)")
        memory_columns = {row["name"] for row in db.execute("PRAGMA table_info(memories)")}
        if "session_id" not in memory_columns:
            db.execute("ALTER TABLE memories ADD COLUMN session_id TEXT NOT NULL DEFAULT 'legacy'")
        db.execute("CREATE TABLE IF NOT EXISTS feedback (id INTEGER PRIMARY KEY AUTOINCREMENT, message_id TEXT NOT NULL, rating INTEGER NOT NULL CHECK(rating BETWEEN 1 AND 5), comment TEXT DEFAULT '', created_at DATETIME DEFAULT CURRENT_TIMESTAMP)")
        db.execute("CREATE TABLE IF NOT EXISTS chat_messages (id INTEGER PRIMARY KEY AUTOINCREMENT, session_id TEXT NOT NULL, role TEXT NOT NULL CHECK(role IN ('user', 'assistant')), content TEXT NOT NULL, created_at DATETIME DEFAULT CURRENT_TIMESTAMP)")
        db.execute("CREATE INDEX IF NOT EXISTS chat_messages_session_id_id ON chat_messages(session_id, id)")
        db.execute("CREATE INDEX IF NOT EXISTS memories_session_id_id ON memories(session_id, id)")
