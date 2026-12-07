from typing import Annotated, Any
from uuid import UUID

from fastapi import (
    APIRouter,
    Depends,
    HTTPException,
    Request,
    status,
)

from app.config.settings import settings
from app.config.roles import (
    HOSPITAL_ADMIN,
    SYSTEM_ADMIN,
)

from app.api.deps import (
    get_current_hospital_id,
    get_match_repository,
    get_patient_note_service,
    get_patient_service,
    require_admin_or_doctor,
    require_roles,
)

from app.config.rate_limit import limiter
from app.repositories.match_repository import MatchRepository

from app.schemas import (
    PatientCreate,
    PatientListResponse,
    PatientResponse,
    PatientUpdate,
)

from app.schemas.match import MatchResponse

from app.schemas.patient_note import (
    PatientNoteCreate,
    PatientNoteResponse,
)

from app.services.patient_note_service import PatientNoteService
from app.services.patient_service import PatientService


router = APIRouter(
    prefix=f"{settings.API_PREFIX}/patients",
    tags=["Patients"],
)


@router.post(
    "",
    response_model=PatientResponse,
    status_code=status.HTTP_201_CREATED,
)
@limiter.limit("30/minute")
def create_patient(
    request: Request,
    patient: PatientCreate,
    current_user: Annotated[
        dict[str, Any],
        Depends(require_admin_or_doctor()),
    ],
    service: Annotated[
        PatientService,
        Depends(get_patient_service),
    ],
    hospital_id: Annotated[
        UUID,
        Depends(get_current_hospital_id),
    ],
) -> PatientResponse:
    """
    Create a new patient inside the authenticated hospital.
    """

    return service.create_patient(
        patient_data=patient,
        hospital_id=hospital_id,
        current_user=current_user,
    )


@router.get(
    "",
    response_model=PatientListResponse,
)
@limiter.limit("60/minute")
def list_patients(
    request: Request,
    current_user: Annotated[
        dict[str, Any],
        Depends(require_admin_or_doctor()),
    ],
    service: Annotated[
        PatientService,
        Depends(get_patient_service),
    ],
    hospital_id: Annotated[
        UUID,
        Depends(get_current_hospital_id),
    ],
) -> PatientListResponse:
    """
    Retrieve all patients belonging to the authenticated hospital.
    """

    patients = service.list_patients(
        hospital_id=hospital_id,
    )

    return PatientListResponse(
        patients=patients,
        total=len(patients),
        page=1,
        page_size=len(patients),
    )


@router.get(
    "/{patient_id}",
    response_model=PatientResponse,
)
@limiter.limit("60/minute")
def get_patient(
    request: Request,
    patient_id: UUID,
    current_user: Annotated[
        dict[str, Any],
        Depends(require_admin_or_doctor()),
    ],
    service: Annotated[
        PatientService,
        Depends(get_patient_service),
    ],
    hospital_id: Annotated[
        UUID,
        Depends(get_current_hospital_id),
    ],
) -> PatientResponse:
    """
    Retrieve a patient from the authenticated hospital.
    """

    patient = service.get_patient(
        patient_id=patient_id,
        hospital_id=hospital_id,
    )

    if patient is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Patient not found.",
        )

    return patient


@router.put(
    "/{patient_id}",
    response_model=PatientResponse,
)
@limiter.limit("20/minute")
def update_patient(
    request: Request,
    patient_id: UUID,
    patient: PatientUpdate,
    current_user: Annotated[
        dict[str, Any],
        Depends(require_admin_or_doctor()),
    ],
    service: Annotated[
        PatientService,
        Depends(get_patient_service),
    ],
    hospital_id: Annotated[
        UUID,
        Depends(get_current_hospital_id),
    ],
) -> PatientResponse:
    """
    Update a patient.
    """

    updated_patient = service.update_patient(
        patient_id=patient_id,
        hospital_id=hospital_id,
        patient_data=patient,
        current_user=current_user,
    )

    if updated_patient is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Patient not found.",
        )

    return updated_patient


@router.delete(
    "/{patient_id}",
    status_code=status.HTTP_204_NO_CONTENT,
)
@limiter.limit("10/minute")
def delete_patient(
    request: Request,
    patient_id: UUID,
    current_user: Annotated[
        dict[str, Any],
        Depends(
            require_roles(
                SYSTEM_ADMIN,
                HOSPITAL_ADMIN,
            )
        ),
    ],
    service: Annotated[
        PatientService,
        Depends(get_patient_service),
    ],
    hospital_id: Annotated[
        UUID,
        Depends(get_current_hospital_id),
    ],
) -> None:
    """
    Delete a patient.

    Only SYSTEM_ADMIN and HOSPITAL_ADMIN roles can delete patient records.
    """

    deleted = service.delete_patient(
        patient_id=patient_id,
        hospital_id=hospital_id,
        current_user=current_user,
    )

    if not deleted:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Patient not found.",
        )


@router.post(
    "/{patient_id}/notes",
    response_model=PatientNoteResponse,
    status_code=status.HTTP_201_CREATED,
)
@limiter.limit("30/minute")
def create_patient_note(
    request: Request,
    patient_id: UUID,
    note: PatientNoteCreate,
    current_user: Annotated[
        dict[str, Any],
        Depends(require_admin_or_doctor()),
    ],
    service: Annotated[
        PatientNoteService,
        Depends(get_patient_note_service),
    ],
    hospital_id: Annotated[
        UUID,
        Depends(get_current_hospital_id),
    ],
) -> PatientNoteResponse:
    """
    Create a patient note and generate its embedding.

    Hospital ownership validation is handled
    inside the service/repository layer.
    """

    return service.create_note(
        patient_id=patient_id,
        note_data=note,
        hospital_id=hospital_id,
        current_user=current_user,
    )

@router.get(
    "/{patient_id}/notes",
    response_model=list[PatientNoteResponse],
)
@limiter.limit("60/minute")
def list_patient_notes(
    request: Request,
    patient_id: UUID,
    current_user: Annotated[
        dict[str, Any],
        Depends(require_admin_or_doctor()),
    ],
    service: Annotated[
        PatientNoteService,
        Depends(get_patient_note_service),
    ],
    hospital_id: Annotated[
        UUID,
        Depends(get_current_hospital_id),
    ],
) -> list[PatientNoteResponse]:
    """
    Retrieve all clinical notes for a patient
    belonging to the authenticated hospital.
    """

    return service.list_notes(
        patient_id=patient_id,
        hospital_id=hospital_id,
    )


@router.get(
    "/{patient_id}/matches",
    response_model=list[MatchResponse],
)
@limiter.limit("60/minute")
def list_patient_matches(
    request: Request,
    patient_id: UUID,
    _: Annotated[
        dict[str, Any],
        Depends(require_admin_or_doctor()),
    ],
    patient_service: Annotated[
        PatientService,
        Depends(get_patient_service),
    ],
    match_repository: Annotated[
        MatchRepository,
        Depends(get_match_repository),
    ],
    hospital_id: Annotated[
        UUID,
        Depends(get_current_hospital_id),
    ],
) -> list[MatchResponse]:
    """
    Retrieve persisted clinical trial matches for a patient
    belonging to the authenticated hospital.
    """

    patient = patient_service.get_patient(
        patient_id=patient_id,
        hospital_id=hospital_id,
    )
    if patient is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Patient not found.",
        )

    matches = match_repository.list_matches_for_patient(
        patient_id=patient_id,
        hospital_id=hospital_id,
    )
    return [
        MatchResponse(
            id=m.id,
            patient_id=m.patient_id,
            trial_id=m.trial_id,
            hospital_id=m.hospital_id,
            trial_title=m.trial.title if m.trial else None,
            trial_condition=m.trial.condition if m.trial else None,
            trial_phase=m.trial.phase if m.trial else None,
            trial_status=m.trial.status if m.trial else None,
            confidence=m.confidence,
            overall_status=m.overall_status,
            matched_criteria=list(m.matched_criteria or []),
            failed_criteria=list(m.failed_criteria or []),
            missing_information=list(m.missing_information or []),
            explanation=m.explanation,
            model_version=m.model_version,
            created_at=m.created_at,
            updated_at=m.updated_at,
        )
        for m in matches
    ]