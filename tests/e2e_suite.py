"""Full end-to-end test suite for KOGNIT (Frontend, Auth/RBAC, Courses, Docs, Live RAG SSE, Sessions, Cleanup).

Runs against the live Docker Compose stack using only the Python standard library.
Cleans up its temporary test user and sessions automatically in a finally block.

Usage:
    docker exec kognit-backend uv run --no-sync python tests/e2e_suite.py
"""

import json
import os
import re
import sys
import time
import urllib.error
import urllib.parse
import urllib.request
from typing import Any, Dict, List, Optional, Tuple


API_BASE = os.getenv("E2E_API_BASE", "http://127.0.0.1:8000")
FRONTEND_BASE = os.getenv("E2E_FRONTEND_BASE", "http://kognit-frontend:80")

RESULTS: List[Tuple[str, bool, str]] = []


def record(name: str, ok: bool, detail: str = "") -> None:
    RESULTS.append((name, ok, detail))
    status = "PASS" if ok else "FAIL"
    suffix = f" — {detail}" if detail else ""
    print(f"[{status}] {name}{suffix}", flush=True)


def http_req(
    method: str,
    url: str,
    body: Optional[bytes] = None,
    headers: Optional[Dict[str, str]] = None,
    timeout: int = 30,
) -> Tuple[int, str, Dict[str, str]]:
    req = urllib.request.Request(url, data=body, method=method, headers=headers or {})
    try:
        with urllib.request.urlopen(req, timeout=timeout) as resp:
            return resp.status, resp.read().decode("utf-8", errors="replace"), dict(resp.headers)
    except urllib.error.HTTPError as err:
        return err.code, err.read().decode("utf-8", errors="replace"), dict(err.headers)


def json_req(
    method: str,
    path: str,
    payload: Optional[Dict[str, Any]] = None,
    token: Optional[str] = None,
    timeout: int = 30,
) -> Tuple[int, Any]:
    headers = {"Content-Type": "application/json"}
    if token:
        headers["Authorization"] = f"Bearer {token}"
    body = json.dumps(payload).encode("utf-8") if payload is not None else None
    code, text, _ = http_req(method, f"{API_BASE}{path}", body=body, headers=headers, timeout=timeout)
    try:
        return code, json.loads(text)
    except json.JSONDecodeError:
        return code, text


def stream_sse(
    payload: Dict[str, Any],
    token: str,
    timeout: int = 90,
) -> Tuple[int, str, List[Dict[str, Any]]]:
    req = urllib.request.Request(
        f"{API_BASE}/chat/stream",
        data=json.dumps(payload).encode("utf-8"),
        method="POST",
        headers={
            "Content-Type": "application/json",
            "Authorization": f"Bearer {token}",
        },
    )
    events: List[Dict[str, Any]] = []
    tokens: List[str] = []
    with urllib.request.urlopen(req, timeout=timeout) as resp:
        code = resp.status
        buffer = ""
        for raw_line in resp:
            line = raw_line.decode("utf-8", errors="replace")
            buffer += line
            if buffer.endswith("\n\n"):
                block = buffer.strip()
                buffer = ""
                if block.startswith("data:"):
                    try:
                        event = json.loads(block[5:].strip())
                        events.append(event)
                        if event.get("type") == "token":
                            tokens.append(event.get("content", ""))
                    except json.JSONDecodeError:
                        pass
    return code, "".join(tokens), events


def cleanup_test_user(email: str) -> None:
    try:
        from sqlalchemy import select
        from app.core.database import SessionLocal
        from app.models.user import User

        db = SessionLocal()
        try:
            user = db.scalar(select(User).where(User.email == email))
            if user is not None:
                db.delete(user)
                db.commit()
        finally:
            db.close()
    except Exception as exc:
        print(f"[WARN] Cleanup error for {email}: {exc}", flush=True)


def run() -> int:
    ts = int(time.time())
    test_email = f"e2e_{ts}@example.com"
    test_password = f"E2ePass!{ts}"
    session_dbms = f"e2e_dbms_{ts}"
    session_ml = f"e2e_ml_{ts}"
    token = ""

    print("=" * 72)
    print("  KOGNIT FULL END-TO-END TEST SUITE")
    print("=" * 72, flush=True)

    try:
        # 1. Frontend routes & assets
        code, html, _ = http_req("GET", f"{FRONTEND_BASE}/")
        record("Frontend GET / returns 200", code == 200, f"HTTP {code}")

        assets = re.findall(r'(?:src|href)="(/assets/[^"]+)"', html)
        record("Frontend HTML references built Vite assets", len(assets) >= 2, f"{len(assets)} assets")
        for asset in assets:
            ac, _, _ = http_req("GET", f"{FRONTEND_BASE}{asset}")
            record(f"Frontend asset {asset}", ac == 200, f"HTTP {ac}")

        code, _, _ = http_req("GET", f"{FRONTEND_BASE}/admin")
        record("Frontend GET /admin returns 200", code == 200, f"HTTP {code}")

        code, _, _ = http_req("GET", f"{FRONTEND_BASE}/admin.html")
        record("Frontend GET /admin.html returns 200", code == 200, f"HTTP {code}")

        # 2. Backend health
        code, health = json_req("GET", "/health")
        record(
            "Backend GET /health healthy + Qdrant connected",
            code == 200 and isinstance(health, dict) and health.get("status") == "healthy" and health.get("qdrant_connected") is True,
            str(health),
        )

        # 3. Unauthenticated RBAC checks
        code, _ = json_req("DELETE", "/documents?source=x.pdf&course_code=DBMS")
        record("Unauthenticated DELETE /documents blocked (401)", code == 401, f"HTTP {code}")

        code, _ = json_req("POST", "/courses", {"code": "E2EX", "name": "Blocked"})
        record("Unauthenticated POST /courses blocked (401)", code == 401, f"HTTP {code}")

        # 4. Register + Login + /auth/me
        code, reg = json_req("POST", "/auth/register", {"name": "E2E Student", "email": test_email, "password": test_password})
        record(
            "Register student user creates role='student'",
            code == 201 and isinstance(reg, dict) and reg.get("role") == "student",
            f"HTTP {code} role={reg.get('role') if isinstance(reg, dict) else reg}",
        )

        code, login = json_req("POST", "/auth/login", {"email": test_email, "password": test_password})
        token = login.get("access_token", "") if isinstance(login, dict) else ""
        record("Login returns Bearer access_token", code == 200 and bool(token), f"HTTP {code}")

        code, me = json_req("GET", "/auth/me", token=token)
        record(
            "GET /auth/me matches user + role='student'",
            code == 200 and me.get("email") == test_email and me.get("role") == "student",
            f"HTTP {code} role={me.get('role') if isinstance(me, dict) else me}",
        )

        # 5. Student role RBAC enforcement (must get 403)
        code, _ = json_req("DELETE", "/documents?source=x.pdf&course_code=DBMS", token=token)
        record("Student DELETE /documents blocked (403)", code == 403, f"HTTP {code}")

        code, _ = json_req("POST", "/courses", {"code": "E2EX", "name": "Blocked"}, token=token)
        record("Student POST /courses blocked (403)", code == 403, f"HTTP {code}")

        # 6. Courses & Documents endpoints
        code, courses_data = json_req("GET", "/courses", token=token)
        courses = courses_data.get("courses", []) if isinstance(courses_data, dict) else []
        record("GET /courses returns seeded courses", code == 200 and len(courses) >= 3, f"count={len(courses)}")

        code, docs_data = json_req("GET", "/documents", token=token)
        docs = docs_data.get("documents", []) if isinstance(docs_data, dict) else []
        v2_count = sum(1 for d in docs if d.get("chunking_version") == "v2")
        record("GET /documents returns indexed v2 documents", code == 200 and v2_count >= 1, f"docs={len(docs)}, v2={v2_count}")

        if docs:
            doc_id = docs[0]["document_id"]
            fc, _, fhdrs = http_req("GET", f"{API_BASE}/documents/files/{urllib.parse.quote(doc_id)}")
            ctype = fhdrs.get("content-type", fhdrs.get("Content-Type", ""))
            record("GET /documents/files/{id} serves PDF", fc == 200 and "pdf" in ctype.lower(), f"HTTP {fc} {ctype}")

        # 7. Live SSE Chat — Course-grounded query
        code, ans, events = stream_sse(
            {
                "query": "What is relational calculus in DBMS?",
                "course_code": "DBMS",
                "session_id": session_dbms,
                "history": [],
                "top_k": 3,
            },
            token=token,
        )
        meta = next((e for e in events if e.get("type") == "metadata"), {})
        ver = next((e for e in events if e.get("type") == "verification"), {})
        cits = meta.get("citations") or []
        valid_cits = all(c.get("metadata_valid") for c in cits) if cits else False
        record(
            "SSE course query -> CORRECT + valid citations + answer",
            code == 200 and meta.get("crag_decision") == "CORRECT" and len(ans) > 50 and len(cits) >= 1 and valid_cits,
            f"crag={meta.get('crag_decision')} cits={len(cits)} valid={valid_cits} chars={len(ans)}",
        )
        record(
            "SSE course query emits grounding + AnswerVerifier event",
            isinstance(ver.get("grounding"), dict) and ver.get("verification", {}).get("status") == "verified",
            f"grounding={ver.get('grounding')} verifier={ver.get('verification', {}).get('status')}",
        )

        # 8. Live SSE Chat — CONVERSATION_HISTORY follow-up
        code, hist_ans, hist_events = stream_sse(
            {
                "query": "what was the very first question asked ?",
                "course_code": "DBMS",
                "session_id": session_dbms,
                "history": [
                    {"role": "user", "content": "What is relational calculus in DBMS?"},
                    {"role": "assistant", "content": ans[:400]},
                ],
                "top_k": 3,
            },
            token=token,
        )
        hist_meta = next((e for e in hist_events if e.get("type") == "metadata"), {})
        record(
            "SSE CONVERSATION_HISTORY recalls first question",
            code == 200 and hist_meta.get("crag_decision") == "CONVERSATION_HISTORY" and "relational calculus" in hist_ans.lower(),
            f"decision={hist_meta.get('crag_decision')} ans={hist_ans[:90]}",
        )

        # 9. Live SSE Chat — Out-of-scope query
        code, oos_ans, oos_events = stream_sse(
            {
                "query": "What is the recipe for chocolate cake?",
                "course_code": "DBMS",
                "session_id": session_dbms,
                "history": [],
                "top_k": 3,
            },
            token=token,
        )
        oos_meta = next((e for e in oos_events if e.get("type") == "metadata"), {})
        record(
            "SSE off-topic/out-of-scope query declined cleanly",
            code == 200 and oos_meta.get("crag_decision") in {"OFF_TOPIC", "OUT_OF_SCOPE"} and len(oos_meta.get("citations") or []) == 0,
            f"decision={oos_meta.get('crag_decision')}",
        )

        # 10. Live SSE Chat — Mixed-intent query
        code, mix_ans, mix_events = stream_sse(
            {
                "query": "who is Oliver Twist? what is multi-head attention?",
                "course_code": "ML",
                "session_id": session_ml,
                "history": [],
                "top_k": 3,
            },
            token=token,
        )
        mix_meta = next((e for e in mix_events if e.get("type") == "metadata"), {})
        mix_ver = next((e for e in mix_events if e.get("type") == "verification"), {})
        record(
            "SSE mixed-intent skips off-topic + answers technical",
            code == 200 and mix_meta.get("crag_decision") == "CORRECT" and "skipped" in mix_ans.lower() and "attention" in mix_ans.lower(),
            f"decision={mix_meta.get('crag_decision')} ver_missing={mix_ver.get('verification', {}).get('missing_parts')}",
        )

        # 11. Session persistence & deletion
        code, sess_list = json_req("GET", "/chat/sessions", token=token)
        ids = {s.get("session_id") for s in (sess_list.get("sessions") or [])}
        record("GET /chat/sessions lists created sessions", code == 200 and session_dbms in ids and session_ml in ids, f"count={len(ids)}")

        code, sess_detail = json_req("GET", f"/chat/session/{session_dbms}", token=token)
        msgs = sess_detail.get("messages") or []
        has_saved_ver = any(isinstance((m.get("metadata") or {}).get("verification"), dict) for m in msgs if m.get("role") == "assistant")
        record("GET /chat/session persists verification metadata", code == 200 and len(msgs) >= 2 and has_saved_ver, f"msgs={len(msgs)} has_ver={has_saved_ver}")

        code, _ = json_req("DELETE", f"/chat/session/{session_dbms}", token=token)
        record("DELETE /chat/session removes session", code == 200, f"HTTP {code}")
        json_req("DELETE", f"/chat/session/{session_ml}", token=token)

    finally:
        cleanup_test_user(test_email)

    passed = sum(1 for _, ok, _ in RESULTS if ok)
    failed = sum(1 for _, ok, _ in RESULTS if not ok)
    print("\n" + "=" * 72)
    print(f"  E2E SUMMARY: {passed} PASSED, {failed} FAILED (total {len(RESULTS)})")
    print("=" * 72, flush=True)
    return 0 if failed == 0 else 1


if __name__ == "__main__":
    sys.exit(run())
