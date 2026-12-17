"""Version-scoped, local conversation snapshots for GovernAI.

Uses the same SQLite database as assessment memory, in a separate table.
No Python pickle or executable objects are stored. No model calls occur here.
"""
import json
import sqlite3
from pathlib import Path
from uuid import uuid4

from src.memory import MEMORY_DB_PATH
from src.schemas import RegulatoryAnswer, RiskAssessment


SCHEMA_VERSION = 1
TABLE = "governai_conversations"


def fresh_workspace():
    return {
        "conversation_id": str(uuid4()), "revision": 0,
        "thread_id": str(uuid4()), "qa_thread_id": str(uuid4()),
        "review_thread": None, "assessment": None,
        "proposed_assessment": None, "assessment_response": None,
        "draft_details": None, "edit_details": None, "status": "Ready",
        "report_paths": None, "chat": [], "qa_history": [],
        "review_error": None, "operation_error": None, "job": None,
        "source_identity": None,
    }


QA_FIELDS = (
    "structured_response", "standalone_question", "requested_provisions",
    "thread_id", "regulatory_metadata", "verification", "initial_verification",
    "initial_answer", "correction_attempts", "initial_semantic_verification",
    "semantic_verification", "correction_history", "verification_status",
    "verification_issues", "evidence_expansion_history",
)
ASSESSMENT_FIELDS = (
    "structured_response", "initial_assessment", "initial_verification",
    "verification", "initial_semantic_verification", "semantic_verification",
    "correction_attempts", "correction_history", "verification_issues",
    "semantic_verification_issues", "verification_status",
    "semantic_verification_status", "overall_verification_status",
    "classification_changed", "applicability_warnings", "evidence_index",
    "confirmed_user_history", "regulatory_metadata", "assessment_generated_at",
)


def json_value(value):
    if hasattr(value, "model_dump"):
        return json_value(value.model_dump(mode="json"))
    if isinstance(value, Path):
        return str(value)
    if isinstance(value, dict):
        return {str(k): json_value(v) for k, v in value.items()}
    if isinstance(value, (tuple, list)):
        return [json_value(v) for v in value]
    if value is None or isinstance(value, (str, bool, int, float)):
        return value
    raise TypeError(f"Unsupported conversation snapshot type: {type(value).__name__}")


def select_fields(value, fields):
    if value is None:
        return None
    return {key: json_value(value[key]) for key in fields if key in value}


def snapshot(workspace):
    # Store only fields required by the UI and for safe continuation.
    result = {
        key: json_value(workspace[key])
        for key in fresh_workspace()
        if key in workspace and key not in ("chat", "assessment_response", "job", "revision")
    }
    result["schema_version"] = SCHEMA_VERSION
    result["assessment_response"] = select_fields(workspace.get("assessment_response"), ASSESSMENT_FIELDS)
    result["chat"] = []
    for item in workspace.get("chat", []):
        entry = {key: json_value(item[key]) for key in ("role", "content", "intent") if key in item}
        if item.get("qa") is not None:
            entry["qa"] = select_fields(item["qa"], QA_FIELDS)
        result["chat"].append(entry)
    # Never serialize or replay a queued approval payload or acknowledgment.
    job = workspace.get("job")
    result["job"] = {"kind": job["kind"], "phase": job["phase"]} if job else None
    return result


def restore_snapshot(payload, revision):
    if payload.get("schema_version") != SCHEMA_VERSION:
        raise ValueError("Unsupported conversation snapshot version.")
    ws = fresh_workspace()
    ws.update({key: value for key, value in payload.items() if key in ws})
    ws["revision"] = revision
    for name in ("assessment", "proposed_assessment"):
        if ws[name] is not None:
            ws[name] = RiskAssessment.model_validate(ws[name])
    if ws["assessment_response"] is not None:
        response = ws["assessment_response"]
        if response.get("structured_response") is not None:
            response["structured_response"] = RiskAssessment.model_validate(response["structured_response"])
        response["evidence_index"] = {
            label: {int(page): text for page, text in pages.items()}
            for label, pages in response.get("evidence_index", {}).items()
        }
    for item in ws["chat"]:
        if item.get("qa") is not None:
            item["qa"]["structured_response"] = RegulatoryAnswer.model_validate(item["qa"]["structured_response"])
    return ws


def connection():
    conn = sqlite3.connect(str(MEMORY_DB_PATH), timeout=30)
    try:
        conn.execute(f"""
            CREATE TABLE IF NOT EXISTS {TABLE} (
                conversation_id TEXT PRIMARY KEY,
                title TEXT NOT NULL,
                snapshot_json TEXT NOT NULL,
                revision INTEGER NOT NULL,
                updated_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP
            )
        """)
        conn.commit()
        return conn
    except Exception:
        conn.close()
        raise


def conversation_title(ws):
    first = next((item["content"] for item in ws["chat"] if item.get("role") == "user"), "")
    title = " ".join(first.split())
    return title[:72] + ("..." if len(title) > 72 else "") if title else "New conversation"


def save_workspace(ws):
    """Atomic optimistic update: refuse to overwrite a newer browser session."""
    payload = json.dumps(snapshot(ws), ensure_ascii=False, allow_nan=False)
    cid, revision = ws["conversation_id"], ws["revision"]
    title = conversation_title(ws)
    conn = connection()
    try:
        with conn:
            if revision == 0:
                try:
                    conn.execute(
                        f"INSERT INTO {TABLE}(conversation_id,title,snapshot_json,revision) VALUES(?,?,?,1)",
                        (cid, title, payload),
                    )
                except sqlite3.IntegrityError as exc:
                    raise RuntimeError("Conversation already exists. Reopen it from history.") from exc
            else:
                changed = conn.execute(
                    f"""UPDATE {TABLE} SET title=?,snapshot_json=?,revision=revision+1,
                        updated_at=CURRENT_TIMESTAMP WHERE conversation_id=? AND revision=?""",
                    (title, payload, cid, revision),
                ).rowcount
                if changed != 1:
                    raise RuntimeError("Conversation changed in another session. Reopen it from history.")
        ws["revision"] = revision + 1
    finally:
        conn.close()


def list_conversations():
    conn = connection()
    try:
        rows = conn.execute(
            f"SELECT conversation_id,title,updated_at,revision FROM {TABLE} ORDER BY updated_at DESC, rowid DESC"
        ).fetchall()
        return [
            {"conversation_id": cid, "title": title, "updated_at": updated, "revision": rev}
            for cid, title, updated, rev in rows
        ]
    finally:
        conn.close()


def load_workspace(conversation_id):
    conn = connection()
    try:
        row = conn.execute(
            f"SELECT snapshot_json,revision FROM {TABLE} WHERE conversation_id=?", (conversation_id,)
        ).fetchone()
    finally:
        conn.close()
    if row is None:
        raise KeyError("Saved conversation was not found.")
    return restore_snapshot(json.loads(row[0]), row[1])


def recover_workspace(ws, reopening=False):
    """Never replay an interrupted model call or human decision.

    A saved pending review is not resumed automatically. Its draft can be
    submitted again with a fresh review thread and a new acknowledgment.
    An ambiguous, potentially consumed finalization requires attention.
    """
    job = ws.get("job")
    if job is not None:
        ws["job"] = None
        if job["kind"] == "message":
            ws["chat"].append({
                "role": "assistant", "content":
                "The previous request was interrupted. It was not automatically replayed. Please submit it again if needed."
            })
        elif job["kind"] == "finalize":
            ws["status"] = "Review requires attention"
            ws["report_paths"] = None
            ws["review_error"] = (
                "The previous review decision did not finish cleanly. It will not be automatically repeated."
            )
        else:
            ws["operation_error"] = "The previous operation was interrupted and was not replayed."
            if job["kind"] == "verify_edit":
                ws["edit_details"] = None
    if reopening and ws["status"] == "Awaiting human approval":
        ws["status"] = "Review needs restart"
        ws["review_thread"] = None
        ws["proposed_assessment"] = None
        ws["edit_details"] = None
        ws["report_paths"] = None
        ws["review_error"] = "Reopened draft. A fresh human review is required; the earlier interrupt is not resumed."
    return ws
