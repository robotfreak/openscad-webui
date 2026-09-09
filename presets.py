"""
Preset manager for OpenSCAD Web Customizer.
Stores user-defined parameter presets per design in SQLite.
"""

import json
import sqlite3
from pathlib import Path
from typing import List, Dict, Any, Optional
from datetime import datetime

DB_PATH = Path(__file__).parent / "presets.db"


def _get_conn():
    conn = sqlite3.connect(str(DB_PATH))
    conn.row_factory = sqlite3.Row
    return conn


def init_db():
    """Create presets table if not exists."""
    with _get_conn() as conn:
        conn.execute("""
            CREATE TABLE IF NOT EXISTS presets (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                design_name TEXT NOT NULL,
                preset_name TEXT NOT NULL,
                params_json TEXT NOT NULL,
                created_at TEXT NOT NULL,
                UNIQUE(design_name, preset_name)
            )
        """)
        conn.commit()


def list_presets(design_name: str) -> List[Dict[str, Any]]:
    """List all presets for a given design."""
    with _get_conn() as conn:
        rows = conn.execute(
            "SELECT id, preset_name, params_json, created_at FROM presets WHERE design_name = ? ORDER BY preset_name",
            (design_name,)
        ).fetchall()
    return [
        {
            "id": r["id"],
            "preset_name": r["preset_name"],
            "params": json.loads(r["params_json"]),
            "created_at": r["created_at"],
        }
        for r in rows
    ]


def save_preset(design_name: str, preset_name: str, params: Dict[str, Any]) -> int:
    """Save or overwrite a preset. Returns preset id."""
    init_db()
    now = datetime.utcnow().isoformat()
    params_json = json.dumps(params, sort_keys=True)

    with _get_conn() as conn:
        conn.execute(
            """
            INSERT INTO presets (design_name, preset_name, params_json, created_at)
            VALUES (?, ?, ?, ?)
            ON CONFLICT(design_name, preset_name) DO UPDATE SET
                params_json=excluded.params_json,
                created_at=excluded.created_at
            """,
            (design_name, preset_name, params_json, now),
        )
        conn.commit()
        row = conn.execute(
            "SELECT id FROM presets WHERE design_name = ? AND preset_name = ?",
            (design_name, preset_name),
        ).fetchone()
        return row["id"]


def delete_preset(preset_id: int) -> bool:
    """Delete a preset by id."""
    with _get_conn() as conn:
        cur = conn.execute("DELETE FROM presets WHERE id = ?", (preset_id,))
        conn.commit()
        return cur.rowcount > 0
