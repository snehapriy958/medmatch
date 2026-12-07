# GitHub Publication & Release Preparation Checklist

> **Execution Status:** Local release preparation verified on `release/medmatch-v1-candidate`. **No** remote push, branch merge, release tag, or public visibility change has been executed; approve the promotion commands in Section 2 before publishing.

---

## 1. Suggested GitHub Repository Metadata

- **Description (`<= 160` chars):**  
  `Multi-tenant clinical trial decision-support prototype pairing Spring Boot RS256 auth, FastAPI + pgvector HNSW retrieval, and grounded LLM eligibility abstention.`
- **Topics:**  
  `clinical-trials`, `rag`, `pgvector`, `fastapi`, `spring-boot`, `react`, `postgresql`, `information-retrieval`, `hybrid-search`, `hnsw`, `medical-nlp`, `docker-compose`

---

## 2. Release Candidate & Branch Promotion Plan (Prepared Commands Only)

1. Verify `release/medmatch-v1-candidate` passes remote `CI` (`ci.yaml`) and `Security Scan` (`security-scan.yaml`) after push.
2. Root [`LICENSE`](../LICENSE) (`MIT`, `Copyright (c) 2026 Sneha Kumari`), [`NOTICE`](../NOTICE), and `pdfminer.six` + `ReportLab` replacement of `PyMuPDF` are resolved cleanly while preserving Git history and the existing historical tag `v1.0.0` (`ba287c78`).
3. Production-specific hardening items (`iss`/`aud` JWT claims, ingress `/metrics` blocking, profile-scoped CORS) are intentionally deferred and documented as prototype limitations.
4. Target new release tag (preserving `v1.0.0`): **`v1.0.0-portfolio`**.
5. Manual promotion workflow (execute only after owner sign-off):
   ```bash
   git push -u origin release/medmatch-v1-candidate
   git checkout main
   git merge --no-ff release/medmatch-v1-candidate -m "Merge release/medmatch-v1-candidate: MedMatch v1.0.0-portfolio"
   git tag -a v1.0.0-portfolio -m "MedMatch V2 initial portfolio release"
   git push origin main --follow-tags
   ```

---

## 3. Draft GitHub Release Notes (`v1.0.0`)

### MedMatch — Multi-Tenant Clinical Trial Matching & Eligibility Prototype

#### Highlights
- **Decoupled Polyglot Microservices:** Spring Boot (`auth-service`) for RBAC + RS256 JWT issuance alongside Python FastAPI + Celery (`ai-service`) sharing PostgreSQL 17 + `pgvector 0.8.5` and Redis 8.
- **Stage-1 Retrieval & HNSW Scaling (Stored TREC CT 2021 Evidence, `n = 45` held-out test topics, `375,580` corpus trials):**
  - Clinical stopword & deduplication preprocessing lifted BM25 `nDCG@10` from `0.2853` to `0.4077`; in-memory hybrid RRF reached `0.4768`.
  - Production PostgreSQL `MatchingService` improved `nDCG@10` from `0.3657` (`dense`) to `0.4232` (`hybrid` RRF `k=60`, `+0.0574`, `p = 0.021`, 95% CI `[0.0113, 0.1026]`); default production `RETRIEVAL_MODE` remains `dense`.
  - HNSW indexing (`ef_search=100`) reduced raw vector scan median latency from `134.04 ms` to `7.69 ms`, and `pgvector 0.8.5` `hnsw.iterative_scan=relaxed_order` resolved small-tenant row truncation (`0.97` -> `100.0` mean rows).
- **Grounded Reasoning & Fail-Safe Abstention:** Structured criterion verdicts verify verbatim patient-note substrings and abstain (`Possibly Eligible`) when protocol requirements are undocumented.
- **Frontend Performance & Testing:** Route-level `React.lazy` splitting reduced the initial entry JS bundle from `962.59 kB` to `309.01 kB` (`-67.9%`); release verification includes `738` active unit/integration tests (`623` Python, `100` Java, `15` Vitest), E2E Docker Compose workflows, and security/checksum checks.

#### Important Disclosures
- Research decision-support prototype — **not** clinically validated or HIPAA-certified.
- External benchmark collections (`trec_ct_2021`, `trec_ct_2022`, `sigir_2016`) are not bundled in Git; see [`evaluation/README.md`](../evaluation/README.md) and [`docs/BENCHMARKS.md`](BENCHMARKS.md).

---

## 4. Pre-Publication Verification Checklist

- [x] Root [`LICENSE`](../LICENSE) populated (`MIT`), [`NOTICE`](../NOTICE) created, and `PyMuPDF` replaced by `pdfminer.six` + `ReportLab` ([`docs/LICENSING_AND_NOTICES.md`](LICENSING_AND_NOTICES.md)).
- [x] History preserved intact (`v1.0.0` preserved; Gitleaks false positives and historical `k8s/secret.yaml` dev placeholder reviewed).
- [x] Confirm `.env`, `*.pem`, `evaluation/.cache/`, `evaluation/data/` remain untracked/gitignored.
- [x] Verify screenshots under `docs/assets/screenshots/` render cleanly on GitHub and contain synthetic data only.
- [ ] Push `release/medmatch-v1-candidate`, verify GitHub Actions (`CI` + `Security Scan`), promote `main`, tag `v1.0.0-portfolio`, and configure repository description/topics.
