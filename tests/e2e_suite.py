"""Full end-to-end test suite for KOGNIT.

Tests against the live Docker Compose stack using only Python stdlib:
- Frontend routes, Vite assets, security headers, blocked source maps
- Backend /health (Postgres, Redis, Qdrant)
- Unauthenticated 401 guards across /documents and /management/*
- Controlled registration, password policy, role-injection prevention
- HttpOnly cookies, CSRF rejection, JWT revocation on logout
- Four-role RBAC (super_admin, admin, teacher, student)
- Super Admin safeguards & Admin escalation blocks
- Account suspension enforcement with an existing valid JWT + reactivation
- Cross-user IDOR isolation (student_b vs student_a sessions)
- Teacher course assignment & scoped activity/analytics
- Authenticated PDF serving & trimmed document metadata
- Live SSE RAG chat (CORRECT, CONVERSATION_HISTORY, OFF_TOPIC, mixed-intent, AnswerVerifier)
- Usage tracking, activity disclosure, persistent audit logs
- Full automatic cleanup of all temporary test users and sessions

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

_ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
if _ROOT not in sys.path:
    sys.path.insert(0, _ROOT)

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
    extra_headers: Optional[Dict[str, str]] = None,
    timeout: int = 30,
) -> Tuple[int, Any, Dict[str, str]]:
    headers = {"Content-Type": "application/json"}
    if token:
        headers["Authorization"] = f"Bearer {token}"
    if extra_headers:
        headers.update(extra_headers)
    body = json.dumps(payload).encode("utf-8") if payload is not None else None
    code, text, resp_headers = http_req(method, f"{API_BASE}{path}", body=body, headers=headers, timeout=timeout)
    try:
        return code, json.loads(text), resp_headers
    except json.JSONDecodeError:
        return code, text, resp_headers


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
    try:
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
    except urllib.error.HTTPError as err:
        return err.code, err.read().decode("utf-8", errors="replace"), []


def _header(headers: Dict[str, str], name: str) -> str:
    low = name.lower()
    for k, v in headers.items():
        if k.lower() == low:
            return v
    return ""


def _create_db_user(email: str, password: str, role: str, name: str) -> str:
    from app.api.auth import hash_password
    from app.core.database import SessionLocal
    from app.models.user import User

    db = SessionLocal()
    try:
        u = User(
            email=email.lower(),
            name=name,
            password_hash=hash_password(password),
            role=role,
            account_status="active",
            email_verified=True,
        )
        db.add(u)
        db.commit()
        db.refresh(u)
        return str(u.id)
    finally:
        db.close()


def _cleanup_emails(emails: List[str]) -> None:
    try:
        from sqlalchemy import delete, select
        from app.core.database import SessionLocal
        from app.models.audit_log import AuditLog
        from app.models.user import User

        db = SessionLocal()
        try:
            users = list(db.scalars(select(User).where(User.email.in_([e.lower() for e in emails]))).all())
            uids = [u.id for u in users]
            if uids:
                db.execute(delete(AuditLog).where(AuditLog.actor_user_id.in_(uids)))
                db.execute(delete(AuditLog).where(AuditLog.target_user_id.in_(uids)))
            for u in users:
                db.delete(u)
            db.commit()
        finally:
            db.close()
    except Exception as exc:
        print(f"[WARN] Cleanup error: {exc}", flush=True)


def run() -> int:
    ts = int(time.time())
    pw = f"E2ePass!{ts}"
    sa_email = f"e2e_sa_{ts}@example.com"
    adm_email = f"e2e_adm_{ts}@example.com"
    tch_email = f"e2e_tch_{ts}@example.com"
    stu_a_email = f"e2e_stua_{ts}@example.com"
    stu_b_email = f"e2e_stub_{ts}@example.com"
    logout_email = f"e2e_out_{ts}@example.com"
    all_emails = [sa_email, adm_email, tch_email, stu_a_email, stu_b_email, logout_email]

    session_dbms = f"e2e_dbms_{ts}"
    session_ml = f"e2e_ml_{ts}"

    print("=" * 72)
    print("  KOGNIT FULL END-TO-END TEST SUITE (RBAC + SECURITY + LIVE RAG)")
    print("=" * 72, flush=True)

    try:
        # 1. Frontend routes, assets, security headers, source-map block
        code, html, fhdrs = http_req("GET", f"{FRONTEND_BASE}/")
        record("Frontend GET / returns 200", code == 200, f"HTTP {code}")
        record(
            "Nginx hides version & sends security headers",
            _header(fhdrs, "Server") == "nginx"
            and _header(fhdrs, "X-Content-Type-Options") == "nosniff"
            and _header(fhdrs, "X-Frame-Options") == "SAMEORIGIN"
            and bool(_header(fhdrs, "Content-Security-Policy")),
            f"Server={_header(fhdrs, 'Server')}",
        )

        assets = re.findall(r'(?:src|href)="(/assets/[^"]+)"', html)
        record("Frontend HTML references built Vite assets", len(assets) >= 2, f"{len(assets)} assets")
        for route in ["/", "/docs", "/app", "/admin", "/admin/users", "/admin/activity", "/admin/analytics", "/admin/quotas", "/admin/docs"]:
            rc, _, _ = http_req("GET", f"{FRONTEND_BASE}{route}")
            record(f"Frontend route {route} returns 200", rc == 200, f"HTTP {rc}")

        mc, _, _ = http_req("GET", f"{FRONTEND_BASE}/assets/nonexistent.js.map")
        record("Source map route blocked (404)", mc == 404, f"HTTP {mc}")

        # 2. Backend /health
        code, health, _ = json_req("GET", "/health")
        record(
            "Backend /health verifies Postgres, Redis & Qdrant",
            code == 200
            and isinstance(health, dict)
            and health.get("status") == "healthy"
            and health.get("postgres_connected") is True
            and health.get("redis_connected") is True
            and health.get("qdrant_connected") is True,
            str(health),
        )

        # 3. Unauthenticated 401 guards
        for method, path in [
            ("GET", "/documents"),
            ("GET", "/documents/jobs/fake"),
            ("GET", "/documents/files/fake"),
            ("DELETE", "/documents?source=x.pdf&course_code=DBMS"),
            ("POST", "/courses"),
            ("GET", "/management/users"),
            ("GET", "/management/activity"),
            ("GET", "/management/audit-logs"),
            ("GET", "/management/analytics"),
            ("GET", "/management/quotas/roles"),
        ]:
            uc, _, _ = json_req(method, path)
            record(f"Unauth {method} {path} blocked (401)", uc == 401, f"HTTP {uc}")

        # 4. Controlled registration & password policy
        wc, _, _ = json_req("POST", "/auth/register", {"name": "Weak", "email": stu_a_email, "password": "weak"})
        record("Weak password rejected (422)", wc == 422, f"HTTP {wc}")

        lc, _, _ = json_req("POST", "/auth/register", {"name": "Long", "email": stu_a_email, "password": "A1" * 40})
        record("Over-72-byte password rejected (422)", lc == 422, f"HTTP {lc}")

        # Attempt role injection during signup -> must still be student!
        rc, reg, _ = json_req(
            "POST",
            "/auth/register",
            {"name": "Student A", "email": stu_a_email, "password": pw, "role": "super_admin"},
        )
        stu_a_id = reg.get("id", "") if isinstance(reg, dict) else ""
        record(
            "Register ignores injected role='super_admin' -> creates 'student'",
            rc == 201 and reg.get("role") == "student",
            f"HTTP {rc} role={reg.get('role') if isinstance(reg, dict) else reg}",
        )

        # Provision other roles directly for thorough RBAC matrix testing
        sa_id = _create_db_user(sa_email, pw, "super_admin", "E2E Super Admin")
        adm_id = _create_db_user(adm_email, pw, "admin", "E2E Admin")
        tch_id = _create_db_user(tch_email, pw, "teacher", "E2E Teacher")
        stu_b_id = _create_db_user(stu_b_email, pw, "student", "E2E Student B")
        _create_db_user(logout_email, pw, "student", "E2E Logout")

        # 5. Login cookies, CSRF & logout revocation
        lc, login_a, lhdrs = json_req("POST", "/auth/login", {"email": stu_a_email, "password": pw, "scope": "student"})
        stu_a_tok = login_a.get("access_token", "") if isinstance(login_a, dict) else ""
        set_cookie = _header(lhdrs, "Set-Cookie")
        record(
            "Login sets HttpOnly auth cookie & returns token",
            lc == 200 and bool(stu_a_tok) and "HttpOnly" in set_cookie,
            f"HTTP {lc} HttpOnly={'HttpOnly' in set_cookie}",
        )

        # Cookie-based POST without CSRF token must be rejected (403)
        cookie_val = f"kognit_access_token={stu_a_tok}; kognit_csrf_token=goodcsrf"
        cc, _, _ = json_req(
            "POST",
            "/auth/logout",
            extra_headers={"Cookie": cookie_val, "Origin": "http://localhost:5500"},
        )
        record("Cookie mutation missing X-CSRF-Token blocked (403)", cc == 403, f"HTTP {cc}")

        # Logout revokes JWT jti in Redis
        _, out_login, _ = json_req("POST", "/auth/login", {"email": logout_email, "password": pw})
        out_tok = out_login.get("access_token", "") if isinstance(out_login, dict) else ""
        oc, _, _ = json_req("POST", "/auth/logout", token=out_tok)
        rc_revoked, _, _ = json_req("GET", "/auth/me", token=out_tok)
        record("Logout revokes JWT (reused token -> 401)", oc == 200 and rc_revoked == 401, f"logout={oc} reuse={rc_revoked}")

        # Issue scoped tokens for RBAC matrix users (avoids hitting the 10/min auth brute-force cap)
        from app.api.auth import create_access_token
        sa_tok = create_access_token(sa_id, role="super_admin", scope="admin")
        adm_tok = create_access_token(adm_id, role="admin", scope="admin")
        tch_tok = create_access_token(tch_id, role="teacher", scope="admin")
        stu_b_tok = create_access_token(stu_b_id, role="student", scope="student")

        # 6. Four-role RBAC enforcement
        for label, tok, method, path, body, expected in [
            ("Student blocked from /management/users", stu_a_tok, "GET", "/management/users", None, 403),
            ("Student blocked from POST /courses", stu_a_tok, "POST", "/courses", {"code": "BAD", "name": "Bad"}, 403),
            ("Student blocked from DELETE /documents", stu_a_tok, "DELETE", "/documents?source=x.pdf&course_code=DBMS", None, 403),
            ("Admin blocked from creating super_admin", adm_tok, "POST", "/management/users", {"email": f"x_{ts}@example.com", "password": pw, "role": "super_admin"}, 403),
            ("Admin blocked from promoting to super_admin", adm_tok, "PUT", f"/management/roles/{stu_a_id}", {"role": "super_admin"}, 403),
            ("Admin blocked from suspending super_admin", adm_tok, "POST", f"/management/suspensions/{sa_id}/suspend", {"reason": "Attempt"}, 403),
            ("Admin blocked from role-wide quota edit", adm_tok, "PUT", "/management/quotas/roles/student", {"per_minute_limit": 50, "per_day_limit": 500}, 403),
            ("Teacher blocked from /management/users", tch_tok, "GET", "/management/users", None, 403),
            ("Teacher blocked from /management/audit-logs", tch_tok, "GET", "/management/audit-logs", None, 403),
            ("Admin allowed GET /management/users", adm_tok, "GET", "/management/users", None, 200),
            ("Admin allowed GET /management/analytics", adm_tok, "GET", "/management/analytics", None, 200),
            ("Super Admin allowed GET /management/quotas/roles", sa_tok, "GET", "/management/quotas/roles", None, 200),
        ]:
            code, _, _ = json_req(method, path, payload=body, token=tok)
            record(label, code == expected, f"HTTP {code} (expected {expected})")

        # 7. Teacher course assignment & suspension live cutoff
        ac, _, _ = json_req("POST", f"/management/users/{tch_id}/courses", {"course_code": "DBMS"}, token=adm_tok)
        record("Admin assigns DBMS course to teacher", ac == 200, f"HTTP {ac}")

        t_act_code, t_act, _ = json_req("GET", "/management/activity", token=tch_tok)
        record("Teacher can view scoped activity + disclosure", t_act_code == 200 and "disclosure" in t_act, f"HTTP {t_act_code}")

        sc, _, _ = json_req("POST", f"/management/suspensions/{stu_b_id}/suspend", {"reason": "E2E hold"}, token=adm_tok)
        b_blocked_me, _, _ = json_req("GET", "/auth/me", token=stu_b_tok)
        b_blocked_chat, _, _ = stream_sse({"query": "What is DBMS?", "course_code": "DBMS", "session_id": f"e2e_s_{ts}"}, token=stu_b_tok)
        record(
            "Suspended student blocked immediately with existing JWT",
            sc == 200 and b_blocked_me == 403 and b_blocked_chat == 403,
            f"suspend={sc} me={b_blocked_me} chat={b_blocked_chat}",
        )

        rec, _, _ = json_req("POST", f"/management/suspensions/{stu_b_id}/reactivate", token=adm_tok)
        b_ok, _, _ = json_req("GET", "/auth/me", token=stu_b_tok)
        record("Reactivated student access restored", rec == 200 and b_ok == 200, f"reactivate={rec} me={b_ok}")

        # 8. Documents metadata trim & auth-protected PDF serving
        dc, docs_data, _ = json_req("GET", "/documents", token=stu_a_tok)
        docs = docs_data.get("documents", []) if isinstance(docs_data, dict) else []
        trimmed = all("stored_filename" not in d and "content_hash" not in d for d in docs)
        record("GET /documents returns trimmed metadata", dc == 200 and trimmed, f"count={len(docs)} trimmed={trimmed}")
        if docs:
            doc_id = docs[0]["document_id"]
            fc, _, fhdrs = http_req("GET", f"{API_BASE}/documents/files/{urllib.parse.quote(doc_id)}", headers={"Authorization": f"Bearer {stu_a_tok}"})
            record("Auth GET /documents/files/{id} serves PDF", fc == 200 and "pdf" in _header(fhdrs, "Content-Type").lower(), f"HTTP {fc}")

        # 9. Live SSE RAG chat (Student A)
        code, ans, events = stream_sse(
            {"query": "What is relational calculus in DBMS?", "course_code": "DBMS", "session_id": session_dbms, "top_k": 3},
            token=stu_a_tok,
        )
        meta = next((e for e in events if e.get("type") == "metadata"), {})
        ver = next((e for e in events if e.get("type") == "verification"), {})
        cits = meta.get("citations") or []
        valid_cits = all(c.get("metadata_valid") for c in cits) if cits else False
        record(
            "SSE course query -> CORRECT + valid citations + answer",
            code == 200 and meta.get("crag_decision") == "CORRECT" and len(ans) > 50 and len(cits) >= 1 and valid_cits,
            f"crag={meta.get('crag_decision')} cits={len(cits)} chars={len(ans)}",
        )
        record(
            "SSE course query emits AnswerVerifier event",
            isinstance(ver.get("grounding"), dict) and ver.get("verification", {}).get("status") == "verified",
            f"verifier={ver.get('verification', {}).get('status')}",
        )

        # Follow-up history recall (uses server-side Redis/DB history, not client spoofed history)
        code, hist_ans, hist_events = stream_sse(
            {"query": "what was the very first question asked ?", "course_code": "DBMS", "session_id": session_dbms, "top_k": 3},
            token=stu_a_tok,
        )
        hist_meta = next((e for e in hist_events if e.get("type") == "metadata"), {})
        record(
            "SSE CONVERSATION_HISTORY recalls first question from server state",
            code == 200 and hist_meta.get("crag_decision") == "CONVERSATION_HISTORY" and "relational calculus" in hist_ans.lower(),
            f"decision={hist_meta.get('crag_decision')}",
        )

        # Off-topic query
        code, _, oos_events = stream_sse(
            {"query": "What is the recipe for chocolate cake?", "course_code": "DBMS", "session_id": session_dbms, "top_k": 3},
            token=stu_a_tok,
        )
        oos_meta = next((e for e in oos_events if e.get("type") == "metadata"), {})
        record(
            "SSE off-topic query declined cleanly",
            code == 200 and oos_meta.get("crag_decision") in {"OFF_TOPIC", "OUT_OF_SCOPE"},
            f"decision={oos_meta.get('crag_decision')}",
        )

        # Mixed-intent query
        code, mix_ans, mix_events = stream_sse(
            {"query": "who is Oliver Twist? what is multi-head attention?", "course_code": "ML", "session_id": session_ml, "top_k": 3},
            token=stu_a_tok,
        )
        mix_meta = next((e for e in mix_events if e.get("type") == "metadata"), {})
        record(
            "SSE mixed-intent skips off-topic + answers technical",
            code == 200 and mix_meta.get("crag_decision") == "CORRECT" and "attention" in mix_ans.lower(),
            f"decision={mix_meta.get('crag_decision')}",
        )

        # 10. IDOR isolation & persistent audit trail
        b_read_a, _, _ = json_req("GET", f"/chat/session/{session_dbms}", token=stu_b_tok)
        b_del_a, _, _ = json_req("DELETE", f"/chat/session/{session_dbms}", token=stu_b_tok)
        record("IDOR: Student B cannot read/delete Student A session (404)", b_read_a == 404 and b_del_a == 404, f"read={b_read_a} del={b_del_a}")

        aud_code, aud_data, _ = json_req("GET", "/management/audit-logs?limit=50", token=adm_tok)
        actions = {row.get("action") for row in (aud_data.get("logs") or [])}
        record(
            "Persistent audit_logs records logins, suspension, course assign & activity view",
            aud_code == 200 and {"auth.login", "user.suspend", "user.course_assign", "activity.view"}.issubset(actions),
            f"actions_found={len(actions)}",
        )

        # Cleanup student sessions
        del_c, _, _ = json_req("DELETE", f"/chat/session/{session_dbms}", token=stu_a_tok)
        record("DELETE /chat/session removes Student A session", del_c == 200, f"HTTP {del_c}")
        json_req("DELETE", f"/chat/session/{session_ml}", token=stu_a_tok)

    finally:
        _cleanup_emails(all_emails)

    passed = sum(1 for _, ok, _ in RESULTS if ok)
    failed = sum(1 for _, ok, _ in RESULTS if not ok)
    print("\n" + "=" * 72)
    print(f"  E2E SUMMARY: {passed} PASSED, {failed} FAILED (total {len(RESULTS)})")
    print("=" * 72, flush=True)
    return 0 if failed == 0 else 1


if __name__ == "__main__":
    sys.exit(run())
