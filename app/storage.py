"""SQLite persistence for triaged IT help desk tickets and queue management."""

from __future__ import annotations

import sqlite3
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Optional

from app.config import TICKETS_DB
from app.schemas import TicketRecord, TriagePrediction


class TicketStore:
    """Lightweight SQLite store for help desk ticket queue operations."""

    def __init__(self, db_path: Path = TICKETS_DB) -> None:
        self.db_path = db_path
        self.db_path.parent.mkdir(parents=True, exist_ok=True)
        self._init_db()

    def _connect(self) -> sqlite3.Connection:
        conn = sqlite3.connect(str(self.db_path))
        conn.row_factory = sqlite3.Row
        return conn

    def _init_db(self) -> None:
        with self._connect() as conn:
            conn.execute(
                """
                CREATE TABLE IF NOT EXISTS tickets (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    ticket_id TEXT UNIQUE NOT NULL,
                    created_at TEXT NOT NULL,
                    requester TEXT NOT NULL,
                    subject TEXT NOT NULL,
                    description TEXT NOT NULL,
                    category TEXT NOT NULL,
                    priority TEXT NOT NULL,
                    team TEXT NOT NULL,
                    status TEXT NOT NULL,
                    auto_escalated INTEGER NOT NULL DEFAULT 0,
                    sla_first_response TEXT NOT NULL,
                    sla_resolution TEXT NOT NULL,
                    suggested_resolution TEXT NOT NULL DEFAULT '',
                    citations_count INTEGER NOT NULL DEFAULT 0
                )
                """
            )
            conn.commit()

    def _next_ticket_id(self, conn: sqlite3.Connection) -> str:
        row = conn.execute("SELECT COALESCE(MAX(id), 0) AS max_id FROM tickets").fetchone()
        next_num = int(row["max_id"]) + 2001
        return f"HD-{next_num}"

    def _row_to_record(self, row: sqlite3.Row) -> TicketRecord:
        return TicketRecord(
            ticket_id=row["ticket_id"],
            created_at=row["created_at"],
            requester=row["requester"],
            subject=row["subject"],
            description=row["description"],
            category=row["category"],
            priority=row["priority"],
            team=row["team"],
            status=row["status"],
            auto_escalated=bool(row["auto_escalated"]),
            sla_first_response=row["sla_first_response"],
            sla_resolution=row["sla_resolution"],
            suggested_resolution=row["suggested_resolution"],
            citations_count=int(row["citations_count"]),
        )

    def create_ticket(
        self,
        requester: str,
        subject: str,
        description: str,
        triage: TriagePrediction,
        suggested_resolution: str = "",
        citations_count: int = 0,
    ) -> TicketRecord:
        now = datetime.now(timezone.utc).isoformat()
        initial_status = "Escalated" if triage.auto_escalated else "Open"
        with self._connect() as conn:
            ticket_id = self._next_ticket_id(conn)
            conn.execute(
                """
                INSERT INTO tickets (
                    ticket_id, created_at, requester, subject, description,
                    category, priority, team, status, auto_escalated,
                    sla_first_response, sla_resolution, suggested_resolution, citations_count
                ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                """,
                (
                    ticket_id,
                    now,
                    requester,
                    subject,
                    description,
                    triage.category,
                    triage.priority,
                    triage.team,
                    initial_status,
                    int(triage.auto_escalated),
                    triage.sla_first_response,
                    triage.sla_resolution,
                    suggested_resolution,
                    citations_count,
                ),
            )
            conn.commit()
            row = conn.execute(
                "SELECT * FROM tickets WHERE ticket_id = ?", (ticket_id,)
            ).fetchone()
        return self._row_to_record(row)

    def list_tickets(
        self,
        status: Optional[str] = None,
        priority: Optional[str] = None,
        category: Optional[str] = None,
        limit: int = 100,
    ) -> list[TicketRecord]:
        clauses: list[str] = []
        params: list[Any] = []
        if status:
            clauses.append("status = ?")
            params.append(status)
        if priority:
            clauses.append("priority = ?")
            params.append(priority)
        if category:
            clauses.append("category = ?")
            params.append(category)

        where_sql = f"WHERE {' AND '.join(clauses)}" if clauses else ""
        sql = f"SELECT * FROM tickets {where_sql} ORDER BY id DESC LIMIT ?"
        params.append(limit)

        with self._connect() as conn:
            rows = conn.execute(sql, params).fetchall()
        return [self._row_to_record(r) for r in rows]

    def get_ticket(self, ticket_id: str) -> Optional[TicketRecord]:
        with self._connect() as conn:
            row = conn.execute(
                "SELECT * FROM tickets WHERE ticket_id = ?", (ticket_id,)
            ).fetchone()
        return self._row_to_record(row) if row else None

    def update_status(self, ticket_id: str, status: str) -> Optional[TicketRecord]:
        with self._connect() as conn:
            cur = conn.execute(
                "UPDATE tickets SET status = ? WHERE ticket_id = ?", (status, ticket_id)
            )
            conn.commit()
            if cur.rowcount == 0:
                return None
            row = conn.execute(
                "SELECT * FROM tickets WHERE ticket_id = ?", (ticket_id,)
            ).fetchone()
        return self._row_to_record(row) if row else None

    def delete_ticket(self, ticket_id: str) -> bool:
        with self._connect() as conn:
            cur = conn.execute("DELETE FROM tickets WHERE ticket_id = ?", (ticket_id,))
            conn.commit()
        return cur.rowcount > 0

    def open_count(self) -> int:
        with self._connect() as conn:
            row = conn.execute(
                "SELECT COUNT(*) AS cnt FROM tickets WHERE status != 'Resolved'"
            ).fetchone()
        return int(row["cnt"])
