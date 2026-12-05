# Design decisions

This document records the current architecture choices and the alternatives rejected for this prototype. The choices favor a reviewable research workflow and operational simplicity over premature service proliferation.

## Authentication in Java, AI workflows in Python

Spring Boot owns identity, role-based access, and JWT issuance. Python/FastAPI owns document processing, retrieval, and eligibility orchestration, where the available ML libraries are strongest.

**Alternatives rejected:** putting ML orchestration in the Java service would complicate Python model and evaluation dependencies; moving authentication into the AI service would couple identity policy to a rapidly changing research codebase.

## PostgreSQL with pgvector

PostgreSQL stores tenant-owned clinical records and trial metadata, while pgvector stores embeddings beside those records. SQL tenant predicates and relational constraints remain available in the same query layer.

**Alternatives rejected:** a dedicated vector database would add a separate consistency and tenant-filtering boundary; a document database would weaken the relational constraints used for patient, hospital, and trial ownership. The current lexical retrieval uses PostgreSQL full-text ranking, which does not provide true BM25 scoring.

## Retrieve, then reason

The retrieval stage finds candidate trials; the reasoning stage evaluates each candidate against available patient facts and returns an explanation. Retrieval similarity ranks documents and does not decide eligibility.

**Alternatives rejected:** asking an LLM to search an entire corpus in one call is difficult to bound or reproduce; using vector similarity as an eligibility verdict can miss hard exclusions and unknown facts.

## Abstention as a fail-safe

When required facts are absent, the system can return `Possibly Eligible` and request review. A missing value is not treated as proof that a criterion is satisfied.

**Alternatives rejected:** forcing a binary verdict hides uncertainty; converting missing evidence into a negative finding can exclude a potentially suitable candidate. The workflow is decision support and leaves final clinical judgment to the care team.

## What changes at 100× scale

At substantially larger corpus and tenant scale, measure query plans and tenant selectivity before adding infrastructure. Likely changes include partitioning or sharding tenant data, isolating ingestion workers, adding read capacity for retrieval, and evaluating a dedicated vector store only if PostgreSQL can no longer meet measured latency and isolation needs. Preserve tenant identity in every storage and job boundary, and rerun filtered-retrieval evaluations after any index or routing change.

**Alternatives rejected:** adding distributed services before measuring bottlenecks would increase operational and consistency costs without evidence that it improves the current workload. Keep the current path until profiling identifies a concrete limit.
