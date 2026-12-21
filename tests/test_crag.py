from unittest.mock import MagicMock

from app.services.rag.crag import CRAGEvaluator


def _make_evaluator():
    evaluator = CRAGEvaluator()
    evaluator.client = None
    evaluator.web_searcher = MagicMock()
    evaluator.web_searcher.search.return_value = []
    return evaluator


def test_score_reads_metadata_rerank_score():
    chunk = {
        "score": 0.032787,
        "text": "Relational calculus is a non-procedural query language.",
        "metadata": {
            "source": "Module3_Lecture12.pdf",
            "page": 2,
            "rerank_score": 0.9514,
        },
    }

    assert CRAGEvaluator._score(chunk) == 0.9514


def test_score_prefers_top_level_rerank_score():
    chunk = {
        "score": 0.03,
        "rerank_score": 0.88,
        "metadata": {"rerank_score": 0.42},
    }

    assert CRAGEvaluator._score(chunk) == 0.88


def test_score_falls_back_to_top_level_score():
    chunk = {
        "score": 0.71,
        "metadata": {"source": "test.pdf", "page": 1},
    }

    assert CRAGEvaluator._score(chunk) == 0.71


def test_evaluate_and_route_returns_correct_with_metadata_rerank_score():
    evaluator = _make_evaluator()
    evaluator._classify_scope = MagicMock(return_value="OUT_OF_SCOPE")

    chunks = [
        {
            "score": 0.032787,
            "text": "Relational calculus is a non-procedural query language in DBMS.",
            "metadata": {
                "source": "Module3_Lecture12.pdf",
                "page": 2,
                "rerank_score": 0.9514,
            },
        }
    ]

    decision, context = evaluator.evaluate_and_route(
        query="What is relational calculus in DBMS?",
        local_chunks=chunks,
        course_code="DBMS",
    )

    assert decision == "CORRECT"
    assert len(context) == 1
    assert context[0]["metadata"]["source_type"] == "course"
    evaluator._classify_scope.assert_not_called()
    evaluator.web_searcher.search.assert_not_called()


def test_evaluate_and_route_does_not_mark_low_metadata_rerank_score_correct():
    evaluator = _make_evaluator()
    evaluator._classify_scope = MagicMock(return_value="IN_SCOPE")

    chunks = [
        {
            "score": 0.032787,
            "text": "Relational calculus is a non-procedural query language in DBMS.",
            "metadata": {
                "source": "Module3_Lecture12.pdf",
                "page": 2,
                "rerank_score": 0.05,
            },
        }
    ]

    decision, _ = evaluator.evaluate_and_route(
        query="What is relational calculus in DBMS?",
        local_chunks=chunks,
        course_code="DBMS",
    )

    assert decision != "CORRECT"
    evaluator._classify_scope.assert_called_once()


def test_keywords_normalize_possessives_and_plurals():
    assert "booth" in CRAGEvaluator._keywords("what is booths algorithm")
    assert "booth" in CRAGEvaluator._keywords("Booth\u2019s Algorithm")
    assert "booth" in CRAGEvaluator._keywords("Booth's Algorithm")
    assert "booth" in CRAGEvaluator._keywords("Booth Multiplier")
    assert "algorithm" in CRAGEvaluator._keywords("sorting algorithms")
    # Preserve common non-plural 's' endings
    assert "dbms" in CRAGEvaluator._keywords("dbms query")
    assert "calculus" in CRAGEvaluator._keywords("relational calculus")
    assert "class" in CRAGEvaluator._keywords("class hierarchy")


def test_evaluate_and_route_returns_course_and_web_when_both_used():
    evaluator = _make_evaluator()
    evaluator._classify_scope = MagicMock(return_value="IN_SCOPE")
    evaluator.web_searcher.search.return_value = [
        {
            "score": 0.0,
            "text": "External supplement on Booth's algorithm.",
            "metadata": {
                "source": "GeeksforGeeks",
                "url": "https://www.geeksforgeeks.org/booth/",
                "source_type": "web",
            },
        }
    ]

    # Score clears low_threshold (0.20) but below high_threshold (0.65)
    local_chunks = [
        {
            "score": 0.03,
            "text": "Booth multiplier uses registers A and Q.",
            "metadata": {"source": "coa.pdf", "page": 26, "rerank_score": 0.35},
        }
    ]

    decision, context = evaluator.evaluate_and_route(
        query="Explain Booth's algorithm",
        local_chunks=local_chunks,
        course_code="COA",
    )

    assert decision == "COURSE_AND_WEB"
    source_types = {c["metadata"]["source_type"] for c in context}
    assert source_types == {"course", "web"}


def test_evaluate_and_route_returns_web_fallback_for_web_only():
    evaluator = _make_evaluator()
    evaluator._classify_scope = MagicMock(return_value="IN_SCOPE")
    evaluator.web_searcher.search.return_value = [
        {
            "score": 0.0,
            "text": "External explanation.",
            "metadata": {
                "source": "GeeksforGeeks",
                "url": "https://www.geeksforgeeks.org/topic/",
                "source_type": "web",
            },
        }
    ]

    # Score below low_threshold (0.20) -> web-only fallback
    local_chunks = [
        {
            "score": 0.01,
            "text": "Unrelated chunk.",
            "metadata": {"source": "coa.pdf", "page": 1, "rerank_score": 0.05},
        }
    ]

    decision, context = evaluator.evaluate_and_route(
        query="Explain topic",
        local_chunks=local_chunks,
        course_code="COA",
    )

    assert decision == "WEB_FALLBACK"
    assert all(c["metadata"]["source_type"] == "web" for c in context)
