# KOGNIT

Evidence-grounded academic RAG assistant built with **FastAPI**, **LangGraph**, **Qdrant**, **PostgreSQL**, **Redis**, **Groq** (`qwen/qwen3.8-27b`), and a **React + Vite + Tailwind v4** frontend.

## Quick Start (One-Command Setup)

**Prerequisite:** [Docker Desktop](https://www.docker.com/products/docker-desktop/) (or Colima on macOS) installed and running.

### macOS / Linux
```bash
git clone https://github.com/sarkarshrayan2-max/Kognit-.git && cd Kognit- && ./setup.sh
```

### Windows (PowerShell)
```powershell
git clone https://github.com/sarkarshrayan2-max/Kognit-.git; cd Kognit-; .\setup.ps1
```

`setup.sh` / `setup.ps1` automatically:
1. Checks that Docker and Docker Compose are installed and running.
2. Creates `.env` from `.env.example` (if missing), prompts for `GROQ_API_KEY`, optional `TAVILY_API_KEY`, and optional initial admin email/password, and generates a random `JWT_SECRET_KEY`.
3. Builds and starts **PostgreSQL, Redis, Qdrant, Backend, and Frontend**.
4. Initializes database tables, migrates `users.role`, seeds default courses (`DBMS`, `COA`, `OS`, `ML`, `DSP`, `CIRCUITS`, `EMT`, `IOT`), and seeds the initial admin account if configured.
5. Waits for `http://localhost:8000/health` to become healthy.

*(If using Colima on macOS after a reboot, run `colima start` first.)*

### URLs
| Service | URL | Notes |
|---|---|---|
| **Landing page** | `http://localhost:5500/` | Public landing page, short docs, and architecture diagram |
| **Student UI** | `http://localhost:5500/app` | Streaming chat, session history, inline PDF preview drawer, dark mode, verification badges (login required) |
| **Docs** | `http://localhost:5500/docs` | Public student/faculty guide |
| **Admin Panel** | `http://localhost:5500/admin` | Admin accounts only — tree sidebar (`Home → Upload & Documents / Analytics`), drag-and-drop PDF upload, subject charts, course creation |
| **API Docs (Swagger)** | `http://localhost:8000/docs` | Interactive FastAPI documentation |
| **Health Check** | `http://localhost:8000/health` | Service and Qdrant status |

---

## Architecture

### Routing
\`\`\`text
React + Vite + Tailwind v4 (nginx :5500)
   ├── /         Landing page (public: what Kognit does, docs, architecture)
   ├── /docs     Public student & faculty guide
   ├── /app      Student Assistant (login, then chat, PDF drawer, dark mode)
   ├── /app/c/:sessionId  Open an existing chat session
   └── /admin    Admin Console (tree sidebar: Upload & Docs / Analytics)
\`\`\`

### Request flow (asking a question)
Student → React web app (nginx) → FastAPI → LangGraph pipeline:

1. Condense the question and detect intent. Greetings, off-topic questions, and chat-history questions are answered here without retrieval.
2. Load long-term memory.
3. Hybrid retrieval: dense (BGE-large) + sparse (BM25), rank fusion, BGE reranker.
4. CRAG routing: use course material, add web sources, fall back to web, or decline as out of scope.
5. Generate and stream the answer (Groq).
6. After streaming: verify the answer against its sources and show the Verified / Needs Review badge.

\`\`\`text
                       FastAPI Gateway (:8000)
                              │
                              ▼
                    LangGraph Orchestrator
   ┌────────────────┼─────────────────────────┐
   ▼                ▼                         ▼
Condenser      Hybrid Retrieval          CRAG + Citations
(Intent,       (BGE-large + BM25         (CORRECT / COURSE_AND_WEB /
Mixed-         + RRF + BGE-              WEB_FALLBACK / OUT_OF_SCOPE /
Intent,        reranker-large)           CONVERSATION_HISTORY)
History)                                          │
                                                  ▼
                                    Groq Streaming Generation
                                                  │
                                                  ▼
                           Post-Stream AnswerVerifier + Grounding
                                                  │
        ┌─────────────────────────────────────────┼─────────────────────┐
        ▼                                         ▼                     ▼
   PostgreSQL                                   Redis                 Qdrant
(Users/Roles,     (Session State &       (Course Vectors,
 Courses,          Chat Context)         v2 Chunks & Tables)
 Docs, Chat History)
\`\`\`

### Adding course material (Flow B)
Faculty / admin → upload PDF → extract text and tables (OCR when needed) → chunk → embed → Qdrant.

**Data stores:** Qdrant (vectors), PostgreSQL (users, courses, documents, chats), Redis (sessions, rate limits). **External services:** Groq (language model), Tavily (web search limited to approved domains).

### Key Features
- **Independent Student & Admin portals** with backend RBAC enforcement (`401` unauthenticated, `403` non-admin on `POST /documents/upload`, `DELETE /documents`, `PATCH /documents/{id}/course`, and `POST /courses`).
- **Modern React + Vite + Tailwind v4 UI:**
  - **Student UI (`/app`):** Responsive sidebar, session threads with delete, course picker, starter prompts, **Stop generation** button (`AbortController`), **inline side-by-side PDF preview drawer** (`#page=N`, `Esc` to close), KaTeX math rendering, copy answer button, and **dark mode toggle**.
  - **Admin Console (`/admin`):** Full-width layout with collapsible **tree sidebar** (`Home → Upload & Documents / Analytics`), drag-and-drop PDF upload with background job polling, native/printed-scan tip banner, spinning Refresh button, inline **Add course** form, **medium bar charts** for Documents & Vector Chunks per subject, and clickable subject coverage cards.
- **Hybrid Ingestion (`chunking_version = v2`):**
  - Native PyMuPDF text extraction, Markdown table extraction (`page.find_tables()`), structure-aware chunking with heading carry-over, and conditional Tesseract OCR fallback.
  - Optional **Vision LLM OCR fallback** (`VISION_OCR_ENABLED=true`, default `qwen/qwen3.8-27b`) for handwritten notes & complex diagrams when `native_char_count < 80`.
- **Hybrid Retrieval:** `BAAI/bge-large-en-v1.5` dense + `Qdrant/bm25` sparse + RRF fusion + `BAAI/bge-reranker-large` reranking with blended final RRF (`candidate_limit=20`).
- **CRAG Routing States:** `CORRECT`, `COURSE_AND_WEB`, `WEB_FALLBACK`, `OUT_OF_SCOPE`, `OFF_TOPIC`, `CONVERSATION_HISTORY`, plus mixed-intent skipping of off-topic sub-questions.
- **Citation Validation & Verification:** Validates document IDs, positive page numbers, and web URLs; computes deterministic grounding ratio; runs post-stream `AnswerVerifier` with live `Verified` / `Needs Review` badges.

---

## Verified Test & Evaluation Results

**Total: `147 / 147` automated checks passed (`0` failures)**

### 1. Full End-to-End Live Suite (`tests/e2e_suite.py`) — **`53 / 53 PASSED`** (47s)
| Area | Checks | Result |
|---|---|---|
| **Frontend, Routes & Security Headers** | `/`, `/admin`, `/admin/users`, `/admin/activity`, `/admin/analytics`, `/admin/quotas`, `/admin/docs`, Vite assets, hidden `Server: nginx` + CSP headers, `*.js.map` blocked (`404`) | **10 / 10 PASS** |
| **Health & Services** | `/health` verifies `postgres_connected`, `redis_connected`, `qdrant_connected` | **1 / 1 PASS** (`healthy`) |
| **Unauthenticated Guards** | `/documents*`, `POST /courses`, and all `/management/*` routes | **10 / 10 PASS** (`HTTP 401`) |
| **Registration, Cookies, CSRF & Logout** | Weak/`>72`-byte password (`422`), role-injection forced to `student`, `HttpOnly` cookie login, missing `X-CSRF-Token` blocked (`403`), logout JWT revocation (`401` on reuse) | **6 / 6 PASS** |
| **Four-Role RBAC & Safeguards** | `super_admin` / `admin` / `teacher` / `student` matrix, escalation blocks (`403`), teacher course assignment & scoped activity, live suspension cutoff with existing valid JWT (`403`) + reactivation (`200`) | **16 / 16 PASS** |
| **Documents & PDFs** | Trimmed metadata (no `stored_filename` / `content_hash`), authenticated PDF serving (`application/pdf`) | **2 / 2 PASS** |
| **Live RAG SSE Pipeline** | `CORRECT` + 3 valid citations (1,637 chars), `AnswerVerifier` (`verified`), `CONVERSATION_HISTORY` from server state, `OFF_TOPIC` decline, mixed-intent handling | **5 / 5 PASS** |
| **IDOR, Audit Trail & Cleanup** | Cross-user session isolation (`404`), persistent `audit_logs` (6 action types), `DELETE /chat/session`, automatic cleanup | **3 / 3 PASS** |

### 2. Full Pytest Suite — **`91 / 91 PASSED`** (31.70s) + **`3 / 3` Live MFA Checks**
| Test Group | Passed | Focus |
|---|---:|---|
| `tests/management/` (`2` files) | **9 / 9** | 4-role hierarchy, last-`super_admin` lock, escalation blocks, suspension auto-expiry, teacher course scoping, attendance policy tiers, quota resolution, CSV validation & dedup |
| `tests/security/` (`3` files) | **17 / 17** | JWT claims & revocation, `HttpOnly` cookies, CSRF & `Origin` checks, password policy, prod startup fail-closed validation, `ChatRequest` bounds, IDOR repo fix, backslash traversal fix, SSRF URL guards, log redaction, upload MIME/PyMuPDF checks, fail-closed rate limiting, HTTP headers & CORS |
| **Live TOTP MFA checks** | **3 / 3** | Fernet encryption/decryption, RFC 6238 TOTP + Redis `SET NX` replay prevention, SHA-256 single-use recovery codes *(unit tests added in `tests/security/test_mfa.py`)* |
| **Core Regression Suite** (`12` files) | **65 / 65** | `test_ingestion` (14), `test_crag` (8), `test_rate_limit` (8), `test_chat` (5), `test_citations` (5), `test_vision_ocr` (5), `test_condenser` (4), `test_failure_recovery` (4), `test_sessions` (4), `test_admin_auth` (3), `test_verifier` (3), `test_graph` (2) |

### 3. Security & Hardening Metrics
- **Database:** `16` PostgreSQL tables, Alembic `1.20.1` migrations (`0001_initial_user_management`, `0002_admin_mfa`), internal DB/Redis/Qdrant ports bound strictly to `127.0.0.1`
- **Container Hardening:** Backend runs as non-root `uid=10001(kognit)` with `--no-dev` and `0` test files baked into the runtime image; frontend builds reproducibly via `npm ci` (`315` pinned packages, `3,404` Vite modules, `sourcemap: false`)
- **Secrets Scan:** GitHub Actions `gitleaks` passed in `8s` (`0` leaked secrets in Git history)
- **Docs & Guides:** [ADMIN_AND_SUPER_ADMIN_GUIDE.md](ADMIN_AND_SUPER_ADMIN_GUIDE.md) · in-app `/admin/docs` · [pending_willbe_done_after_deployemnt.md](pending_willbe_done_after_deployemnt.md) · [LICENSE](LICENSE) (MIT)

### 3. Retrieval Baseline (`n=20`: `S01`–`S10`, `R01`–`R10`, `top_k=20`, `rrf_k=60`)
| `candidate_limit` | Hit@1 | Hit@3 | Hit@5 | Hit@10 | MRR | Avg First Rank |
|---:|---:|---:|---:|---:|---:|---:|
| **20** (production) | **14/20 (70.0%)** | **100.0%** | 100.0% | 100.0% | **0.8333** | **1.40** |
| 40 | 14/20 (70.0%) | 95.0% | 100.0% | 100.0% | 0.8292 | 1.45 |
| 60 | 15/20 (75.0%) | 95.0% | 100.0% | 100.0% | 0.8542 | 1.40 |

**Blended final RRF vs. pure cross-encoder reranking (`candidate_limit=20`):**
- Blended RRF (kept in production): **Hit@1 70.0% | Hit@3 100.0% | MRR 0.8333 | AvgRank 1.40**
- Pure rerank score only: Hit@1 70.0% | Hit@3 95.0% | MRR 0.8250 | AvgRank 1.55

---

## Important Commands

### Docker Lifecycle
```bash
# macOS (Colima) — start Docker daemon after reboot
colima start

# Start all services
docker compose up -d

# Rebuild backend and/or frontend after code changes
docker compose build backend frontend && docker compose up -d --no-deps backend frontend

# Check container status & health
docker ps
curl -sS http://localhost:8000/health && echo

# Stream live backend logs
docker logs -f kognit-backend

# Stop all services (keeps data volumes)
docker compose down
```

### Run Full Tests
```bash
# Full end-to-end suite (25 checks against live stack)
docker exec kognit-backend uv run --no-sync python -u -m tests.e2e_suite

# Full pytest unit suite (57 tests)
docker exec kognit-backend uv run --no-sync pytest -v
```

### Enable Optional Vision OCR (Handwritten Notes)
Add to `.env`:
```env
VISION_OCR_ENABLED=true
VISION_OCR_MODEL=qwen/qwen3.8-27b
```
Then apply:
```bash
docker compose up -d --no-deps backend
```

### Promote a User to Admin
```bash
docker exec kognit-postgres psql -U kognit_admin -d kognit_db \
  -c "UPDATE users SET role = 'admin' WHERE email = 'user1@example.com';"
```

### Database & Redis Inspection
```bash
# PostgreSQL shell
docker exec -it kognit-postgres psql -U kognit_admin -d kognit_db

# List registered users and roles
docker exec kognit-postgres psql -U kognit_admin -d kognit_db \
  -c "SELECT email, name, role FROM users ORDER BY created_at;"

# Redis shell
docker exec -it kognit-redis redis-cli
```

### Evaluation Scripts
```bash
docker exec kognit-backend uv run --no-sync python -m evaluation.diagnose_retrieval
docker exec kognit-backend uv run --no-sync python -m evaluation.exp1_candidate_pool
```
