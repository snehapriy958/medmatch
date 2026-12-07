"""
Tests for Grounding Isolation, Production Protection, and Benchmark Guardrails.
Phase 8: Grounding Evaluation & Faithfulness Auditing.
"""

import ast
from pathlib import Path
import pytest

from scripts.grounding_experiment import GroundingExperimentHarness
from scripts.nonrag_experiment import InformationLeakageError, NonRAGExperimentRunner

REPO_ROOT = Path(__file__).resolve().parents[2]
RESEARCH_MODULE_PREFIXES = (
    "scripts.grounding_",
    "scripts.nonrag_",
    "grounding_schema",
    "claim_extractor",
    "grounding_validator",
    "grounding_experiment",
)


class TestGroundingIsolationAndGuardrails:
    """Verifies strict production isolation, anti-leakage guards, and benchmark guardrails."""

    def test_g1_nonrag_grounding_strictly_withholds_retrieval(self):
        """G1 evaluation executes without retrieval and has zero retrieval context."""
        harness = GroundingExperimentHarness()
        criteria = [{"id": "c1", "criteria_type": "INCLUSION", "description": "Metastatic NSCLC"}]
        facts = [
            {
                "fact_id": "f1",
                "concept": "metastatic NSCLC",
                "assertion": "PRESENT",
                "snippet": "metastatic NSCLC",
                "start_char": 0,
                "end_char": 16,
            }
        ]

        result = harness.run_g1_nonrag_grounding(
            trial_id="TRIAL-G1",
            criteria=criteria,
            patient_facts=facts,
            demographics={"age": 55},
        )

        assert result["condition"] == "G1_NONRAG"
        trial_eval = result["trial_evaluation"]
        assert trial_eval.total_criteria_evaluated == 1
        for crit in trial_eval.criterion_evaluations:
            for cit in crit.evidence_citations:
                assert not cit.source_field.startswith("dense:")
                assert not cit.source_field.startswith("hybrid_rrf:")
                assert not cit.source_field.startswith("hybrid_reranked:")

    def test_g1_rejects_retrieval_leakage(self):
        """NonRAG runner in G1 raises InformationLeakageError if retrieval metadata is present."""
        runner = NonRAGExperimentRunner()
        leaky_input = {
            "retrieved_evidence": {"source": "dense", "score": 0.85},
            "criteria": [{"id": "c1", "description": "Age >= 18"}],
        }
        with pytest.raises(InformationLeakageError):
            runner.assert_no_retrieval_leakage(leaky_input)

    def test_benchmark_guardrail_prevents_unvalidated_claims(self):
        """Guardrail confirms external benchmark is not ingested."""
        harness = GroundingExperimentHarness()
        assert harness.check_research_benchmark_available(data_dir="data") is False

    def test_production_services_do_not_import_research_scripts(self):
        """Verify via AST that production AI service code never imports Phase 8 research modules."""
        services_dir = REPO_ROOT / "services" / "ai-service" / "app"
        violations = []
        for py_file in services_dir.rglob("*.py"):
            tree = ast.parse(py_file.read_text(encoding="utf-8"), filename=str(py_file))
            for node in ast.walk(tree):
                if isinstance(node, ast.Import):
                    for alias in node.names:
                        if alias.name.startswith(RESEARCH_MODULE_PREFIXES):
                            violations.append((str(py_file), alias.name))
                elif isinstance(node, ast.ImportFrom) and node.module:
                    if node.module.startswith(RESEARCH_MODULE_PREFIXES):
                        violations.append((str(py_file), node.module))

        assert not violations, f"Production code imports Phase 8 research scripts: {violations}"
