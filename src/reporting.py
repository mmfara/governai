
import json

from datetime import datetime, timezone
from uuid import uuid4

from src.config import REPORTS_DIR
from src.schemas import RiskAssessment


def generate_markdown_report(
    assessment: RiskAssessment,
    regulatory_metadata: dict = None,
    review_metadata: dict = None
) -> str:

    regulatory_metadata = regulatory_metadata or {}
    review_metadata = review_metadata or {}

    generated_at = review_metadata.get(
        "report_generated_at",
        datetime.now(timezone.utc).isoformat()
    )

    review_status = review_metadata.get(
        "status",
        "Draft — human approval not confirmed"
    )

    amendments = regulatory_metadata.get(
        "amendments", []
    )

    amendment_text = (
        ", ".join(amendments)
        if amendments
        else "Not recorded"
    )

    lines = [
        "# GovernAI — AI Risk Assessment Report",
        "",
        f"**Review status:** {review_status}",
        "",
        f"**Report generated:** {generated_at}",
        "",
        f"**Assessment generated:** "
        f"{review_metadata.get('assessment_generated_at', 'Not recorded')}",
        "",
        f"**Review decision:** "
        f"{review_metadata.get('decision', 'Not recorded')}",
        "",
        f"**Approval recorded at:** "
        f"{review_metadata.get('approval_recorded_at', 'Not recorded')}",
        "",

        "## Regulatory Source and Traceability",
        "",

        f"**Regulation:** "
        f"{regulatory_metadata.get('regulation', 'Not recorded')}",
        "",

        f"**Regulatory version:** "
        f"{regulatory_metadata.get('version', 'Not recorded')}",
        "",

        f"**Source type:** "
        f"{regulatory_metadata.get('source_type', 'Not recorded')}",
        "",

        f"**Source document:** "
        f"{regulatory_metadata.get('document_name', 'Not recorded')}",
        "",

        f"**Incorporated amendments:** {amendment_text}",
        "",

        f"**Source URL:** "
        f"{regulatory_metadata.get('source_url', 'Not recorded')}",
        "",

        f"**PDF pages:** "
        f"{regulatory_metadata.get('pdf_pages', 'Not recorded')}",
        "",

        f"**Document SHA-256:** "
        f"{regulatory_metadata.get('document_sha256', 'Not recorded')}",
        "",

        f"**Vectorstore:** "
        f"{regulatory_metadata.get('vectorstore', 'Not recorded')}",
        "",

        f"**Source authentication:** "
        f"{regulatory_metadata.get('source_authentication', 'Not recorded')}",
        "",

        "Regulatory citations and PDF page numbers "
        "refer to the document version identified above.",
        "",

        "Consolidated regulatory texts are documentation "
        "tools. Authentic legal texts are those published "
        "in the Official Journal.",
        "",

        "## 1. Executive Summary",
        "",
        assessment.executive_summary,
        "",

        "## 2. AI System Overview",
        "",
        f"**System name:** {assessment.system_name}",
        "",
        f"**Description:** {assessment.system_description}",
        "",
        f"**Intended purpose:** {assessment.intended_purpose}",
        "",

        "## 3. Regulatory Risk Classification",
        "",
        f"**Classification:** {assessment.risk_classification}",
        "",
        assessment.classification_reasoning,
        "",

        "## 4. Regulatory References",
        ""
    ]

    for reference in assessment.regulatory_references:

        lines.extend([
            f"### {reference.provision}",
            "",
            reference.explanation,
            "",
            f"**Evidence:** {reference.evidence}",
            ""
        ])

    lines.extend([
        "## 5. Identified Risks",
        ""
    ])

    for risk in assessment.identified_risks:

        lines.extend([
            f"### {risk.category}",
            "",
            f"**Severity:** {risk.severity}",
            "",
            risk.description,
            "",
            "**Affected stakeholders:**",
            ""
        ])

        for stakeholder in risk.affected_stakeholders:

            lines.append(f"- {stakeholder}")

        lines.extend([
            "",
            "**Recommended mitigation measures:**",
            ""
        ])

        for measure in risk.mitigation_measures:

            lines.append(f"- {measure}")

        lines.append("")

    lines.extend([
        "## 6. Regulatory Obligations",
        ""
    ])

    for obligation in assessment.regulatory_obligations:

        lines.extend([
            f"### {obligation.provision}",
            "",
            f"**Requirement:** {obligation.requirement}",
            "",
            f"**Applicability:** {obligation.applicability}",
            "",
            f"**Recommended action:** "
            f"{obligation.recommended_action}",
            ""
        ])

    lines.extend([
        "## 7. Human Oversight Measures",
        ""
    ])

    for measure in assessment.human_oversight_measures:

        lines.append(f"- {measure}")

    lines.extend([
        "",
        "## 8. Missing Information",
        ""
    ])

    for item in assessment.missing_information:

        lines.append(f"- {item}")

    lines.extend([
        "",
        "## 9. Assessment Limitations",
        ""
    ])

    for limitation in assessment.assessment_limitations:

        lines.append(f"- {limitation}")

    lines.extend([
        "",
        "## Disclaimer",
        "",
        "This report was generated with AI assistance.",
        "",
        "Human approval does not constitute independent "
        "legal validation or regulatory certification.",
        "",
        "Automated verification does not guarantee "
        "factual accuracy, completeness or correct "
        "regulatory applicability.",
        "",
        "The regulatory knowledge base may not reflect "
        "subsequent legislative amendments, guidance "
        "or other applicable legal requirements.",
        "",
        "This report does not constitute legal advice.",
        "",
        "Generated by GovernAI."
    ])

    return "\n".join(lines)


def save_approved_reports(
    response: dict,
    decision: dict,
    reviewed_assessment: RiskAssessment,
    regulatory_metadata: dict = None,
    assessment_generated_at: str = None
):

    from src.review import get_approved_assessment

    # STEP 1: Enforce human approval

    assessment = get_approved_assessment(
        response,
        decision,
        reviewed_assessment
    )

    if assessment is None:

        raise PermissionError(
            "A successfully approved assessment is required."
        )

    # STEP 2: Preserve assessment-specific metadata

    if regulatory_metadata is None:

        regulatory_metadata = response.get(
            "regulatory_metadata"
        )

    if not regulatory_metadata:

        raise ValueError(
            "Assessment-specific regulatory metadata "
            "is required before exporting reports."
        )

    required_fields = [
        "regulation",
        "version",
        "document_name",
        "document_sha256",
        "source_authentication"
    ]

    missing_fields = [
        field
        for field in required_fields
        if not regulatory_metadata.get(field)
    ]

    if missing_fields:

        raise ValueError(
            "Incomplete regulatory metadata: "
            + ", ".join(missing_fields)
        )

    # STEP 3: Record review and export information

    generated_at = datetime.now(
        timezone.utc
    ).isoformat()

    decision_type = decision.get("type")

    review_metadata = {

        "status": "Human-approved",

        "decision": decision_type,

        "assessment_generated_at": (
            assessment_generated_at
            or "Not recorded"
        ),

        "approval_recorded_at": generated_at,

        "report_generated_at": generated_at
    }

    # STEP 4: Prepare report output paths

    REPORTS_DIR.mkdir(
        parents=True,
        exist_ok=True
    )

    timestamp = datetime.now(
        timezone.utc
    ).strftime("%Y%m%d_%H%M%S")

    report_id = uuid4().hex[:8]

    filename = f"assessment_{timestamp}_{report_id}"

    markdown_path = REPORTS_DIR / f"{filename}.md"

    json_path = REPORTS_DIR / f"{filename}.json"

    # STEP 5: Generate Markdown report

    markdown_report = generate_markdown_report(

        assessment=assessment,

        regulatory_metadata=regulatory_metadata,

        review_metadata=review_metadata
    )

    # STEP 6: Generate structured JSON report

    json_report = {

        "report_id": report_id,

        "report_schema_version": "1.1",

        "regulatory_metadata": regulatory_metadata,

        "review_metadata": review_metadata,

        "assessment": assessment.model_dump(
            mode="json"
        )
    }

    # STEP 7: Save approved reports

    markdown_path.write_text(
        markdown_report,
        encoding="utf-8"
    )

    json_path.write_text(
        json.dumps(
            json_report,
            indent=4,
            ensure_ascii=False
        ),
        encoding="utf-8"
    )

    return {

        "markdown": markdown_path,

        "json": json_path
    }
