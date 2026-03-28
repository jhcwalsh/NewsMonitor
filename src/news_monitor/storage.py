from __future__ import annotations

import sqlite3
from pathlib import Path

from .models import Article


class Storage:
    def __init__(self, db_path: str | Path) -> None:
        self.db_path = Path(db_path)
        self.db_path.parent.mkdir(parents=True, exist_ok=True)
        self.connection = sqlite3.connect(self.db_path)
        self.connection.row_factory = sqlite3.Row
        self._init_schema()

    def _init_schema(self) -> None:
        self.connection.executescript(
            """
            CREATE TABLE IF NOT EXISTS seen_items (
                topic_id TEXT NOT NULL,
                url TEXT NOT NULL,
                first_seen_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP,
                PRIMARY KEY (topic_id, url)
            );
            """
        )
        self.connection.commit()

    def is_seen(self, topic_id: str, url: str) -> bool:
        row = self.connection.execute(
            "SELECT 1 FROM seen_items WHERE topic_id = ? AND url = ?",
            (topic_id, url),
        ).fetchone()
        return row is not None

    def mark_seen(self, article: Article) -> None:
        self.connection.execute(
            "INSERT OR IGNORE INTO seen_items (topic_id, url) VALUES (?, ?)",
            (article.topic_id, article.url),
        )
        self.connection.commit()

    def close(self) -> None:
        self.connection.close()
