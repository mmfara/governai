"""Offline regression tests for supplemental QA evidence retrieval."""
import unittest
from types import SimpleNamespace
from unittest.mock import patch

from src import regulatory_qa as qa


def document(label=None, page=1, text="Evidence", method=None):
    metadata = {"page": page, "document_name": "EU_AI_Act_Updated.pdf"}
    if label is not None:
        metadata["provision"] = label
    if method:
        metadata["retrieval_method"] = method
    return SimpleNamespace(metadata=metadata, page_content=text)


def response(provisions, documents=(), requested=()):
    return {
        "structured_response": SimpleNamespace(
            regulatory_references=[
                SimpleNamespace(provision=p) for p in provisions
            ]
        ),
        "retrieved_documents": list(documents),
        "requested_provisions": list(requested),
    }


class EvidenceExpansionTests(unittest.TestCase):

    def test_broad_question_recovers_citations(self):
        semantic = document(page=1)
        art1 = document("ARTICLE 1", 1, method="targeted")
        art2 = document("ARTICLE 2", 3, method="targeted")
        data = response(["Article 1 (Subject matter)", "Article 1(2)", "Article 2"], [semantic])
        with patch.object(qa, "retrieve_regulations", return_value=[art1, art1, art2, semantic]) as retrieve:
            extra = qa.expand_cited_evidence(data, "initial_answer")
        self.assertEqual(len(extra), 2)
        self.assertEqual(retrieve.call_args.args[0], "Article 1 ; Article 2")
        self.assertEqual(qa.targeted_provisions(data["retrieved_documents"]), {"ARTICLE 1", "ARTICLE 2"})
        self.assertEqual(data["requested_provisions"], [])
        self.assertIs(data["retrieved_documents"][0], semantic)

    def test_explicit_provision_already_retrieved(self):
        data = response(["Article 56"], [document("ARTICLE 56", method="targeted")], ["Article 56"])
        with patch.object(qa, "retrieve_regulations") as retrieve:
            self.assertEqual(qa.expand_cited_evidence(data, "initial_answer"), [])
            retrieve.assert_not_called()
        self.assertEqual(data["requested_provisions"], ["Article 56"])

    def test_missing_provision_not_fabricated_or_retried(self):
        data = response(["Article 999"])
        with patch.object(qa, "retrieve_regulations", return_value=[document("ARTICLE 1", method="targeted"), document()]) as retrieve:
            self.assertEqual(qa.expand_cited_evidence(data, "initial_answer"), [])
            self.assertEqual(qa.expand_cited_evidence(data, "correction_1"), [])
            retrieve.assert_called_once()
        self.assertEqual(data["retrieved_documents"], [])
        self.assertEqual(data["evidence_expansion_history"][0]["missing_provisions"], ["ARTICLE 999"])

    def test_new_correction_reference_preserves_prior_evidence(self):
        data = response(["Article 1"], [])
        initial = document("ARTICLE 1", method="targeted")
        new = document("ANNEX XIV", page=149, method="targeted")
        with patch.object(qa, "retrieve_regulations", side_effect=[[initial], [new]]) as retrieve:
            qa.expand_cited_evidence(data, "initial_answer")
            data["structured_response"].regulatory_references.append(SimpleNamespace(provision="Annex XIV"))
            qa.expand_cited_evidence(data, "correction_1")
            self.assertEqual(retrieve.call_args.args[0], "Annex XIV")
        self.assertEqual(qa.targeted_provisions(data["retrieved_documents"]), {"ARTICLE 1", "ANNEX XIV"})

    def test_supplemental_budget_is_shared(self):
        data = response(["Article " + str(i) for i in range(1, 13)])
        with patch.object(qa, "retrieve_regulations", return_value=[]) as retrieve:
            qa.expand_cited_evidence(data, "initial_answer")
            qa.expand_cited_evidence(data, "correction_1")
            retrieve.assert_called_once()
        self.assertEqual(len(data["evidence_expansion_history"][0]["attempted_provisions"]), qa.MAX_SUPPLEMENTAL_PROVISIONS)

    def test_empty_targeted_content_is_not_evidence(self):
        data = response(["Article 4a"])
        with patch.object(qa, "retrieve_regulations", return_value=[document("ARTICLE 4A", text=" ", method="targeted")]):
            qa.expand_cited_evidence(data, "initial_answer")
        self.assertEqual(qa.targeted_provisions(data["retrieved_documents"]), set())


if __name__ == "__main__":
    unittest.main(verbosity=2)
