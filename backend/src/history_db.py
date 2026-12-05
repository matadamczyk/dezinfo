import json
import sqlite3
from datetime import datetime, timezone
from pathlib import Path
from typing import Any


def get_db_path() -> Path:
    root_dir = Path(__file__).resolve().parent.parent.parent
    data_dir = root_dir / "data"
    data_dir.mkdir(parents=True, exist_ok=True)
    return data_dir / "history.db"


def _connect(db_path: Path | None = None) -> sqlite3.Connection:
    path = db_path or get_db_path()
    path.parent.mkdir(parents=True, exist_ok=True)
    conn = sqlite3.connect(str(path), timeout=10.0)
    conn.row_factory = sqlite3.Row
    conn.execute("PRAGMA journal_mode=WAL;")
    return conn


def init_db(db_path: Path | None = None) -> None:
    with _connect(db_path) as conn:
        conn.execute(
            """
            CREATE TABLE IF NOT EXISTS analyses (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                created_at TEXT NOT NULL,
                original_text TEXT NOT NULL,
                verdict TEXT NOT NULL,
                toxicity_score REAL NOT NULL,
                is_toxic INTEGER NOT NULL,
                response_json TEXT NOT NULL
            )
            """
        )
        conn.execute(
            "CREATE INDEX IF NOT EXISTS idx_analyses_id_desc ON analyses (id DESC)"
        )
        conn.commit()


def save_analysis(
    original_text: str,
    response_payload: dict[str, Any],
    db_path: Path | None = None,
) -> tuple[int, str]:
    init_db(db_path)
    created_at = datetime.now(timezone.utc).isoformat().replace("+00:00", "Z")
    fact_check = response_payload.get("fact_check", {})
    style = response_payload.get("style", {})

    verdict = str(fact_check.get("verdict") or response_payload.get("verdict") or "NIEZWERYFIKOWANE")
    toxicity_score = float(style.get("toxicity_score", response_payload.get("toxicity_score", 0.0)))
    is_toxic = 1 if bool(style.get("is_toxic", response_payload.get("is_toxic", False))) else 0

    payload_to_store = dict(response_payload)
    payload_to_store["created_at"] = created_at

    with _connect(db_path) as conn:
        cursor = conn.execute(
            """
            INSERT INTO analyses (created_at, original_text, verdict, toxicity_score, is_toxic, response_json)
            VALUES (?, ?, ?, ?, ?, ?)
            """,
            (
                created_at,
                original_text,
                verdict,
                toxicity_score,
                is_toxic,
                json.dumps(payload_to_store, ensure_ascii=False),
            ),
        )
        row_id = int(cursor.lastrowid)
        payload_to_store["history_id"] = row_id
        conn.execute(
            "UPDATE analyses SET response_json = ? WHERE id = ?",
            (json.dumps(payload_to_store, ensure_ascii=False), row_id),
        )
        conn.commit()

    return row_id, created_at


def list_analyses(limit: int = 30, db_path: Path | None = None) -> list[dict[str, Any]]:
    init_db(db_path)
    safe_limit = max(1, min(int(limit), 200))
    with _connect(db_path) as conn:
        rows = conn.execute(
            """
            SELECT id, created_at, original_text, verdict, toxicity_score, is_toxic, response_json
            FROM analyses
            ORDER BY id DESC
            LIMIT ?
            """,
            (safe_limit,),
        ).fetchall()

    items: list[dict[str, Any]] = []
    for row in rows:
        try:
            parsed_response = json.loads(row["response_json"])
        except Exception:
            continue
        items.append(
            {
                "id": int(row["id"]),
                "created_at": str(row["created_at"]),
                "original_text": str(row["original_text"]),
                "verdict": str(row["verdict"]),
                "toxicity_score": float(row["toxicity_score"]),
                "is_toxic": bool(row["is_toxic"]),
                "response": parsed_response,
            }
        )
    return items


def delete_analysis(analysis_id: int, db_path: Path | None = None) -> bool:
    init_db(db_path)
    with _connect(db_path) as conn:
        cursor = conn.execute("DELETE FROM analyses WHERE id = ?", (int(analysis_id),))
        conn.commit()
        return cursor.rowcount > 0
