"""Comprehensive Redis + PostgreSQL integration test script for KOGNIT.

Tests live Redis connectivity, SessionManager roundtrips/TTL/isolation/trimming,
PostgreSQL schema & CRUD/JSONB persistence/cascade deletes, and graceful Redis
failure recovery. Automatically cleans up all temporary rows and Redis keys.

Usage:
    docker exec kognit-backend uv run --no-sync python -u -m tests.test_db_integration
"""

import sys
import time
import uuid
from typing import List, Tuple
from unittest.mock import MagicMock

import redis.exceptions
from sqlalchemy import inspect, select, text

from app.core.database import SessionLocal, engine
from app.models.chat import Conversation, Message
from app.models.course import Course
from app.models.user import User
from app.services.chat.persistence import chat_persistence
from app.services.session.manager import SessionManager


RESULTS: List[Tuple[str, bool, str]] = []


def record(name: str, ok: bool, detail: str = "") -> None:
    RESULTS.append((name, ok, detail))
    status = "PASS" if ok else "FAIL"
    suffix = f" — {detail}" if detail else ""
    print(f"[{status}] {name}{suffix}", flush=True)


def run() -> int:
    ts = int(time.time())
    test_user_id = uuid.uuid4()
    test_email = f"dbint_{ts}_{test_user_id.hex}@example.com"
    sess_a = f"dbint_a_{ts}"
    sess_b = f"dbint_b_{ts}"
    other_user_id = uuid.uuid4()

    sm = SessionManager(max_history_messages=4, ttl_seconds=120)

    print("=" * 72)
    print("  KOGNIT REDIS + POSTGRESQL INTEGRATION TEST")
    print("=" * 72, flush=True)

    # ------------------------------------------------------------------
    # 1. REDIS LIVE TESTS
    # ------------------------------------------------------------------
    try:
        pong = sm.redis.ping()
        record("Redis PING responds True", pong is True, f"pong={pong}")

        sm.add_message(test_user_id, sess_a, "user", "What is normalization?", "DBMS")
        sm.add_message(test_user_id, sess_a, "assistant", "Normalization reduces redundancy.", "DBMS")
        sm.add_message(test_user_id, sess_a, "user", "What is cache memory?", "COA")

        dbms_ctx = sm.get_context(test_user_id, sess_a, "DBMS")
        coa_ctx = sm.get_context(test_user_id, sess_a, "COA")
        record(
            "Redis add_message + get_context filters by course",
            len(dbms_ctx) == 2 and len(coa_ctx) == 1,
            f"dbms={len(dbms_ctx)} coa={len(coa_ctx)}",
        )

        # Trimming check (max_history_messages=4)
        sm.add_message(test_user_id, sess_a, "user", "Extra 1", "DBMS")
        sm.add_message(test_user_id, sess_a, "user", "Extra 2", "DBMS")
        raw_len = sm.redis.llen(sm._session_key(test_user_id, sess_a))
        record("Redis ltrim enforces max_history_messages=4", raw_len == 4, f"llen={raw_len}")

        # TTL check
        sess_ttl = sm.redis.ttl(sm._session_key(test_user_id, sess_a))
        record("Redis session key has positive TTL", sess_ttl > 0, f"ttl={sess_ttl}s")

        # State roundtrip + unicode
        state_payload = {
            "crag_decision": "CORRECT",
            "query": "Explain X → Y",
            "grounding": {"support_ratio": 1.0, "supported_sentences": 3, "total_sentences": 3},
        }
        sm.set_state(test_user_id, sess_a, state_payload)
        loaded_state = sm.get_state(test_user_id, sess_a)
        state_ttl = sm.redis.ttl(sm._state_key(test_user_id, sess_a))
        record(
            "Redis set_state + get_state roundtrip (unicode + nested dict)",
            loaded_state == state_payload and state_ttl > 0,
            f"ttl={state_ttl}s",
        )

        # Isolation check
        other_ctx = sm.get_context(other_user_id, sess_a, "DBMS")
        empty_ctx = sm.get_context(test_user_id, sess_b, "DBMS")
        record(
            "Redis isolates sessions by user_id and session_id",
            other_ctx == [] and empty_ctx == [],
            f"other={len(other_ctx)} other_sess={len(empty_ctx)}",
        )

        # Clear session check
        sm.clear_session(test_user_id, sess_a)
        after_ctx = sm.get_context(test_user_id, sess_a, "DBMS")
        after_state = sm.get_state(test_user_id, sess_a)
        record(
            "Redis clear_session removes messages and state",
            after_ctx == [] and after_state is None,
        )

        # Failure recovery check (simulated ConnectionError)
        broken = SessionManager()
        broken.redis = MagicMock()
        err = redis.exceptions.ConnectionError("Simulated outage")
        broken.redis.rpush.side_effect = err
        broken.redis.lrange.side_effect = err
        broken.redis.setex.side_effect = err
        broken.redis.get.side_effect = err
        broken.redis.delete.side_effect = err
        broken.add_message(test_user_id, sess_a, "user", "hi", "DBMS")
        broken.set_state(test_user_id, sess_a, {"a": 1})
        broken.clear_session(test_user_id, sess_a)
        record(
            "Redis failures degrade gracefully without raising",
            broken.get_context(test_user_id, sess_a, "DBMS") == []
            and broken.get_state(test_user_id, sess_a) is None,
        )
    finally:
        sm.clear_session(test_user_id, sess_a)
        sm.clear_session(test_user_id, sess_b)

    # ------------------------------------------------------------------
    # 2. POSTGRESQL LIVE TESTS
    # ------------------------------------------------------------------
    db = SessionLocal()
    try:
        ping_val = db.execute(text("SELECT 1")).scalar()
        record("PostgreSQL SELECT 1 connectivity", ping_val == 1, f"result={ping_val}")

        inspector = inspect(engine)
        tables = set(inspector.get_table_names())
        expected_tables = {
            "users",
            "courses",
            "documents",
            "conversations",
            "messages",
            "long_term_memories",
        }
        missing = expected_tables - tables
        record(
            "PostgreSQL contains all expected tables",
            len(missing) == 0,
            f"missing={sorted(missing)}" if missing else f"tables={len(expected_tables)}",
        )

        user_cols = {c["name"] for c in inspector.get_columns("users")}
        record("PostgreSQL users.role column exists", "role" in user_cols)

        # Create temp user
        user = User(id=test_user_id, email=test_email, name="DB Integration", role="student")
        db.add(user)
        db.commit()
        db.refresh(user)

        fetched_user = db.get(User, test_user_id)
        record(
            "PostgreSQL User create + read",
            fetched_user is not None and fetched_user.email == test_email and fetched_user.role == "student",
        )

        course = db.scalar(select(Course).order_by(Course.id).limit(1))
        record("PostgreSQL has at least one course row", course is not None, f"code={course.code if course else None}")

        if course is not None:
            conv = Conversation(
                user_id=test_user_id,
                course_id=course.id,
                session_id=sess_a,
                title="DB Integration Test",
            )
            db.add(conv)
            db.commit()
            db.refresh(conv)

            meta = {
                "crag_decision": "CORRECT",
                "citations": [{"source": "test.pdf", "page": 1, "metadata_valid": True}],
                "grounding": {"support_ratio": 1.0, "supported_sentences": 2, "total_sentences": 2},
                "verification": {"status": "verified", "supported": True},
            }
            chat_persistence.save_message(db=db, conversation_id=conv.id, role="user", content="Q1")
            chat_persistence.save_message(db=db, conversation_id=conv.id, role="assistant", content="A1", metadata=meta)

            msgs = chat_persistence.get_messages(db=db, conversation_id=conv.id, limit=10)
            record(
                "PostgreSQL Conversation + JSONB Message persistence",
                len(msgs) == 2
                and msgs[0].content == "Q1"
                and msgs[1].message_metadata == meta,
                f"msgs={len(msgs)}",
            )

            # Cascade delete test
            conv_id = conv.id
            db.delete(conv)
            db.commit()
            remaining = db.scalars(select(Message).where(Message.conversation_id == conv_id)).all()
            record("PostgreSQL deleting Conversation cascades Messages", len(remaining) == 0)
    finally:
        try:
            db.rollback()
            leftover = db.get(User, test_user_id)
            if leftover is not None:
                db.delete(leftover)
                db.commit()
        finally:
            db.close()

    passed = sum(1 for _, ok, _ in RESULTS if ok)
    failed = sum(1 for _, ok, _ in RESULTS if not ok)
    print("\n" + "=" * 72)
    print(f"  DB INTEGRATION SUMMARY: {passed} PASSED, {failed} FAILED (total {len(RESULTS)})")
    print("=" * 72, flush=True)
    return 0 if failed == 0 else 1


if __name__ == "__main__":
    sys.exit(run())
