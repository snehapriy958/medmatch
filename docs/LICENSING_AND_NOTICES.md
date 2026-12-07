# Licensing & Third-Party Notices Inventory

> **Status:** Inventory only. No root `LICENSE` file has been selected or added by the repository owner. Unless a license file is added by the project maintainers, all original source code, documentation, and project-authored artifacts in this repository remain unlicensed / proprietary to the repository maintainers.

## 1. Repository Ownership

- **Repository:** MedMatch V2 (`services/auth-service`, `services/ai-service`, `frontend/medmatch-ui`, `infra/`, `evaluation/`, `scripts/`, `tests/`, `docs/`)
- **Status:** No open-source license file (`LICENSE`) is present at the repository root. A license selection decision rests exclusively with the project owner prior to public release.
- **Clinical Disclaimer:** MedMatch is a research clinical-trial decision-support prototype and is **not** a certified medical device.

## 2. Vendored Pretrained Model Weights

| Artifact Path | Upstream Model | Upstream License | Notes |
|---|---|---|---|
| `services/ai-service/models/all-MiniLM-L6-v2` | `sentence-transformers/all-MiniLM-L6-v2` (Hugging Face / Microsoft MiniLM) | Apache-2.0 | Stored locally for deterministic offline embedding inference (`384`-dimensional vectors). Weights and tokenizer files are unmodified upstream artifacts. |

## 3. External Benchmark Datasets (Not Redistributed in Git)

The evaluation scripts in [`evaluation/benchmarks/`](../evaluation/benchmarks/) support standard public IR test collections downloaded separately by the operator and are **not** bundled in this repository:

| Benchmark Identifier | Citation / Source | Distribution & Usage Notes |
|---|---|---|
| `trec_ct_2021` | Roberts et al., *Overview of the TREC 2021 Clinical Trials Track* (NIST SP 500-335) | ClinicalTrials.gov corpus, NIST topics, and qrels obtained per NIST / ClinicalTrials.gov terms; omitted from Git. |
| `trec_ct_2022` | Roberts et al., *Overview of the TREC 2022 Clinical Trials Track* | ClinicalTrials.gov corpus, NIST topics, and qrels obtained separately; omitted from Git. |
| `sigir_2016` | Koopman & Zuccon (SIGIR 2016) / CSIRO DAP (`csiro:17152` v1 & `csiro:22333` v4) | Collection and qrels obtained under CSIRO Data Access Portal terms; omitted from Git. |

## 4. Project-Authored Synthetic Data & Fixtures

- `data/splits/`, `data/fixtures/`, `data/demo/`, `data/manifests/`, and `evaluation/fixtures/` contain **100% synthetic** oncology patient profiles, protocol notes, and demonstration trials authored for reproducible testing and evaluation. Zero real PHI/PII is included.

## 5. Third-Party Software Dependency Ecosystems

MedMatch relies on third-party open-source packages resolved from official upstream registries:

- **Java (`services/auth-service/pom.xml`):** Spring Boot, Spring Security, Flyway, PostgreSQL JDBC, Nimbus JOSE+JWT (Apache-2.0, BSD-2-Clause, MIT, EPL).
- **Python (`services/ai-service/requirements.txt`, `requirements-dev.txt`):** FastAPI, SQLAlchemy, Alembic, pgvector, Pydantic, PyTorch CPU, Sentence-Transformers, NumPy, PyMuPDF (`fitz`, AGPL-3.0 / commercial — verify compatibility with intended distribution before release), Celery, Redis, google-genai (Apache-2.0 / MIT / BSD / AGPL-3.0 per package).
- **Frontend (`frontend/medmatch-ui/package.json`, `package-lock.json`):** React, React Router, Axios, Tailwind CSS, Lucide Icons, Recharts, Vite, Vitest (MIT / ISC / Apache-2.0).

> [!IMPORTANT]
> Note on `PyMuPDF` (`pymupdf` in `services/ai-service/requirements.txt`): PyMuPDF is dual-licensed under AGPL-3.0 or a commercial Artifex license. Review `PyMuPDF` license obligations alongside repository license selection before commercial or SaaS distribution.
