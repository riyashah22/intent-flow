import json
import sqlite3
from datetime import UTC, datetime
from pathlib import Path
from uuid import uuid4


class RunStore:
    def __init__(self, path: str) -> None:
        self.path = path
        self._initialize()

    def _connect(self) -> sqlite3.Connection:
        connection = sqlite3.connect(self.path)
        connection.row_factory = sqlite3.Row
        return connection

    def _initialize(self) -> None:
        Path(self.path).parent.mkdir(parents=True, exist_ok=True)
        with self._connect() as connection:
            connection.execute(
                """CREATE TABLE IF NOT EXISTS runs (
                    id TEXT PRIMARY KEY, query TEXT NOT NULL, route TEXT NOT NULL,
                    confidence REAL NOT NULL, answer TEXT NOT NULL, escalated INTEGER NOT NULL,
                    steps TEXT NOT NULL, created_at TEXT NOT NULL
                )"""
            )

    def save(self, state: dict[str, object]) -> dict[str, object]:
        run = {
            "id": str(uuid4()),
            "query": state["query"],
            "route": state["route"],
            "confidence": state["confidence"],
            "answer": state.get("answer", ""),
            "escalated": bool(state.get("escalated", False)),
            "steps": state.get("steps", []),
            "created_at": datetime.now(UTC).isoformat(),
        }
        with self._connect() as connection:
            connection.execute(
                "INSERT INTO runs VALUES (?, ?, ?, ?, ?, ?, ?, ?)",
                (
                    run["id"], run["query"], run["route"], run["confidence"], run["answer"],
                    int(run["escalated"]), json.dumps(run["steps"]), run["created_at"],
                ),
            )
        return run

    def list(self, limit: int = 20) -> list[dict[str, object]]:
        with self._connect() as connection:
            rows = connection.execute(
                "SELECT * FROM runs ORDER BY created_at DESC LIMIT ?", (limit,)
            ).fetchall()
        return [
            {
                **dict(row),
                "escalated": bool(row["escalated"]),
                "steps": json.loads(row["steps"]),
            }
            for row in rows
        ]

