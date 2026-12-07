"""
Historical Snapshot (Phase 8 Isolation Guard):
Preserves the pre-Phase-15 snapshot assertion that string-matched Phase 8 metric
field names across services/ai-service/app/. Superseded by AST dependency boundary
verification in tests/grounding_evaluation/test_grounding_isolation_and_guardrails.py.
"""

import os
import subprocess


class TestGroundingIsolationHistoricalSnapshot:
    """Preserved pre-Phase-15 string-matching isolation snapshot."""

    def test_production_services_untouched_and_unimporting(self):
        """Zero Phase 8 terms appear in services/ai-service/app and services/ has zero diff."""
        diff = subprocess.run(
            ["git", "diff", "--stat", "--", "services/"],
            capture_output=True,
            text=True,
            check=True,
        )
        assert diff.stdout.strip() == "", f"Production files modified:\n{diff.stdout}"

        forbidden = [
            "grounding_schema",
            "claim_extractor",
            "grounding_validator",
            "grounding_metrics",
            "grounding_experiment",
        ]
        services_dir = os.path.join("services", "ai-service", "app")
        for root, _, files in os.walk(services_dir):
            for file in files:
                if file.endswith(".py"):
                    full_path = os.path.join(root, file)
                    with open(full_path, "r", encoding="utf-8") as f:
                        content = f.read()
                        for term in forbidden:
                            assert term not in content, (
                                f"Production file '{full_path}' references historical term '{term}'!"
                            )
