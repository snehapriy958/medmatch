# MedMatch Engineering Notes

Technical deep dive summarizing key architectural trade-offs, verified defects resolved during stabilization and hardening, security boundaries, performance optimizations, and testing methodology.

---

## 1. Architecture Decisions and Trade-Offs

- **Polyglot boundary (Spring Boot identity + FastAPI AI workloads):** Identity management, BCrypt password hashing, RBAC user provisioning, and RSA-2048 JWT signing live in `services/auth-service`, while dense embedding generation (`all-MiniLM-L6-v2`), vector/lexical retrieval, Celery PDF ingestion, and structured LLM calls live in `services/ai-service` ([`DESIGN_DECISIONS.md`](DESIGN_DECISIONS.md)).
- **Shared PostgreSQL 17 + `pgvector` vs external vector store:** Co-locating relational entities (`hospitals`, `patients`, `trials`, `matches`) and `vector(384)` embeddings inside one ACID database guarantees transactional consistency on trial/patient CRUD and tenant isolation via SQL `WHERE hospital_id = :hospital_id` predicates without cross-store synchronization lag.
- **Two-stage retrieve-then-reason pipeline with `dense` default:** Production retrieval defaults to `RETRIEVAL_MODE=dense` (`HNSW_EF_SEARCH=100`, `SIMILARITY_THRESHOLD=0.75`), with opt-in `RETRIEVAL_MODE=hybrid` (`k=60` RRF). MedCPT Cross-Encoder (`0.5471` dev-selected `k=20`) remains harness-only because CPU inference (`~7.52s/query` at `2.66 pairs/s`) exceeds interactive latency budgets ([`RESULTS.md`](../evaluation/results/RESULTS.md) Sec. 13).

---

## 2. Significant Engineering Bugs & Root Causes

### A. BM25 Query Preprocessing Failure (Patient Vignette Dilution)
- **Symptom:** Raw TREC CT 2021 topic prose scored only **`0.2853` `nDCG@10`** (`Recall@100 = 0.1173`) under standard BM25, underperforming dense MiniLM (`0.3657`).
- **Root cause:** Multi-sentence clinical case notes repeat high-frequency clinical boilerplate (`patient`, `history`, `year-old`, `admitted`) with extreme term frequencies, drowning rare biomarker/condition terms (`EGFR`, `exon 19`, `KRAS G12C`).
- **Resolution:** Shared clinical stopword stripping + query token deduplication (`bm25_dedup_stop` in `evaluation/benchmarks/retrievers.py`) lifted BM25 `nDCG@10` from `0.2853` to **`0.4077`** (`+0.1224`), enabling hybrid RRF (`hybrid_rrf_dedup_stop`) to reach **`0.4768`** ([`trec_ct_2021_hybrid_v2.json`](../evaluation/results/trec_ct_2021_hybrid_v2.json)).

### B. Filtered HNSW Query Truncation & Slow Naive `ts_rank_cd`
- **Symptom 1 (Filtered HNSW Trap):** When partitioning `375,580` trials across 5 tenants (`40/30/18/10/2%`), PostgreSQL chose an HNSW `Nested Loop` plan on the smallest (`2%`, `7,510` rows) hospital even at selective filtering. With `hnsw.iterative_scan = off` and `ef_search = 40`, HNSW stopped after examining 40 global neighbors before post-filtering by `hospital_id`, returning **`0.97` rows on average** (`Recall@100 = 0.0097` vs exact scan, sometimes `0` trials!).
- **Resolution 1:** Raised default [`HNSW_EF_SEARCH`](../services/ai-service/app/config/settings.py#L235-L240) to `100` (clamped `>= limit`) and applied transaction-local [`HNSW_ITERATIVE_SCAN=relaxed_order`](../services/ai-service/app/repositories/matching_repository.py) on `pgvector >= 0.8`, restoring **`100.0` mean rows** and `0.9000` `Recall@100` (`0.9947` `Recall@10`) through `MatchingService` ([`trec_ct_2021_hnsw_filtered_service_verification.json`](../evaluation/results/trec_ct_2021_hnsw_filtered_service_verification.json)).
- **Symptom 2 (PostgreSQL Lexical Latency & Lack of IDF):** Naive 47-term `OR tsquery` + `ts_rank_cd(32)` matched `194,491 / 375,580` rows (`13.76s–67s+` per query, pulling hybrid below dense).
- **Resolution 2:** [`MatchingRepository.find_lexical_trials`](../services/ai-service/app/repositories/matching_repository.py) prunes common lexemes using `pg_stats.most_common_elems`, probes GIN with a `DF_CAP=3000` cap over top-18 rare non-numeric terms, and computes BM25 over `unnest(trials.search_vector)`, improving production `pgvector` hybrid `nDCG@10` from `0.3657` (`dense`) to **`0.4232`** (`p = 0.021`).

### C. Cross-Hospital Authorization & Privilege Escalation Hardening
- **Symptom:** Prior audit found missing role restrictions on public/admin edges (`AUTH_EXPOSE_DOCS` / `/users` registration) and needed strict enforcement preventing `HOSPITAL_ADMIN` accounts from minting `SYSTEM_ADMIN` users or creating users in other hospitals.
- **Resolution:** Commit [`ef4a9db`](../services/auth-service/src/main/java/com/medmatch/auth/service/UserCreationPolicy.java) extracted `UserCreationPolicy` enforcing single-tenant scoping on `HOSPITAL_ADMIN` user creation, rejected role escalation (`SYSTEM_ADMIN`), gated `/api/evaluation/*` to admin roles, verified `/api/tasks/{task_id}` against JWT `hospital_id` stored in Redis, and verified fail-closed enforcement in `tests/security/` and [`test_trial_and_matching_rbac.py`](../services/ai-service/tests/test_trial_and_matching_rbac.py).

### D. Database Migration Ordering & Kustomize Name-Reference Bug
- **Symptom 1 (Compose Race):** Both `auth-service` and `ai-service` ran schema migrations sharing `hospitals` FKs; relying on `service_started` caused race failures when `ai-migrate` ran Alembic before Flyway created `hospitals`.
- **Resolution 1:** [`docker-compose.yml`](../docker-compose.yml) decouples `auth-migrate` (`flyway/flyway:10-alpine`, `V1`–`V16`) and `ai-migrate` (`alembic upgrade head`, `0001`–`0010`) into one-shot Init jobs chained via `condition: service_completed_successfully`.
- **Symptom 2 (Kustomize Nested Base Reference Bug):** Including `infra/kubernetes` as a nested base under root [`kustomization.yaml`](../kustomization.yaml) broke Kustomize's hash-suffix rewriting on `auth-migration-sql` inside `auth-migrate-job.yaml`. Flattening resource declarations into root [`kustomization.yaml`](../kustomization.yaml) (commit `40eb85f`) and explicitly emptying `infra/kubernetes/kustomization.yaml` fixed ConfigMap volume resolution (`kubectl kustomize .`).

### E. React Asynchronous Race Conditions (`Matching.tsx`)
- **Symptom:** Switching selected patients quickly on [`Matching.tsx`](../frontend/medmatch-ui/src/pages/Matching.tsx) could allow an older `listPatientNotes(selectedPatientId)` HTTP response resolving later to overwrite notes and textarea state belonging to the newer patient, or update state after unmount.
- **Resolution:** Added per-effect `let cancelled = false` cleanup guards in [`Matching.tsx`](../frontend/medmatch-ui/src/pages/Matching.tsx#L133-L211) and [`AuthContext.tsx`](../frontend/medmatch-ui/src/context/AuthContext.tsx#L41-L73), verified by automated unit tests in [`matchingAndEval.test.tsx`](../frontend/medmatch-ui/src/test/matchingAndEval.test.tsx).

### F. Frontend Route-Level Code Splitting (`962.59 kB` -> `309.01 kB`)
- **Symptom:** Eager imports bundled `recharts` and all 9 pages into a single **`962.59 kB`** (`gzip: 276.45 kB`) Vite chunk triggering bundle-size warnings.
- **Resolution:** Commit [`c1e2c21`](../frontend/medmatch-ui/src/App.tsx) converted all page imports to `React.lazy(...)` with a shared `<Suspense fallback={<RouteFallback />}>`, reducing the initial entry bundle by **`67.9%`** to **`309.01 kB`** (`gzip: 101.36 kB`) and deferring charting (`EvaluationDashboard-Br1mO-pV.js`, `431.27 kB`) until `/evaluation` is visited.

### G. Cross-Platform Dataset Checksum Portability (`.gitattributes`)
- **Symptom:** Cloning on Windows with `core.autocrlf=true` caused `tests/dataset` SHA-256 verification to fail on LF/CRLF line-ending conversion.
- **Resolution:** Commit `ae68016` scoped explicit `text eol=lf` (`data/splits/*.jsonl`, `data/manifests/*`) and `text eol=crlf` (`data/fixtures/*.json`) rules in [`.gitattributes`](../.gitattributes), yielding `10/10` exact SHA-256 matches on fresh clones.

---

## 3. Security Design, Performance & Testing Summary

- **Security Boundaries:** RS256 signed JWTs (`private.pem` mounted only into `auth-service`, `public.pem` distributed to `ai-service`), strict CSP & framing headers in [`nginx.conf`](../infra/docker/nginx.conf), `runAsNonRoot` + `drop: ["ALL"]` + `NetworkPolicy` in [`infra/kubernetes/`](../infra/kubernetes/), PDF magic-byte/size validation, and prompt-injection trial-ID allowlisting. Residual gaps (`iss`/`aud` claims, `localStorage` bearer trade-off, upstream base-image CVEs, `nginx` `/api/ai/metrics` path) are transparently documented in [`SECURITY.md`](../SECURITY.md) and [`docs/security/security-policy.md`](security/security-policy.md).
- **Evaluation Methodology:** Seeded `dev`/`test` topic splits (`seed=42`), exact `trec_eval`/`ir_measures` linear `nDCG@10` parity, non-parametric bootstrap `95%` CIs, balanced Stage-2 LLM evaluation with deterministic disk cache, and clinical abstention guardrails (`RESULTS.md`).
- **Testing & Reproducibility:** Layered verification across `738` active unit/integration tests (`195` AI unit, `3` Testcontainers Postgres/Redis, `425` active root tests across safety/grounding/dataset/security/evaluation/retrieval, `100` Java JUnit 5, `15` Vitest/RTL), `23`-step Compose E2E smoke + Playwright UI checks, and clean-clone Docker Compose bootstrap testing documented in [`docs/TESTING_POLICY.md`](TESTING_POLICY.md).
