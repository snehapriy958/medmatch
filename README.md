# MedMatch

Multi-tenant clinical trial decision-support prototype combining Spring Boot RS256 authentication, FastAPI + Celery semantic/hybrid trial retrieval over PostgreSQL + `pgvector`, and criterion-level LLM eligibility reasoning with verbatim evidence grounding and fail-safe abstention.

> **Research Prototype Disclaimer:** MedMatch is clinical trial matching decision-support software for engineering and research evaluation. It is **not** HIPAA-certified, clinically validated, or a certified medical device.

---

## Key Verified Engineering Metrics

- **Hybrid Retrieval Quality (TREC CT 2021, `375,580` trials, `n = 45` held-out test topics):** Query deduplication + clinical stopword removal raised BM25 `nDCG@10` from **`0.2853` to `0.4077`**, and the evaluation harness hybrid RRF reached **`0.4768`**. Inside production PostgreSQL (`MatchingService`), enabling opt-in hybrid retrieval improved `nDCG@10` from **`0.3657`** (`dense`) to **`0.4232`** (**`p = 0.021`**, 95% CI **`[0.0113, 0.1026]`**, uncorrected paired bootstrap).
- **HNSW Vector Scaling & Filtered Multi-Tenant Fix (`pgvector 0.8.5`, `375,580` rows):** Adding HNSW indexing (`ef_search=100`) cut raw vector scan median latency from **`134.04 ms` to `7.69 ms`** (`Recall@10 = 0.9680`); enabling transaction-local `hnsw.iterative_scan=relaxed_order` recovered small-tenant (`2%` selectivity) filtered retrieval from **`0.97` to `100.0` mean returned rows**.
- **Eligibility Abstention & Ranking (Stored Gemini 2.5 Flash Caches):** Baseline evaluation recorded **`0/125`** false-`Eligible` predictions across balanced `test` slices (`1/170` including `dev`), while ranking via tier + confidence raised `Eligible` vs `Not Eligible` AUROC from **`0.7173` to `0.9031`** (TREC CT 2021) and **`0.7168` to `0.8534`** (SIGIR 2016).
- **Frontend Bundle Optimization:** Route-level `React.lazy` splitting cut initial entry JavaScript payload by **`67.9%`**, from **`962.59 kB`** (`276.45 kB` gzip) down to **`309.01 kB`** (`101.36 kB` gzip).
- **Automated Quality Gate:** **`779`** active distinct unit/integration tests across Python **`659`** (`230` AI service unit tests at `81.39%` coverage, `3` Testcontainers Postgres/pgvector/Redis tests, and `426` root active tests), Java **`101`**, and Vitest/RTL **`19`**, alongside a 23-step isolated Docker Compose E2E suite (deterministic mocked LLM evaluation + live Celery/Postgres/Redis), browser UI verification, Trivy (`0` CRITICAL/HIGH on lockfiles/manifests), and Gitleaks checks. [`.github/workflows/ci.yaml`](.github/workflows/ci.yaml) configures all `779` unit/integration tests (including enforced Testcontainers execution with `MEDMATCH_REQUIRE_CONTAINER_TESTS=1`).

---

## 1. Problem Statement

Screening patients against clinical trial protocols requires matching unstructured clinical notes across hundreds of granular inclusion and exclusion criteria while enforcing strict multi-tenant data isolation. Pure lexical keyword search over verbose clinical prose suffers from query-term dilution, pure dense embeddings miss exact biomarker/drug terminology, and forcing an LLM to guess when critical lab or imaging records are missing creates unsafe false-positive eligibility verdicts. MedMatch addresses this with a bounded **retrieve-then-reason** pipeline built inside a hospital-isolated relational + vector database architecture.

---

## 2. Technology Stack

| Layer | Technologies |
|---|---|
| **Identity & Admin Service** (`services/auth-service`) | Java 21, Spring Boot 4.1 / Spring Security, Flyway (`V1`–`V16`), Nimbus JOSE+JWT (`RS256`), PostgreSQL JDBC, Micrometer Prometheus |
| **AI & Retrieval Service** (`services/ai-service`) | Python 3.12 / 3.13, FastAPI, SQLAlchemy, Alembic (`0001`–`0010`), `pgvector 0.8.5`, Sentence-Transformers (`all-MiniLM-L6-v2` 384-d), `pdfminer.six`, Celery, Redis 8, `google-genai` (`gemini-2.5-flash`) |
| **Frontend SPA** (`frontend/medmatch-ui`) | React 19, TypeScript, Vite 8, Tailwind CSS 4, React Hook Form + Zod, Axios, Recharts, Vitest + React Testing Library |
| **Infrastructure & CI** | Docker Compose, Kubernetes + Kustomize (root [`kustomization.yaml`](kustomization.yaml)), Nginx reverse proxy, GitHub Actions, Trivy, Gitleaks |

---

## 3. System Architecture

```mermaid
flowchart LR
    User["Clinician / Admin"] --> UI["React 19 SPA (:5173, Nginx)"]
    UI -->|"/api/auth/*"| Auth["Spring Boot Auth Service (:8081)"]
    UI -->|"/api/patients, /api/trials, /api/ai/*"| AI["FastAPI AI Service (:8000)"]
    Auth -->|"JDBC + Flyway V1-V16"| PG[("PostgreSQL 17 + pgvector 0.8.5")]
    AI -->|"SQLAlchemy + Alembic 0001-0010"| PG
    AI -->|"Cache & Task Enqueue"| Redis[("Redis 8 (:6379)")]
    Redis -->|"Celery Queue"| Worker["Celery PDF Worker"]
    Worker --> PG
    AI -.->|"Optional LLM Evaluation"| Gemini["Gemini API"]
```

Detailed source-verified diagrams for all 10 architecture views (auth sequence, tenant isolation, matching sequence, hybrid RRF + HNSW pipeline, Celery ingestion, grounding/abstention, ER diagram, Kubernetes topology, and evaluation pipeline) live in [`docs/architecture/diagrams.md`](docs/architecture/diagrams.md). Deep engineering case studies live in [`docs/ENGINEERING_NOTES.md`](docs/ENGINEERING_NOTES.md).

---

## 4. Core Application Workflows

1. **Multi-Tenant RBAC & Provisioning:** `SYSTEM_ADMIN` manages hospitals (`METRO_ONC`, `HARBOR_RES`) and monitors platform health; `HOSPITAL_ADMIN` accounts are strictly scoped by [`UserCreationPolicy`](services/auth-service/src/main/java/com/medmatch/auth/service/UserCreationPolicy.java) to manage clinicians/coordinators within their own hospital without role escalation.
2. **Protocol CRUD & Async PDF Ingestion:** Hospitals create structured trials or upload protocol PDFs (`POST /api/trials/upload`). FastAPI validates file extension, `%PDF-` magic bytes, and size limits, records tenant task ownership in Redis, and dispatches Celery background extraction + `all-MiniLM-L6-v2` embedding persistence.
3. **Patient Management & Clinical Notes:** Hospital-scoped patient profiles and clinical notes automatically generate `384`-dimensional `patient_note_embeddings` in PostgreSQL.
4. **Two-Stage Matching & Grounded Abstention:**
   - **Search (`POST /api/matching/search`):** Retrieves tenant-scoped trial candidates within `SIMILARITY_THRESHOLD = 0.75` cosine distance.
   - **Evaluate (`POST /api/matching/evaluate`):** Supplies retrieved trials' complete inclusion/exclusion criteria to `LLMService`, validates exact `1:1` trial ID coverage (collapsing omitted/duplicate/hallucinated IDs to `Possibly Eligible`), verifies `evidence_quote` verbatim against the source patient note (`EVIDENCE_MIN_QUOTE_LENGTH = 20`), and outputs `Eligible`, `Not Eligible`, or intentional `Possibly Eligible` abstention when facts are missing.

---

## 5. Application Screenshots (Synthetic Demo Stack)

All screenshots were captured from an isolated Docker Compose stack seeded strictly with synthetic oncology data.

| View | Preview |
|---|---|
| **System Administration Dashboard** (`SYSTEM_ADMIN`, service health & multi-hospital overview) | ![System Overview Dashboard](docs/assets/screenshots/02-system-dashboard.png) |
| **Hospital Administration Overview** (`HOSPITAL_ADMIN` tenant view) | ![Hospital Admin Overview](docs/assets/screenshots/03-hospital-admin-dashboard.png) |
| **Patient Management** (Synthetic oncology cohort) | ![Patients Management](docs/assets/screenshots/04-patients-management.png) |
| **Clinical Trials Management** (Protocols & criteria counts) | ![Clinical Trials Management](docs/assets/screenshots/05-clinical-trials.png) |
| **Semantic Vector Search (`pgvector`)** | ![Matching Vector Search](docs/assets/screenshots/06-matching-search.png) |
| **Eligibility Reasoning, Verbatim Grounding & Abstention** *(Deterministic demonstration using mocked LLM output)* | ![Eligibility Results and Grounding — Deterministic Mocked LLM Demo](docs/assets/screenshots/07-eligibility-results.png) |
| **Evaluation & Benchmarks Dashboard** (Phase 15 read-only evidence layer) | ![Evaluation Dashboard](docs/assets/screenshots/08-evaluation-dashboard.png) |

Login preview: [`01-login.png`](docs/assets/screenshots/01-login.png). Two-to-three-minute walkthrough script: [`docs/DEMO.md`](docs/DEMO.md).

---

## 6. Retrieval & Evaluation Methodology

- **Production Default vs Opt-In Hybrid ([`docs/RETRIEVAL_DESIGN.md`](docs/RETRIEVAL_DESIGN.md)):** Production `MatchingService` defaults to **`RETRIEVAL_MODE=dense`** (`all-MiniLM-L6-v2`, `HNSW_EF_SEARCH=100`, `HNSW_ITERATIVE_SCAN=relaxed_order`, `SIMILARITY_THRESHOLD=0.75`). Setting `RETRIEVAL_MODE=hybrid` activates Reciprocal Rank Fusion (`k = 60`) combining dense HNSW vector search with tenant-scoped PostgreSQL `search_vector` SQL BM25 (`pg_stats` common-term pruning + `DF_CAP=3000` top-18 rare lexemes).
- **External Dataset Disclosure:** Full public evaluation collections (**375,580** TREC CT 2021/2022 trials; **204,855** SIGIR 2016 trials) and LLM disk caches do **not** ship in this repository and were not re-executed end-to-end in Phase 5/6. Committed benchmark metrics in [`evaluation/results/`](evaluation/results/) reflect original evaluation runs (`seed = 42` dev/test splits), while offline unit/metric parity tests (`tests/evaluation/`, `52 passed`) and `tiny_fixture` runs are directly reproducible offline. See [`docs/BENCHMARKS.md`](docs/BENCHMARKS.md) and [`evaluation/README.md`](evaluation/README.md).

### Retrieval Results (TREC CT 2021 Held-Out Test Split, `n = 45`, `375,580` Trials)

| Environment | Configuration | `nDCG@10` (`95% CI`) | `Recall@100` | Latency (`p50 / p95`) | Source |
|---|---|---:|---:|---|---|
| In-memory harness (`top_k=500`) | `bm25` | `0.2853` `[0.2074, 0.3659]` | `0.1173` | In-memory | [`trec_ct_2021_bm25.json`](evaluation/results/trec_ct_2021_bm25.json) |
| In-memory harness (`top_k=500`) | `bm25_dedup_stop` | `0.4077` `[0.3402, 0.4788]` | `0.1834` | In-memory | [`trec_ct_2021_hybrid_v2.json`](evaluation/results/trec_ct_2021_hybrid_v2.json) |
| In-memory harness (`top_k=500`) | `dense_minilm` | `0.3657` `[0.3069, 0.4224]` | `0.2162` | In-memory | [`trec_ct_2021_hybrid_v2.json`](evaluation/results/trec_ct_2021_hybrid_v2.json) |
| In-memory harness (`top_k=500`) | **`hybrid_rrf_dedup_stop`** | **`0.4768`** `[0.4187, 0.5433]` | **`0.2453`** | In-memory | [`trec_ct_2021_hybrid_v2.json`](evaluation/results/trec_ct_2021_hybrid_v2.json) |
| Production PostgreSQL (`limit=100`) | `production_dense` | `0.3657` `[0.3069, 0.4224]` | `0.2162` | `965.06 / 1062.65 ms` | [`trec_ct_2021_production_pgvector.json`](evaluation/results/trec_ct_2021_production_pgvector.json) |
| Production PostgreSQL (`limit=100`) | **`production_hybrid`** | **`0.4232`** `[0.3567, 0.4890]` | **`0.2447`** | `1740.28 / 2114.32 ms` | [`trec_ct_2021_production_pgvector.json`](evaluation/results/trec_ct_2021_production_pgvector.json) |

- Detailed breakdown (including `trec_ct_2022`, `sigir_2016` low `judged@10` density, HNSW `134.04 ms -> 7.69 ms` scaling, and `p = 0.021` paired significance): [`docs/BENCHMARKS.md`](docs/BENCHMARKS.md) & [`evaluation/results/RESULTS.md`](evaluation/results/RESULTS.md).

---

## 7. Security & Tenant Isolation

- **Cryptographic Identity:** `auth-service` signs JWTs with an RSA-2048 private key (`RS256`); `ai-service` verifies signatures using `public.pem` and enforces mandatory claims (`sub`, `exp`, `iat`, `hospital_id`, `role`), rejecting `alg=none`, HS256 confusion, and expired/tampered tokens (`tests/security/test_jwt_security.py`).
- **Tenant Containment:** All clinical records, trial searches, asynchronous upload tasks, and match results scope strictly by JWT `hospital_id` — never caller-supplied hospital query parameters.
- **Upload & Prompt Defenses:** `.pdf` extension + `%PDF-` magic-byte checks, UUID server filenames, XML-like prompt encapsulation, and strict trial-ID validation on LLM outputs.
- **Security Posture & Disclosures ([`SECURITY.md`](SECURITY.md)):**
  - Trivy filesystem scanning reports **`0` CRITICAL/HIGH** vulnerabilities on repo lockfiles/manifests (`requirements.txt`, `pom.xml`, `package-lock.json`); however, **upstream container base images** (`pgvector/pgvector:pg17`, `flyway/flyway:10-alpine`, `python:3.12-slim`, `node:22-alpine`) carry known OS/package CVEs documented in [`SECURITY.md`](SECURITY.md).
  - Proposed pre-deployment hardening items (`iss`/`aud` JWT claim checks, ingress `/metrics` blocking, profile-gated CORS, `localStorage` bearer trade-off) are detailed in Section 16 of the release review without claiming HIPAA compliance or production hospital readiness.

---

## 8. Quick Start (Local Docker Compose)

Prerequisites: Docker, Docker Compose, OpenSSL (or Python `cryptography`), Python 3.11+ (for optional admin bootstrap / tests).

```bash
# 1. Configure local environment (never commit .env)
cp .env.example .env

# 2. Generate ephemeral local RSA-2048 keys (gitignored)
mkdir -p services/auth-service/src/main/resources/keys services/ai-service/keys
openssl genrsa -out services/auth-service/src/main/resources/keys/private.pem 2048
openssl rsa -in services/auth-service/src/main/resources/keys/private.pem -pubout -out services/auth-service/src/main/resources/keys/public.pem
cp services/auth-service/src/main/resources/keys/public.pem services/ai-service/keys/public.pem
chmod 600 services/auth-service/src/main/resources/keys/private.pem

# 3. Build and start services (Flyway V1-V16 + Alembic 0001-0010 run automatically)
docker compose up --build -d

# 4. Bootstrap an initial synthetic SYSTEM_ADMIN (migrations seed roles only)
python scripts/bootstrap_dev_admin.py \
  --database-url postgresql://postgres:postgres@127.0.0.1:5434/medmatch \
  --email sysadmin@medmatch-local.example \
  --password "<your-local-test-password>"
```

Service URLs: Frontend `http://localhost:5173` (default supported origin; dev `CorsConfig` allows `localhost:5173/5174/5175` and `127.0.0.1:5173`), Auth Service `http://localhost:8081`, AI Service `http://localhost:8000`. Use the repository root Python `.venv` for local scripts and test suites. Full runbook: [`docs/runbooks/local-development.md`](docs/runbooks/local-development.md).

---

## 9. Automated Testing Commands

See [`docs/TESTING_POLICY.md`](docs/TESTING_POLICY.md) for the complete test tier separation (`779` active distinct unit/integration tests configured in [`.github/workflows/ci.yaml`](.github/workflows/ci.yaml), plus `1` E2E functional pytest locally = `780` total active; `25` historical snapshot tests excluded). Note that unit, root active, Testcontainers, and E2E evaluation tests mock external Gemini calls (`GOOGLE_API_KEY=""` or synthetic test keys); live Gemini verification was limited to single-document Celery PDF extraction during isolated Compose E2E checks and prior stored benchmark caches.

```bash
# Python AI Service Unit Tests (230 tests, 81.39% coverage, blank & synthetic API key modes)
cd services/ai-service
pip install -r requirements.txt -r requirements-dev.txt
GOOGLE_API_KEY="" PYTHONPATH=. pytest tests/ -q --ignore=tests/integration
GOOGLE_API_KEY="test-synthetic-ci-key-12345" PYTHONPATH=. pytest tests/ -q --ignore=tests/integration --cov=app --cov-fail-under=75

# Root Active Suites (426 tests across safety, grounding, evaluation, security, dataset, retrieval, demo seeding, integration)
cd ../..
PYTHONPATH=services/ai-service pytest tests \
  --ignore=tests/historical --ignore=tests/reliability \
  --ignore=tests/live_staging_e2e_runner.py --ignore=tests/e2e -q

# Enforced Testcontainers Integration (3 tests, requires Docker + requirements-dev.txt; enabled in CI)
cd services/ai-service && MEDMATCH_REQUIRE_CONTAINER_TESTS=1 GOOGLE_API_KEY="" PYTHONPATH=. pytest tests/integration/test_container_backed_flows.py -v

# Java Auth Service Suite (101 tests across 14 classes)
cd services/auth-service && mvn -B test

# Frontend Lint, Typecheck (Project Mode), Vitest (19 tests), Build
cd frontend/medmatch-ui && npm run lint && npx tsc -b --noEmit && npm test && npm run build
```

---

## 10. Repository Structure

```text
├── .github/workflows/       # CI, Docker build, security-scan, and deploy gates
├── data/                    # Canonical synthetic splits, fixtures, demo PDFs, SHA-256 manifests
├── docs/
│   ├── architecture/        # Architecture docs & 10 Mermaid diagrams (diagrams.md)
│   ├── assets/screenshots/  # Synthetic UI showcase screenshots
│   ├── archive/             # Historical phase reports (reports/) & capstone specs (capstone/)
│   ├── runbooks/            # Local development & production deployment runbooks
│   ├── BENCHMARKS.md        # Concise benchmark overview & reproduction guide
│   ├── DEMO.md              # 2–3 minute live walkthrough script
│   ├── DESIGN_DECISIONS.md  # Architectural ADRs & scale trade-offs
│   ├── ENGINEERING_NOTES.md # Verified bugs, root causes & performance optimizations
│   ├── LICENSING_AND_NOTICES.md # Ownership, model notices & PyMuPDF AGPL analysis
│   ├── RELEASE_CHECKLIST.md # GitHub publication & promotion checklist
│   ├── RETRIEVAL_DESIGN.md  # Dense default, hybrid RRF, SQL BM25 & HNSW design
│   └── TESTING_POLICY.md    # Active, integration, security, eval, historical & live tiers
├── evaluation/              # Benchmark loaders, metrics, results/*.json & RESULTS.md
├── frontend/medmatch-ui/    # React 19 + TypeScript + Vite SPA & Vitest tests
├── infra/                   # Dockerfiles, Nginx config, Kubernetes manifests, Prometheus/Alerts
├── kustomization.yaml       # Authoritative repository-root Kustomize entrypoint
├── scripts/                 # Bootstrap utility, dataset generators & validation helpers
├── services/
│   ├── ai-service/          # FastAPI, SQLAlchemy, Alembic (0001–0010), Celery worker, vendored MiniLM
│   └── auth-service/        # Spring Boot, Spring Security RS256, Flyway (V1–V16)
└── tests/                   # Active domain/security/evaluation suites, E2E smoke & archived historical tests
```

---

## 11. Known Limitations

- **Clinical & Regulatory Scope:** Uses public IR benchmarks and synthetic vignettes; abstention rate (`72.0%`–`78.7%` on balanced test caches) reflects prompt design on terse vignettes and is not a population estimate. Not HIPAA-certified or clinically validated.
- **SQL BM25 vs Full Text:** Production `trials.search_vector` omits `trial_criteria` descriptions (`-0.0536` `nDCG@10` vs in-memory hybrid on TREC 2021 test), and MedCPT Cross-Encoder reranking remains harness-only due to CPU latency.
- **LLM Reliability & Quota:** One cached baseline item triggered a `13,707`-char repetition loop exceeding `EligibilityResponse.reasoning` (`max_length=3000`); Gemini Free-Tier daily quota (`429`) halted remaining prompt calibration dev/test arms.
- **CORS & Auth Claims:** Dev `CorsConfig` hardcodes localhost origins (`http://localhost`, `http://localhost:5173`, `5174`, `5175`, and `http://127.0.0.1:5173`, so requests from other ports receive `403 Invalid CORS request`); JWTs do not currently validate `iss`/`aud`.

---

## 12. Licensing & Third-Party Notices

- **Project License Status:** Original project-authored source code, documentation, infrastructure manifests, evaluation code, tests, and synthetic demo fixtures are licensed under the **MIT License** ([`LICENSE`](LICENSE), `Copyright (c) 2026 Sneha Kumari`).
- **Third-Party Artifacts & Excluded Scope:** The MIT License does **not** cover third-party software dependencies, vendored pretrained weights (`services/ai-service/models/all-MiniLM-L6-v2`, **Apache-2.0**, unmodified), or externally hosted benchmark datasets (`trec_ct_2021`, `trec_ct_2022`, `sigir_2016`). Production PDF extraction uses **`pdfminer.six`** (**MIT**), synthetic PDF generation uses **`ReportLab`** (**BSD-3-Clause**, dev/test-only), and historical `PyMuPDF` usage has been removed from active dependencies. Full attributions: [`NOTICE`](NOTICE) and [`docs/LICENSING_AND_NOTICES.md`](docs/LICENSING_AND_NOTICES.md).
