import logging
from typing import Any
from uuid import UUID

from sqlalchemy.exc import IntegrityError
from app.models.trial import Trial
from app.models.trial_criteria import TrialCriteria
from app.repositories.trial_criteria_repository import (
    TrialCriteriaRepository,
)
from app.repositories.trial_repository import TrialRepository
from app.schemas.trial import (
    TrialCreate,
    TrialUpdate,
)
from app.services.audit_service import AuditService
from app.services.embedding_service import EmbeddingService
from app.services.llm_service import LLMService
from app.services.pdf_service import PDFService
from app.services.text_cleaner import TextCleaner
from app.exceptions.api_exceptions import BadRequestException

logger = logging.getLogger(__name__)


class TrialService:
    """
    Business logic for clinical trials.
    """

    def __init__(
        self,
        repository: TrialRepository,
        criteria_repository: TrialCriteriaRepository,
        pdf_service: PDFService,
        text_cleaner: TextCleaner,
        llm_service: LLMService,
        embedding_service: EmbeddingService,
        audit_service: AuditService,
    ) -> None:
        self.repository = repository
        self.criteria_repository = criteria_repository
        self.pdf_service = pdf_service
        self.text_cleaner = text_cleaner
        self.llm_service = llm_service
        self.embedding_service = embedding_service
        self.audit_service = audit_service

    @staticmethod
    def _actor_audit_fields(
        current_user: dict[str, Any] | None,
    ) -> dict[str, Any]:
        if not current_user:
            return {}
        fields: dict[str, Any] = {}
        sub = current_user.get("sub")
        if sub:
            try:
                fields["performed_by_id"] = UUID(str(sub))
            except (TypeError, ValueError):
                pass
        if current_user.get("email"):
            fields["performed_by_username"] = current_user["email"]
        if current_user.get("role"):
            fields["performed_by_role"] = current_user["role"]
        return fields

    def _build_trial_embedding_text(
        self,
        trial: Trial,
        inclusion_criteria: list[str] | None = None,
        exclusion_criteria: list[str] | None = None,
    ) -> str:
        """
        Build a canonical text representation of a clinical trial.

        This text is embedded for first-stage semantic trial retrieval.
        """

        text_parts = [
            f"Title: {trial.title}",
            f"Condition: {trial.condition or ''}",
            f"Summary: {trial.brief_summary or ''}",
            f"Phase: {trial.phase or ''}",
            f"Status: {trial.status or ''}",
        ]

        if inclusion_criteria:
            text_parts.append(
                "Inclusion criteria: "
                + " ".join(inclusion_criteria)
            )

        if exclusion_criteria:
            text_parts.append(
                "Exclusion criteria: "
                + " ".join(exclusion_criteria)
            )

        return "\n".join(
            part
            for part in text_parts
            if part.strip()
        )

    def _build_trial_embedding_from_model(
        self,
        trial: Trial,
    ) -> str:
        """Build canonical trial embedding text preserving existing criteria."""
        criteria = getattr(trial, "criteria", None) or []
        inclusion_criteria = [
            c.description
            for c in criteria
            if (c.criteria_type or "").upper() == "INCLUSION"
        ]
        exclusion_criteria = [
            c.description
            for c in criteria
            if (c.criteria_type or "").upper() == "EXCLUSION"
        ]
        return self._build_trial_embedding_text(
            trial=trial,
            inclusion_criteria=inclusion_criteria,
            exclusion_criteria=exclusion_criteria,
        )

    def _persist_trial_with_criteria_and_audit(
        self,
        *,
        trial: Trial,
        criteria_specs: list[tuple[str, str]],
        hospital_id: UUID,
        current_user: dict[str, Any] | None,
        audit_details: str,
        refresh_trial: bool = False,
    ) -> int:
        """Persist a trial, its criteria, embeddings, and audit event atomically."""
        self.repository.create_trial(trial)
        self.repository.flush()

        created_criteria = [
            TrialCriteria(
                trial_id=trial.id,
                criteria_type=criteria_type,
                description=description,
            )
            for criteria_type, description in criteria_specs
        ]
        for entity in created_criteria:
            self.criteria_repository.create(entity)

        if created_criteria:
            self.criteria_repository.flush()
            for entity in created_criteria:
                self.embedding_service.create_trial_embedding(
                    criteria_id=entity.id,
                    text=entity.description,
                )

        trial_embedding_text = self._build_trial_embedding_text(
            trial=trial,
            inclusion_criteria=[
                c.description
                for c in created_criteria
                if (c.criteria_type or "").upper() == "INCLUSION"
            ],
            exclusion_criteria=[
                c.description
                for c in created_criteria
                if (c.criteria_type or "").upper() == "EXCLUSION"
            ],
        )
        self.embedding_service.create_or_update_trial_embedding(
            trial_id=trial.id,
            text=trial_embedding_text,
        )

        self.audit_service.log(
            action="CREATE_TRIAL",
            resource_type="Trial",
            resource_id=trial.id,
            hospital_id=hospital_id,
            **self._actor_audit_fields(current_user),
            details=audit_details,
            commit=False,
        )

        self.repository.commit()
        if refresh_trial:
            self.repository.refresh(trial)

        return len(created_criteria)

    def create_trial(
        self,
        trial_data: TrialCreate,
        hospital_id: UUID,
        current_user: dict[str, Any] | None = None,
    ) -> Trial:
        """
        Create a new clinical trial.
        """

        try:
            existing_trial = (
                self.repository.find_existing_trial(
                    hospital_id=hospital_id,
                    title=trial_data.title,
                    condition=trial_data.condition,
                    phase=trial_data.phase,
                )
            )

            if existing_trial is not None:
                return existing_trial

            trial = Trial(
                title=trial_data.title,
                brief_summary=(
                    trial_data.brief_summary or ""
                ),
                condition=trial_data.condition,
                phase=trial_data.phase,
                status=trial_data.status,
                hospital_id=hospital_id,
            )

            criteria_inputs = list(trial_data.criteria or [])
            if not criteria_inputs:
                fallback_parts = [
                    p.strip()
                    for p in (trial.condition, trial.brief_summary, trial.title)
                    if p and p.strip()
                ]
                criteria_specs = (
                    [
                        (
                            "INCLUSION",
                            f"Clinical profile compatible with: {'; '.join(fallback_parts[:2])}"[:2000],
                        )
                    ]
                    if fallback_parts
                    else []
                )
            else:
                criteria_specs = [
                    (c.criteria_type.upper(), c.description.strip())
                    for c in criteria_inputs
                    if c.description.strip()
                ]

            self._persist_trial_with_criteria_and_audit(
                trial=trial,
                criteria_specs=criteria_specs,
                hospital_id=hospital_id,
                current_user=current_user,
                audit_details=f"Trial '{trial.title}' created.",
                refresh_trial=True,
            )

            return trial

        except Exception:
            self.repository.rollback()

            logger.exception(
                "Failed to create trial '%s'.",
                trial_data.title,
            )

            raise

    def get_trial(
        self,
        trial_id: UUID,
        hospital_id: UUID,
    ) -> Trial | None:
        """
        Retrieve a trial by ID.
        """
        return self.repository.get_trial_by_id(
            trial_id,
            hospital_id,
        )


    def update_trial(
        self,
        trial_id: UUID,
        hospital_id: UUID,
        trial_data: TrialUpdate,
        current_user: dict[str, Any] | None = None,
    ) -> Trial | None:
        """
        Update an existing clinical trial.
        """

        trial = self.repository.get_trial_by_id(
            trial_id,
            hospital_id,
        )

        if trial is None:
            return None

        update_data = trial_data.model_dump(
            exclude_unset=True,
            exclude_none=True,
        )

        if not update_data:
            return trial

        try:
            self.repository.update_trial(
                trial,
                update_data,
            )

            self.repository.flush()

            trial_embedding_text = (
                self._build_trial_embedding_from_model(trial)
            )

            self.embedding_service.create_or_update_trial_embedding(
                trial_id=trial.id,
                text=trial_embedding_text,
            )

            self.audit_service.log(
                action="UPDATE_TRIAL",
                resource_type="Trial",
                resource_id=trial.id,
                hospital_id=hospital_id,
                **self._actor_audit_fields(current_user),
                details=(
                    f"Trial '{trial.title}' updated."
                ),
                commit=False,
            )

            self.repository.commit()

            self.repository.refresh(
                trial
            )

            return trial

        except Exception:
            self.repository.rollback()

            logger.exception(
                "Failed to update trial %s.",
                trial_id,
            )

            raise

    def list_trials(
        self,
        hospital_id: UUID,
    ) -> list[Trial]:
        """
        Retrieve all clinical trials.
        """
        return self.repository.list_trials(hospital_id)

    def delete_trial(
        self,
        trial_id: UUID,
        hospital_id: UUID,
        current_user: dict[str, Any] | None = None,
    ) -> bool:
        """
        Delete a clinical trial.
        """

        trial = self.repository.get_trial_by_id(
            trial_id,
            hospital_id,
        )

        if trial is None:
            return False

        trial_title = trial.title

        try:
            self.repository.delete_trial(
                trial
            )

            self.repository.flush()

            self.audit_service.log(
                action="DELETE_TRIAL",
                resource_type="Trial",
                resource_id=trial_id,
                hospital_id=hospital_id,
                **self._actor_audit_fields(current_user),
                details=(
                    f"Trial '{trial_title}' deleted."
                ),
                commit=False,
            )

            self.repository.commit()

            return True

        except IntegrityError as exc:
            self.repository.rollback()
            raise BadRequestException(
                "Cannot delete trial because it has recorded patient matches."
            ) from exc

        except Exception:
            self.repository.rollback()

            logger.exception(
                "Failed to delete trial %s.",
                trial_id,
            )

            raise

    def process_pdf(
        self,
        file_path: str,
        hospital_id: UUID,
        current_user: dict[str, Any] | None = None,
    ) -> dict[str, str]:
        """
        Process a saved clinical trial PDF.

        The PDF is extracted and converted into structured trial
        information. Before creating anything in the database,
        an existing trial is checked using hospital + title +
        condition + phase.

        If the trial already exists, the import is skipped so that
        duplicate trials, criteria, and embeddings are not created.
        """

        try:
            raw_text = self.pdf_service.extract_text(file_path)

        except ValueError as exc:
            raise BadRequestException(
                str(exc)
            ) from exc

        clean_text = self.text_cleaner.clean(raw_text)

        extraction = self.llm_service.extract_trial_information(
            clean_text
        )

        # ------------------------------------------------------------
        # DUPLICATE CHECK
        # ------------------------------------------------------------

        existing_trial = self.repository.find_existing_trial(
            hospital_id=hospital_id,
            title=extraction.title,
            condition=extraction.condition,
            phase=extraction.phase,
        )

        if existing_trial is not None:
            logger.info(
                "Trial already exists. Skipping duplicate PDF import. "
                "trial_id=%s hospital_id=%s title='%s'",
                existing_trial.id,
                hospital_id,
                existing_trial.title,
            )

            return {
                "trial_id": str(existing_trial.id),
                "message": (
                    "Trial already exists. "
                    "Duplicate import skipped."
                ),
            }

        # ------------------------------------------------------------
        # CREATE TRIAL + CRITERIA + EMBEDDINGS
        #
        # One database transaction owns the entire PDF import.
        # ------------------------------------------------------------

        try:
            trial = Trial(
                title=extraction.title,
                brief_summary="",
                condition=extraction.condition,
                phase=extraction.phase,
                status=extraction.recruitment_status,
                hospital_id=hospital_id,
            )

            criteria_specs = [
                ("INCLUSION", text) for text in extraction.inclusion_criteria
            ] + [
                ("EXCLUSION", text) for text in extraction.exclusion_criteria
            ]

            criteria_count = self._persist_trial_with_criteria_and_audit(
                trial=trial,
                criteria_specs=criteria_specs,
                hospital_id=hospital_id,
                current_user=current_user,
                audit_details=f"Trial '{trial.title}' created from PDF import.",
                refresh_trial=False,
            )

            logger.info(
                "Trial PDF processed successfully. "
                "trial_id=%s criteria_count=%s",
                trial.id,
                criteria_count,
            )

            return {
                "trial_id": str(trial.id),
                "message": "Trial imported successfully.",
            }

        except Exception:

            self.repository.rollback()

            logger.exception(
                "Failed to process PDF '%s'.",
                file_path,
            )

            raise