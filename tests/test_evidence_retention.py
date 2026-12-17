
from src.verification import merge_evidence_indexes


def test_preserve_previous_evidence():

    initial = {
        "ARTICLE 5": {51: "Prohibited practices"},
        "ARTICLE 6": {53: "High-risk classification"}
    }

    incoming = {
        "ARTICLE 16": {62: "Provider obligations"}
    }

    merged = merge_evidence_indexes(
        initial,
        incoming
    )

    assert "ARTICLE 5" in merged
    assert "ARTICLE 6" in merged
    assert "ARTICLE 16" in merged

    assert len(merged) == 3


def test_merge_additional_pages():

    initial = {
        "ARTICLE 26": {67: "Deployer obligations"}
    }

    incoming = {
        "ARTICLE 26": {68: "Additional obligations"}
    }

    merged = merge_evidence_indexes(
        initial,
        incoming
    )

    assert sorted(merged["ARTICLE 26"]) == [67, 68]


def test_original_evidence_unchanged():

    initial = {
        "ARTICLE 26": {67: "Original evidence"}
    }

    incoming = {
        "ARTICLE 26": {68: "Additional evidence"}
    }

    merge_evidence_indexes(initial, incoming)

    assert sorted(initial["ARTICLE 26"]) == [67]


def test_empty_incoming_evidence():

    initial = {
        "ARTICLE 5": {51: "Prohibited practices"}
    }

    merged = merge_evidence_indexes(initial, {})

    assert merged == initial
