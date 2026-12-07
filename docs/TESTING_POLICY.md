# MedMatch Testing Policy

MedMatch separates automated tests by scope, runtime dependency requirements, and historical purpose so active release gates remain fast, deterministic, and free of paid external LLM calls.

## 1. Active Unit Tests

- **AI Service Unit Suite (`services/ai-service/tests/`, excluding `integration/`)**
  - Covers FastAPI routes, Pydantic schemas, repository queries, PDF validation/extraction regression (`pdfminer.six`), clinical eligibility post-processing, caching, hybrid RRF fusion logic, and health checks using deterministic mocks and synthetic keys.
  - **Commands:**
    ```bash
    cd services/ai-service
    GOOGLE_API_KEY="" pytest tests/ -q --ignore=tests/integration
    GOOGLE_API_KEY="test-synthetic-ci-key-12345" pytest tests/ -q --ignore=tests/integration
    ```
- **Auth Service Java Unit & Slice Suite (`services/auth-service/src/test/`)**
  - Covers RS256 JWT parsing/validation, RBAC, hospital tenant isolation, privilege escalation guards, dashboard aggregation error propagation, and actuator security rules using Mockito & MockMvc.
  - **Command:**
    ```bash
    cd services/auth-service && mvn -B test
    ```
- **Frontend Behavioral Suite (`frontend/medmatch-ui/src/`)**
  - Covers authentication flows, role-gated views, patient/trial workflows, AI matching (results, abstention, empty, errors), async cancellation/race conditions, and evaluation dashboard rendering via Vitest + React Testing Library.
  - **Command:**
    ```bash
    cd frontend/medmatch-ui && npm test
    ```
- **Root Active Offline Suites (`tests/clinical_safety`, `tests/dataset`, `tests/document_intelligence`, `tests/eligibility`, `tests/explainability`, `tests/grounding_evaluation`, `tests/human_review`, `tests/patient_information`, `tests/performance`, `tests/production_engineering`, `tests/rag_evaluation`, `tests/retrieval`)**
  - **Command:**
    ```bash
    PYTHONPATH=services/ai-service pytest \
      tests/clinical_safety tests/dataset tests/document_intelligence \
      tests/eligibility tests/explainability tests/grounding_evaluation \
      tests/human_review tests/patient_information tests/performance \
      tests/production_engineering tests/rag_evaluation tests/retrieval -q
    ```

## 2. Active Integration Tests

- **In-Process FastAPI Journey Suite (`tests/integration/test_journey_a..e`)**
  - **Command:**
    ```bash
    PYTHONPATH=services/ai-service pytest tests/integration/ -q
    ```
- **Container-Backed PostgreSQL + pgvector + Redis Suite (`services/ai-service/tests/integration/test_container_backed_flows.py`)**
  - Spins up ephemeral Docker PostgreSQL (`pgvector/pgvector:pg17`) and Redis (`redis:8-alpine`), verifies tenant isolation and matching end-to-end without a Gemini API key, and stops containers on teardown. Enabled in GitHub Actions (`.github/workflows/ci.yaml`) with `MEDMATCH_REQUIRE_CONTAINER_TESTS=1` so missing Docker/dependencies fail CI instead of silently skipping.
  - **Command:**
    ```bash
    cd services/ai-service && MEDMATCH_REQUIRE_CONTAINER_TESTS=1 GOOGLE_API_KEY="" PYTHONPATH=. pytest tests/integration/test_container_backed_flows.py -v
    ```

## 3. Security Tests

- **Root Security Suite (`tests/security/`)** + Java security slice tests (`AuthControllerSecurityTest`, `ProductionEndpointSecurityTest`, `JwtServiceTest`, `UserControllerTest`, `UserServiceImplTest`).
  - Covers RS256 enforcement, `alg=none`/HS256 confusion rejection, expired token handling, PDF magic-byte/upload guards, prompt injection containment, tenant boundaries, and production endpoint restrictions.
  - **Command:**
    ```bash
    PYTHONPATH=services/ai-service pytest tests/security/ -v
    ```

## 4. Evaluation Tests

- **Phase 15 Evidence & Benchmark API Suite (`tests/evaluation/`)**
  - Validates benchmark summary parsing, evidence classification badges, bootstrap CIs, and non-fabrication guards against stored offline results.
  - **Command:**
    ```bash
    PYTHONPATH=services/ai-service pytest tests/evaluation/ -q
    ```

## 5. Historical Snapshot Tests (`tests/historical/`)

- Explicitly archived pre-remediation snapshot tests (`test_production_engineering_baseline.py`, `test_phase8_isolation_snapshot.py`, `test_phase9_isolation.py`, `test_phase10_isolation.py`). Excluded from active release gates (`--ignore=tests/historical`) and preserved strictly for historical traceability.
  - **Command (audit only):**
    ```bash
    PYTHONPATH=services/ai-service pytest tests/historical/ -v
    ```

## 6. Live External-Service Tests (Excluded from PR CI)

- Target a running multi-container stack (`http://localhost:8081` & `http://localhost:8000`) and are never executed in offline pull-request CI:
  - `tests/e2e/test_e2e_functional_smoke.py` (23-step functional API/DB/Redis workflow smoke; requires running Compose stack)
  - `tests/e2e/browser_smoke_playwright.py` (Playwright Chromium UI smoke against built frontend)
  - `tests/live_staging_e2e_runner.py`
  - `tests/reliability/test_live_reliability.py`
- **Command (only against an isolated local/staging stack):**
  ```bash
  PYTHONPATH=services/ai-service pytest tests/e2e/test_e2e_functional_smoke.py -v
  python tests/e2e/browser_smoke_playwright.py
  python tests/live_staging_e2e_runner.py
  pytest tests/reliability/test_live_reliability.py -v
  ```
