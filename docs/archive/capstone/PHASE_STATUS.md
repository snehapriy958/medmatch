# MedMatch Capstone Phase Status

```text
PHASE 0 — CURRENT SYSTEM AUDIT
STATUS: COMPLETE

PHASE 1 — RESEARCH PROBLEM + EVALUATION DESIGN
STATUS: COMPLETE

PHASE 2 — DATASET + GROUND TRUTH
STATUS: COMPLETE and ACCEPTED

PHASE 3 — CLINICAL TRIAL DOCUMENT INTELLIGENCE
STATUS: COMPLETE and ACCEPTED

PHASE 4 — PATIENT CLINICAL INFORMATION EXTRACTION
STATUS: COMPLETE

PHASE 5 — RETRIEVAL ENGINE
STATUS: COMPLETE

PHASE 6 — ELIGIBILITY REASONING
STATUS: COMPLETE

PHASE 7 — RAG vs. NON-RAG EXPERIMENTAL EVALUATION
STATUS: COMPLETE and ACCEPTED

PHASE 8 — EVIDENCE GROUNDING & HALLUCINATION EVALUATION
STATUS: COMPLETE and ACCEPTED

PHASE 9 — CLINICAL DECISION SUPPORT ROBUSTNESS & SAFETY HARNESS (UNCERTAINTY & HUMAN REVIEW)
STATUS: COMPLETE and ACCEPTED

PHASE 10 — EXPLAINABILITY & EVIDENCE GRAPH FOUNDATION
STATUS: COMPLETE and ACCEPTED

PHASE 11 — EVALUATION & ABLATION
STATUS: COMPLETE and ACCEPTED

PHASE 12 — CLINICAL SAFETY
STATUS: COMPLETE and ACCEPTED

PHASE 13 — PRODUCTION ENGINEERING, RELIABILITY, OBSERVABILITY, PERFORMANCE & DEPLOYMENT HARDENING
STATUS: IN PROGRESS (Phase 13.0 Audit Complete; Phase 13.1 Security & Secrets Remediation Complete — Awaiting Review)

Next phase:
PHASE 14 — CAPSTONE SYNTHESIS & FINAL SYSTEM INTEGRATION (NOT STARTED)
```

---

## Artifact Index for Phase 13 (Production Engineering Audit & Readiness)

- [Phase 13 Production Engineering Baseline Audit](phase13_production_engineering_audit.md)
- [Phase 13.1 Security & Secrets Remediation Report](phase13_security_remediation.md)
- [Phase 13 Production Readiness Matrix](phase13_production_readiness_matrix.md)
- [Phase 13 Resilience & Failure Matrix (Scenarios 1–18)](phase13_failure_matrix.md)
- [Phase 13 Production Reliability Specification](phase13_reliability_specification.md)
- [Phase 13 Observability & Monitoring Specification](phase13_observability_specification.md)
- [Phase 13 Security Hardening Specification](phase13_security_hardening_specification.md)
- [Phase 13 Production Deployment Specification](phase13_deployment_specification.md)
- [Phase 13 Production Error Taxonomy (PE-01–PE-20)](phase13_error_taxonomy.md)
- [Phase 13 Reproducibility & Audit Verification Guide](phase13_reproducibility.md)
- [Phase 13 Final Production Engineering Report](phase13_production_engineering_report.md)
- [Phase 13 Production Engineering Baseline Test Suite](../../../tests/production_engineering/test_production_engineering_baseline.py)
- [Phase 13.1 Task Endpoint Security Tests](../../../services/ai-service/tests/test_task_security.py)
- [Phase 13.1 Redis Authentication Tests](../../../services/ai-service/tests/test_redis_config.py)
- [Phase 13.1 RSA JWT End-to-End Tests](../../../services/ai-service/tests/test_rsa_jwt_verification.py)
- [Phase 13 Audit Summary Data Artifact](../../../results/phase13/audit_summary.json)


---

## Artifact Index for Phase 12 (Clinical Safety)

- [Phase 12 Clinical Safety Audit](phase12_clinical_safety_audit.md)
- [Phase 12 Safety Architecture & Model](phase12_safety_model.md)
- [Phase 12 Clinical Safety Policy](phase12_safety_policy.md)
- [Phase 12 Safety Error Taxonomy (S1–S24)](phase12_safety_error_taxonomy.md)
- [Phase 12 Machine-Checkable Safety Invariants (INV-01–INV-15)](phase12_safety_invariants.md)
- [Phase 12 Safety Metrics Specification](phase12_safety_metrics.md)
- [Phase 12 Safety Experiment Specification (S-E0–S-E4)](phase12_safety_experiment_specification.md)
- [Phase 12 Deterministic Error Injection Specification (INJ-01–INJ-14)](phase12_error_injection_specification.md)
- [Phase 12 Reproducibility Specification](phase12_reproducibility.md)
- [Phase 12 Final Clinical Safety Report](phase12_clinical_safety_report.md)
- [Canonical Safety Schemas](../../../scripts/safety_schema.py)
- [Clinical Safety Policy Implementation](../../../scripts/safety_policy.py)
- [Deterministic Safety Gates (GATE-01–GATE-20)](../../../scripts/safety_gates.py)
- [Machine-Checkable Invariant Validator](../../../scripts/safety_validator.py)
- [Clinical Safety Metrics Engine](../../../scripts/safety_metrics.py)
- [Controlled Safety Experiment Runner](../../../scripts/safety_experiment.py)
- [Deterministic Error Injection Harness](../../../scripts/error_injector.py)
- [Phase 12 Master Pipeline Runner](../../../scripts/run_phase12_pipeline.py)
- [Synthetic Clinical Safety Scenarios](../../../data/fixtures/phase12/safety_scenarios.json)
- [Phase 12 Clinical Safety Test Suite](../../../tests/clinical_safety)
- [Phase 12 Result Artifacts Bundle](../../../results/phase12)

---

## Artifact Index for Phase 11 (Evaluation & Ablation)

- [Phase 11 Evaluation Audit](phase11_evaluation_audit.md)
- [Canonical Evaluation Schemas](../../../scripts/evaluation_schema.py)
- [Extended Dataset Validator](../../../scripts/dataset_validator_extended.py)
- [Comprehensive Metrics Engine](../../../scripts/evaluation_metrics.py)
- [Controlled Experiment Runner (E0–E4)](../../../scripts/experiment_runner.py)
- [Controlled Ablation Runner (A1–A5)](../../../scripts/ablation_runner.py)
- [Deterministic Error Analyzer](../../../scripts/error_analyzer.py)
- [Statistical Significance Safeguard Analyzer](../../../scripts/statistical_analyzer.py)
- [Phase 11 Master Pipeline Runner](../../../scripts/run_phase11_pipeline.py)
- [Phase 11 Experiment Specification](phase11_experiment_specification.md)
- [Phase 11 Ablation Specification](phase11_ablation_specification.md)
- [Phase 11 Metrics Specification & Report](phase11_metrics_report.md)
- [Phase 11 Error Analysis](phase11_error_analysis.md)
- [Phase 11 Reproducibility Specification](phase11_reproducibility.md)
- [Phase 11 Final Evaluation Report](phase11_evaluation_report.md)
- [Phase 11 Test Suite](../../../tests/evaluation)
- [Phase 11 Result Artifacts Bundle](../../../results/phase11)

---

## Artifact Index for Phase 10 (Explainability & Evidence Graph Foundation)

- [Phase 10 Explainability Audit](phase10_explainability_audit.md)
- [Canonical Evidence Graph Schema](../../../scripts/evidence_graph_schema.py)
- [Canonical Evidence Graph Builder](../../../scripts/evidence_graph_builder.py)
- [Canonical Evidence Graph Validator](../../../scripts/evidence_graph_validator.py)
- [Evidence Graph Specification](phase10_evidence_graph_specification.md)
- [Canonical Explanation Schema](../../../scripts/explanation_schema.py)
- [Deterministic Explanation Generator](../../../scripts/explanation_generator.py)
- [Deterministic Explanation Validator](../../../scripts/explanation_validator.py)
- [Explanation Model & Guardrails Specification](phase10_explanation_model.md)
- [Phase 10 Error Taxonomy (X1–X14)](phase10_error_taxonomy.md)
- [Explainability Metrics Engine](../../../scripts/explainability_metrics.py)
- [Explainability Metrics Specification](phase10_metrics_specification.md)
- [Phase 10 Experiment Harness](../../../scripts/explainability_experiment.py)
- [Phase 10 Development Fixtures](../../../data/fixtures/phase10/explainability_fixtures.json)
- [Phase 10 Development Fixtures README](../../../data/fixtures/phase10/README.md)
- [Phase 10 Explainability Test Suite](../../../tests/explainability)
- [Phase 10 Reproducibility Specification](phase10_reproducibility.md)
- [Phase 10 Final Report](phase10_explainability_report.md)

---

## Artifact Index for Phase 9 (Uncertainty & Human Review Foundation)

- [Phase 9 Uncertainty Audit](phase9_uncertainty_audit.md)
- [Canonical Uncertainty Schema](../../../scripts/uncertainty_schema.py)
- [Canonical Review Schema](../../../scripts/review_schema.py)
- [Uncertainty Model Specification](phase9_uncertainty_model.md)
- [Human Review Workflow Specification](phase9_review_workflow.md)
- [Deterministic Review Routing Policy](../../../scripts/review_policy.py)
- [Review Policy Specification](phase9_review_policy.md)
- [Deterministic Review Prioritizer](../../../scripts/review_priority.py)
- [Review Resolution & Audit Manager](../../../scripts/review_audit.py)
- [Conflict Resolution & Recency Policy](phase9_conflict_resolution.md)
- [Error Taxonomy & Guardrails (U1–U12)](phase9_error_taxonomy.md)
- [Uncertainty Metrics Specification](phase9_metrics_specification.md)
- [Uncertainty Metrics Engine](../../../scripts/uncertainty_metrics.py)
- [Phase 9 Experiment Harness](../../../scripts/human_review_experiment.py)
- [Phase 9 Development Fixtures](../../../data/fixtures/phase9/human_review_fixtures.json)
- [Phase 9 Development Fixtures README](../../../data/fixtures/phase9/README.md)
- [Phase 9 Human Review Test Suite](../../../tests/human_review)
- [Phase 9 Reproducibility Specification](phase9_reproducibility.md)
- [Phase 9 Final Report](phase9_human_review_report.md)

---

## Artifact Index for Phase 8 (Evidence Grounding & Hallucination Evaluation)

- [Phase 8 Grounding Audit](phase8_grounding_audit.md)
- [Canonical Grounding Schema](../../../scripts/grounding_schema.py)
- [Claim Extraction Specification](phase8_claim_extraction_specification.md)
- [Deterministic Claim Extractor](../../../scripts/claim_extractor.py)
- [Evidence Support Policy](phase8_grounding_policy.md)
- [Grounding & Provenance Validator](../../../scripts/grounding_validator.py)
- [Hallucination Error Taxonomy (H1–H10)](phase8_hallucination_error_taxonomy.md)
- [Grounding Metrics Specification](phase8_metrics_specification.md)
- [Grounding Metrics Engine](../../../scripts/grounding_metrics.py)
- [Phase 8 Experiment Matrix (G1–G4)](phase8_experiment_matrix.md)
- [Phase 8 Grounding Experiment Harness](../../../scripts/grounding_experiment.py)
- [Phase 8 Development Fixtures](../../../data/fixtures/phase8/grounding_fixtures.json)
- [Phase 8 Development Fixtures README](../../../data/fixtures/phase8/README.md)
- [Phase 8 Grounding Test Suite](../../../tests/grounding_evaluation)
- [Phase 8 Reproducibility Specification](phase8_reproducibility.md)
- [Phase 8 Final Grounding Evaluation Report](phase8_grounding_evaluation_report.md)

---

## Artifact Index for Phase 7 (RAG vs. Non-RAG Experimental Evaluation)

- [Phase 7 RAG Audit](phase7_rag_audit.md)
- [Controlled RAG vs. Non-RAG Experiment Contract](phase7_rag_nonrag_contract.md)
- [Phase 7 Experiment Matrix & Ablation Design](phase7_experiment_matrix.md)
- [Phase 7 Comparative Error Taxonomy](phase7_rag_nonrag_error_taxonomy.md)
- [Phase 7 Reproducibility & Provenance Specification](phase7_reproducibility.md)
- [Phase 7 Evaluation Methodology & Statistical Protocol](phase7_evaluation_methodology.md)
- [Phase 7 RAG vs. Non-RAG Report](phase7_rag_nonrag_report.md)
- [Non-RAG Experiment Runner (E5)](../../../scripts/nonrag_experiment.py)
- [RAG Experiment Runner (E6/E7/E8)](../../../scripts/rag_experiment.py)
- [Phase 7 Comparative Evaluation Harness](../../../scripts/run_phase7_experiment.py)
- [Phase 7 Test Suite](../../../tests/rag_evaluation)

---

## Artifact Index for Phase 6 (Eligibility Reasoning)

- [Phase 6 Eligibility Reasoning Audit](phase6_eligibility_reasoning_audit.md)
- [Canonical Eligibility Reasoning Contract](eligibility_reasoning_contract.md)
- [Eligibility Evidence Policy](eligibility_evidence_policy.md)
- [Eligibility Uncertainty Policy](eligibility_uncertainty_policy.md)
- [Phase 6 Eligibility Evaluation Methodology](phase6_eligibility_evaluation.md)
- [Eligibility Reasoning Error Taxonomy](eligibility_reasoning_error_taxonomy.md)
- [Phase 6 Eligibility Reasoning Report](phase6_eligibility_reasoning_report.md)
- [Canonical Eligibility Schemas](../../../scripts/eligibility_schema.py)
- [Evidence-Grounded Reasoner](../../../scripts/eligibility_reasoner.py)
- [Deterministic Eligibility Aggregator](../../../scripts/eligibility_aggregator.py)
- [Deterministic Eligibility Validator](../../../scripts/validate_eligibility.py)
- [Phase 6 Eligibility Test Suite](../../../tests/eligibility)

---

## Artifact Index for Phase 5 (Retrieval Engine)

- [Phase 5 Retrieval Audit](phase5_retrieval_audit.md)
- [Canonical Retrieval Contract](retrieval_contract.md)
- [Retrieval Pydantic Schemas](../../../scripts/retrieval_schema.py)
- [Modular Retrieval Engine & Algorithms](../../../scripts/retrieval_engine.py)
- [Retrieval Evaluation Utilities](../../../scripts/retrieval_evaluation.py)
- [Retrieval Error Taxonomy](retrieval_error_taxonomy.md)
- [Phase 5 Retrieval Experiment Matrix](phase5_retrieval_experiment_matrix.md)
- [Phase 5 Retrieval Report](phase5_retrieval_report.md)
- [Phase 5 Retrieval Test Suite](../../../tests/retrieval)

---

## Artifact Index for Phase 4 (Patient Clinical Information Extraction)

- [Phase 4 Patient Pipeline Audit](phase4_patient_pipeline_audit.md)
- [Canonical Patient Profile Schemas](../../../scripts/patient_schema.py)
- [Patient Temporal Representation Specification](patient_temporal_representation.md)
- [Patient Uncertainty & Negation Specification](patient_uncertainty_specification.md)
- [Patient Information Provenance Specification](patient_information_provenance.md)
- [Modular Patient Extractor Interface](../../../scripts/patient_extractor.py)
- [Deterministic Patient Profile Validator](../../../scripts/validate_patient_profile.py)
- [Patient Extraction Evaluation Design](patient_extraction_evaluation.md)
- [Patient Extraction Error Taxonomy](patient_extraction_error_taxonomy.md)
- [Phase 4 Patient Information Report](phase4_patient_information_report.md)
- [Phase 4 Development Fixture README](../../../data/fixtures/phase4/README.md)
- [Phase 4 Patient Profile Development Fixture](../../../data/fixtures/phase4/patient_clinical_profile_fixture.json)
- [Phase 4 Extraction Contract Fixture](../../../data/fixtures/phase4/patient_extraction_contract.json)
- [Phase 4 Test Suite](../../../tests/patient_information)

---

## Artifact Index for Phase 3 (Clinical Trial Document Intelligence)

- [Phase 3 Document Pipeline Audit](phase3_document_pipeline_audit.md)
- [Canonical Document Intelligence Schemas](../../../scripts/document_schema.py)
- [Criterion Representation Specification](criterion_representation_specification.md)
- [Document Provenance Specification](document_provenance_specification.md)
- [Deterministic Section Normalizer](../../../scripts/section_normalizer.py)
- [Deterministic Document Extraction Validator](../../../scripts/validate_document_extraction.py)
- [Document Extraction Evaluation Design](document_extraction_evaluation.md)
- [Document Extraction Error Taxonomy](document_extraction_error_taxonomy.md)
- [Phase 3 Document Intelligence Report](phase3_document_intelligence_report.md)
- [Phase 3 Development Fixture README](../../../data/fixtures/phase3/README.md)
- [Phase 3 Trial Document Development Fixture](../../../data/fixtures/phase3/trial_document_fixture.json)
- [Phase 3 Extraction Contract Fixture](../../../data/fixtures/phase3/document_extraction_contract.json)
- [Phase 3 Test Suite](../../../tests/document_intelligence)

---

## Artifact Index for Phase 2 (Dataset + Ground Truth)

- [Dataset Source Audit](dataset_source_audit.md)
- [Dataset Card](dataset_card.md)
- [Dataset Statistics](dataset_statistics.md)
- [Phase 2 Dataset Report](phase2_dataset_report.md)
- [Dataset Reproduction Guide](../../../data/README.md)
- [Dataset Master Manifest](../../../data/manifests/dataset_manifest.json)
- [Dataset SHA-256 Checksums](../../../data/manifests/checksums.sha256)
- [Canonical Dataset Schemas](../../../scripts/dataset_schema.py)
- [Dataset Quality Validator](../../../scripts/validate_dataset.py)
- [Synthetic Patient Generator](../../../scripts/data_generation/generate_synthetic_patients.py)

---

## Artifact Index for Phase 1 (Research Problem & Evaluation Design)

- [Phase 1 Research Problem](phase1_research_problem.md)
- [Research Questions](research_questions.md)
- [Hypotheses](hypotheses.md)
- [Evaluation Methodology](evaluation_methodology.md)
- [Dataset Specification](dataset_specification.md)
- [Ground Truth Schema](ground_truth_schema.md)
- [Metrics Specification](metrics_specification.md)
- [Experiment Matrix](experiment_matrix.md)
- [Error Taxonomy](error_taxonomy.md)
- [Reproducibility Specification](reproducibility_specification.md)

---

## Artifact Index for Phase 0 (Current System Audit)

- [Phase 0 System Audit](phase0_system_audit.md)
- [Architecture Baseline](architecture_baseline.md)
- [AI Pipeline Baseline](ai_pipeline_baseline.md)
- [Data Pipeline Baseline](data_pipeline_baseline.md)
- [Evaluation Baseline](evaluation_baseline.md)
- [Security Baseline](security_baseline.md)
- [Capstone Gap Analysis](capstone_gap_analysis.md)
