# MedMatch 2–3 Minute Walkthrough & Demonstration Script

> **Notice:** Use an isolated synthetic tenant (`HOSPITAL_ADMIN` / `SYSTEM_ADMIN` via [`scripts/bootstrap_dev_admin.py`](../scripts/bootstrap_dev_admin.py)) and synthetic patient/protocol fixtures exclusively. Do not enter real patient information. UI capabilities are illustrated via static screenshots under [`docs/assets/screenshots/`](assets/screenshots/); no recorded video artifact is bundled.

## 0:00 – 0:25 | The Problem & Architecture
- **Problem:** Matching oncology patients against hundreds of unstructured inclusion/exclusion criteria is slow and error-prone if done purely manually or with naive keyword matching.
- **Design:** Split Spring Boot (`auth-service`, RS256 JWTs, hospital tenants, Flyway `V1`–`V16`) from Python FastAPI + Celery (`ai-service`, retrieval, document parsing, eligibility reasoning, Alembic `0001`–`0010`), sharing PostgreSQL 17 + `pgvector 0.8.5` so vector search and tenant isolation happen in one transactional database.
- **Show:** `01-login.png` and `02-system-dashboard.png` (`System Overview` health checks `UP` across auth, AI service, PostgreSQL, Redis, and vector search).

## 0:25 – 0:55 | Multi-Tenant Hospital Administration & Trial Ingestion
- Switch to a `HOSPITAL_ADMIN` account (`03-hospital-admin-dashboard.png` — `Hospital Overview`).
- Open **Clinical Trials** (`05-clinical-trials.png`) and walk through adding or uploading a protocol PDF (`POST /api/trials/upload`): FastAPI validates `%PDF-` magic bytes and size limits, records tenant ownership metadata in Redis, and enqueues a Celery worker task to extract criteria and embed them (`all-MiniLM-L6-v2`, 384-d).
- Open **Patients** (`04-patients-management.png`) showing synthetic oncology profiles and clinical notes scoped strictly to the authenticated hospital.

## 0:55 – 1:40 | Patient Matching, Eligibility Reasoning & Fail-Safe Abstention
- Open **AI Matching** -> **Search** (`06-matching-search.png`): run semantic vector search against the hospital's trials, displaying representative criteria and cosine distance scores (`<= 0.75`). Note that production defaults to `RETRIEVAL_MODE=dense` and supports opt-in `RETRIEVAL_MODE=hybrid` (dense + Postgres `search_vector` SQL BM25 via RRF `k=60`).
- Switch to **Evaluate** (`07-eligibility-results.png` — *deterministic demonstration using mocked LLM output*) to inspect criterion-level verdicts:
  - **`Eligible`** trial shows matched inclusion criteria backed by verbatim substring `evidence_quote` grounding badges.
  - **`Possibly Eligible`** trial demonstrates intentional fail-safe abstention when a protocol requires lab values (`AST/ALT`, `bilirubin`) omitted from the patient note — surfacing `missing_information` rather than guessing `Eligible`.
  - Mention post-processing validation: hallucinated, duplicate, or omitted trial IDs collapse safely to `Possibly Eligible` (`confidence=0.0`).

## 1:40 – 2:05 | Security Isolation & Engineering Safeguards
- Explain tenant boundaries: `hospital_id` and `role` come strictly from verified RS256 JWT claims, never request query/body parameters on tenant endpoints (`UserCreationPolicy.java`, `deps.py`, `matching_repository.py`).
- Cross-hospital `/api/patients/{id}`, `/api/trials/{id}`, `/api/tasks/{task_id}`, and privilege-escalation role attempts fail closed (`401`/`403`/`404`).

## 2:05 – 2:40 | Retrieval Benchmarks, HNSW Scaling & Release Engineering
- Open **Evaluation & Benchmarks** (`08-evaluation-dashboard.png`), explaining that the UI reads committed evaluation artifacts (`evaluation/results/`).
- Highlight three engineering findings:
  1. On `375,580` TREC CT 2021 trials (`45` held-out test topics), query deduplication + clinical stopword removal raised BM25 `nDCG@10` from `0.2853` to `0.4077`, and in-memory hybrid RRF reached `0.4768`; in PostgreSQL `MatchingService`, hybrid retrieval improved `nDCG@10` from `0.3657` (`dense`) to `0.4232` (`p = 0.021`, 95% CI `[0.0113, 0.1026]`).
  2. Indexing `375,580` embeddings with HNSW (`ef_search=100`) cut raw scan median latency from `134.04 ms` to `7.69 ms`, while enabling `pgvector 0.8.5` `hnsw.iterative_scan=relaxed_order` fixed severe row truncation on small 2%-selectivity hospital tenants (`0.97` -> `100.0` mean rows).
  3. Automated verification spans `738` active unit/integration tests across Python (`623`), Java (`100`), and Vitest/RTL (`15`), plus isolated Docker E2E, Playwright smoke, Trivy, and Gitleaks gates.

## Close
- Remind viewers that MedMatch is an open-source portfolio **research decision-support prototype**, not HIPAA-certified production software or a medical device.
