from datetime import date, datetime, timezone
from typing import Annotated, Any
from uuid import UUID

from fastapi import APIRouter, Depends, HTTPException, Request, status
from pydantic import BaseModel, ConfigDict, Field

from app.api.deps import (
    get_current_hospital_id,
    get_match_repository,
    get_matching_service,
    require_doctor_or_researcher,
    require_trial_viewer,
)
from app.config.rate_limit import limiter
from app.config.roles import TRIAL_SPONSOR
from app.config.settings import settings
from app.repositories.match_repository import MatchRepository
from app.schemas import MatchingResponse
from app.schemas.eligibility import EligibilityEvaluationResponse
from app.schemas.match import MatchSummaryResponse
from app.services.matching_service import MatchingService


class MatchingRequest(BaseModel):
    patient_note: str = Field(
        min_length=20,
        max_length=10000,
        description="Clinical note used for semantic trial matching.",
        examples=[
            (
                "54-year-old male with Stage II colon cancer. "
                "Completed surgery. ECOG 0. "
                "No liver disease. Creatinine normal."
            )
        ],
    )

    limit: int = Field(
        default=settings.TOP_K_RESULTS,
        ge=1,
        le=100,
        description="Maximum number of criteria to retrieve.",
        examples=[10],
    )

    patient_id: UUID | None = Field(
        default=None,
        description="Patient whose saved note is being evaluated and whose matches may be persisted.",
    )

    note_id: UUID | None = Field(
        default=None,
        description="Optional saved patient note used as the evidence source.",
    )

    model_config = ConfigDict(
        extra="forbid",
    )


router = APIRouter(
    prefix=f"{settings.API_PREFIX}/matching",
    tags=["Matching"],
)


@router.post(
    "/search",
    response_model=MatchingResponse,
    summary="Semantic Trial Search",
    description=(
        "Retrieve the most relevant clinical trial "
        "criteria using vector similarity search."
    ),
)
@limiter.limit(settings.SEARCH_RATE_LIMIT)
def search_matching_trials(
    request: Request,
    body: MatchingRequest,
    _: Annotated[
        dict[str, Any],
        Depends(require_doctor_or_researcher()),
    ],
    service: Annotated[
        MatchingService,
        Depends(get_matching_service),
    ],
    hospital_id: Annotated[
        UUID,
        Depends(get_current_hospital_id),
    ],
) -> MatchingResponse:
    """
    Search for the most similar trial criteria.
    """

    return service.find_matching_criteria(
        patient_note=body.patient_note,
        hospital_id=hospital_id,
        limit=body.limit,
    )


@router.post(
    "/evaluate",
    response_model=EligibilityEvaluationResponse,
    summary="Evaluate Clinical Trial Eligibility",
    description=(
        "Evaluate patient eligibility using semantic "
        "retrieval followed by Gemini reasoning."
    ),
)
@limiter.limit(settings.EVALUATE_RATE_LIMIT)
def evaluate_patient_eligibility(
    request: Request,
    body: MatchingRequest,
    current_user: Annotated[
        dict[str, Any],
        Depends(require_doctor_or_researcher()),
    ],
    service: Annotated[
        MatchingService,
        Depends(get_matching_service),
    ],
    hospital_id: Annotated[
        UUID,
        Depends(get_current_hospital_id),
    ],
) -> EligibilityEvaluationResponse:
    """
    Evaluate a patient's eligibility for a clinical trial using
    semantic retrieval followed by LLM reasoning.
    """

    return service.evaluate_eligibility(
        patient_note=body.patient_note,
        hospital_id=hospital_id,
        current_user=current_user,
        limit=body.limit,
        patient_id=body.patient_id,
        note_id=body.note_id,
    )


@router.get(
    "/summary",
    response_model=MatchSummaryResponse,
    summary="Hospital Eligibility Evaluation Summary",
    description=(
        "Aggregate counts of persisted eligibility evaluations for the "
        "authenticated hospital, optionally filtered by date range."
    ),
)
@limiter.limit("60/minute")
def get_matching_summary(
    request: Request,
    current_user: Annotated[
        dict[str, Any],
        Depends(require_trial_viewer()),
    ],
    match_repository: Annotated[
        MatchRepository,
        Depends(get_match_repository),
    ],
    hospital_id: Annotated[
        UUID,
        Depends(get_current_hospital_id),
    ],
    start_date: date | None = None,
    end_date: date | None = None,
) -> MatchSummaryResponse:
    """
    Return persisted match statistics for the authenticated hospital.
    """

    if start_date and end_date and start_date > end_date:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="start_date must not be after end_date.",
        )

    start_dt = (
        datetime(
            start_date.year,
            start_date.month,
            start_date.day,
            0,
            0,
            0,
            tzinfo=timezone.utc,
        )
        if start_date
        else None
    )
    end_dt = (
        datetime(
            end_date.year,
            end_date.month,
            end_date.day,
            23,
            59,
            59,
            999999,
            tzinfo=timezone.utc,
        )
        if end_date
        else None
    )

    summary = match_repository.get_hospital_summary(
        hospital_id=hospital_id,
        start_dt=start_dt,
        end_dt=end_dt,
    )
    if current_user.get("role") == TRIAL_SPONSOR:
        summary["patients_matched_count"] = None

    return MatchSummaryResponse(**summary)
