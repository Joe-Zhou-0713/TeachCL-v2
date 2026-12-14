"""PostgreSQL persistence for TeachCL conversation and analysis records.

Configure a connection string with the ``DATABASE_URL`` environment variable,
or in Streamlit secrets as ``[postgres] url = "postgresql://..."``. For a
local PostgreSQL instance, ``sslmode`` can be set to ``disable`` in the secrets
table; cloud connections default to TLS with ``sslmode=require``.
"""

from contextlib import contextmanager
from datetime import datetime, timezone
import json
import os


class DatabaseNotConfiguredError(RuntimeError):
    """Raised when no PostgreSQL connection string is configured."""


def _configured_settings():
    """Return the DSN and SSL mode without exposing credentials to callers."""
    dsn = os.environ.get("DATABASE_URL", "").strip()
    sslmode = os.environ.get("POSTGRES_SSLMODE", "").strip()
    if dsn:
        return dsn, sslmode or "require"

    try:
        import streamlit as st

        postgres = st.secrets.get("postgres", {})
        if hasattr(postgres, "get"):
            dsn = str(postgres.get("url", "")).strip()
            sslmode = str(postgres.get("sslmode", "")).strip()
            if dsn:
                return dsn, sslmode or "require"
        # Also accept a simple root-level secret for deployments using env style.
        dsn = str(st.secrets.get("DATABASE_URL", "")).strip()
        if dsn:
            return dsn, sslmode or "require"
    except Exception:
        # A missing Streamlit secrets file is normal for a standalone install.
        pass
    return "", ""


def is_configured():
    """Return whether a PostgreSQL DSN is available."""
    dsn, _ = _configured_settings()
    return bool(dsn)


@contextmanager
def _connection():
    dsn, sslmode = _configured_settings()
    if not dsn:
        raise DatabaseNotConfiguredError(
            "Set DATABASE_URL or configure [postgres].url in Streamlit secrets."
        )

    try:
        import psycopg
        from psycopg.types.json import Jsonb
    except ImportError as error:
        raise RuntimeError(
            "PostgreSQL support is missing; install the project requirements."
        ) from error

    connection = psycopg.connect(dsn, connect_timeout=8, sslmode=sslmode)
    try:
        yield connection, Jsonb
        connection.commit()
    except Exception:
        connection.rollback()
        raise
    finally:
        connection.close()


def _ensure_schema(connection):
    connection.execute(
        """
        CREATE TABLE IF NOT EXISTS teachcl_sessions (
            session_run_id TEXT PRIMARY KEY,
            participant_code TEXT NOT NULL,
            arm_code SMALLINT,
            group_label TEXT,
            study_phase TEXT,
            phase_code TEXT,
            scenario_id TEXT,
            composite_serial TEXT,
            filename_prefix TEXT,
            status TEXT NOT NULL,
            started_at TIMESTAMPTZ,
            updated_at TIMESTAMPTZ NOT NULL DEFAULT NOW(),
            completed_at TIMESTAMPTZ,
            analysis_json JSONB NOT NULL DEFAULT '{}'::jsonb
        )
        """
    )
    connection.execute(
        """
        CREATE TABLE IF NOT EXISTS teachcl_messages (
            session_run_id TEXT NOT NULL REFERENCES teachcl_sessions(session_run_id)
                ON DELETE CASCADE,
            message_index INTEGER NOT NULL,
            role TEXT NOT NULL CHECK (role IN ('user', 'assistant')),
            content TEXT NOT NULL,
            created_at TIMESTAMPTZ,
            message_status TEXT NOT NULL DEFAULT 'complete',
            PRIMARY KEY (session_run_id, message_index)
        )
        """
    )
    connection.execute(
        "CREATE INDEX IF NOT EXISTS teachcl_sessions_participant_idx "
        "ON teachcl_sessions (participant_code, study_phase)"
    )


def _as_datetime(value):
    if not value:
        return None
    if isinstance(value, datetime):
        result = value
    else:
        text = str(value).strip()
        if text.endswith("Z"):
            text = text[:-1] + "+00:00"
        result = datetime.fromisoformat(text)
    if result.tzinfo is None:
        result = result.replace(tzinfo=timezone.utc)
    return result


def save_session_record(record):
    """Save or update one session and its messages in a single transaction.

    Call this with an in-progress conversation snapshot after each chatbot
    turn, then again with the completed record after analysis has finished.
    ``record`` follows the shape produced by ``conversation_export.py``.
    """
    study_context = record.get("study_context") or {}
    session_run_id = str(
        study_context.get("session_run_id") or record.get("session_id") or ""
    ).strip()
    participant_code = str(
        study_context.get("participant_code") or record.get("participant_id") or ""
    ).strip()
    if not session_run_id:
        raise ValueError("A session_run_id or session_id is required for storage.")
    if not participant_code:
        raise ValueError("A participant code is required for storage.")

    arm_code = study_context.get("arm_code")
    try:
        arm_code = int(arm_code) if arm_code not in (None, "") else None
    except (TypeError, ValueError) as error:
        raise ValueError("The study arm code must be an integer.") from error

    messages = record.get("messages") or []
    analysis = {
        key: record.get(key)
        for key in ("coding", "pattern", "evidence", "feedback", "visualization")
        if key in record
    }
    if record.get("analysis") is not None:
        analysis["analysis"] = record["analysis"]

    with _connection() as (connection, Jsonb):
        _ensure_schema(connection)
        connection.execute(
            """
            INSERT INTO teachcl_sessions (
                session_run_id, participant_code, arm_code, group_label,
                study_phase, phase_code, scenario_id, composite_serial,
                filename_prefix, status, started_at, updated_at, completed_at,
                analysis_json
            ) VALUES (
                %(session_run_id)s, %(participant_code)s, %(arm_code)s,
                %(group_label)s, %(study_phase)s, %(phase_code)s,
                %(scenario_id)s, %(composite_serial)s, %(filename_prefix)s,
                %(status)s, %(started_at)s, NOW(), %(completed_at)s, %(analysis)s
            )
            ON CONFLICT (session_run_id) DO UPDATE SET
                participant_code = EXCLUDED.participant_code,
                arm_code = EXCLUDED.arm_code,
                group_label = EXCLUDED.group_label,
                study_phase = EXCLUDED.study_phase,
                phase_code = EXCLUDED.phase_code,
                scenario_id = EXCLUDED.scenario_id,
                composite_serial = EXCLUDED.composite_serial,
                filename_prefix = EXCLUDED.filename_prefix,
                status = EXCLUDED.status,
                updated_at = NOW(),
                completed_at = COALESCE(EXCLUDED.completed_at, teachcl_sessions.completed_at),
                analysis_json = CASE
                    WHEN EXCLUDED.analysis_json = '{}'::jsonb
                    THEN teachcl_sessions.analysis_json
                    ELSE EXCLUDED.analysis_json
                END
            """,
            {
                "session_run_id": session_run_id,
                "participant_code": participant_code,
                "arm_code": arm_code,
                "group_label": study_context.get("group_label"),
                "study_phase": study_context.get("study_phase"),
                "phase_code": study_context.get("phase_code"),
                "scenario_id": study_context.get("scenario_id"),
                "composite_serial": study_context.get("composite_serial"),
                "filename_prefix": record.get("filename_prefix")
                or study_context.get("filename_prefix"),
                "status": record.get("status", "in_progress"),
                "started_at": _as_datetime(record.get("created_at")),
                "completed_at": _as_datetime(record.get("completed_at")),
                "analysis": Jsonb(analysis),
            },
        )

        for fallback_index, message in enumerate(messages, start=1):
            role = message.get("role")
            if role not in {"user", "assistant"}:
                continue
            message_index = int(message.get("message_index") or fallback_index)
            connection.execute(
                """
                INSERT INTO teachcl_messages (
                    session_run_id, message_index, role, content,
                    created_at, message_status
                ) VALUES (%s, %s, %s, %s, %s, %s)
                ON CONFLICT (session_run_id, message_index) DO UPDATE SET
                    role = EXCLUDED.role,
                    content = EXCLUDED.content,
                    created_at = EXCLUDED.created_at,
                    message_status = EXCLUDED.message_status
                """,
                (
                    session_run_id,
                    message_index,
                    role,
                    str(message.get("content", "")),
                    _as_datetime(message.get("timestamp")),
                    message.get("message_status", "partial" if message.get("partial") else "complete"),
                ),
            )

    return session_run_id
