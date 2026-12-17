
import json

from uuid import uuid4

from src.reporting import (
    save_approved_reports,
    generate_markdown_report
)

from src.agent import assess_ai_system

from src.review import (
    submit_for_review,
    resume_review
)

from src.schemas import RiskAssessment

from src.config import (
    REGULATORY_VERSION,
    REPORTS_DIR
)


def main():

    assessment_thread = str(uuid4())
    review_thread = str(uuid4())

    system_description = """
    An AI-powered recruitment system screens CVs,
    ranks applicants and automatically rejects
    candidates below a specified threshold.

    The organisation purchased the system from
    an external vendor.
    """

    # STEP 1: Generate assessment

    response = assess_ai_system(
        system_description,
        thread_id=assessment_thread
    )

    assessment = response["structured_response"]

    regulatory_metadata = response[
        "regulatory_metadata"
    ]

    assessment_generated_at = response[
        "assessment_generated_at"
    ]

    print("\n--- DRAFT ASSESSMENT ---\n")

    print(assessment.model_dump_json(indent=4))

    # STEP 2: Validate regulatory metadata

    print("\n--- REGULATORY METADATA ---\n")

    print(json.dumps(
        regulatory_metadata,
        indent=4
    ))

    assert (
        regulatory_metadata["version"]
        == REGULATORY_VERSION
    )

    assert len(
        regulatory_metadata["document_sha256"]
    ) == 64

    assert regulatory_metadata["pdf_pages"] == 151

    assert assessment_generated_at

    print("Regulatory metadata validation: PASSED")

    # STEP 3: Verify draft report status

    draft_markdown = generate_markdown_report(
        assessment=assessment,
        regulatory_metadata=regulatory_metadata
    )

    assert (
        "Draft — human approval not confirmed"
        in draft_markdown
    )

    print("Draft status validation: PASSED")

    # STEP 4: Submit assessment for human review

    review_response = submit_for_review(
        assessment,
        thread_id=review_thread
    )

    if not review_response.get("__interrupt__"):

        raise RuntimeError(
            "Human review was not triggered."
        )

    interrupt = review_response["__interrupt__"][0]

    print("\n--- HUMAN REVIEW REQUIRED ---\n")

    print(interrupt.value)

    requests = interrupt.value["action_requests"]

    if len(requests) != 1:

        raise RuntimeError(
            "Expected exactly one review request."
        )

    action = requests[0]

    assert action["name"] == "finalize_assessment"

    proposed_assessment = (
        RiskAssessment.model_validate_json(
            action["args"]["assessment_json"]
        )
    )

    # Ensure the review agent has not altered
    # the original assessment.

    assert proposed_assessment == assessment, (
        "The proposed assessment differs from "
        "the original draft."
    )

    print("Assessment preservation: PASSED")

    # STEP 5: Prevent premature report export

    existing_reports = set(
        REPORTS_DIR.glob("assessment_*")
    )

    try:

        save_approved_reports(
            response=review_response,
            decision={"type": "approve"},
            reviewed_assessment=proposed_assessment,
            regulatory_metadata=regulatory_metadata,
            assessment_generated_at=assessment_generated_at
        )

    except PermissionError:

        print(
            "Premature export prevention: PASSED"
        )

    else:

        raise AssertionError(
            "Report export succeeded before "
            "human approval."
        )

    assert set(
        REPORTS_DIR.glob("assessment_*")
    ) == existing_reports

    # STEP 6: Obtain human decision

    print(
        "\n--- ASSESSMENT PROPOSED "
        "FOR FINALIZATION ---\n"
    )

    print(
        proposed_assessment.model_dump_json(
            indent=4
        )
    )

    choice = input(
        "\nApprove or reject? (a/r): "
    ).strip().lower()

    if choice == "a":

        decision = {
            "type": "approve"
        }

    elif choice == "r":

        reason = input(
            "Reason for rejection: "
        )

        decision = {
            "type": "reject",
            "message": reason
        }

    else:

        print(
            "Invalid decision. Review remains pending."
        )

        return

    # STEP 7: Resume review workflow

    final_response = resume_review(
        review_thread,
        decision
    )

    print("\n--- REVIEW RESULT ---\n")

    if final_response.get("__interrupt__"):

        raise RuntimeError(
            "Further human review is required."
        )

    print(
        final_response["messages"][-1].content
    )

    print("\nReview thread:", review_thread)

    # STEP 8: Validate approved report export

    if choice == "a":

        report_paths = save_approved_reports(

            response=final_response,

            decision=decision,

            reviewed_assessment=proposed_assessment,

            regulatory_metadata=regulatory_metadata,

            assessment_generated_at=assessment_generated_at
        )

        print("\n--- REPORTS GENERATED ---\n")

        print(
            "Markdown:",
            report_paths["markdown"]
        )

        print(
            "JSON:",
            report_paths["json"]
        )

        # Validate output files

        assert report_paths["markdown"].exists()

        assert report_paths["json"].exists()

        print("Report file creation: PASSED")

        # STEP 9: Validate JSON report

        json_report = json.loads(
            report_paths["json"].read_text(
                encoding="utf-8"
            )
        )

        assert (
            json_report["report_schema_version"]
            == "1.1"
        )

        assert (
            json_report["regulatory_metadata"]
            == regulatory_metadata
        )

        assert (
            json_report["review_metadata"]["status"]
            == "Human-approved"
        )

        assert (
            json_report["review_metadata"]["decision"]
            == "approve"
        )

        assert (
            json_report["review_metadata"][
                "assessment_generated_at"
            ]
            == assessment_generated_at
        )

        exported_assessment = (
            RiskAssessment.model_validate(
                json_report["assessment"]
            )
        )

        assert (
            exported_assessment
            == proposed_assessment
        )

        print("JSON report validation: PASSED")

        # STEP 10: Validate Markdown report

        markdown_report = (
            report_paths["markdown"].read_text(
                encoding="utf-8"
            )
        )

        assert (
            "Human-approved"
            in markdown_report
        )

        assert (
            regulatory_metadata["version"]
            in markdown_report
        )

        assert (
            regulatory_metadata["document_sha256"]
            in markdown_report
        )

        assert (
            regulatory_metadata["document_name"]
            in markdown_report
        )

        assert (
            assessment_generated_at
            in markdown_report
        )

        assert (
            "Regulatory Source and Traceability"
            in markdown_report
        )

        print("Markdown report validation: PASSED")

        print(
            "Regulatory source preservation: PASSED"
        )

        print(
            "\n--- APPROVAL WORKFLOW PASSED ---"
        )

    # STEP 11: Validate rejected report prevention

    else:

        try:

            save_approved_reports(

                response=final_response,

                decision=decision,

                reviewed_assessment=proposed_assessment,

                regulatory_metadata=regulatory_metadata,

                assessment_generated_at=assessment_generated_at
            )

        except PermissionError:

            print(
                "Rejected report export prevention: "
                "PASSED"
            )

        else:

            raise AssertionError(
                "A rejected assessment was exported."
            )

        assert set(
            REPORTS_DIR.glob("assessment_*")
        ) == existing_reports

        print(
            "Assessment rejected. No report generated."
        )

        print(
            "\n--- REJECTION WORKFLOW PASSED ---"
        )


if __name__ == "__main__":

    main()
