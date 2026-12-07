"""
Phase 9 Dependency Boundary and Clinical Benchmark Guardrails.

Replaces string-matching isolation in tests/historical/test_phase9_isolation.py
with AST import verification ensuring production code does not import Phase 9
research scripts while permitting read-only evaluation schema fields.
"""

import ast
from pathlib import Path

from scripts.human_review_experiment import has_validated_benchmark

REPO_ROOT = Path(__file__).resolve().parents[2]
FORBIDDEN_PREFIXES = (
    "scripts.human_review_",
    "uncertainty_schema",
    "review_schema",
    "review_policy",
    "review_priority",
    "review_audit",
    "human_review_experiment",
)


def test_production_services_do_not_import_phase9_scripts():
    """Verify via AST that services/ai-service/app never imports Phase 9 research modules."""
    services_dir = REPO_ROOT / "services" / "ai-service" / "app"
    violations = []
    for py_file in services_dir.rglob("*.py"):
        tree = ast.parse(py_file.read_text(encoding="utf-8"), filename=str(py_file))
        for node in ast.walk(tree):
            if isinstance(node, ast.Import):
                for alias in node.names:
                    if alias.name.startswith(FORBIDDEN_PREFIXES):
                        violations.append((str(py_file), alias.name))
            elif isinstance(node, ast.ImportFrom) and node.module:
                if node.module.startswith(FORBIDDEN_PREFIXES):
                    violations.append((str(py_file), node.module))

    assert not violations, f"Found Phase 9 imports in production services: {violations}"


def test_empirical_benchmark_guardrail():
    """Verify that has_validated_benchmark() remains False on dev fixtures."""
    assert has_validated_benchmark() is False
