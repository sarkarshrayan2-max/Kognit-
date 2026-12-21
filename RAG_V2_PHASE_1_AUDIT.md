# KOGNIT RAG v2 — Complete Architecture Audit, Implementation Status & Roadmap

## 1. Project Overview

- **Project:** KOGNIT
- **Version:** RAG v2
- **Branch:** `feature/rag-accuracy-v2`
- **Application:** FastAPI + LangGraph + Qdrant
- **Database:** PostgreSQL
- **Session and state management:** Redis
- **Vector collection:** `ecs_knowledge_base`
- **Audit status:** Findings documented
- **Implementation status:** In progress
- **Current focus:** Retrieval optimization

### Git Checkpoints

- Audit document references baseline commit: `1d51d61`.
- Retrieval evaluation checkpoint: `5fa9c8b`.
- Commit message: `Add RAG retrieval baseline evaluation`.

The relationship between these commits and the current remote branch must be verified before further implementation.

---

# 2. Verified Application Architecture

The existing RAG pipeline follows this execution flow:

1. Chat API receives the question.
2. LangGraph condenses the query.
3. Intent routing occurs.
4. Long-term memory is retrieved.
5. Hybrid retrieval executes.
6. Dense and sparse candidates are combined using Reciprocal Rank Fusion (RRF).
7. BGE cross-encoder reranks candidates.
8. CRAG evaluates retrieval and routing.
9. Context and citations are assembled.
10. LLM generates a streaming response.
11. Response is finalized and persisted.

### Existing Architecture Components

- FastAPI application.
- LangGraph orchestration.
- Qdrant vector database.
- PostgreSQL durable conversation storage.
- Redis session and context management.
- Dense embedding retrieval.
- Sparse BM25 retrieval.
- RRF candidate fusion.
- Cross-encoder reranking.
- CRAG retrieval evaluation.
- Conditional web fallback.
- Streaming LLM generation.
- Citation construction and persistence.

---

# 3. Phase 1 — Architecture Audit

## Status

**AUDIT FINDINGS DOCUMENTED**

The API, ingestion, retrieval, CRAG, prompt, generation, citation and persistence components were inspected.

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

## Additional Findings — Part 3

| ID | Finding | Priority |
|---|---|---|
| A20 | Retrieved content lacks explicit untrusted-content boundaries | High |
| A21 | No structured claim-to-source citation mapping | High |
| A22 | No explicit multi-part answer completeness requirement | High |
| A23 | No post-generation answer verification | High |
| A24 | Source instructions duplicated across prompts | Medium |

## Additional Findings — Part 4

| ID | Finding | Priority |
|---|---|---|
| A25 | Citation metadata is not independently validated before persistence | High |
| A26 | Generation failures can be returned and persisted as normal assistant answers | High |

---

# 4. Verified Existing Strengths

The following capabilities are already implemented and should be preserved unless controlled experiments demonstrate a reason to change them.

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

Existing implementation includes:

- Lexical overlap guard.
- Semantic score thresholds.
- Multiple supporting chunks considered.
- LLM-based course-scope classification.
- Conditional web fallback.

Remaining limitations:

- Threshold calibration is unverified.
- No explicit multi-part evidence sufficiency check.
- No dedicated contradictory-evidence outcome.

## Citation Pipeline

Existing capabilities:

- Citations constructed from retrieved chunk metadata.
- Source filename preserved.
- Original page metadata preserved when available.
- Document IDs included.
- Course-document URLs constructed from document IDs.
- Web citations use stored source URLs.
- Citation metadata transmitted through SSE.
- Citation metadata persisted in PostgreSQL JSONB.
- Session retrieval returns stored message metadata.

### Citation Limitations

- Missing pages can become `?`.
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

## Existing Test Coverage

Existing tests cover:

- SSE.
- Retrieval.
- CRAG citation construction.
- Sessions.
- Some failure recovery.

Additional automated coverage is needed for:

- Full RAG evaluation dataset.
- Citation correctness evaluation.
- Page validation.
- Claim-level grounding.
- Multi-part completeness.
- Contradictory evidence.
- End-to-end answer verification.

---

# 5. Current Models and Configuration

## Models

| Component | Model |
|---|---|
| Dense embedding | `BAAI/bge-large-en-v1.5` |
| Sparse retrieval | `Qdrant/bm25` |
| Cross-encoder reranker | `BAAI/bge-reranker-large` |
| LLM | `qwen/qwen3.8-27b` |

## Previously Audited Retrieval Defaults

| Parameter | Value |
|---|---:|
| Chunk size | 700 characters |
| Chunk overlap | 70 characters |
| Candidate limit | 10 |
| RRF constant | 60 |
| Default final chunks | 3 |

**Configuration distinction:** These are the previously audited application defaults. The retrieval diagnostic currently uses `candidate_limit=20` and requests `top_k=20`. Experimental evaluation must distinguish diagnostic settings from production defaults.

---

# 6. PDF Extraction and OCR Investigation

## Environment

- OS: macOS.
- Package manager: MacPorts.
- Tesseract: 5.5.5.
- OCR language: English (`eng`).
- PDF renderer: Poppler 26.12.0.

## Test Results

### Module 2 Lecture 10–11

- Native extraction is poor.
- OCR recovers SQL queries, table names and values.
- SQL identifiers and table alignment contain recognition errors.

### Module 3 Lecture 12

- Native extraction is poor.
- OCR recovers relational calculus definitions and classification.
- Diagram structure is only partially represented.

### Module 4 Lecture 15

- Native extraction is very poor.
- OCR recovers the aggregation function heading.
- Diagram details are not adequately extracted.

## Investigation Findings

- Native extraction alone is insufficient for image-heavy PDFs.
- Tesseract OCR successfully recovers additional textual content.
- OCR output requires quality checks.
- Table and diagram structure cannot be reliably preserved by plain OCR.
- Page-level extraction quality assessment is required.

## Hybrid Ingestion Pipeline

The proposed approach:

1. Native PDF text extraction.
2. Page-level extraction quality assessment.
3. Conditional page rendering.
4. OCR fallback using Tesseract.
5. OCR text validation and normalization.
6. Preserve page numbers and source metadata.
7. Continue through existing chunking and indexing.

## Additional Visual Validation

- Module 4 Lecture 15, page 4 was visually inspected.
- The original PDF page contains horizontally clipped SQL examples.
- OCR correctly recovered portions of the visible text.
- Missing SQL statement beginnings are absent from the rendered PDF itself.
- Increasing OCR resolution cannot recover content missing from the source.

### Decision

Preserve extracted text and page metadata. Flag the page as low-quality evidence rather than attempting reconstruction.

---

# 7. Phase 3.2 — Extraction Quality Metadata

## Status

**IMPLEMENTED AND TESTED**

Page-level extraction quality metadata has been added to the ingestion pipeline.

## Metadata Fields

| Field | Description |
|---|---|
| `extraction_method` | `native` or `ocr` |
| `native_char_count` | Alphanumeric character count from native extraction |
| `ocr_char_count` | Alphanumeric character count from OCR |
| `quality_status` | `good` or `low` |

## Quality Classification

Based on the selected extracted text:

- `good`: at least 80 alphanumeric characters.
- `low`: 1–79 alphanumeric characters.
- Empty pages continue to be skipped.

## Implementation Details

- All four metadata fields are included in each indexed chunk's Qdrant payload.
- Existing chunking logic preserved.
- Existing embeddings preserved.
- Existing IDs preserved.
- Original page numbers preserved.
- Course metadata preserved.
- Visibility filters preserved.
- OCR language remains English (`eng`).

## Validation

- Targeted ingestion tests: **9 passed**.
- Full regression suite: **24 passed**.
- Warnings: 2 existing Redis `setex()` deprecation warnings.
- Added a test verifying extraction metadata reaches the Qdrant payload.

## Limitations

- Existing indexed documents are not automatically updated with the new metadata.
- Metadata will be present when documents are newly indexed or reindexed.
- Empty pages are skipped and therefore do not produce Qdrant payloads.

---

# 8. Retrieval Evaluation — Baseline Establishment

## Status

**BASELINE EVALUATION COMPLETED**

A dedicated retrieval diagnostic script was created:

`evaluation/diagnose_retrieval.py`

The diagnostic evaluates retrieval and reranking results against a manually validated ground-truth dataset.

## Evaluation Dataset

Path:

`evaluation/dataset/rag_eval_v1.jsonl`

- Total dataset records: 120.
- Target evaluation records: 20.

| Group | IDs | Questions |
|---|---|---:|
| S-series | S01–S10 | 10 |
| R-series | R01–R10 | 10 |
| Total | | 20 |

All 20 target questions are marked answerable.

## Ground-Truth Validation

Source documents:

- `Sample_COA.pdf`
- `Module3_Lecture12.pdf`

The relevant page labels for S09 and S10 were manually checked against the source PDF content and corrected.

Final labels:

- S09: `[3, 6, 7, 8]`
- S10: `[6, 9, 10, 11]`

No other target labels were changed during this correction.

## Diagnostic Information

The evaluation script reports:

- Query ID.
- Retrieved chunks.
- Retrieval rank.
- Rerank rank.
- Rerank score.
- Page number.
- Chunk information.
- Relevant-result indicators.
- Best relevant rank per query.
- Aggregate retrieval metrics.

A `retrieval_rank` metadata field was added to the retrieval results to make original retrieval positions available to the diagnostic.

This instrumentation does not intentionally change candidate selection, RRF scoring, cross-encoder scoring or final result ordering.

## Evaluation Metrics

- Hit@1.
- Hit@3.
- Hit@5.
- Hit@10.
- Mean Reciprocal Rank (MRR).
- Average first relevant rank.

## Corrected Baseline Results

### Overall

| Metric | Result |
|---|---:|
| Total queries | 20 |
| Hit@1 | 70% |
| Hit@3 | 100% |
| Hit@5 | 100% |
| Hit@10 | 100% |
| MRR | 0.8333 |
| Average first relevant rank | 1.40 |

### S-Series

| Metric | Result |
|---|---:|
| Queries | 10 |
| Hit@1 | 70% |
| Hit@3 | 100% |
| Hit@5 | 100% |
| Hit@10 | 100% |
| MRR | 0.8500 |
| Average first relevant rank | 1.30 |

### R-Series

| Metric | Result |
|---|---:|
| Queries | 10 |
| Hit@1 | 70% |
| Hit@3 | 100% |
| Hit@5 | 100% |
| Hit@10 | 100% |
| MRR | 0.8167 |
| Average first relevant rank | 1.50 |

## Baseline Interpretation

The initial retrieval baseline is strong.

- All 20 queries retrieve at least one relevant result within the top 3.
- 14 of 20 queries retrieve a relevant result at rank 1.
- Six queries have their first relevant result at rank 2 or 3.
- MRR of 0.8333 indicates that relevant results generally appear near the top.

### Main Optimization Objective

Improve Hit@1 and MRR without sacrificing Hit@3.

The baseline is an experimental reference, not a guarantee of generalization across all courses and document types.

The 20-query evaluation set should eventually be expanded.

---

# 9. Phase 2 — Retrieval Optimization

## Status

**PENDING — NEXT IMPLEMENTATION PHASE**

The retrieval architecture is already functional. The objective is to improve ranking quality without unnecessarily rewriting the pipeline.

## Existing Retrieval Pipeline

1. Dense retrieval.
2. Sparse BM25 retrieval.
3. RRF fusion.
4. Candidate deduplication.
5. Candidate selection.
6. BGE cross-encoder reranking.
7. Final result ranking.

## Planned Experiments

### Experiment 1 — Candidate Pool Size

Test different candidate pool sizes while keeping the other retrieval components unchanged.

Proposed values:

- 20.
- 40.
- 60.

Keep the following constant:

- Same evaluation dataset.
- Same query set.
- Same reranker.
- Same RRF formula.
- Same embedding models.
- Same final `top_k`.
- Same relevance labels.

Compare:

- Hit@1.
- Hit@3.
- MRR.
- Average first relevant rank.

The experiment should initially be performed in a separate evaluation script without modifying production retrieval behavior.

### Experiment 2 — RRF Evaluation

Investigate whether the existing RRF configuration produces optimal candidate ordering.

Evaluate:

- RRF constant.
- Dense and sparse ranking contribution.
- Candidate fusion behaviour.
- Deduplication correctness.

Preserve existing RRF deduplication.

### Experiment 3 — Reranker Evaluation

Investigate:

- Cross-encoder ranking effectiveness.
- Whether the reranker improves on initial retrieval ordering.
- Whether the candidate pool contains sufficient relevant evidence.
- Whether reranking introduces regressions.

Avoid query-specific tuning without broader evidence.

### Experiment 4 — Retrieval Parameter Optimization

After individual experiments:

- Select the best candidate pool configuration.
- Validate fusion settings.
- Validate reranker configuration.
- Compare against the original baseline.

## Acceptance Criteria

- Hit@1 should improve beyond 70%.
- MRR should improve beyond 0.8333.
- Hit@3 should remain at 100% on the current evaluation set.
- No unexplained regressions.
- Improvements must be validated on a broader evaluation dataset before making general performance claims.

---

# 10. Phase 3 — Remaining Ingestion Improvements

## Status

**PARTIALLY COMPLETED**

OCR and extraction quality metadata are implemented. Further structural improvements remain.

| Task | Priority | Status |
|---|---|---|
| Native PDF extraction | High | Implemented |
| Conditional OCR fallback | High | Implemented |
| Page-level extraction metadata | High | Implemented |
| Preserve original page numbers | High | Implemented |
| Structure-aware chunking | High | Pending |
| Heading hierarchy preservation | Medium | Pending |
| Explicit table extraction strategy | High | Pending |
| Better SQL/code structure preservation | High | Pending |
| Improved handling of diagrams | Medium | Pending |
| Low-quality evidence handling | High | Partially addressed |

## Planned Improvements

### Structure-Aware Chunking

Move beyond purely character-based chunking.

Investigate:

- Heading-aware chunk boundaries.
- Paragraph-aware chunk boundaries.
- Section preservation.
- SQL statement preservation.
- Code block preservation.
- Avoiding splits in meaningful definitions and explanations.

### Table Extraction

Investigate dedicated table extraction methods.

Requirements:

- Preserve row and column relationships.
- Retain headers.
- Preserve cell values.
- Avoid flattening unrelated table content into ambiguous text.
- Preserve source page metadata.

### Metadata Improvements

Potential metadata additions:

- Section title.
- Heading hierarchy.
- Content type.
- Table identifier.
- Extraction confidence or quality details.

These changes must preserve existing IDs, document metadata, page numbers, course metadata and visibility filters unless a migration is explicitly designed.

---

# 11. Phase 4 — CRAG Improvements

## Status

**PENDING**

The existing CRAG pipeline contains lexical and semantic checks, supporting chunk evaluation and conditional web fallback.

The objective is to make evidence sufficiency and routing decisions more reliable.

## Planned Improvements

| Task | Priority |
|---|---|
| Calibrate semantic thresholds | Critical |
| Evaluate lexical overlap thresholds | High |
| Multi-part evidence sufficiency checks | High |
| Contradictory evidence detection | High |
| Improve course-scope classification | Medium |
| Validate conditional web fallback | High |

## Implementation Goals

### Threshold Calibration

Calibrate thresholds against a representative evaluation dataset.

Avoid arbitrary threshold adjustments based on individual queries.

### Multi-Part Evidence Sufficiency

For questions containing multiple requirements:

- Identify individual question components.
- Check evidence coverage for each component.
- Avoid marking a query fully supported when only one part is covered.

### Contradictory Evidence

Introduce an explicit outcome for conflicting evidence.

The system should distinguish:

- Sufficient supporting evidence.
- Insufficient evidence.
- Contradictory evidence.
- Out-of-scope questions.

### Evaluation

Measure:

- Evidence sufficiency accuracy.
- False-positive support decisions.
- False-negative rejection decisions.
- Correct web fallback decisions.

---

# 12. Phase 5 — Citation and Answer Reliability

## Status

**PENDING**

The existing citation construction and persistence pipeline is implemented, but independent verification is missing.

## Planned Improvements

| Task | Priority |
|---|---|
| Document existence validation | Critical |
| Page existence validation | Critical |
| Citation metadata validation | High |
| Claim-to-source mapping | High |
| Claim-level citation support verification | Critical |
| Post-generation answer verification | High |
| Multi-part answer completeness | High |
| Generation failure distinction | High |
| Untrusted-content boundaries | High |

## Citation Validation

Before citations are persisted or returned:

- Verify that document IDs exist.
- Verify that referenced pages are valid.
- Validate constructed document URLs.
- Reject or flag invalid citation metadata.
- Preserve valid web source URLs.

## Claim-to-Source Mapping

Introduce a structured relationship between answer claims and retrieved evidence.

Each supported claim should be traceable to relevant source passages.

The system should not assume that the presence of a citation automatically proves that the cited passage supports the claim.

## Post-Generation Verification

Introduce a verification stage after answer generation.

Evaluate:

- Whether generated claims are supported by retrieved evidence.
- Whether citations support their associated claims.
- Whether important question components have been answered.
- Whether unsupported claims are present.
- Whether contradictory evidence was ignored.

## Multi-Part Completeness

The system should identify all requested components of a question and verify that the final answer addresses them.

Incomplete answers should not automatically be treated as fully grounded answers.

## Generation Failure Handling

Generation failures should be distinguishable from successful assistant responses.

Errors should not be silently persisted as normal completed answers.

## Untrusted Content Boundaries

Retrieved document content must be treated as evidence rather than executable instructions.

Introduce clear boundaries between:

- System instructions.
- User instructions.
- Retrieved document content.
- Web content.
- Long-term memory.

---

# 13. Phase 6 — Architecture and Configuration Improvements

## Status

**PENDING**

| ID | Task | Priority |
|---|---|---|
| A06 | Standardize configuration access | Medium |
| A07 | Evaluate lazy model initialization | Medium |
| A09 | Consolidate implementation where justified | Low |
| A11 | Centralize Tavily configuration | Medium |
| A12 | Improve Redis context failure handling | Medium |
| A17 | Review document-global chunk index | Low |
| A24 | Reduce duplicated prompt instructions | Medium |
| A26 | Improve generation failure handling | High |

## Planned Work

### Configuration

- Centralize environment and API-key access.
- Avoid separate configuration access patterns.
- Keep sensitive credentials outside source code.

### Model Initialization

Evaluate lazy model initialization to reduce unnecessary startup cost and improve resource management.

Preserve caching and model reuse.

### Redis Context Handling

Ensure conversation context failures are explicit and observable.

Avoid silently degrading conversation quality when context cannot be recovered.

### Prompt Consolidation

Reduce duplicated instructions across system and user prompts.

Preserve existing source distinctions and evidence restrictions.

### Module Organization

Refactor consolidated or empty modules only when there is a clear maintainability benefit.

Avoid unnecessary structural changes.

---

# 14. Phase 7 — Automated Testing and Evaluation

## Status

**PARTIALLY COMPLETED**

Existing regression coverage and retrieval baseline evaluation are established.

## Current Test Status

| Test category | Current status |
|---|---|
| Existing regression suite | 24 passed |
| Targeted ingestion tests | 9 passed |
| Extraction metadata payload test | Passed |
| Retrieval diagnostic | Implemented |
| Retrieval ground-truth validation | Completed |
| Citation correctness evaluation | Pending |
| Page validation tests | Pending |
| Claim-level grounding evaluation | Pending |
| Multi-part completeness tests | Pending |
| Contradictory evidence tests | Pending |
| End-to-end answer verification | Pending |

## Planned Evaluation Dataset Expansion

The current evaluation dataset contains 120 records, with 20 selected target questions used for the initial baseline.

Expand evaluation coverage across:

- Multiple courses.
- Different PDF structures.
- Text-heavy documents.
- Image-heavy documents.
- SQL and code examples.
- Tables.
- Definition-based questions.
- Multi-part questions.
- Questions requiring evidence from multiple pages.
- Unanswerable questions.
- Contradictory or ambiguous evidence.

## Planned Evaluation Categories

### Retrieval Evaluation

- Hit@K.
- MRR.
- Average first relevant rank.
- Recall@K.

### CRAG Evaluation

- Evidence sufficiency accuracy.
- Routing accuracy.
- False-positive support rate.
- False-negative rejection rate.

### Answer Evaluation

- Correctness.
- Completeness.
- Groundedness.
- Citation correctness.
- Unsupported claim rate.

### Reliability Evaluation

- Ingestion failures.
- Retrieval failures.
- Generation failures.
- Persistence failures.
- Streaming failures.

---

# 15. Recommended Implementation Order

The following is the proposed execution sequence.

| Order | Phase | Main objective | Status |
|---:|---|---|---|
| 1 | Architecture audit | Identify existing strengths and weaknesses | Completed |
| 2 | OCR and extraction metadata | Improve PDF extraction reliability | Completed |
| 3 | Retrieval baseline | Establish measurable starting performance | Completed |
| 4 | Retrieval optimization | Improve ranking and retrieval quality | Next |
| 5 | Structure-aware ingestion | Preserve document structure | Pending |
| 6 | CRAG calibration | Improve evidence sufficiency decisions | Pending |
| 7 | Citation verification | Ensure source references are valid and supported | Pending |
| 8 | Answer verification | Improve grounding and completeness | Pending |
| 9 | Architecture cleanup | Improve maintainability and reliability | Pending |
| 10 | Expanded evaluation | Validate end-to-end improvements | Pending |

---

# 16. Development and Change Management Rules

The following rules should be followed throughout RAG v2 development.

1. Inspect existing implementations before changing them.
2. Preserve working architecture unless evidence justifies modification.
3. Change one major variable at a time.
4. Avoid arbitrary parameter tuning.
5. Do not overfit to individual evaluation queries.
6. Maintain a reproducible baseline.
7. Run targeted tests after individual changes.
8. Run regression tests after meaningful implementation changes.
9. Compare experiment metrics against the original baseline.
10. Preserve existing course filters and visibility constraints.
11. Preserve document IDs and source page metadata.
12. Avoid introducing unnecessary dependencies.
13. Avoid modifying unrelated files.
14. Document implementation decisions and measured results.
15. Commit stable checkpoints before major changes.

---

# 17. Current Project Status

## Completed

- Architecture audit.
- Findings A01–A26 documented.
- Existing architecture and strengths inspected.
- PDF OCR investigation.
- Native extraction and OCR fallback implementation.
- Page-level extraction quality metadata.
- Qdrant payload metadata integration.
- Targeted ingestion tests.
- Full regression test run.
- Retrieval evaluation dataset preparation.
- Ground-truth validation and correction.
- Retrieval diagnostic implementation.
- Initial retrieval baseline measurement.
- Baseline evaluation commit created.

## In Progress

- Phase 1 documentation and checkpoint reconciliation.
- Retrieval improvement planning.

## Pending

- Candidate pool experiments.
- RRF optimization.
- Reranker optimization.
- Expanded retrieval evaluation.
- Structure-aware chunking.
- Heading hierarchy preservation.
- Table extraction.
- CRAG threshold calibration.
- Multi-part evidence sufficiency.
- Contradictory evidence handling.
- Citation verification.
- Claim-to-source mapping.
- Answer verification.
- Configuration improvements.
- Reliability improvements.
- Expanded automated testing.
- Final end-to-end evaluation.

---

# 18. Immediate Next Steps

## Step 1 — Verify Git State

Confirm:

- Current branch.
- Latest commit.
- Working tree status.
- Relationship between the audit checkpoint and evaluation checkpoint.

## Step 2 — Begin Retrieval Optimization

Use the existing corrected baseline.

First experiment:

- Candidate limits: 20, 40 and 60.
- Keep all other retrieval parameters unchanged.
- Use the same 20 target questions.
- Keep final `top_k=20`.
- Run experiments separately from production retrieval code.

## Step 3 — Compare Results

Compare each experiment against:

| Metric | Original baseline |
|---|---:|
| Hit@1 | 70% |
| Hit@3 | 100% |
| Hit@5 | 100% |
| Hit@10 | 100% |
| MRR | 0.8333 |
| Average first relevant rank | 1.40 |

## Step 4 — Accept or Reject Changes

Only retain changes that demonstrate measurable improvement without unexplained regressions.

## Step 5 — Continue to the Next Component

After retrieval optimization, proceed to structure-aware ingestion, CRAG calibration, citation verification and answer verification.

---

# 19. Overall Objective

The objective of KOGNIT RAG v2 is to build a reliable, evidence-grounded academic RAG system.

The system should:

- Retrieve relevant information accurately.
- Preserve document structure and page references.
- Recognize insufficient or contradictory evidence.
- Answer all parts of a question.
- Ground generated claims in retrieved sources.
- Verify citations before returning answers.
- Handle ingestion, retrieval and generation failures reliably.
- Preserve conversation context.
- Maintain reproducible evaluation and regression testing.

**Current milestone: Retrieval optimization, starting from the validated baseline.**

The existing architecture should be improved systematically rather than rewritten without evidence.

**End of current project status document.**




# 20. AI Agent Execution Instructions

## Role

The AI coding agent acts as the primary implementation and engineering assistant for KOGNIT RAG v2.

The agent must use this document as the project context and development roadmap.

## Before Starting Any Task

1. Read this document completely.
2. Inspect the current Git branch and working tree.
3. Inspect the relevant source code before modifying it.
4. Understand existing dependencies and execution flow.
5. Identify the specific finding or improvement being addressed.
6. Establish the expected behaviour and validation criteria.

## Implementation Rules

1. Do not rewrite existing architecture without justification.
2. Preserve working functionality.
3. Avoid unrelated modifications.
4. Implement one major change at a time.
5. Do not modify multiple retrieval variables in a single experiment.
6. Do not overfit to individual evaluation queries.
7. Preserve existing document IDs, metadata and visibility filters.
8. Do not remove existing tests to make changes pass.
9. Avoid unnecessary dependencies.
10. Do not claim an implementation is complete without testing it.

## Evaluation Rules

For retrieval modifications:

- Run the same evaluation dataset.
- Compare results against the original baseline.
- Report Hit@1, Hit@3, Hit@5, Hit@10, MRR and average first relevant rank.
- Explain improvements and regressions.
- Preserve the original baseline for comparison.

Original retrieval baseline:

- Hit@1: 70%.
- Hit@3: 100%.
- Hit@5: 100%.
- Hit@10: 100%.
- MRR: 0.8333.
- Average first relevant rank: 1.40.

For other components, define suitable targeted tests before implementation.

## Testing Requirements

After each implementation:

1. Run relevant targeted tests.
2. Run regression tests when appropriate.
3. Inspect errors and warnings.
4. Verify that existing functionality remains intact.
5. Report exact test results.

## Reporting Requirements

After each task, report:

- Finding or objective addressed.
- Files inspected.
- Files modified.
- Implementation details.
- Tests executed.
- Test results.
- Evaluation results, where applicable.
- Remaining limitations.
- Recommended next step.

## Git and Checkpoint Rules

- Never overwrite uncommitted user changes.
- Never reset or discard user changes without explicit authorization.
- Do not push or commit without user authorization.
- Create logical checkpoints after validated implementation milestones.
- Keep experimental code separate from production code when practical.

## Execution Principle

Work sequentially through the documented roadmap.

Do not jump to unrelated findings while an active implementation task is being validated.

The agent should prioritize correctness, reproducibility, maintainability and measurable improvements over making large numbers of changes quickly.