"""Evaluation-only calibrated Stage-2 prompt variant (production prompt unchanged)."""

from __future__ import annotations

import difflib
import sys
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parents[2]
AI_SERVICE_DIR = REPO_ROOT / "services" / "ai-service"
if str(AI_SERVICE_DIR) not in sys.path:
    sys.path.insert(0, str(AI_SERVICE_DIR))

from app.prompts.trial_matching_prompt import TRIAL_MATCHING_PROMPT  # noqa: E402
from app.rag.prompt_builder import PromptBuilder  # noqa: E402

CALIBRATED_PROMPT_VERSION = "stage2_calibrated_v1"

_PROD_DECISION_BLOCK = """# DECISION RULES

## Eligible

Return Eligible ONLY when:

- All required inclusion criteria are explicitly satisfied.
- No exclusion criteria are triggered.
- No critical information is missing.

---

## Possibly Eligible

Return Possibly Eligible when:

- No required inclusion criterion is explicitly failed.
- No exclusion criterion is explicitly triggered.
- One or more eligibility requirements remain unknown.

This classification may be used even when no inclusion criterion
has yet been explicitly satisfied, provided that the available
patient information does not establish that the patient is
Not Eligible.

Do not return Eligible while any critical eligibility requirement
remains unknown."""

_CALIBRATED_DECISION_BLOCK = """# DECISION RULES

## Eligible

Return Eligible when ALL of the following hold:

- Every required inclusion criterion that the patient note can address is satisfied (no required inclusion criterion is explicitly failed).
- No stated exclusion criterion is explicitly triggered (NEVER return Eligible when any stated exclusion criterion is triggered).
- Any remaining unknowns (such as confirmatory screening labs, imaging/staging tests, ECOG/performance status, or unmentioned exclusion checks requiring clinical confirmation) are explicitly listed in missing_information for the human clinician to confirm.

---

## Possibly Eligible

Return Possibly Eligible when:

- No required inclusion criterion is explicitly failed and no stated exclusion criterion is explicitly triggered,
- AND the patient note either cannot establish alignment with core disease/treatment inclusion criteria or leaves substantial ambiguity preventing an Eligible screening determination."""

assert TRIAL_MATCHING_PROMPT.count(_PROD_DECISION_BLOCK) == 1, (
    "Expected exact single occurrence of _PROD_DECISION_BLOCK in TRIAL_MATCHING_PROMPT."
)

CALIBRATED_TRIAL_MATCHING_PROMPT = TRIAL_MATCHING_PROMPT.replace(
    _PROD_DECISION_BLOCK,
    _CALIBRATED_DECISION_BLOCK,
    1,
)


def build_calibrated_matching_prompt(
    patient_note: str,
    retrieved_criteria: list[dict],
) -> str:
    """Render evaluation-only calibrated prompt with identical trial/patient formatting."""
    baseline = PromptBuilder.build_matching_prompt(
        patient_note=patient_note,
        retrieved_criteria=retrieved_criteria,
    )
    assert baseline.count(_PROD_DECISION_BLOCK) == 1
    return baseline.replace(_PROD_DECISION_BLOCK, _CALIBRATED_DECISION_BLOCK, 1)


def get_calibrated_prompt_diff() -> str:
    """Return unified diff between production TRIAL_MATCHING_PROMPT and calibrated variant."""
    return "".join(
        difflib.unified_diff(
            TRIAL_MATCHING_PROMPT.splitlines(keepends=True),
            CALIBRATED_TRIAL_MATCHING_PROMPT.splitlines(keepends=True),
            fromfile="services/ai-service/app/prompts/trial_matching_prompt.py (production)",
            tofile=f"evaluation/benchmarks/calibrated_prompt.py ({CALIBRATED_PROMPT_VERSION})",
            n=3,
        )
    )
