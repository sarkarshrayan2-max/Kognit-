
# KOGNIT RAG v2 — Phase 1 Audit

## Audit Status
IN PROGRESS

## Baseline
- Branch: feature/rag-accuracy-v2
- Commit: 1d51d61
- Working tree: Clean
- Application: FastAPI + LangGraph + Qdrant

## Verified Architecture

1. Chat API receives the question.
2. LangGraph condenses the query.
3. Intent routing occurs.
4. Long-term memory is retrieved.
5. Hybrid retrieval executes.
6. Dense and sparse candidates are combined using RRF.
7. BGE cross-encoder reranks candidates.
8. CRAG evaluates retrieval and routing.
9. Context and citations are assembled.
10. LLM generates a streaming response.
11. Response is finalized and persisted.

## Initial Findings

| ID | Finding | Priority |
|---|---|---|
| A01 | Character-based chunking | High |
| A02 | No OCR fallback | High |
| A03 | Uncalibrated CRAG thresholds | Critical |
| A04 | No multi-part completeness check | High |
| A05 | No citation verification | Critical |
| A06 | Inconsistent configuration access | Medium |
| A07 | Eager model initialization | Medium |
| A08 | No answer verification stage | High |
| A09 | Empty modules / consolidated implementation | Low |
| A10 | Limited automated RAG tests | High |

## Current Models

- Dense: BAAI/bge-large-en-v1.5
- Sparse: Qdrant/bm25
- Reranker: BAAI/bge-reranker-large
- LLM: qwen/qwen3.8-27b

## Current Retrieval Defaults

- Chunk size: 700 characters
- Overlap: 70 characters
- Candidate limit: 10
- RRF constant: 60
- Default final chunks: 3

## Implementation Status

No source code modified.

Next: Complete API, ingestion, retrieval,
CRAG and persistence audit.


## Additional Findings — Part 2

| ID | Finding | Priority |
|---|---|---|
| A11 | Tavily key accessed separately from central settings | Medium |
| A12 | Redis failure can silently remove conversation context | Medium |
| A13 | RRF deduplication already implemented | Preserve |
| A14 | Dense and sparse retrieval use course filtering | Preserve |
| A15 | Character-based chunking can split meaningful structures | High |
| A16 | No OCR fallback for scanned PDFs | High |
| A17 | Chunk index is document-global | Low |
| A18 | No explicit table extraction strategy | High |
| A19 | Heading hierarchy is not preserved in metadata | Medium |

## Verified Existing Strengths

- PyMuPDF PDF extraction.
- Original page numbers preserved.
- Stable document IDs.
- SHA-256 content hashing.
- Duplicate document detection.
- Dense and sparse indexing.
- Course-filtered retrieval.
- RRF fusion and candidate deduplication.
- Cross-encoder reranking.
- Course and web source distinction.
- Redis session persistence with failure handling.
- LangGraph orchestration.
- Streaming answer generation.

## Current Audit Status

Phase 1: IN PROGRESS

No source code modified.



## Additional Findings — Part 3

| ID | Finding | Priority |
|---|---|---|
| A20 | Retrieved content lacks explicit untrusted-content boundaries | High |
| A21 | No structured claim-to-source citation mapping | High |
| A22 | No explicit multi-part answer completeness requirement | High |
| A23 | No post-generation answer verification | High |
| A24 | Source instructions duplicated across prompts | Medium |

## Prompt and Generation Findings

- Separate system and user prompts.
- Explicit source-type distinction.
- Long-term memory excluded from course evidence.
- Last four conversation messages included.
- Streaming and non-streaming generation supported.
- Temperature: 0.7.
- Maximum completion tokens: 900.
- No dedicated answer-verification stage.

## CRAG Findings

- Lexical overlap guard implemented.
- Semantic score thresholds implemented.
- Multiple supporting chunks considered.
- LLM-based course-scope classification implemented.
- Conditional web fallback implemented.
- No explicit multi-part evidence sufficiency check.
- No dedicated contradictory-evidence outcome.
- Threshold calibration remains unverified.

## Phase 1 Status

IN PROGRESS

No source code modified.



## Additional Findings — Part 4

| ID | Finding | Priority |
|---|---|---|
| A25 | Citation metadata is not independently validated before persistence | High |
| A26 | Generation failures can be returned and persisted as normal assistant answers | High |

## Citation Pipeline

- Citations constructed from retrieved chunk metadata.
- Source filename preserved.
- Original page metadata preserved when available.
- Document IDs included.
- Course-document URLs constructed from document IDs.
- Web citations use stored source URLs.
- Citation metadata transmitted through SSE.
- Citation metadata persisted in PostgreSQL JSONB.
- Session retrieval returns stored message metadata.

## Citation Limitations

- Missing pages can become "?".
- Missing document IDs can produce empty URLs.
- No document/page existence validation.
- No claim-level citation verification.
- No post-generation evidence verification.
- No independent check that cited passages support generated claims.

## Persistence Findings

- PostgreSQL is the durable conversation store.
- Redis maintains session context and state.
- Assistant metadata stores citations and CRAG decisions.
- Conversation access is scoped to authenticated users.
- Generation errors are not clearly distinguished from successful answers.

## Test Coverage Findings

Existing tests cover SSE, retrieval,
CRAG citation construction, sessions,
and some failure recovery.

Missing:
- Full RAG evaluation dataset.
- Citation correctness evaluation.
- Page validation.
- Claim-level grounding.
- Multi-part completeness.
- Contradictory evidence.
- End-to-end answer verification.

## Phase 1 Status

AUDIT FINDINGS DOCUMENTED

No source code modified.


## PDF OCR Investigation

### Environment
- OS: macOS
- Package manager: MacPorts
- Tesseract: 5.5.5
- Language: English (eng)
- PDF renderer: Poppler 26.12.0

### Test Results

1. Module 2 Lecture 10–11:
   - Native extraction is poor.
   - OCR recovers SQL queries, table names and values.
   - SQL identifiers and table alignment contain recognition errors.

2. Module 3 Lecture 12:
   - Native extraction is poor.
   - OCR recovers relational calculus definitions and classification.
   - Diagram structure is only partially represented.

3. Module 4 Lecture 15:
   - Native extraction is very poor.
   - OCR recovers the aggregation function heading.
   - Diagram details are not adequately extracted.

### Findings
- Native extraction alone is insufficient for image-heavy PDFs.
- Tesseract OCR successfully recovers additional textual content.
- OCR output requires quality checks.
- Table and diagram structure cannot be reliably preserved by plain OCR.
- Page-level extraction quality assessment is required.

### Proposed Improvement
Implement a hybrid ingestion pipeline:
1. Native PDF text extraction.
2. Page-level extraction quality assessment.
3. Conditional page rendering.
4. OCR fallback using Tesseract.
5. OCR text validation and normalization.
6. Preserve page numbers and source metadata.
7. Continue through the existing chunking and indexing pipeline.

Status: Investigation completed; implementation pending approval.


### Additional Visual Validation

- Module 4 Lecture 15, page 4 was visually inspected.
- The original PDF page contains horizontally clipped SQL examples.
- OCR correctly recovered portions of the visible text.
- Missing SQL statement beginnings are absent from the rendered PDF itself.
- Increasing OCR resolution cannot recover content missing from the source.
- Decision: Preserve extracted text and page metadata; flag the page as low-quality evidence rather than attempting reconstruction.

Status: Source-layout limitation confirmed.


## Phase 3.2 — Extraction Quality Metadata

### Implementation
- Added page-level extraction metadata:
  - `extraction_method`: native or ocr
  - `native_char_count`: alphanumeric character count from native extraction
  - `ocr_char_count`: alphanumeric character count from OCR
  - `quality_status`: good or low
- Quality status is based on the selected text:
  - good: at least 80 alphanumeric characters
  - low: 1–79 alphanumeric characters
- Empty pages continue to be skipped.
- Added all four metadata fields to each indexed chunk's Qdrant payload.
- Preserved existing chunking, embeddings, IDs, page numbers, course metadata and visibility filters.
- OCR language remains English (`eng`).

### Validation
- Targeted ingestion tests: 9 passed.
- Full regression suite: 24 passed.
- Warnings: 2 existing Redis `setex()` deprecation warnings.
- Added a test verifying extraction metadata reaches the Qdrant payload.

### Limitations
- Existing indexed documents are not automatically updated with the new metadata.
- Metadata will be present when documents are newly indexed or reindexed.
- Empty pages are skipped and therefore do not produce Qdrant payloads.

Status: Implementation and regression testing completed.