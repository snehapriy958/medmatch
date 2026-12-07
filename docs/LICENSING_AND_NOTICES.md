# Licensing, Third-Party Notices & Publication Scope

> **Project License Status:** Original project-authored MedMatch source code, documentation, infrastructure manifests, evaluation code, tests, and synthetic demo fixtures are licensed under the **MIT License** ([`LICENSE`](../LICENSE), `Copyright (c) 2026 Sneha Kumari`). Third-party dependencies, vendored model weights, and external benchmark datasets remain under their respective upstream licenses and are excluded from the repository MIT grant ([`NOTICE`](../NOTICE)).

---

## 1. Project-Authored Source Code Ownership

- **Repository authorship verification:** Git commit history across all refs records original authorship by **`Sneha Kumari`** (`snehapriy958 <snehapriy958@gmail.com>` and `Sneha Kumari <snehapriy958@gmail.com>`, 157 commits) alongside AI coding-assistant pair commits (`Claude` / `Claude (Anthropic)`, 3 commits authored under the repository owner's account). All original code under `services/auth-service/`, `services/ai-service/app/`, `frontend/medmatch-ui/src/`, `infra/`, `scripts/`, `evaluation/`, `tests/`, and `docs/` is licensed under [`LICENSE`](../LICENSE) (`MIT`).
- **Scope boundary:** The MIT License applies strictly to original MedMatch-authored files and does **not** extend to vendored pretrained weights (`services/ai-service/models/all-MiniLM-L6-v2`), third-party libraries, container base images, or external benchmark collections omitted from Git.

---

## 2. Vendored Pretrained Model Weights (`all-MiniLM-L6-v2`)

| Artifact | Upstream Model | Upstream License | Notice & Modification Status |
|---|---|---|---|
| `services/ai-service/models/all-MiniLM-L6-v2/` | [`sentence-transformers/all-MiniLM-L6-v2`](https://huggingface.co/sentence-transformers/all-MiniLM-L6-v2) (`nreimers/MiniLM-L6-H384-uncased`) | **Apache License 2.0** | Includes `config.json`, `modules.json`, `model.safetensors`, `tokenizer.json`, `tokenizer_config.json`, `special_tokens_map.json`, `vocab.txt`, and `1_Pooling/config.json`. **Unmodified** upstream weights; Apache-2.0 notice preserved in [`NOTICE`](../NOTICE) and [`models/all-MiniLM-L6-v2/NOTICE.txt`](../services/ai-service/models/all-MiniLM-L6-v2/NOTICE.txt). |

---

## 3. External Benchmark Datasets (Omitted from Repository)

Public evaluation collections referenced by [`evaluation/benchmarks/`](../evaluation/benchmarks/) are **not** bundled in Git and must be obtained separately by users under each provider's terms:

| Collection | Upstream Source | Redistribution & Terms |
|---|---|---|
| `trec_ct_2021` / `trec_ct_2022` | NIST TREC Clinical Trials Track (`trec-cds.org`) / ClinicalTrials.gov | Subject to NIST TREC participation/data terms and ClinicalTrials.gov public data policies; not re-hosted in this repository. |
| `sigir_2016` | Koopman & Zuccon (SIGIR 2016), CSIRO Data Access Portal (`csiro:17152` v1 / `csiro:22333` v4) | Governed by CSIRO Data Access Portal / Creative Commons attribution terms; not re-hosted in this repository. |

- Committed data under `data/` and `evaluation/fixtures/` consists solely of **project-authored synthetic oncology fixtures** with zero real patient data.

---

## 4. Third-Party Dependency Licensing & Historical PyMuPDF Resolution

### Active Dependencies Summary
- **PDF Extraction & Synthetic Test Generation:**
  - **`pdfminer.six` (`>=20260107`, runtime in `services/ai-service/requirements.txt`):** **MIT License** (`Copyright (c) 2004-2016 Yusuke Shinyama & pdfminer.six contributors`). Used by `PDFService` for PDF validation and text extraction.
  - **`ReportLab` (`>=4.0`, dev/test-only in `services/ai-service/requirements-dev.txt`):** **BSD-3-Clause** (`Copyright (c) 2000-2025, ReportLab Inc.`, plus Bitstream Vera License for bundled `Vera.ttf`). Used exclusively by synthetic demo/benchmark/test generators (`scripts/generate_demo_pdfs.py`, `scripts/performance/benchmark_ingestion.py`, `tests/integration/test_journey_b_document.py`, `tests/security/test_file_upload_security.py`, `services/ai-service/tests/test_pdf_service.py`) and not shipped inside the runtime `ai-service` Docker image.
- **Python Runtime (`services/ai-service/requirements.txt`):** FastAPI (`MIT`), Uvicorn (`MIT`), SQLAlchemy (`MIT`), Pydantic (`MIT`), PyTorch (`BSD-3-Clause`), Sentence-Transformers (`Apache-2.0`), Transformers (`Apache-2.0`), HuggingFace Hub (`Apache-2.0`), Celery (`BSD-3-Clause`), Redis-py (`MIT`), `google-genai` (`Apache-2.0`), `pgvector` (`PostgreSQL License`), `psycopg2-binary` (`LGPL-3.0-or-later` / `ZPL-2.1`).
- **Java (`services/auth-service/pom.xml`):** Spring Boot (`Apache-2.0`), Spring Security (`Apache-2.0`), Flyway Core (`Apache-2.0`), PostgreSQL JDBC (`BSD-2-Clause`), Nimbus JOSE+JWT (`Apache-2.0`), Micrometer (`Apache-2.0`), springdoc-openapi (`Apache-2.0`), Lombok (`MIT`).
- **Frontend (`frontend/medmatch-ui/package.json`):** React (`MIT`), React Router (`MIT`), Axios (`MIT`), Tailwind CSS (`MIT`), Recharts (`MIT`), Zod (`MIT`), Lucide React (`ISC`), Vite/Vitest (`MIT`).

### Historical Note: Removal of `PyMuPDF` (`fitz`)
- Prior to commit `1fcbf19b` on `release/medmatch-v1-candidate`, MedMatch imported **`pymupdf`** (`fitz`, dual-licensed **GNU AGPL-3.0** / commercial Artifex license) in `PDFService` and synthetic PDF scripts/tests.
- Distributing Docker images or operating `ai-service` as a networked service with `pymupdf` would have carried **AGPL-3.0** source-disclosure obligations for the combined application.
- **Resolution executed:** `pymupdf` was removed from active runtime, script, and test dependencies and replaced with **`pdfminer.six` (`MIT`)** in production extraction and **`ReportLab` (`BSD-3-Clause`)** for synthetic PDF generation, eliminating active AGPL-3.0 copyleft dependencies while preserving Git history untouched (`PyMuPDF` remains documented only in historical commits and archived reports).
