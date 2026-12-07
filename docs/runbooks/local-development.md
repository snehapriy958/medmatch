# MedMatch Local Development Runbook

---

# 1. Document Information

| Field | Value |
|---|---|
| Document Name | MedMatch Local Development Runbook |
| Document ID | RUN-001 |
| Version | 1.0.0 |
| Status | Draft |
| Owner | MedMatch Engineering Team |
| Applies To | Developer Environment |
| Last Updated | YYYY-MM-DD |

---

# 2. Purpose

This document describes how to configure and run the MedMatch platform locally.

A developer should be able to:

- Clone the repository
- Configure dependencies
- Start services
- Run the complete platform
- Troubleshoot common issues

---

# 3. System Requirements

## Required Software

| Software | Version |
|---|---|
| Java | 21+ |
| Python | 3.11+ |
| Node.js | 22+ |
| Docker | Latest |
| Docker Compose | Latest |
| Git | Latest |

---

# 4. Repository Structure

```
MedMatch

├── services
│
├── frontend
│
├── infra
│
└── docs
```

---

# 5. Clone Repository

Clone the repository:

```bash
git clone <repository-url>
```

Navigate:

```bash
cd MedMatch
```

---

# 6. Environment Configuration

From the repository root, copy the safe example file and generate a local RS256 key pair. These commands create `private.pem` and `public.pem` in the directory mounted by Compose into both services. Keep `.env` and `private.pem` local; never commit the private key.

```bash
cp .env.example .env
mkdir -p services/auth-service/src/main/resources/keys
openssl genrsa -out services/auth-service/src/main/resources/keys/private.pem 2048
openssl rsa -in services/auth-service/src/main/resources/keys/private.pem -pubout -out services/auth-service/src/main/resources/keys/public.pem
```

`GOOGLE_API_KEY` is optional at startup. Leave it blank for migrations and non-LLM features. Set a real Gemini API key in `.env` only for LLM-backed trial parsing and eligibility reasoning; the AI service reports a clear configuration error if an LLM feature is requested without it. Never paste real keys into documentation or commit them. The example lists the AI service settings, Compose interpolation variables, frontend API base URLs, and optional evaluation-provider settings.

# 7. Running With Docker Compose

The recommended development method is Docker Compose.

Start all services:

```bash
docker compose up --build
```

After the stack is healthy, optionally seed fictional demo data using the host Python environment and commands in the [README Quickstart](../../README.md#quickstart). In development, the seeder creates the `HOSP001` demo hospital and `demo-contact-001@example.com` SYSTEM_ADMIN account with password `password123` when missing. This bootstrap is disabled outside development, `dev`, and testing environments. The script creates additional demo accounts across four demo hospitals with password `password123`. With `GOOGLE_API_KEY` blank, it seeds those demo accounts, structured trials, and fictional patients (plus embeddings) without Gemini, and skips only Gemini-backed PDF extraction and match evaluation; configure a key only when you intend to make live Gemini calls. Seeding takes a few minutes because of auth and API rate limits. These credentials are for disposable local demos only.

---

# 8. Running Services

Expected services:

| Service | Port |
|---|---|
| Frontend | 5173 |
| Spring Boot Backend | 8081 |
| FastAPI AI Service | 8000 |
| PostgreSQL | 5434 (host) / 5432 (container) |
| Redis | 6380 (host) / 6379 (container) |

---

# 9. Service Verification

Check running containers:

```bash
docker compose ps
```

Expected:

```
medmatch-frontend
medmatch-auth
medmatch-ai
medmatch-worker
medmatch-postgres
medmatch-redis

medmatch-redis
```

---

# 10. Health Checks

Verify backend:

```
GET /health
```

Verify AI service:

```
GET /health
```

Expected:

```json
{
 "status": "UP"
}
```

---

# 11. Database Setup

PostgreSQL is started through Docker.

Database:

```
medmatch
```

The AI-service Alembic migration installs the `vector` extension before creating the first vector column; no manual extension setup is needed.

Required extensions:

```
pgvector
```

Verify:

```sql
SELECT * FROM pg_extension;
```

---

# 12. Database Migration

Database schema changes are managed through migrations.

Before starting services:

Verify:

```
flyway_schema_history
```

exists.

---

# 13. Running Backend Manually

Navigate:

```
services/auth-service
```

Run:

```bash
./mvnw spring-boot:run
```

---

# 14. Running AI Service Manually

Navigate:

```
services/ai-service
```

Install dependencies:

```bash
pip install -r requirements.txt
```

Run:

```bash
uvicorn app.main:app --reload
```

---

# 15. Running Celery Worker

Navigate:

```
services/ai-service
```

Start worker:

```bash
celery -A app.celery.celery_app worker --loglevel=info
```

---

# 16. Running Frontend

Navigate:

```
frontend
```

Install dependencies:

```bash
npm install
```

Start:

```bash
npm run dev
```

---

# 17. Common Issues

## Database Connection Failed

Check:

```
docker compose ps
```

Verify:

- PostgreSQL running
- Correct credentials
- Correct port

---

## Redis Connection Failed

Check:

```bash
docker logs medmatch-redis
```

Verify:

```
REDIS_HOST
REDIS_PORT
```

---

## Celery Worker Not Starting

Check:

- Redis availability
- Celery module path
- Python dependencies

---

## JWT Authentication Failure

Verify:

- Public key matches private key
- Token expiration
- Authorization header format

Expected:

```
Authorization: Bearer <token>
```

---

# 18. Development Workflow

Recommended flow:

```
Create Feature Branch

↓

Implement Change

↓

Run Tests

↓

Start Docker Environment

↓

Verify APIs

↓

Create Pull Request
```

---

# 19. Debugging Commands

View logs:

```bash
docker compose logs -f
```

Restart services:

```bash
docker compose restart
```

Rebuild:

```bash
docker compose up --build
```

Stop services:

```bash
docker compose down
```

---

# 20. Revision History

| Version | Date | Description |
|---|---|---|
| 1.0.0 | YYYY-MM-DD | Initial local development runbook |

---

# End of Document
