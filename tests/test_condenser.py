import json
from types import SimpleNamespace
from unittest.mock import MagicMock

from app.services.rag.condenser import QueryCondenser


def _make_condenser(response_payload):
    condenser = QueryCondenser()
    client = MagicMock()
    client.chat.completions.create.return_value = SimpleNamespace(
        choices=[SimpleNamespace(message=SimpleNamespace(content=json.dumps(response_payload)))]
    )
    condenser.client = client
    return condenser


def test_analyze_detailed_extracts_mixed_intent_off_topic_parts():
    condenser = _make_condenser(
        {
            "intent": "TECHNICAL",
            "standalone_query": "What is multi-head attention?",
            "off_topic_parts": ["who is Oliver Twist?"],
        }
    )

    intent, standalone, off_topic = condenser.analyze_detailed(
        query="who is Oliver Twist? what is multi-head attention?",
        history=[],
        course_code="ML",
    )

    assert intent == "TECHNICAL"
    assert standalone == "What is multi-head attention?"
    assert off_topic == ["who is Oliver Twist?"]


def test_analyze_stays_backwards_compatible():
    condenser = _make_condenser(
        {
            "intent": "TECHNICAL",
            "standalone_query": "What is multi-head attention?",
            "off_topic_parts": ["who is Oliver Twist?"],
        }
    )

    intent, standalone = condenser.analyze(
        query="who is Oliver Twist? what is multi-head attention?",
        history=[],
        course_code="ML",
    )

    assert intent == "TECHNICAL"
    assert standalone == "What is multi-head attention?"


def test_conversational_returns_empty_off_topic_parts():
    condenser = QueryCondenser()
    intent, standalone, off_topic = condenser.analyze_detailed(
        query="thanks",
        history=[],
        course_code="ML",
    )

    assert intent == "CONVERSATIONAL"
    assert standalone == "thanks"
    assert off_topic == []


def test_conversation_history_intent_is_supported():
    condenser = _make_condenser(
        {
            "intent": "CONVERSATION_HISTORY",
            "standalone_query": "What was the very first question asked?",
            "off_topic_parts": [],
        }
    )

    intent, standalone, off_topic = condenser.analyze_detailed(
        query="what was the very first question asked ?",
        history=[{"role": "user", "content": "food additives"}],
        course_code="FOODREG",
    )

    assert intent == "CONVERSATION_HISTORY"
    assert standalone == "What was the very first question asked?"
    assert off_topic == []
