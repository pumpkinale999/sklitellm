"""
ASR file job persistence.

Prefer Postgres (CREATE TABLE IF NOT EXISTS via prisma). Fall back to process memory
so unit tests and DB-less local runs still work. Spend must only fire once (spend_logged).
"""

from __future__ import annotations

import json
import threading
import uuid
from dataclasses import asdict, dataclass, field
from datetime import datetime, timezone
from typing import Any, Final

_TABLE: Final = "LiteLLM_ASRFileJobs"
_CREATE_SQL: Final = f"""
CREATE TABLE IF NOT EXISTS "{_TABLE}" (
  id TEXT PRIMARY KEY,
  upstream_task_id TEXT NOT NULL,
  model TEXT NOT NULL,
  file_url TEXT NOT NULL,
  status TEXT NOT NULL,
  text TEXT,
  duration_ms INTEGER,
  error_code TEXT,
  error_message TEXT,
  token_hash TEXT NOT NULL,
  user_id TEXT,
  team_id TEXT,
  end_user TEXT,
  diarization_enabled BOOLEAN NOT NULL DEFAULT FALSE,
  spend_logged BOOLEAN NOT NULL DEFAULT FALSE,
  spend REAL,
  created_at TIMESTAMPTZ NOT NULL DEFAULT NOW(),
  updated_at TIMESTAMPTZ NOT NULL DEFAULT NOW()
)
"""

_memory: dict[str, "ASRFileJob"] = {}
_memory_lock = threading.Lock()
_table_ready = False


@dataclass
class ASRFileJob:
    id: str
    upstream_task_id: str
    model: str
    file_url: str
    status: str
    token_hash: str
    text: str | None = None
    duration_ms: int | None = None
    error_code: str | None = None
    error_message: str | None = None
    user_id: str | None = None
    team_id: str | None = None
    end_user: str | None = None
    diarization_enabled: bool = False
    spend_logged: bool = False
    spend: float | None = None
    created_at: str = field(default_factory=lambda: datetime.now(timezone.utc).isoformat())
    updated_at: str = field(default_factory=lambda: datetime.now(timezone.utc).isoformat())

    def to_public(self) -> dict[str, Any]:
        body: dict[str, Any] = {
            "id": self.id,
            "object": "asr.file.task",
            "model": self.model,
            "status": self.status,
            "file_url": self.file_url,
            "created_at": self.created_at,
            "updated_at": self.updated_at,
        }
        if self.status == "SUCCEEDED":
            body["text"] = self.text or ""
            body["duration_ms"] = self.duration_ms
            body["duration_seconds"] = (
                (self.duration_ms / 1000.0) if self.duration_ms is not None else None
            )
            if self.spend is not None:
                body["spend"] = self.spend
        if self.status in {"FAILED", "CANCELED"}:
            body["error"] = {
                "code": self.error_code or self.status,
                "message": self.error_message or "",
            }
        return body


def new_job_id() -> str:
    return f"asr_{uuid.uuid4().hex}"


async def _ensure_table(prisma_client: Any) -> None:
    global _table_ready
    if _table_ready:
        return
    try:
        await prisma_client.db.execute_raw(_CREATE_SQL)
        _table_ready = True
    except Exception:
        # Memory fallback remains available.
        pass


def _row_to_job(row: dict[str, Any]) -> ASRFileJob:
    return ASRFileJob(
        id=str(row["id"]),
        upstream_task_id=str(row["upstream_task_id"]),
        model=str(row["model"]),
        file_url=str(row["file_url"]),
        status=str(row["status"]),
        token_hash=str(row["token_hash"]),
        text=row.get("text"),
        duration_ms=row.get("duration_ms"),
        error_code=row.get("error_code"),
        error_message=row.get("error_message"),
        user_id=row.get("user_id"),
        team_id=row.get("team_id"),
        end_user=row.get("end_user"),
        diarization_enabled=bool(row.get("diarization_enabled") or False),
        spend_logged=bool(row.get("spend_logged") or False),
        spend=row.get("spend"),
        created_at=str(row.get("created_at") or ""),
        updated_at=str(row.get("updated_at") or ""),
    )


async def insert_job(job: ASRFileJob, prisma_client: Any | None) -> ASRFileJob:
    with _memory_lock:
        _memory[job.id] = job
    if prisma_client is None:
        return job
    try:
        await _ensure_table(prisma_client)
        await prisma_client.db.execute_raw(
            f"""
            INSERT INTO "{_TABLE}" (
              id, upstream_task_id, model, file_url, status, text, duration_ms,
              error_code, error_message, token_hash, user_id, team_id, end_user,
              diarization_enabled, spend_logged, spend
            ) VALUES (
              $1,$2,$3,$4,$5,$6,$7,$8,$9,$10,$11,$12,$13,$14,$15,$16
            )
            """,
            job.id,
            job.upstream_task_id,
            job.model,
            job.file_url,
            job.status,
            job.text,
            job.duration_ms,
            job.error_code,
            job.error_message,
            job.token_hash,
            job.user_id,
            job.team_id,
            job.end_user,
            job.diarization_enabled,
            job.spend_logged,
            job.spend,
        )
    except Exception:
        pass
    return job


async def get_job(job_id: str, prisma_client: Any | None) -> ASRFileJob | None:
    with _memory_lock:
        mem = _memory.get(job_id)
    if prisma_client is None:
        return mem
    try:
        await _ensure_table(prisma_client)
        rows = await prisma_client.db.query_raw(
            f'SELECT * FROM "{_TABLE}" WHERE id = $1',
            job_id,
        )
        if rows:
            job = _row_to_job(rows[0] if isinstance(rows[0], dict) else dict(rows[0]))
            with _memory_lock:
                _memory[job.id] = job
            return job
    except Exception:
        pass
    return mem


async def update_job(job: ASRFileJob, prisma_client: Any | None) -> ASRFileJob:
    job.updated_at = datetime.now(timezone.utc).isoformat()
    with _memory_lock:
        _memory[job.id] = job
    if prisma_client is None:
        return job
    try:
        await _ensure_table(prisma_client)
        await prisma_client.db.execute_raw(
            f"""
            UPDATE "{_TABLE}" SET
              status=$2, text=$3, duration_ms=$4, error_code=$5, error_message=$6,
              spend_logged=$7, spend=$8, updated_at=NOW()
            WHERE id=$1
            """,
            job.id,
            job.status,
            job.text,
            job.duration_ms,
            job.error_code,
            job.error_message,
            job.spend_logged,
            job.spend,
        )
    except Exception:
        pass
    return job


def clear_memory_for_tests() -> None:
    with _memory_lock:
        _memory.clear()


def dump_memory_for_tests() -> list[dict[str, Any]]:
    with _memory_lock:
        return [asdict(j) for j in _memory.values()]
