from app.services.rag.citations import (
    build_validated_citations,
    estimate_grounding,
)


def test_valid_course_citation():
    chunks = [
        {
            "score": 0.0328,
            "text": "Normalization reduces data redundancy in relational tables.",
            "metadata": {
                "source": "dbms.pdf",
                "page": 4,
                "document_id": "doc123",
                "source_type": "course",
                "rerank_score": 0.9412,
            },
        }
    ]

    citations = build_validated_citations(chunks)

    assert len(citations) == 1
    c = citations[0]
    assert c["metadata_valid"] is True
    assert c["validation_issues"] == []
    assert c["page"] == 4
    assert c["score"] == 0.9412
    assert c["url"] == "/documents/files/doc123#page=4"


def test_invalid_course_citation_flags_issues():
    chunks = [
        {
            "score": 0.5,
            "text": "Some passage with missing metadata.",
            "metadata": {
                "source": "unknown.pdf",
                "page": "?",
                "source_type": "course",
            },
        }
    ]

    citations = build_validated_citations(chunks)

    assert len(citations) == 1
    c = citations[0]
    assert c["metadata_valid"] is False
    assert "missing_or_invalid_page" in c["validation_issues"]
    assert "missing_document_id" in c["validation_issues"]
    assert c["page"] is None
    assert c["url"] == ""


def test_web_citation_url_validation():
    chunks = [
        {
            "score": 0.0,
            "text": "Valid web excerpt.",
            "metadata": {
                "source": "GeeksforGeeks",
                "url": "https://www.geeksforgeeks.org/dbms/",
                "source_type": "web",
            },
        },
        {
            "score": 0.0,
            "text": "Broken web excerpt.",
            "metadata": {
                "source": "Bad Source",
                "url": "not-a-url",
                "source_type": "web",
            },
        },
    ]

    citations = build_validated_citations(chunks)
    assert citations[0]["metadata_valid"] is True
    assert citations[0]["page"] == "Web"
    assert citations[1]["metadata_valid"] is False
    assert "missing_or_invalid_url" in citations[1]["validation_issues"]


def test_empty_text_chunk_is_excluded_from_citations():
    assert build_validated_citations([{"score": 0.8, "text": "   ", "metadata": {}}]) == []


def test_estimate_grounding_distinguishes_supported_and_unsupported():
    context = [
        {"text": "Paging divides logical memory into fixed-size blocks called pages."}
    ]

    supported = estimate_grounding(
        "Paging divides logical memory into fixed-size blocks called pages.",
        context,
    )
    unsupported = estimate_grounding(
        "Quantum entanglement enables instantaneous cryptographic key distribution across satellites.",
        context,
    )

    assert supported["support_ratio"] == 1.0
    assert unsupported["support_ratio"] == 0.0
