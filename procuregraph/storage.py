"""Lightweight SQLite persistence for ProcureGraph AI analysis runs."""

from __future__ import annotations

import sqlite3
from pathlib import Path
from typing import Optional

from procuregraph.models import ProcurementAnalysisReport


class ProcurementStore:
    """SQLite store for persisting and retrieving procurement analysis reports."""

    def __init__(self, db_path: str = "procuregraph.db") -> None:
        self.db_path = db_path
        Path(db_path).parent.mkdir(parents=True, exist_ok=True)
        self._init_db()

    def _connect(self) -> sqlite3.Connection:
        conn = sqlite3.connect(self.db_path)
        conn.row_factory = sqlite3.Row
        return conn

    def _init_db(self) -> None:
        with self._connect() as conn:
            conn.execute(
                """
                CREATE TABLE IF NOT EXISTS analysis_runs (
                    run_id TEXT PRIMARY KEY,
                    created_at TEXT NOT NULL,
                    project_name TEXT NOT NULL,
                    spec_filename TEXT NOT NULL,
                    overall_risk_level TEXT NOT NULL,
                    report_json TEXT NOT NULL
                )
                """
            )
            conn.commit()

    def save_report(self, report: ProcurementAnalysisReport) -> None:
        with self._connect() as conn:
            conn.execute(
                """
                INSERT OR REPLACE INTO analysis_runs
                (run_id, created_at, project_name, spec_filename, overall_risk_level, report_json)
                VALUES (?, ?, ?, ?, ?, ?)
                """,
                (
                    report.run_id,
                    report.created_at,
                    report.project_name,
                    report.spec_filename,
                    report.risk_summary.overall_risk_level,
                    report.model_dump_json(),
                ),
            )
            conn.commit()

    def get_report(self, run_id: str) -> Optional[ProcurementAnalysisReport]:
        with self._connect() as conn:
            row = conn.execute(
                "SELECT report_json FROM analysis_runs WHERE run_id = ?",
                (run_id,),
            ).fetchone()
        if not row:
            return None
        return ProcurementAnalysisReport.model_validate_json(row["report_json"])

    def list_runs(self, limit: int = 20) -> list[dict]:
        with self._connect() as conn:
            rows = conn.execute(
                """
                SELECT run_id, created_at, project_name, spec_filename, overall_risk_level
                FROM analysis_runs
                ORDER BY created_at DESC
                LIMIT ?
                """,
                (limit,),
            ).fetchall()
        return [dict(r) for r in rows]
