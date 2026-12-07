"""Pure retrieval-fusion, validation, metadata, grounding, and abstention helpers for MatchingService."""

import logging
import re
from uuid import UUID

from app.config.settings import settings
from app.metrics.metrics import EVIDENCE_DROPPED, EVIDENCE_GROUNDED
from app.schemas.eligibility import (
    EligibilityEvaluationResponse,
    EligibilityResponse,
    EligibilityStatus,
)

logger = logging.getLogger(__name__)


def validate_llm_trial_results(
    llm_results: list[EligibilityResponse],
    expected_trial_ids: set[str],
) -> None:
    """Validate that the LLM returned one evaluation per retrieved clinical trial."""
    returned_trial_ids: list[str] = []

    for result in llm_results:
        if len(result.trial_ids_evaluated) != 1:
            raise ValueError(
                "Each eligibility result must correspond "
                "to exactly one clinical trial."
            )
        returned_trial_ids.append(result.trial_ids_evaluated[0])

    returned_trial_id_set = set(returned_trial_ids)
    unexpected_trial_ids = returned_trial_id_set - expected_trial_ids

    if unexpected_trial_ids:
        logger.error(
            "LLM returned trial IDs that were not retrieved: %s",
            sorted(unexpected_trial_ids),
        )
        raise ValueError(
            "LLM returned an evaluation for an unexpected clinical trial."
        )

    if len(returned_trial_ids) != len(returned_trial_id_set):
        logger.error(
            "LLM returned duplicate eligibility evaluations. trial_ids=%s",
            returned_trial_ids,
        )
        raise ValueError("LLM returned duplicate clinical trial evaluations.")

    missing_trial_ids = expected_trial_ids - returned_trial_id_set
    if missing_trial_ids:
        logger.error(
            "LLM did not evaluate all retrieved trials. missing_trial_ids=%s",
            sorted(missing_trial_ids),
        )
        raise ValueError(
            "LLM did not return an eligibility evaluation for every retrieved clinical trial."
        )


def fuse_rrf_candidates(
    dense_rows: list[dict],
    lexical_rows: list[dict],
    limit: int,
    k: int = 60,
) -> list[tuple[UUID, float]]:
    """Fuse dense and lexical trial rankings with Reciprocal Rank Fusion (1 / (k + rank))."""
    scores: dict[UUID, float] = {}
    best_rank: dict[UUID, int] = {}

    for rank, row in enumerate(dense_rows, start=1):
        tid = row["trial_id"]
        scores[tid] = scores.get(tid, 0.0) + (1.0 / (k + rank))
        if tid not in best_rank or rank < best_rank[tid]:
            best_rank[tid] = rank

    for rank, row in enumerate(lexical_rows, start=1):
        tid = row["trial_id"]
        scores[tid] = scores.get(tid, 0.0) + (1.0 / (k + rank))
        if tid not in best_rank or rank < best_rank[tid]:
            best_rank[tid] = rank

    ordered = sorted(
        scores.items(),
        key=lambda item: (-item[1], best_rank[item[0]], str(item[0])),
    )
    return ordered[: max(1, min(limit, 100))]


def normalize_evidence_text(value: str) -> str:
    """Collapse internal whitespace runs for verbatim substring grounding."""
    return re.sub(r"\s+", " ", value).strip()


def ground_criterion_evidence(
    results: list[EligibilityResponse],
    *,
    patient_note: str,
    verified_note_id: UUID | None,
    note_id_was_supplied: bool,
) -> None:
    """Verify criterion quotes appear verbatim in the authenticated source note."""
    normalized_note = normalize_evidence_text(patient_note)
    source_note_verified = (
        not note_id_was_supplied or verified_note_id is not None
    )

    for result in results:
        for verdict in result.criterion_verdicts:
            quote = verdict.evidence_quote
            normalized_quote = (
                normalize_evidence_text(quote)
                if quote is not None
                else ""
            )
            if (
                source_note_verified
                and len(normalized_quote) >= settings.EVIDENCE_MIN_QUOTE_LENGTH
                and normalized_quote in normalized_note
            ):
                verdict.grounded = True
                verdict.note_id = verified_note_id
                EVIDENCE_GROUNDED.inc()
            else:
                verdict.evidence_quote = None
                verdict.note_id = None
                verdict.grounded = False
                EVIDENCE_DROPPED.inc()


def extract_trial_metadata(
    filtered_criteria: list[dict],
) -> dict[str, dict[str, str | None]]:
    """Map trial_id strings to display metadata from retrieved criteria rows."""
    metadata: dict[str, dict[str, str | None]] = {}
    for row in filtered_criteria:
        tid = row.get("trial_id")
        if tid is None:
            continue
        tid_str = str(tid)
        if tid_str not in metadata:
            metadata[tid_str] = {
                "title": row.get("title"),
                "condition": row.get("condition"),
                "phase": row.get("phase"),
                "status": row.get("status"),
                "brief_summary": row.get("brief_summary"),
            }
    return metadata


def enrich_results_with_trial_metadata(
    results: list[EligibilityResponse],
    trial_metadata: dict[str, dict[str, str | None]],
) -> None:
    """Attach trial title, condition, phase, and status to each evaluation result."""
    for result in results:
        if len(result.trial_ids_evaluated) != 1:
            continue
        meta = trial_metadata.get(result.trial_ids_evaluated[0])
        if not meta:
            continue
        result.trial_title = meta.get("title")
        result.trial_condition = meta.get("condition")
        result.trial_phase = meta.get("phase")
        result.trial_status = meta.get("status")


def build_abstention_response(
    *,
    summary: str,
    missing_information: list[str],
    recommendation: str,
    reasoning: str,
) -> EligibilityEvaluationResponse:
    """Build a fail-closed POSSIBLY_ELIGIBLE abstention response with zero confidence."""
    return EligibilityEvaluationResponse(
        results=[
            EligibilityResponse(
                eligibility=EligibilityStatus.POSSIBLY_ELIGIBLE,
                confidence=0.0,
                trial_ids_evaluated=[],
                summary=summary,
                matched_inclusion=[],
                failed_inclusion=[],
                satisfied_exclusion=[],
                triggered_exclusion=[],
                missing_information=missing_information,
                recommendation=recommendation,
                matched_criteria=[],
                failed_criteria=[],
                reasoning=reasoning,
            )
        ]
    )
