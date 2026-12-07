# MedMatch Architecture Diagrams

All diagrams below are derived directly from the repository source code, Nginx/Kubernetes configurations, SQLAlchemy/Flyway schemas, and evaluation pipeline.

---

## 1. High-Level System Architecture

```mermaid
flowchart LR
    User["Clinician / Researcher / Admin"] --> UI["React 19 SPA (frontend/medmatch-ui, Nginx :5173)"]
    UI -->|"/api/auth/*"| Auth["Spring Boot Auth Service (:8081)"]
    UI -->|"/api/patients, /api/trials, /api/tasks, /api/ai/*"| AI["FastAPI AI Service (:8000)"]
    Auth -->|"JDBC / JPA (Flyway V1-V16)"| PG[("PostgreSQL 17 + pgvector 0.8.5")]
    AI -->|"SQLAlchemy + psycopg2 (Alembic 0001-0010)"| PG
    AI -->|"Cache + Task Enqueue"| Redis[("Redis 8 (:6379)")]
    Redis -->|"Celery Broker / Result Backend"| Worker["Celery Document Worker"]
    Worker -->|"PDF Extraction + Embeddings"| PG
    AI -->|"Eligibility Evaluation (Optional)"| Gemini["Gemini API (gemini-2.5-flash)"]
    Worker -->|"Protocol Extraction (Optional)"| Gemini
```

---

## 2. Authentication and RS256 Authorization Sequence

Verified against [`AuthController.java`](../../services/auth-service/src/main/java/com/medmatch/auth/controller/AuthController.java), [`JwtService.java`](../../services/auth-service/src/main/java/com/medmatch/auth/security/JwtService.java), [`SecurityConfig.java`](../../services/auth-service/src/main/java/com/medmatch/auth/security/SecurityConfig.java), and [`deps.py`](../../services/ai-service/app/api/deps.py).

```mermaid
sequenceDiagram
    actor Client as Browser SPA
    participant Auth as Auth Service (Spring Boot)
    participant PG as PostgreSQL (users, roles, audit_logs)
    participant AI as AI Service (FastAPI)

    Client->>Auth: POST /api/auth/login (email, password)
    Auth->>PG: Load user + BCrypt verify + record LOGIN_SUCCESS audit
    Auth-->>Client: 200 OK { accessToken (RS256 JWT: sub, email, role, hospital_id, iat, exp) }
    Client->>Auth: GET /api/auth/users/me (Bearer JWT)
    Auth-->>Client: 200 OK { user profile, role, hospitalId }
    Client->>AI: POST /api/matching/evaluate (Bearer JWT)
    AI->>AI: Verify RS256 signature with public.pem + enforce required claims
    AI->>AI: require_roles(...) & extract hospital_id strictly from JWT
    AI-->>Client: 200 OK (Tenant-scoped results) or 401/403
```

---

## 3. Hospital Tenant Isolation Boundaries

Verified against [`deps.py`](../../services/ai-service/app/api/deps.py), [`matching_repository.py`](../../services/ai-service/app/repositories/matching_repository.py), and [`UserController.java`](../../services/auth-service/src/main/java/com/medmatch/auth/controller/UserController.java).

```mermaid
flowchart TD
    Req["Authenticated API Request (Bearer RS256 JWT)"] --> Claims["Extract hospital_id and role strictly from verified JWT"]
    Claims -->|"Missing or malformed hospital_id"| Reject401["401 Unauthorized (Fail Closed)"]
    Claims --> AuthSvc{"Target Service"}
    AuthSvc -->|"Auth Service"| JavaCheck["CustomUserDetails + Role Checks (/users/hospital/{hospitalId}, /hospitals)"]
    JavaCheck -->|"Cross-hospital or privilege escalation"| Reject403A["403 Forbidden"]
    AuthSvc -->|"AI Service"| RepoScope["Repository SQL Scope: WHERE hospital_id = :jwt_hospital_id"]
    RepoScope --> Tables["patients, trials, trial_embeddings, matches, audit_logs"]
    AIWorker["Async Celery Task Metadata"] --> RedisMeta["Redis task owner hospital_id check (/api/tasks/{task_id})"]
    RedisMeta -->|"hospital_id mismatch"| Reject403B["403 Forbidden"]
```

---

## 4. Patient-to-Trial Matching Sequence

Verified against [`matching.py`](../../services/ai-service/app/api/routes/matching.py), [`matching_service.py`](../../services/ai-service/app/services/matching_service.py), and [`matching_repository.py`](../../services/ai-service/app/repositories/matching_repository.py).

```mermaid
sequenceDiagram
    actor Clinician
    participant UI as Matching.tsx
    participant AI as FastAPI /api/matching
    participant Redis as Redis Cache
    participant PG as PostgreSQL + pgvector
    participant LLM as Gemini API

    Clinician->>UI: Submit patient note (optional patient_id, note_id)
    UI->>AI: POST /api/matching/evaluate
    AI->>Redis: Check CacheKeys.retrieval (hospital-scoped key)
    alt Cache Miss
        AI->>AI: Encode patient_note with all-MiniLM-L6-v2 (384-d)
        AI->>PG: Tenant-scoped HNSW / Hybrid retrieval + SIMILARITY_THRESHOLD (0.75)
        PG-->>AI: Candidate trial_ids and complete trial_criteria
        AI->>Redis: Cache retrieval candidates
    end
    AI->>Redis: Check CacheKeys.llm (hospital + model + criteria hash)
    alt LLM Cache Miss
        AI->>LLM: Prompt with patient_note + retrieved trial criteria
        LLM-->>AI: Structured JSON verdicts
    end
    AI->>AI: validate_llm_trial_results + ground_criterion_evidence
    AI->>PG: Persist matches (when patient_id provided) & ELIGIBILITY_EVALUATED audit log
    AI-->>UI: EligibilityEvaluationResponse
```

---

## 5. Stage-1 Retrieval Pipeline (`dense` Default vs `hybrid` Mode)

Verified against [`settings.py`](../../services/ai-service/app/config/settings.py), [`matching_repository.py`](../../services/ai-service/app/repositories/matching_repository.py), and [`matching_postprocess.py`](../../services/ai-service/app/services/matching_postprocess.py).

```mermaid
flowchart TD
    Query["Patient Note Query"] --> Mode{"settings.RETRIEVAL_MODE (Default: dense)"}
    Query --> Embed["all-MiniLM-L6-v2 384-d Vector"]
    Embed --> HNSW["SET LOCAL hnsw.ef_search = max(100, limit) & hnsw.iterative_scan = relaxed_order (pgvector >= 0.8)"]
    HNSW --> DenseSQL["Dense SQL: WHERE t.hospital_id = :hospital_id ORDER BY te.embedding <=> :vec LIMIT limit*2"]
    DenseSQL --> DistFilter["Filter criterion distance <= SIMILARITY_THRESHOLD (0.75)"]
    Mode -->|"dense (default)"| OutDense["Return Dense Top-K Trials & Representative Criteria"]
    Mode -->|"hybrid"| Preprocess["Clinical Stopword & Dedup Query Preprocessing"]
    Preprocess --> RareLex["Prune via pg_stats.most_common_elems + DF_CAP=3000 (top-18 rare lexemes)"]
    RareLex --> LexBM25["Pure-Postgres unnest(trials.search_vector) BM25 (tenant-scoped)"]
    DistFilter --> RRF["fuse_rrf_candidates(dense, lexical, k=60)"]
    LexBM25 --> RRF
    RRF --> OutHybrid["Return Hybrid Top-K Trials & Representative Criteria"]
```

---

## 6. PDF Ingestion and Celery Task Processing

Verified against [`trial.py`](../../services/ai-service/app/api/routes/trial.py), [`tasks.py`](../../services/ai-service/app/celery/tasks.py), [`pdf_service.py`](../../services/ai-service/app/services/pdf_service.py), and [`trial_service.py`](../../services/ai-service/app/services/trial_service.py).

```mermaid
sequenceDiagram
    actor Admin as Hospital Admin
    participant API as POST /api/trials/upload
    participant Disk as Shared uploads_data Volume
    participant Redis as Redis Broker + Owner Metadata
    participant Worker as Celery Worker (process_trial)
    participant PG as PostgreSQL + pgvector

    Admin->>API: Upload .pdf file (Bearer JWT)
    API->>API: Validate extension (.pdf), %PDF- magic bytes, MAX_UPLOAD_SIZE_MB
    API->>Disk: Write UUID filename under uploads/
    API->>Redis: Store task ownership (task_id -> hospital_id) & enqueue task
    API-->>Admin: 202 Accepted { task_id }
    Worker->>Disk: PDFService.extract_text (PyMuPDF) -> TextCleaner.clean
    Worker->>Worker: LLMService.extract_trial_information -> TrialExtraction schema
    Worker->>PG: Duplicate check (hospital_id, title, condition, phase)
    Worker->>PG: Persist trials, trial_criteria, trial_embeddings, criteria_embeddings, audit_logs
    Worker->>Disk: Delete temporary uploaded PDF
    Admin->>API: GET /api/tasks/{task_id}
    API->>Redis: Verify task belongs to JWT hospital_id
    API-->>Admin: SUCCESS / FAILURE task status
```

---

## 7. Clinical Eligibility Reasoning, Grounding, and Abstention

Verified against [`matching_postprocess.py`](../../services/ai-service/app/services/matching_postprocess.py) and [`matching_service.py`](../../services/ai-service/app/services/matching_service.py).

```mermaid
flowchart TD
    LLMOut["Raw LLM JSON Array"] --> Parse["Pydantic Parse (EligibilityResponse)"]
    Parse -->|"Malformed JSON after retries"| Err500["InvalidLLMResponseError -> HTTP 502/503 (MATCH_FAILURE)"]
    Parse --> ValidCheck["validate_llm_trial_results(results, expected_trial_ids)"]
    ValidCheck -->|"Omitted, duplicate, or hallucinated trial_id"| Abstain["build_abstention_response (Possibly Eligible, confidence=0.0)"]
    ValidCheck -->|"1:1 trial_id match"| Ground["ground_criterion_evidence against patient_note"]
    Ground --> QuoteLen{"Normalized quote len >= EVIDENCE_MIN_QUOTE_LENGTH (20) & substring match?"}
    QuoteLen -->|"Yes"| MarkTrue["verdict.grounded = True (increment medmatch_ai_evidence_grounded_total)"]
    QuoteLen -->|"No or unverified note mismatch"| MarkFalse["verdict.grounded = False (increment medmatch_ai_evidence_dropped_total)"]
    MarkTrue --> Persist["Enrich trial metadata, save Match row, emit AuditLog"]
    MarkFalse --> Persist
```

---

## 8. Database Entity Relationships

Verified against Flyway migrations (`V1`–`V16`) and SQLAlchemy models under `services/ai-service/app/models/`.

```mermaid
erDiagram
    hospitals ||--o{ users : "employs"
    roles ||--o{ users : "assigns"
    hospitals ||--o{ patients : "owns"
    hospitals ||--o{ trials : "owns"
    hospitals ||--o{ matches : "scopes"
    patients ||--o{ patient_notes : "has"
    patient_notes ||--o| patient_note_embeddings : "embedded_as"
    patients ||--o{ matches : "evaluated_in"
    trials ||--o{ trial_criteria : "defines"
    trials ||--o| trial_embeddings : "embedded_as"
    trial_criteria ||--o| criteria_embeddings : "embedded_as"
    trials ||--o{ matches : "candidate_for"

    hospitals {
        uuid id PK
        varchar code UK
        varchar name
        boolean active
    }
    users {
        uuid id PK
        varchar email UK
        uuid hospital_id FK
        bigint role_id FK
    }
    patients {
        uuid id PK
        varchar mrn
        uuid hospital_id FK
        varchar cancer_type
    }
    trials {
        uuid id PK
        varchar title
        uuid hospital_id FK
        tsvector search_vector
    }
    trial_embeddings {
        uuid id PK
        uuid trial_id FK
        vector embedding "vector(384) HNSW"
    }
    matches {
        uuid id PK
        uuid patient_id FK
        uuid trial_id FK
        uuid hospital_id FK
        varchar overall_status
        float confidence
    }
    audit_logs {
        uuid id PK
        varchar action
        uuid hospital_id
        uuid performed_by_id
    }
```

---

## 9. Deployment Architecture (Compose & Kubernetes)

Verified against [`docker-compose.yml`](../../docker-compose.yml), [`kustomization.yaml`](../../kustomization.yaml), and `infra/kubernetes/`.

```mermaid
flowchart TB
    Ingress["NGINX / Ingress Controller"] -->|"/api/auth/*"| AuthPod["auth-service Deployment (:8081)"]
    Ingress -->|"/ (SPA + Static Assets)"| FEPod["frontend-service Deployment (:5173)"]
    FEPod -->|"Nginx Proxy (/api/patients, /api/trials, /api/ai/*)"| AIPod["ai-service Deployment (:8000)"]
    FEPod -->|"Nginx Proxy (/api/auth/*)"| AuthPod
    AuthInit["auth-migrate Job (Flyway V1-V16)"] --> PGPod[("Postgres StatefulSet + PVC (:5432)")]
    AIInit["ai-migrate Job (Alembic 0001-0010)"] --> PGPod
    AuthPod --> PGPod
    AIPod --> PGPod
    AIPod --> RedisPod[("Redis StatefulSet (:6379)")]
    WorkerPod["celery-worker Deployment"] --> PGPod
    WorkerPod --> RedisPod
    WorkerPod --- UploadsPVC[("Shared uploads PVC / Volume")]
    AIPod --- UploadsPVC
    Secrets["K8s Secrets & RSA Keys (/app/keys readOnly)"] -.-> AuthPod
    Secrets -.-> AIPod
```

---

## 10. Evaluation and Benchmark Pipeline

Verified against [`evaluation/benchmarks/run_benchmark.py`](../../evaluation/benchmarks/run_benchmark.py), [`metrics.py`](../../evaluation/benchmarks/metrics.py), and [`evaluation.py`](../../services/ai-service/app/api/routes/evaluation.py).

```mermaid
flowchart LR
    Data["External Collections: TREC CT 2021/2022, SIGIR 2016 (Not in Git)"] --> Load["loaders.py + Seed=42 Dev/Test Splits"]
    Load --> Stage1["Stage-1 Retrievers: BM25, BM25-Dedup-Stop, MiniLM Dense, Hybrid RRF, MedCPT"]
    Stage1 -->|"nDCG@10, P@10, Recall@100/500, MRR + Bootstrap CIs"| Results["evaluation/results/*.json + RESULTS.md"]
    Load -->|"Dev/Test Balanced Samples + SHA-256 Disk Cache"| Stage2["Stage-2 Isolated LLM Evaluation (Abstention & AUROC)"]
    Stage2 --> Results
    Results -->|"Read-only Volume Mount"| EvalAPI["GET /api/evaluation/* (Admin RBAC)"]
    EvalAPI --> Dashboard["EvaluationDashboard.tsx"]
```
