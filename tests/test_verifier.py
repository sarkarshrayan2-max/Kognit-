import json
from types import SimpleNamespace
from unittest.mock import MagicMock

from app.services.rag.verifier import AnswerVerifier


def _make_verifier(response_payload=None, error=None):
    verifier = AnswerVerifier()
    client = MagicMock()
    if error is not None:
        client.chat.completions.create.side_effect = error
    else:
        content = json.dumps(response_payload)
        client.chat.completions.create.return_value = SimpleNamespace(
            choices=[SimpleNamespace(message=SimpleNamespace(content=content))]
        )
    verifier.client = client
    return verifier


def test_verifier_returns_verified_payload():
    verifier = _make_verifier(
        {
            "supported": False,
            "unsupported_claims": ["States an unverified latency number."],
            "missing_parts": ["Did not compare with hash indexing."],
            "has_contradiction": False,
            "confidence": "high",
        }
    )

    result = verifier.verify(
        question="Compare B-tree and hash indexing.",
        answer="B-tree indexing takes 2ms.",
        evidence_chunks=[
            {
                "text": "B-tree indexing maintains sorted keys for range queries.",
                "metadata": {"source": "dbms.pdf", "page": 3},
            }
        ],
    )

    assert result["status"] == "verified"
    assert result["supported"] is False
    assert result["unsupported_claims"] == ["States an unverified latency number."]
    assert result["missing_parts"] == ["Did not compare with hash indexing."]
    assert result["has_contradiction"] is False
    assert result["confidence"] == "high"


def test_verifier_skips_when_inputs_missing():
    verifier = _make_verifier({})
    assert verifier.verify("", "ans", [{"text": "ctx"}])["status"] == "skipped"
    assert verifier.verify("q", "", [{"text": "ctx"}])["status"] == "skipped"
    assert verifier.verify("q", "ans", [])["status"] == "skipped"


def test_verifier_handles_missing_client_and_errors():
    verifier = AnswerVerifier()
    verifier.client = None
    assert verifier.verify("q", "ans", [{"text": "ctx"}])["status"] == "unavailable"

    failing = _make_verifier(error=RuntimeError("boom"))
    result = failing.verify("q", "ans", [{"text": "ctx"}])
    assert result["status"] == "error"
    assert result["supported"] is None
