from datetime import datetime
from uuid import UUID

from pydantic import BaseModel, ConfigDict, Field


class MatchResponse(BaseModel):
    id: UUID
    patient_id: UUID
    trial_id: UUID
    hospital_id: UUID
    trial_title: str | None = None
    trial_condition: str | None = None
    trial_phase: str | None = None
    trial_status: str | None = None
    confidence: float
    overall_status: str
    matched_criteria: list[str] = Field(default_factory=list)
    failed_criteria: list[str] = Field(default_factory=list)
    missing_information: list[str] = Field(default_factory=list)
    explanation: str
    model_version: str
    created_at: datetime
    updated_at: datetime

    model_config = ConfigDict(from_attributes=True)


class MatchSummaryResponse(BaseModel):
    """Hospital-scoped aggregate statistics for persisted eligibility matches."""

    total_evaluations: int
    eligible_count: int
    possibly_eligible_count: int
    not_eligible_count: int
    patients_matched_count: int | None = None
