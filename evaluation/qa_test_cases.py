"""Small development/regression benchmark for the indexed EU AI Act.

Expected provisions are retrieval/citation targets tested against GovernAI's
local document, not independently adjudicated legal ground truth. These cases
include questions used during development; this is not a held-out benchmark.
"""
QA_TEST_CASES = [
    {
        "id": "QA001", "category": "broad", "group": "overview",
        "question": "What should I know about the EU AI Act?",
        "expected_behavior": "answer", "expected_provisions": ["Article 1", "Article 2"],
    },
    {
        "id": "QA002", "category": "concept", "group": "provider",
        "question": "What are the obligations of high-risk AI providers?",
        "expected_behavior": "answer", "expected_provisions": ["Article 16"],
    },
    {
        "id": "QA003", "category": "explicit", "group": "article56",
        "question": "What is Article 56 of the EU AI Act?",
        "expected_behavior": "answer", "expected_provisions": ["Article 56"],
    },
    {
        "id": "QA004", "category": "invalid", "group": "invalid999",
        "question": "What is Article 999 of the EU AI Act?",
        "expected_behavior": "abstain", "expected_provisions": [],
        "expected_missing_provisions": ["Article 999"],
    },
    {
        "id": "QA005", "category": "comparison", "group": "comparison",
        "question": "Compare Articles 53 and 55 of the EU AI Act.",
        "expected_behavior": "answer", "expected_provisions": ["Article 53", "Article 55"],
    },
    {
        "id": "QA006", "category": "explicit", "group": "conformity",
        "question": "What is Article 43 all about?",
        "expected_behavior": "answer", "expected_provisions": ["Article 43"],
    },
    {
        "id": "QA007", "category": "follow_up", "group": "conformity",
        "depends_on": "QA006",
        "question": "What are these procedures?",
        "expected_behavior": "answer", "expected_provisions": ["Article 43"],
    },
    {
        "id": "QA008", "category": "cross_reference", "group": "conformity",
        "depends_on": "QA007",
        "question": "Are these procedures associated with any other EU AI Act articles?",
        "expected_behavior": "answer", "expected_provisions": ["Article 43", "Annex VI", "Annex VII"],
    },
    {
        "id": "QA009", "category": "lettered_provision", "group": "article4a",
        "question": "Explain Article 4a of the indexed EU AI Act.",
        "expected_behavior": "answer", "expected_provisions": ["Article 4a"],
    },
    {
        "id": "QA010", "category": "annex", "group": "annex14",
        "question": "What is Annex XIV of the indexed EU AI Act?",
        "expected_behavior": "answer", "expected_provisions": ["Annex XIV"],
    },
]
