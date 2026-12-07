# Licensing, Third-Party Notices & Publication Considerations

> **Current Status:** No open-source license has been selected or populated in the root [`LICENSE`](../LICENSE) file (currently `0` bytes). Until the repository owner selects a license and resolves third-party compatibility items below, all original MedMatch code and documentation remain proprietary/unlicensed by default, and the repository should not be published as an open-source release without owner sign-off.

---

## 1. Project-Authored Source Code Ownership

- All application code under `services/auth-service/`, `services/ai-service/app/`, `frontend/medmatch-ui/src/`, `infra/`, `scripts/`, `evaluation/`, `tests/`, and `docs/` (excluding third-party artifacts noted in Sections 2–4) consists of original project-authored software owned by the repository maintainer (`snehapriy958`).

---

## 2. Vendored Pretrained Model Weights

| Artifact | Upstream Model | Upstream License | Required Attribution & Terms |
|---|---|---|---|
| `services/ai-service/models/all-MiniLM-L6-v2` | `sentence-transformers/all-MiniLM-L6-v2` | **Apache License 2.0** | Unmodified pretrained model weights and tokenizer configs (`model.safetensors`, `config.json`, `tokenizer.json`, `vocab.txt`). If distributed under an open-source license, include standard Apache-2.0 notice attribution and acknowledge modifications (none made to weights). |

---

## 3. External Benchmark Datasets (Omitted from Repository)

Public evaluation collections referenced by [`evaluation/benchmarks/`](../evaluation/benchmarks/) are **not** bundled in Git and must be downloaded separately by users under each provider's terms:

| Collection | Upstream Source | Redistribution Restriction Summary |
|---|---|---|
| `trec_ct_2021` / `trec_ct_2022` | NIST TREC Clinical Trials Track (`trec-cds.org`) / ClinicalTrials.gov | Subject to NIST TREC participation/data terms and ClinicalTrials.gov public data policies; not re-hosted in this repository. |
| `sigir_2016` | Koopman & Zuccon (SIGIR 2016), CSIRO Data Access Portal (`csiro:17152` v1 / `csiro:22333` v4) | Governed by CSIRO Data Access Portal / Creative Commons attribution terms; not re-hosted in this repository. |

- Committed data under `data/` and `evaluation/fixtures/` consists solely of **project-authored synthetic oncology fixtures** with zero real patient data.

---

## 4. Third-Party Dependency Licensing & MIT Compatibility Analysis

### Summary of Ecosystems
- **Java (`services/auth-service/pom.xml`):** Spring Boot (`Apache-2.0`), Spring Security (`Apache-2.0`), Flyway Core (`Apache-2.0`), PostgreSQL JDBC (`BSD-2-Clause`), Nimbus JOSE+JWT (`Apache-2.0`), Micrometer (`Apache-2.0`), Lombok (`MIT`). Fully compatible with permissive project licensing (e.g., `MIT` or `Apache-2.0`).
- **Frontend (`frontend/medmatch-ui/package.json`):** React (`MIT`), React Router (`MIT`), Axios (`MIT`), Tailwind CSS (`MIT`), Recharts (`MIT`), Zod (`MIT`), Lucide React (`ISC`), Vite/Vitest (`MIT`). Fully compatible with `MIT` or `Apache-2.0`.
- **Python (`services/ai-service/requirements.txt`):** FastAPI (`MIT`), SQLAlchemy (`MIT`), Pydantic (`MIT`), PyTorch (`BSD-3-Clause`), Sentence-Transformers (`Apache-2.0`), Celery (`BSD-3-Clause`), Redis-py (`MIT`), `google-genai` (`Apache-2.0`), and **`pymupdf` (`AGPL-3.0` OR Commercial Artifex License)**.

### Key Publication Blocker: `PyMuPDF` (`fitz`)
- **`pymupdf` (installed version `1.25.x` in `services/ai-service/requirements.txt`) is dual-licensed under GNU AGPL-3.0 or a paid commercial Artifex license.**
- **Compatibility with a potential `MIT` license on MedMatch:**
  - **Source-level copyright on original MedMatch files:** You may still license your original Python/Java/TS source files under `MIT` or `Apache-2.0`, because permissive licenses allow combining under stronger copyleft at distribution time.
  - **Combined / Networked Application Obligation (`AGPL-3.0`):** Because `services/ai-service` imports `fitz` (`pymupdf`) directly for PDF text extraction (`services/ai-service/app/services/pdf_service.py`), distributing Docker images, packaged builds, **or operating MedMatch as a hosted network service** triggers **`AGPL-3.0`** source-disclosure obligations for the combined server application unless a commercial Artifex license is purchased or `pymupdf` is replaced by a permissively licensed parser (`pypdf` BSD-3-Clause or `pdfminer.six` MIT).

---

## 5. Owner Licensing Options (Decision Pending)

| Option | Legal & Portfolio Impact | Action Required Before Release |
|---|---|---|
| **Option A — MIT License + Replace `pymupdf` (Recommended for permissive OSS)** | Cleanest recruiter/employer-friendly permissive portfolio license (`MIT`) with zero AGPL network copyleft obligations. | Replace `fitz` (`pymupdf`) in `pdf_service.py` with `pypdf` (`BSD-3-Clause`) or `pdfminer.six` (`MIT`), update tests, populate `LICENSE` with MIT text, and preserve Apache-2.0 attribution for `all-MiniLM-L6-v2`. |
| **Option B — AGPL-3.0 Project License** | Fully honors `pymupdf` upstream copyleft with no code changes. | Populate root `LICENSE` with GNU `AGPL-3.0`, keep Apache-2.0 notices in `NOTICE`. Acceptable for academic/research OSS, though some corporate reviewers avoid AGPL dependencies. |
| **Option C — Keep MIT Source + Explicit AGPL Dependency Notice (Portfolio Only)** | Allows viewing source cleanly if kept source-only without shipping prebuilt Docker images or SaaS hosting; ambiguous for downstream users building containers. | Document clearly in `LICENSE` / `NOTICE` that container distribution/hosting invokes `pymupdf` AGPL-3.0 terms unless substituted. |
