
import pytest

from src.verification import extract_cited_pages


@pytest.mark.parametrize(
    "citation, expected",
    [
        ("PDF page 5", [5]),

        ("PDF p. 5", [5]),

        (
            "PDF pages 13-17",
            [13, 14, 15, 16, 17]
        ),

        (
            "PDF pp. 59-60",
            [59, 60]
        ),

        (
            "PDF pp. 17, 19",
            [17, 19]
        ),

        (
            "PDF pages 17 and 19",
            [17, 19]
        ),

        (
            "PDF pp. 17-19, 131-134",
            [17, 18, 19, 131, 132, 133, 134]
        ),

        (
            "Article 6, PDF pp. 17-19; "
            "Annex III, PDF pp. 131-134",
            [17, 18, 19, 131, 132, 133, 134]
        ),

        (
            "Article 50(1), PDF p. 59",
            [59]
        ),

        ("PDF pp. 150-155", []),

        ("PDF pp. 60-59", []),

        ("PDF page 0", []),

        ("Article 50(1)", []),

        ("", []),

        (
            "PDF pages 13–15",
            [13, 14, 15]
        ),

        (
            "PDF pages 13—15",
            [13, 14, 15]
        ),

        (
            "PDF p. 5; PDF page 5",
            [5]
        ),

        (
            "PDF pp. 13-15 and 17",
            [13, 14, 15, 17]
        )
    ]
)
def test_extended_page_extraction(
    citation,
    expected
):

    assert extract_cited_pages(
        citation
    ) == expected
