# MedMatch

MedMatch is a clinical-trial decision-support prototype that retrieves candidate studies from patient notes and trial protocols, then produces criterion-level explanations with an abstention when information is missing. Spring Boot handles authentication and tenant identity; the Python AI service handles retrieval, document processing, and eligibility reasoning. It is intended to help research teams review candidates, not to make clinical decisions.

## Architecture

```mermaid
flowchart LR
    Clinician[Research team] --> UI[React web app]
    UI --> Auth[Spring Boot authentication and JWT]
    UI --> AI[FastAPI AI service]
    Auth --> PG[(PostgreSQL and pgvector)]
    AI --> PG
    AI --> Redis[(Redis task queue and cache)]
    Redis --> Worker[Celery document worker]
    Worker --> PG
    AI --> LLM[Configured LLM provider]
```

## Retrieval results

`nDCG@10` is reported with the bootstrap confidence interval stored in the result artifact. The harness uses in-memory retrieval over benchmark text; the production rows use the PostgreSQL `MatchingService` path. Dev is for selection; held-out test is reported separately.

| Dataset | Path | Split | Corpus trials | Topics | Configuration | nDCG@10 (95% CI) | Source |
|---|---|---|---:|---:|---|---:|---|
| TREC CT 2021 | Harness, in-memory | Dev | 375,580 | 30 | `bm25_dedup_stop` | 0.4354 [0.3567, 0.5187] | [`trec_ct_2021_bm25_dev_selection.json`](evaluation/results/trec_ct_2021_bm25_dev_selection.json) |
| TREC CT 2021 | Harness, in-memory | Held-out test | 375,580 | 45 | `dense_minilm` | 0.3657 [0.3069, 0.4224] | [`trec_ct_2021_hybrid_v2.json`](evaluation/results/trec_ct_2021_hybrid_v2.json) |
| TREC CT 2021 | Harness, in-memory | Held-out test | 375,580 | 45 | `hybrid_rrf_dedup_stop` | 0.4768 [0.4187, 0.5433] | [`trec_ct_2021_hybrid_v2.json`](evaluation/results/trec_ct_2021_hybrid_v2.json) |
| TREC CT 2021 | Production, PostgreSQL | Held-out test | 375,580 | 45 | `production_dense` | 0.3657 [0.3069, 0.4224] | [`trec_ct_2021_production_pgvector.json`](evaluation/results/trec_ct_2021_production_pgvector.json) |
| TREC CT 2021 | Production, PostgreSQL | Held-out test | 375,580 | 45 | `production_hybrid` | 0.4232 [0.3567, 0.4890] | [`trec_ct_2021_production_pgvector.json`](evaluation/results/trec_ct_2021_production_pgvector.json) |

## Quickstart

With Docker Compose and OpenSSL available, prepare the local environment and signing keys from the repository root. The AI service starts without a Gemini key; LLM-backed trial parsing and eligibility reasoning require one. See [`.env.example`](.env.example) for configuration variables.

```sh
cp .env.example .env
mkdir -p services/auth-service/src/main/resources/keys
openssl genrsa -out services/auth-service/src/main/resources/keys/private.pem
openssl rsa -in services/auth-service/src/main/resources/keys/private.pem -pubout -out services/auth-service/src/main/resources/keys/public.pem
docker compose up --build
```

In Windows PowerShell, if `openssl` is not on `PATH` but Git for Windows is installed, run the two key-generation commands with its bundled executable:

```powershell
& 'C:\Program Files\Git\usr\bin\openssl.exe' genrsa -out services/auth-service/src/main/resources/keys/private.pem
& 'C:\Program Files\Git\usr\bin\openssl.exe' rsa -in services/auth-service/src/main/resources/keys/private.pem -pubout -out services/auth-service/src/main/resources/keys/public.pem
```

The key pair is mounted into both services. Keep `.env` and `private.pem` local; never commit a private key or a populated `.env`. Set `GOOGLE_API_KEY` in `.env` only when using Gemini-backed features. For the demo data step and demo credentials, see [Local development](docs/runbooks/local-development.md). Compose provisions pgvector through the AI-service migration. For health checks and service details, see the runbook.

The seeder runs on the host and needs `httpx` and `pymupdf`. Create a local environment and install those two dependencies:

```sh
python -m venv .venv
```

On Windows PowerShell:

```powershell
.venv\Scripts\python.exe -m pip install httpx pymupdf
.venv\Scripts\python.exe scripts/seed_demo_data.py
```

On macOS or Linux:

```sh
.venv/bin/python -m pip install httpx pymupdf
.venv/bin/python scripts/seed_demo_data.py
```

The seeder creates the `HOSP001` demo hospital and `demo-contact-001@example.com` SYSTEM_ADMIN account with password `password123` when that account is absent. This bootstrap runs only when `ENVIRONMENT` is `development`, `dev`, or `testing`; the copied `.env.example` sets `development`. The seeder creates additional demo accounts across four demo hospitals with password `password123`. With `GOOGLE_API_KEY` blank, it seeds those demo accounts, twenty-seven structured trials, and twenty-six additional fictional patients (plus embeddings) without Gemini, and skips only Gemini-backed PDF extraction and match evaluation. Set a real key only if you intend to make live Gemini calls. Seeding takes a few minutes because of auth and API rate limits. These credentials are for disposable local demos only.

## Demo data

After the Compose services are healthy, run `.venv\Scripts\python.exe scripts/seed_demo_data.py` on Windows or `.venv/bin/python scripts/seed_demo_data.py` on macOS/Linux. The seeder is idempotent and refuses to run outside `development`, `dev`, or `testing`. It creates a deterministic synthetic catalog of twenty-seven structured trials and twenty-six additional fictional patients alongside the existing demo patients, with example.com addresses and synthetic telephone values. Trial criteria and patient-note embeddings are generated through the normal APIs without Gemini. When `GOOGLE_API_KEY` is set, the existing synthetic PDF fixtures are also uploaded and Gemini-backed eligibility evaluations are run; leave the key blank to avoid live LLM calls.

Reset only this Compose project with `docker compose down -v`. This removes its local database volume and demo data.

<!-- Screenshot placeholder: System Overview -->
<!-- Screenshot placeholder: Patients -->
<!-- Screenshot placeholder: Clinical Trials -->

## Repository map

- `services/ai-service/` contains the FastAPI API, retrieval and matching services, workers, and unit tests.
- `services/auth-service/` contains the Spring Boot identity and hospital-tenant service.
- `frontend/medmatch-ui/` contains the React clinician and administrator interface.
- `evaluation/` contains benchmark loaders, evaluation code, and committed result artifacts.
- `docs/` contains current architecture, retrieval, deployment, API, and demo guidance; [docs index](docs/README.md) is the entry point. Historical capstone and audit reports are under `docs/archive/`.
- `infra/` contains Docker, monitoring, and Kubernetes deployment configuration.
- `scripts/` contains repository validation and data-generation utilities.

## Design decisions

- **Separate identity from AI workloads:** Spring Boot owns user authentication and JWT issuance; Python/FastAPI owns retrieval and reasoning. See [design decisions](docs/DESIGN_DECISIONS.md).
- **Use PostgreSQL and pgvector:** relational records, tenant filters, and embeddings share one datastore. The lexical production branch is PostgreSQL full-text ranking rather than a true BM25 engine.
- **Retrieve, then reason:** candidate search narrows the trial set before criterion-level review. Similarity is a retrieval signal, not an eligibility verdict.
- **Abstain when evidence is incomplete:** the system returns `Possibly Eligible` when required facts are missing and leaves the final decision to a qualified reviewer.
- **Keep hybrid retrieval opt-in:** `RETRIEVAL_MODE` defaults to `dense`; hybrid is an explicit deployment setting.

## Limitations and caveats

- The evaluation uses public benchmark data and synthetic development fixtures. MedMatch is decision support only and is not a medical device.
- Retrieval significance tests use 45 held-out TREC CT 2021 topics, and reported p-values are uncorrected for multiple comparisons. See [`RESULTS.md`](evaluation/results/RESULTS.md) for split and methodology details.
- SIGIR 2016 retrieval scores are not reported here because most retrieved top-ten results are unjudged; judged-at-ten coverage is described in the [results report](evaluation/results/RESULTS.md).
- On the held-out production run, hybrid retrieval improved nDCG@10 from 0.366 to 0.423 (dense score 0.3657 unrounded; hybrid score 0.4232 unrounded). The production PostgreSQL hybrid still scores below the in-memory hybrid at 0.4768; its lexical component is PostgreSQL full-text ranking, not a true BM25 implementation (the table above).
- LLM abstention is intentional. In the balanced test caches, model-declared abstention ranges from 72.0% to 78.7%, about three quarters, because the prompt directs the model to abstain when required clinical information is unknown. This is not a population estimate.
- The combined baseline evaluation recorded 1 false-Eligible verdict among 170 gold Not Eligible cases. Confidence is a ranking signal, not an automatic decision rule.
- The AI-service suite includes Postgres and Redis Testcontainers flows. Running them locally requires the AI development dependencies and an accessible Docker engine; the tests use real containers when those prerequisites are available.
- The cross-encoder was evaluated in the in-memory harness and is not shipped in the production matching path. The dev-selected cutoff estimate is 7.52 seconds per query at 2.66 pairs per second, which is too costly for the current synchronous path. See [`trec_ct_2021_medcpt_cross_dev_selection.json`](evaluation/results/trec_ct_2021_medcpt_cross_dev_selection.json).
- At 375,580 vectors, HNSW reduced median latency from 134 ms for exact scan to 7.7 ms at `ef_search=100`, with Recall@10 of 0.968. See [`trec_ct_2021_hnsw_benchmark.json`](evaluation/results/trec_ct_2021_hnsw_benchmark.json).
- Filtered HNSW queries can return too few results for small tenants when iterative scanning is off: the benchmark's smallest tenant returned 0.97 rows on average, with Recall@100 of 0.0097. The configured `hnsw.iterative_scan = relaxed_order` fix restored 100 rows on average and Recall@100 of 0.8968 in that benchmark. See [`trec_ct_2021_hnsw_benchmark.json`](evaluation/results/trec_ct_2021_hnsw_benchmark.json) and [`trec_ct_2021_hnsw_filtered_service_verification.json`](evaluation/results/trec_ct_2021_hnsw_filtered_service_verification.json).

## Feature inventory

- Trial PDF upload, text extraction, and background embedding jobs.
- Dense and opt-in hybrid trial retrieval with PostgreSQL and pgvector.
- Criterion-level eligibility reasoning with missing-information abstention.
- Hospital-scoped patients, trials, audit events, and matching workflows.
- Evaluation dashboard for retrieval and eligibility artifacts.
- Docker Compose development stack.

More detail: [retrieval design](docs/RETRIEVAL_DESIGN.md), [evaluation methodology and outputs](evaluation/README.md), and the [demo script](docs/DEMO.md).

## Verification

Latest local verification on clean dependencies (with `GOOGLE_API_KEY` empty):

- AI service (`services/ai-service/tests/` and `tests/test_seed_demo_data.py`): 191 passed, 81.20% coverage (including Docker Testcontainers Postgres and Redis integration tests).
- Evaluation suite (`tests/evaluation/`): 52 passed.
- Auth service (`services/auth-service`, `mvn -B test`): 86 passed.
- Frontend (`frontend/medmatch-ui`, `npm ci && npm run lint && npm run build`): lint and build passed.

## Demo media

- Screenshots: _Placeholder — add reviewed application screenshots before publication._
- Demo video: _Placeholder — add a recorded walkthrough link before publication._
