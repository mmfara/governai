"""GovernAI's Streamlit interface.

Run from the existing GovernAI project with:
    python -m streamlit run app.py

The backend in src/ and its regulatory knowledge base are required.
"""
import hashlib
import json
from pathlib import Path
from uuid import uuid4

import streamlit as st
from pydantic import ValidationError

from src.agent import assess_ai_system, get_combined_verification_status
from src.config import REPORTS_DIR
from src.conversation_store import (
    fresh_workspace, save_workspace, list_conversations,
    load_workspace, recover_workspace,
)
from src.applicability import check_regulatory_applicability
from src.regulatory_metadata import get_regulatory_metadata
from src.regulatory_qa import answer_regulatory_question
from src.reporting import save_approved_reports
from src.review import submit_for_review, resume_review
from src.router import route_intent
from src.schemas import RiskAssessment
from src.semantic_verification import verify_assessment_semantics
from src.verification import verify_assessment, get_verification_issues

st.set_page_config(page_title="GovernAI", page_icon="⚖️", layout="wide")

ASSET_DIR = Path(__file__).resolve().parent / "assets"
PROFILE = next(
    (path for path in (ASSET_DIR / "profile.png", ASSET_DIR / "profile.webp") if path.is_file()),
    ASSET_DIR / "profile.png",
)
PASS = "No detected verification issues"
LOCKED = {"Awaiting human approval", "Review requires attention", "Review needs restart"}
STATE_KEY = "governai_workspace_v3"


if STATE_KEY not in st.session_state:
    st.session_state[STATE_KEY] = fresh_workspace()

ws = st.session_state[STATE_KEY]

# Preserve a still-active workspace from the earlier interface, if available.
if "conversation_id" not in ws:
    defaults = fresh_workspace()
    for key, value in defaults.items():
        ws.setdefault(key, value)
    if ws["chat"]:
        try:
            save_workspace(ws)
        except Exception as error:
            st.error(f"Could not save existing conversation: {error}")
            st.stop()

# Running means a prior script run was interrupted; never replay it.
if ws.get("job") and ws["job"]["phase"] == "running":
    recover_workspace(ws)
    try:
        save_workspace(ws)
    except Exception as error:
        st.error(f"Conversation recovery could not be saved: {error}")
        st.stop()


def persist():
    save_workspace(ws)


def queue_job(kind, **payload):
    """Queue first, then rerun the UI with navigation and input disabled."""
    if ws.get("job") is not None:
        return
    chat_count = len(ws["chat"])
    ws["operation_error"] = None
    if kind == "message":
        ws["chat"].append({"role": "user", "content": payload["message"]})
    ws["job"] = {"kind": kind, "phase": "queued", **payload}
    try:
        persist()
    except Exception as error:
        ws["job"] = None
        del ws["chat"][chat_count:]
        st.error(f"Could not queue request safely: {error}")
        return
    st.rerun()


def as_dict(value):
    """Make Pydantic objects and plain dictionaries displayable."""
    if hasattr(value, "model_dump"):
        return value.model_dump(mode="json")
    return value


def fingerprint(assessment):
    canonical = json.dumps(
        assessment.model_dump(mode="json"), sort_keys=True,
        ensure_ascii=False, separators=(",", ":")
    )
    return hashlib.sha256(canonical.encode("utf-8")).hexdigest()


def percent(value):
    return "N/A" if value is None else f"{value:.1%}"


def metadata_matches(metadata):
    """Do not silently re-verify against a different regulatory document."""
    current = get_regulatory_metadata()
    required = ("version", "document_sha256")
    return all(metadata.get(k) and metadata[k] == current.get(k) for k in required)


def display_source(metadata):
    if not metadata:
        st.warning("Regulatory source metadata is unavailable.")
        return
    st.caption(
        f"{metadata.get('regulation', 'EU AI Act')} · "
        f"Document version: {metadata.get('version', 'Unknown')} · "
        f"{metadata.get('pdf_pages', '?')} PDF pages"
    )
    st.caption("Source authentication: " + metadata.get("source_authentication", "Unknown"))
    with st.expander("Regulatory source provenance"):
        st.json(metadata)


def make_details(assessment, response, edited=False):
    """Checks are tied to the exact draft or human-edited assessment."""
    evidence = response.get("evidence_index", {})
    verification = verify_assessment(
        {"structured_response": assessment}, evidence_index=evidence
    )
    issues = get_verification_issues(verification)
    if edited:
        if not metadata_matches(response.get("regulatory_metadata") or {}):
            raise RuntimeError("The regulatory source has changed. Generate a new assessment before review.")
        history = response.get("confirmed_user_history") or []
        if not history:
            raise RuntimeError("Confirmed user facts are unavailable; edited assessment cannot be checked.")
        # Re-evaluate the exact edited content independently of the original verdict.
        semantic_object = verify_assessment_semantics(
            {"structured_response": assessment},
            system_description=history[-1]["content"],
            evidence_index=evidence,
            conversation_history=history[:-1],
        )
        semantic = as_dict(semantic_object)
        overall = get_combined_verification_status(issues, semantic_object)
    else:
        semantic = as_dict(response.get("semantic_verification"))
        overall = response.get("overall_verification_status", "Insufficient evidence")
    if issues:
        overall = "Issues detected"
    elif not evidence or not semantic:
        overall = "Insufficient evidence"
    elif semantic.get("verdict") == "Fail":
        overall = "Issues detected"
    elif semantic.get("verdict") != "Pass":
        overall = "Insufficient evidence"
    return {
        "assessment_sha256": fingerprint(assessment),
        "verification": verification,
        "issues": issues,
        "semantic_verification": semantic,
        "overall_verification_status": overall,
        "applicability_warnings": check_regulatory_applicability(assessment),
        "initial_verification": response.get("initial_verification"),
        "initial_semantic_verification": as_dict(response.get("initial_semantic_verification")),
        "agent_final_semantic_verification": as_dict(response.get("semantic_verification")),
        "correction_attempts": response.get("correction_attempts", 0),
        "correction_history": response.get("correction_history", []),
        "classification_changed_during_agent_correction": response.get("classification_changed"),
        "evidence_available": bool(evidence),
        "verification_target": "Human-edited assessment" if edited else "Agent-generated draft",
        "scope": (
            "Automated provision/page checks and LLM semantic review are "
            "fallible. Human review is required; passing is not legal validation."
        ),
    }


def show_status(status):
    if status == PASS:
        st.success(status)
    else:
        st.warning(status or "Verification status unavailable")


def display_verification(details):
    st.subheader("Automated verification")
    if not details:
        st.warning("Verification is unavailable for this version of the assessment.")
        return
    st.caption(details["scope"])
    st.caption("Checked version: " + details["verification_target"])
    show_status(details["overall_verification_status"])
    verification = details["verification"]
    metrics = verification["metrics"]
    semantic = details["semantic_verification"] or {}
    a, b, c, d = st.columns(4)
    a.metric("Reference coverage", percent(metrics.get("reference_evidence_coverage")))
    b.metric("Obligation coverage", percent(metrics.get("obligation_retrieval_coverage")))
    c.metric("Semantic verdict", semantic.get("verdict", "N/A"))
    d.metric("Correction attempts", details["correction_attempts"])
    if not details["evidence_available"]:
        st.warning("No retained evidence index is available.")
    for issue in details["issues"]:
        st.warning(issue)
    if not metrics.get("total_references") or not metrics.get("total_obligations"):
        st.caption("An empty reference or obligation category is not validated.")
    with st.expander("Provision and page checks"):
        st.json(verification)
    st.subheader("Semantic review")
    if semantic:
        st.write(semantic.get("summary", ""))
        for issue in semantic.get("issues", []):
            st.warning(
                f"{issue.get('severity', '')} {issue.get('category', '')}: "
                f"{issue.get('description', '')}"
            )
            if issue.get("recommended_correction"):
                st.write(issue["recommended_correction"])
        with st.expander("Full semantic verification"):
            st.json(semantic)
    else:
        st.warning("Semantic verification unavailable.")
    st.subheader("Applicability warnings")
    for item in details["applicability_warnings"]:
        st.warning(f"{item.get('provision', '')}: {item.get('warning', '')}")
        if item.get("applicability"):
            st.caption("Generated applicability: " + item["applicability"])
    if not details["applicability_warnings"]:
        st.caption("No selected provision-specific warnings; applicability is not established by this check.")
    with st.expander("Agent correction history"):
        st.json(details["correction_history"])


def display_assessment(assessment, details):
    st.subheader(assessment.system_name)
    st.info(assessment.risk_classification)
    risks = assessment.identified_risks
    a, b, c, d = st.columns(4)
    a.metric("Identified risks", len(risks))
    b.metric("High / critical", sum(r.severity in ("High", "Critical") for r in risks))
    c.metric("References", len(assessment.regulatory_references))
    d.metric("Obligations", len(assessment.regulatory_obligations))
    overview, risk_tab, refs, obligations, oversight, limitations, verify, raw = st.tabs([
        "Overview", "Risks", "References", "Obligations", "Human oversight",
        "Limitations", "Verification", "JSON"
    ])
    with overview:
        st.markdown("#### Executive summary")
        st.write(assessment.executive_summary)
        st.markdown("#### System description")
        st.write(assessment.system_description)
        st.markdown("#### Intended purpose")
        st.write(assessment.intended_purpose)
        st.markdown("#### Classification reasoning")
        st.write(assessment.classification_reasoning)
    with risk_tab:
        for risk in risks:
            with st.expander(f"{risk.category} — {risk.severity}", expanded=True):
                st.write(risk.description)
                st.markdown("**Affected stakeholders**")
                for stakeholder in risk.affected_stakeholders:
                    st.write("- " + stakeholder)
                st.markdown("**Mitigation measures**")
                for measure in risk.mitigation_measures:
                    st.write("- " + measure)
    with refs:
        for reference in assessment.regulatory_references:
            st.markdown(f"#### {reference.provision}")
            st.write(reference.explanation)
            st.caption(reference.evidence)
            st.divider()
        if not assessment.regulatory_references:
            st.info("No regulatory references were generated.")
    with obligations:
        for obligation in assessment.regulatory_obligations:
            st.markdown(f"#### {obligation.provision}")
            st.write(obligation.requirement)
            st.write("**Applicability:** " + obligation.applicability)
            st.write(obligation.recommended_action)
            st.divider()
        if not assessment.regulatory_obligations:
            st.info("No regulatory obligations were generated.")
    with oversight:
        for measure in assessment.human_oversight_measures:
            st.write("- " + measure)
    with limitations:
        st.markdown("#### Missing information")
        for item in assessment.missing_information:
            st.write("- " + item)
        st.markdown("#### Assessment limitations")
        for item in assessment.assessment_limitations:
            st.write("- " + item)
    with verify:
        display_verification(details)
        response = ws["assessment_response"] or {}
        with st.expander("Retained regulatory evidence"):
            for provision, pages in sorted(response.get("evidence_index", {}).items()):
                st.markdown(f"**{provision}**")
                for page, content in sorted(pages.items(), key=lambda pair: int(pair[0])):
                    st.caption(f"PDF page {page}")
                    st.text(content)
    with raw:
        st.json(assessment.model_dump(mode="json"))


def display_qa(response):
    answer = response["structured_response"]
    status = response.get("verification_status", "Insufficient evidence")
    show_status(status)
    if not answer.evidence_sufficient or status != PASS:
        st.warning("Evidence is insufficient or verification raised concerns. Do not rely on this answer without independent review.")
    st.write(answer.answer)
    if answer.key_points:
        st.markdown("**Key points**")
        for point in answer.key_points:
            st.write("- " + point)
    if answer.regulatory_references:
        st.markdown("**Regulatory references**")
        for i, reference in enumerate(answer.regulatory_references, 1):
            st.markdown(f"**{reference.provision}**")
            st.write(reference.explanation)
            st.caption(reference.evidence)
    if answer.limitations:
        st.markdown("**Limitations**")
        for limitation in answer.limitations:
            st.write("- " + limitation)
    with st.expander("Answer verification"):
        st.caption(f"Correction attempts: {response.get('correction_attempts', 0)}")
        st.json({
            "status": status,
            "requested_provisions": response.get("requested_provisions", []),
            "citation_verification": response.get("verification"),
            "semantic_verification": as_dict(response.get("semantic_verification")),
            "verification_issues": response.get("verification_issues", []),
            "correction_history": response.get("correction_history", []),
            "evidence_expansion_history": response.get("evidence_expansion_history", []),
        })
    display_source(response.get("regulatory_metadata"))


def record_reply(content, qa=None, intent=None):
    entry = {"role": "assistant", "content": content, "intent": intent}
    if qa is not None:
        entry["qa"] = qa
    ws["chat"].append(entry)


def clear_draft():
    """Never expose a previous report or verdict as a newly generated assessment."""
    for name in ("assessment", "assessment_response", "draft_details",
                 "proposed_assessment", "review_thread", "report_paths",
                 "edit_details", "review_error"):
        ws[name] = None
    ws["status"] = "Ready"


def process_message(message):
    # The router gets conversational context, not raw tool responses.
    router_history = [
        {"role": item["role"], "content": item["content"]}
        for item in ws["chat"][:-1][-8:]
    ]
    # The user message was recorded and saved when the request was queued.
    metadata = get_regulatory_metadata()
    identity = {k: metadata.get(k) for k in ("version", "document_sha256")}
    if ws.get("source_identity") and ws["source_identity"] != identity:
        raise RuntimeError("The regulatory source has changed. Open a new conversation before asking further questions.")
    ws["source_identity"] = identity
    persist()
    routing = route_intent(
        message,
        has_existing_assessment=ws["assessment"] is not None,
        conversation_history=router_history,
    )
    routing = as_dict(routing)
    intent = routing["intent"]
    if intent == "regulatory_question":
        response = answer_regulatory_question(
            question=message,
            thread_id=ws["qa_thread_id"],
            conversation_history=ws["qa_history"],
        )
        answer = response["structured_response"]
        status = response.get("verification_status", "Insufficient evidence")
        ws["qa_history"].append({"role": "user", "content": message})
        # Flagged answers are displayed but not treated as established facts
        # when rewriting subsequent regulatory questions.
        if answer.evidence_sufficient and status == PASS:
            ws["qa_history"].append({"role": "assistant", "content": answer.answer})
        record_reply(answer.answer, qa=response, intent=intent)
    elif intent in ("risk_assessment", "assessment_update"):
        if intent == "risk_assessment":
            ws["thread_id"] = str(uuid4())
        if intent == "assessment_update" and ws["assessment"] is None:
            record_reply("There is no current assessment to update. Please describe the AI system first.", intent=intent)
            return
        clear_draft()
        # Persist the new thread and remove stale report links before invoking.
        persist()
        # The backend retains confirmed user facts on this assessment thread.
        # Deliberately do not pass assistant messages or regulatory QA history.
        response = assess_ai_system(message, thread_id=ws["thread_id"])
        assessment = response["structured_response"]
        details = make_details(assessment, response)
        ws["assessment_response"] = response
        ws["assessment"] = assessment
        ws["draft_details"] = details
        ws["status"] = "Draft"
        record_reply(
            f"Draft assessment: {assessment.system_name}. "
            f"Classification: {assessment.risk_classification}. "
            "See the assessment panel for risks, evidence, verification and human review.",
            intent=intent,
        )
    elif intent == "clarification_required":
        record_reply(
            routing.get("clarification_question") or "Please clarify your regulatory question or describe the AI system.",
            intent=intent,
        )
    else:
        record_reply(
            "I can explain EU AI Act provisions using the indexed document, "
            "assess a particular AI system, and update that assessment with new facts. "
            "Draft assessments can be reviewed, edited, rejected or approved for report generation. "
            "Ask a regulatory question or describe an AI system to get started.",
            intent=intent,
        )


def prepare_review():
    assessment = ws["assessment"]
    if assessment is None:
        raise RuntimeError("No current draft to review.")
    if not metadata_matches((ws["assessment_response"] or {}).get("regulatory_metadata") or {}):
        raise RuntimeError("The regulatory source has changed. Generate a new assessment before review.")
    response = submit_for_review(assessment, thread_id=(review_thread := str(uuid4())))
    interrupts = response.get("__interrupt__") or []
    if len(interrupts) != 1:
        raise RuntimeError("Expected exactly one human-review interrupt.")
    requests = interrupts[0].value["action_requests"]
    if len(requests) != 1 or requests[0]["name"] != "finalize_assessment":
        raise RuntimeError("Unexpected review request.")
    proposed = RiskAssessment.model_validate_json(requests[0]["args"]["assessment_json"])
    if proposed != assessment:
        raise RuntimeError("The review agent changed the draft. Review was not opened.")
    ws["review_thread"] = review_thread
    ws["proposed_assessment"] = proposed
    ws["edit_details"] = None
    ws["review_error"] = None
    ws["status"] = "Awaiting human approval"


def complete_review(decision, reviewed_assessment, details=None, acknowledged=False):
    is_rejection = decision["type"] == "reject"
    if not is_rejection:
        if not acknowledged or not details or details["assessment_sha256"] != fingerprint(reviewed_assessment):
            raise PermissionError("The current assessment must be checked and acknowledged.")
        source = ws["assessment_response"].get("regulatory_metadata") or {}
        if not metadata_matches(source):
            raise RuntimeError("Source version/hash changed. Start a new assessment before approval.")
    # Once resume starts, do not permit blindly retrying a possibly consumed interrupt.
    ws["status"] = "Review requires attention"
    ws["report_paths"] = None
    persist()
    response = resume_review(ws["review_thread"], decision)
    if response.get("__interrupt__"):
        raise RuntimeError("A further review interrupt was returned. No report was generated.")
    if is_rejection:
        ws["status"] = "Rejected"
        ws["review_error"] = None
        return

    origin = ws["assessment_response"]
    report_paths = save_approved_reports(
        response=response,
        decision=decision,
        reviewed_assessment=reviewed_assessment,
        regulatory_metadata=origin["regulatory_metadata"],
        assessment_generated_at=origin["assessment_generated_at"],
    )
    # Preserve the approved report JSON format; store verification in a companion audit.
    audit = {
        **details,
        "regulatory_metadata": origin["regulatory_metadata"],
        "assessment_generated_at": origin["assessment_generated_at"],
        "review_thread": ws["review_thread"],
        "assessment_thread": ws["thread_id"],
        "human_decision": decision["type"],
        "reviewer_acknowledged_warnings": acknowledged,
        "original_draft_sha256": fingerprint(ws["proposed_assessment"]),
    }
    audit_text = json.dumps(audit, indent=4, ensure_ascii=False, default=str)
    json_path = Path(report_paths["json"])
    audit_path = json_path.with_name(json_path.stem + "_verification.json")
    audit_path.write_text(audit_text, encoding="utf-8")
    with Path(report_paths["markdown"]).open("a", encoding="utf-8") as report:
        report.write("\n\n## Verification and human review\n\n")
        report.write("Human approval is not legal certification.\n\n")
        report.write("Verification status: " + details["overall_verification_status"] + "\n\n")
        report.write("    " + audit_text.replace("\n", "\n    ") + "\n")
    ws["assessment"] = reviewed_assessment
    ws["draft_details"] = details
    ws["report_paths"] = {**report_paths, "verification": audit_path}
    ws["review_error"] = None
    ws["status"] = "Approved"


def review_interface():
    st.header("Human review")
    st.warning("Check the assessment against the actual regulation and investigate unresolved warnings before deciding.")
    proposed = ws["proposed_assessment"]
    choice = st.radio("Decision", ["Approve", "Edit", "Reject"], horizontal=True)
    reviewed = proposed
    details = ws["draft_details"]
    reason = ""
    if choice == "Edit":
        edited_text = st.text_area(
            "Edit structured assessment JSON",
            value=proposed.model_dump_json(indent=4), height=440,
            key=f"edit_{ws['review_thread']}",
        )
        try:
            reviewed = RiskAssessment.model_validate_json(edited_text)
        except ValidationError as error:
            reviewed = None
            st.warning("Invalid assessment JSON. Correct it before requesting verification.")
            with st.expander("Validation details"):
                st.text(str(error))
        current_hash = fingerprint(reviewed) if reviewed else None
        cached = ws["edit_details"]
        details = cached if cached and cached["assessment_sha256"] == current_hash else None
        if st.button("Verify edited assessment", disabled=reviewed is None):
            queue_job("verify_edit", assessment=reviewed.model_dump(mode="json"))
        if details:
            display_verification(details)
        elif reviewed:
            st.info("Run verification for this exact edited version before confirming.")
    elif choice == "Reject":
        reason = st.text_area("Reason for rejection")

    acknowledged = False
    if choice != "Reject" and reviewed is not None and details:
        acknowledged = st.checkbox(
            "I have independently reviewed this version, including any unresolved evidence, semantic and applicability warnings.",
            key=f"ack_{ws['review_thread']}_{choice}_{fingerprint(reviewed)}",
        )
    can_confirm = choice == "Reject" or (
        acknowledged and reviewed is not None and details is not None
        and details["assessment_sha256"] == fingerprint(reviewed)
    )
    if st.button("Confirm decision", type="primary", disabled=not can_confirm):
        if choice == "Approve":
            decision = {"type": "approve"}
        elif choice == "Edit":
            decision = {
                "type": "edit",
                "edited_action": {
                    "name": "finalize_assessment",
                    "args": {"assessment_json": reviewed.model_dump_json()},
                },
            }
        else:
            decision = {"type": "reject", "message": reason.strip() or "Assessment rejected by reviewer."}
        queue_job(
            "finalize", decision=decision,
            assessment=reviewed.model_dump(mode="json"),
            details=details, acknowledged=acknowledged,
        )


def execute_queued_job():
    """Execute outside page-specific branches. No interrupted job is replayed."""
    job = ws.get("job")
    if not job or job["phase"] != "queued":
        return
    job["phase"] = "running"
    try:
        persist()
    except Exception as error:
        st.error(f"Unable to start operation safely: {error}")
        st.stop()
    try:
        with st.spinner("Processing request and checking evidence..."):
            if job["kind"] == "message":
                process_message(job["message"])
            elif job["kind"] == "prepare_review":
                if ws["status"] not in ("Draft", "Review needs restart"):
                    raise RuntimeError("No eligible draft for a new review.")
                prepare_review()
            elif job["kind"] == "verify_edit":
                if ws["status"] != "Awaiting human approval":
                    raise RuntimeError("No pending review.")
                ws["edit_details"] = None
                assessment = RiskAssessment.model_validate(job["assessment"])
                ws["edit_details"] = make_details(assessment, ws["assessment_response"], edited=True)
            elif job["kind"] == "finalize":
                if ws["status"] != "Awaiting human approval":
                    raise RuntimeError("No pending review.")
                complete_review(
                    job["decision"],
                    RiskAssessment.model_validate(job["assessment"]),
                    job["details"], job["acknowledged"],
                )
            else:
                raise RuntimeError("Unrecognized queued operation.")
    except Exception as error:
        ws["operation_error"] = str(error)
        if job["kind"] == "message":
            record_reply("The request could not be completed. Please retry or start a new conversation.")
        elif job["kind"] == "finalize":
            ws["review_error"] = str(error)
        elif job["kind"] == "verify_edit":
            ws["edit_details"] = None
    ws["job"] = None
    try:
        persist()
    except Exception as error:
        st.error(f"Operation finished, but its result could not be saved: {error}")
        st.stop()
    st.rerun()


# The interface uses only the existing backend. No regulatory text or model
# responses are uploaded by Streamlit itself except through that backend.
busy = ws.get("job") is not None

with st.sidebar:
    st.title("GovernAI")
    st.caption("AI governance & regulatory assurance")
    page = st.radio(
        "Navigation", ["Conversation", "Risk Assessment"],
        key=f"navigation_{ws['conversation_id']}", disabled=busy,
    )
    st.divider()
    st.markdown("**Workspace status**")
    st.write("Processing request..." if busy else ws["status"])

    # Every completed operation is saved, so switching conversations does
    # not require discarding the active workspace.
    if st.button("New conversation", disabled=busy, use_container_width=True):
        st.session_state[STATE_KEY] = fresh_workspace()
        st.rerun()

    st.markdown("**Conversation history**")
    try:
        saved = list_conversations()
        labels = {
            item["conversation_id"]: f"{item['title']} ({item['updated_at'][:10]})"
            for item in saved
        }
        active = ws["conversation_id"]
        options = [active] + [item["conversation_id"] for item in saved if item["conversation_id"] != active]
        selected = st.selectbox(
            "Saved conversations", options, index=0,
            format_func=lambda cid: labels.get(cid, "Current conversation"),
            key=f"history_{active}_{st.session_state.get('history_nonce', 0)}", disabled=busy,
        )
        if selected != active and not busy:
            recovered = load_workspace(selected)
            needs_recovery = bool(recovered.get("job")) or recovered["status"] == "Awaiting human approval"
            if needs_recovery:
                recover_workspace(recovered, reopening=True)
                save_workspace(recovered)
            st.session_state[STATE_KEY] = recovered
            st.session_state["history_nonce"] = st.session_state.get("history_nonce", 0) + 1
            st.rerun()
    except Exception as error:
        st.error(f"Conversation history unavailable: {error}")
    st.caption("Saved locally in your version-specific SQLite database.")
    with st.expander("Session details"):
        st.caption("Assessment thread")
        st.code(ws["thread_id"])
        st.caption("Regulatory Q&A thread")
        st.code(ws["qa_thread_id"])
    st.divider()
    st.markdown("**Regulatory knowledge base**")
    try:
        metadata = get_regulatory_metadata()
        st.write(metadata.get("regulation", "EU AI Act"))
        st.caption("Indexed document: " + metadata.get("version", "Unknown"))
        st.caption("Source: " + metadata.get("source_authentication", "Unknown"))
    except Exception as error:
        st.warning(f"Source metadata unavailable: {error}")
    st.divider()
    st.markdown("**About the developer**")
    if PROFILE.is_file():
        st.image(str(PROFILE), width=144)
    else:
        st.caption("Profile image not found in assets/.")
    st.markdown("**Dr. Michael Mayowa Farayola**")
    st.caption("Creator & developer of GovernAI")
    st.caption("Responsible AI · AI Governance · AI Engineering")
    st.markdown("[GitHub](https://github.com/mmfara)")


st.title("GovernAI")
st.caption("Regulatory intelligence, structured AI risk assessment and human oversight")
st.warning(
    "Research prototype. Outputs are preliminary and bounded by the indexed "
    "regulatory document. Neither automated verification nor human approval provides legal certification."
)



# The queued operation executes regardless of which navigation page was
# selected. Controls above are already disabled on this rerun.
if busy:
    execute_queued_job()
    st.stop()

if ws.get("operation_error"):
    st.error(ws["operation_error"])

if page == "Conversation":
    if not ws["chat"]:
        st.markdown("Ask about an EU AI Act provision, or describe an AI system you want to assess.")
        st.caption(
            "Examples: What is Article 56? · Compare Articles 53 and 55 · "
            "Assess an AI system that ranks job applicants."
        )
    for item in ws["chat"]:
        with st.chat_message(item["role"]):
            if item.get("qa") is not None:
                display_qa(item["qa"])
            else:
                st.write(item["content"])
    locked = ws["status"] in LOCKED
    if locked:
        st.info("Resolve the review in Risk Assessment, or switch to another conversation.")
    with st.form("conversation_input", clear_on_submit=True):
        message = st.text_area(
            "Your question or system description",
            placeholder="Ask a regulatory question, describe a system, or provide an assessment update...",
            height=110, disabled=locked,
        )
        submitted = st.form_submit_button("Send", type="primary", disabled=locked)
    if submitted and not locked:
        if not message.strip():
            st.warning("Please enter a message.")
        else:
            queue_job("message", message=message.strip())

elif page == "Risk Assessment":
    if ws["assessment"] is None:
        st.info("No current assessment. Describe an AI system in Conversation.")
    else:
        st.caption("Review status: " + ws["status"])
        display_source((ws["assessment_response"] or {}).get("regulatory_metadata"))
        display_assessment(ws["assessment"], ws["draft_details"])
        if ws["status"] in ("Draft", "Review needs restart"):
            if ws["status"] == "Review needs restart":
                st.warning(ws["review_error"])
            label = "Start fresh human review" if ws["status"] == "Review needs restart" else "Submit for human review"
            if st.button(label, type="primary"):
                queue_job("prepare_review")
        elif ws["status"] == "Awaiting human approval":
            st.divider()
            review_interface()
        elif ws["status"] == "Approved":
            st.success("Human-approved assessment (not legal certification).")
            st.subheader("Download reports")
            paths = ws["report_paths"] or {}
            columns = st.columns(3)
            for column, key, label, mime in zip(
                columns,
                ("markdown", "json", "verification"),
                ("Markdown report", "JSON report", "Verification audit"),
                ("text/markdown", "application/json", "application/json"),
            ):
                if key in paths:
                    path = Path(paths[key])
                    if path.is_file() and path.resolve().is_relative_to(Path(REPORTS_DIR).resolve()):
                        column.download_button(label, data=path.read_bytes(), file_name=path.name, mime=mime, key=f"download_{key}")
                    else:
                        column.warning(f"{label} is unavailable.")
        elif ws["status"] == "Rejected":
            st.error("Assessment rejected. No approved reports were generated. Add new facts in Conversation to revise the assessment.")
        elif ws["status"] == "Review requires attention":
            st.error("Review could not be confirmed safely. No approved report is available in this workspace.")
            if ws["review_error"]:
                st.caption(ws["review_error"])
            st.info("Switch to another conversation or start a new one; a possibly consumed review is not retried automatically.")