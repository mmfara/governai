"""Offline regression tests using a temporary SQLite database."""
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from src import conversation_store as store
from src.schemas import RegulatoryAnswer, RiskAssessment


def assessment():
    return RiskAssessment(
        system_name="Recruitment",
        system_description="An AI system screens applications.",
        intended_purpose="Recruitment",
        risk_classification="Potentially high-risk",
        classification_reasoning="Example assessment for offline testing.",
        regulatory_references=[], identified_risks=[], regulatory_obligations=[],
        human_oversight_measures=[], missing_information=[], assessment_limitations=[],
        executive_summary="Example draft.",
    )


def answer():
    return RegulatoryAnswer(
        question="What is Article 56?",
        answer="Example answer",
        key_points=[], regulatory_references=[], limitations=[],
        evidence_sufficient=True,
    )


class ConversationStoreTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.db = Path(self.temp.name) / "history.db"
        patcher = patch.object(store, "MEMORY_DB_PATH", self.db)
        patcher.start()
        self.addCleanup(patcher.stop)

    def test_roundtrip_conversation_and_continuation(self):
        ws = store.fresh_workspace()
        ws["chat"] = [
            {"role": "user", "content": "What is Article 56?"},
            {"role": "assistant", "content": "Example answer", "qa": {
                "structured_response": answer(),
                "verification_status": "No detected verification issues",
                "regulatory_metadata": {"version": "2026-07-27"},
                "retrieved_documents": [object()],  # not persisted
            }},
        ]
        ws["qa_history"] = [{"role": "user", "content": "What is Article 56?"}]
        ws["assessment"] = assessment()
        ws["draft_details"] = {"assessment_sha256": "example"}
        ws["assessment_response"] = {
            "structured_response": ws["assessment"],
            "evidence_index": {"ARTICLE 6": {17: "example"}},
            "regulatory_metadata": {"version": "2026-07-27"},
            "confirmed_user_history": [{"role": "user", "content": "Recruitment system."}],
            "messages": [object()],  # not persisted
        }
        ws["status"] = "Draft"
        store.save_workspace(ws)
        restored = store.load_workspace(ws["conversation_id"])
        self.assertEqual(restored["thread_id"], ws["thread_id"])
        self.assertEqual(restored["qa_thread_id"], ws["qa_thread_id"])
        self.assertEqual(restored["assessment"], ws["assessment"])
        self.assertEqual(restored["chat"][1]["qa"]["structured_response"], answer())
        self.assertEqual(restored["qa_history"], ws["qa_history"])
        self.assertEqual(restored["assessment_response"]["evidence_index"]["ARTICLE 6"][17], "example")
        self.assertNotIn("messages", restored["assessment_response"])
        self.assertNotIn("retrieved_documents", restored["chat"][1]["qa"])
        restored["chat"].append({"role": "user", "content": "Follow-up"})
        store.save_workspace(restored)
        self.assertEqual(len(store.load_workspace(ws["conversation_id"])["chat"]), 3)

    def test_new_conversation_isolation(self):
        first, second = store.fresh_workspace(), store.fresh_workspace()
        first["chat"] = [{"role": "user", "content": "First conversation"}]
        second["chat"] = [{"role": "user", "content": "Second conversation"}]
        store.save_workspace(first)
        store.save_workspace(second)
        self.assertNotEqual(first["thread_id"], second["thread_id"])
        self.assertEqual(len(store.list_conversations()), 2)
        self.assertEqual(store.load_workspace(first["conversation_id"])["chat"], first["chat"])

    def test_stale_snapshot_cannot_overwrite(self):
        ws = store.fresh_workspace()
        store.save_workspace(ws)
        older = store.load_workspace(ws["conversation_id"])
        store.save_workspace(ws)
        with self.assertRaises(RuntimeError):
            store.save_workspace(older)

    def test_interrupted_message_not_replayed(self):
        ws = store.fresh_workspace()
        ws["chat"].append({"role": "user", "content": "Assess my system"})
        ws["job"] = {"kind": "message", "phase": "running", "message": "Assess my system"}
        store.save_workspace(ws)
        reopened = store.load_workspace(ws["conversation_id"])
        store.recover_workspace(reopened, reopening=True)
        self.assertIsNone(reopened["job"])
        self.assertIn("interrupted", reopened["chat"][-1]["content"])

    def test_pending_review_requires_restart(self):
        ws = store.fresh_workspace()
        ws["status"] = "Awaiting human approval"
        ws["assessment"] = ws["proposed_assessment"] = assessment()
        ws["review_thread"] = "old-review-thread"
        store.save_workspace(ws)
        reopened = store.load_workspace(ws["conversation_id"])
        store.recover_workspace(reopened, reopening=True)
        self.assertEqual(reopened["status"], "Review needs restart")
        self.assertIsNone(reopened["review_thread"])
        self.assertIsNone(reopened["proposed_assessment"])
        self.assertEqual(reopened["assessment"], assessment())

    def test_approval_is_never_replayed_after_restart(self):
        ws = store.fresh_workspace()
        ws["status"] = "Awaiting human approval"
        ws["job"] = {"kind": "finalize", "phase": "running", "decision": {"type": "approve"}, "acknowledged": True}
        store.save_workspace(ws)
        reopened = store.load_workspace(ws["conversation_id"])
        self.assertNotIn("decision", reopened["job"])
        self.assertNotIn("acknowledged", reopened["job"])
        store.recover_workspace(reopened, reopening=True)
        self.assertEqual(reopened["status"], "Review requires attention")
        self.assertIsNone(reopened["job"])
        self.assertIsNone(reopened["report_paths"])

    def test_approved_report_paths_restored(self):
        ws = store.fresh_workspace()
        ws["status"] = "Approved"
        ws["report_paths"] = {"markdown": Path("reports/example.md"), "json": Path("reports/example.json")}
        store.save_workspace(ws)
        reopened = store.load_workspace(ws["conversation_id"])
        store.recover_workspace(reopened, reopening=True)
        self.assertEqual(reopened["status"], "Approved")
        self.assertEqual(Path(reopened["report_paths"]["json"]), Path("reports/example.json"))


if __name__ == "__main__":
    unittest.main(verbosity=2)
