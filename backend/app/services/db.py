import sqlite3
import re
from app.config import settings


def connect() -> sqlite3.Connection:
    path = settings.resolve(settings.database_path)
    path.parent.mkdir(parents=True, exist_ok=True)
    conn = sqlite3.connect(path)
    conn.row_factory = sqlite3.Row
    return conn


def init_db() -> None:
    with connect() as db:
        db.executescript("""
        CREATE TABLE IF NOT EXISTS chunks (
          chunk_id TEXT PRIMARY KEY, document_id TEXT, edition TEXT, chapter_number TEXT,
          chapter_title TEXT, section_title TEXT, printed_page_start TEXT, printed_page_end TEXT,
          pdf_page TEXT, source_url TEXT, content TEXT NOT NULL
        );
        CREATE VIRTUAL TABLE IF NOT EXISTS chunks_fts USING fts5(
          chunk_id UNINDEXED, content, chapter_title, section_title, tokenize='porter'
        );
        CREATE TABLE IF NOT EXISTS quizzes (
          quiz_id TEXT PRIMARY KEY, created_at TEXT NOT NULL, chapter TEXT, difficulty TEXT,
          questions_json TEXT NOT NULL, submitted_json TEXT, result_json TEXT
        );
        CREATE TABLE IF NOT EXISTS chat_history (
          conversation_id TEXT NOT NULL, role TEXT NOT NULL, content TEXT NOT NULL,
          created_at TEXT DEFAULT CURRENT_TIMESTAMP
        );
        """)


def upsert_chunks(chunks: list[dict]) -> None:
    with connect() as db:
        for c in chunks:
            db.execute("INSERT OR REPLACE INTO chunks VALUES(?,?,?,?,?,?,?,?,?,?,?)",
              (c["chunk_id"], c["document_id"], c["edition"], c["chapter_number"], c["chapter_title"],
               c["section_title"], c["printed_page_start"], c["printed_page_end"], c["pdf_page"],
               c["source_url"], c["content"]))
            db.execute("DELETE FROM chunks_fts WHERE chunk_id=?", (c["chunk_id"],))
            db.execute("INSERT INTO chunks_fts(chunk_id,content,chapter_title,section_title) VALUES(?,?,?,?)",
              (c["chunk_id"], c["content"], c["chapter_title"], c["section_title"]))


def keyword_search(query: str, limit: int = 8, chapter: str | None = None) -> list[str]:
    stop_words = {"what", "when", "where", "which", "who", "why", "how", "the", "and", "for", "from",
                  "with", "that", "this", "does", "are", "is", "was", "were", "can", "could", "would",
                  "should", "explain", "tell", "about", "please"}
    terms = [w for w in re.findall(r"[A-Za-z0-9]+", query.lower()) if len(w) > 2 and w not in stop_words]
    if not terms:
        return []
    match = " OR ".join('"' + w.replace('"', '') + '"' for w in terms[:12])
    with connect() as db:
        try:
            rows = db.execute("SELECT chunk_id FROM chunks_fts WHERE chunks_fts MATCH ? ORDER BY rank LIMIT ?", (match, limit)).fetchall()
            if chapter and chapter.lower() != "all":
                allowed = {x[0] for x in db.execute("SELECT chunk_id FROM chunks WHERE chapter_number=? OR chapter_title LIKE ?", (chapter, f"%{chapter}%"))}
                rows = [r for r in rows if r[0] in allowed]
            return [r["chunk_id"] for r in rows]
        except sqlite3.OperationalError:
            return []


def get_chunks(ids: list[str]) -> list[dict]:
    if not ids:
        return []
    with connect() as db:
        rows = db.execute(f"SELECT * FROM chunks WHERE chunk_id IN ({','.join('?' for _ in ids)})", ids).fetchall()
        by_id = {r["chunk_id"]: dict(r) for r in rows}
        return [by_id[i] for i in ids if i in by_id]
