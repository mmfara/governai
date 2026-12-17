
from src.verification import extract_cited_pages


def test_single_page():

    assert extract_cited_pages(
        "PDF page 62"
    ) == [62]


def test_page_range():

    assert extract_cited_pages(
        "Pages 51-53"
    ) == [51, 52, 53]


def test_en_dash():

    assert extract_cited_pages(
        "PDF pages 67–69"
    ) == [67, 68, 69]


def test_multiple_references():

    assert extract_cited_pages(
        "Page 53 and page 127"
    ) == [53, 127]


def test_missing_page():

    assert extract_cited_pages(
        "Article 26 of the EU AI Act"
    ) == []


def test_invalid_range():

    assert extract_cited_pages(
        "Pages 69-67"
    ) == []
