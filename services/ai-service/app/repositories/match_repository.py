from datetime import datetime
import logging
from typing import Any
from uuid import UUID

from sqlalchemy import case, func
from sqlalchemy.orm import Session

from app.models.match import Match


logger = logging.getLogger(__name__)


class MatchRepository:
    """
    Handles all database operations for persisted matches.

    Every read method requires hospital_id and filters on it
    explicitly, alongside whichever other identifier is supplied.
    This repository makes no assumption that an id passed in by a
    caller has already been hospital-scoped upstream.
    """

    def __init__(
        self,
        db: Session,
    ) -> None:
        self.db = db

    def create_match(
        self,
        match: Match,
    ) -> Match:
        """
        Add a new match entity.
        """

        self.db.add(match)

        return match

    def get_match_by_id(
        self,
        match_id: UUID,
        hospital_id: UUID,
    ) -> Match | None:
        """
        Retrieve a match only from the authenticated hospital.
        """

        return (
            self.db.query(Match)
            .filter(
                Match.id == match_id,
                Match.hospital_id == hospital_id,
            )
            .first()
        )

    def list_matches_for_patient(
        self,
        patient_id: UUID,
        hospital_id: UUID,
    ) -> list[Match]:
        """
        Retrieve all matches for a patient, scoped to a hospital.
        """

        return (
            self.db.query(Match)
            .filter(
                Match.patient_id == patient_id,
                Match.hospital_id == hospital_id,
            )
            .order_by(
                Match.created_at.desc(),
            )
            .all()
        )

    def list_matches_for_trial(
        self,
        trial_id: UUID,
        hospital_id: UUID,
    ) -> list[Match]:
        """
        Retrieve all matches for a trial, scoped to a hospital.
        """

        return (
            self.db.query(Match)
            .filter(
                Match.trial_id == trial_id,
                Match.hospital_id == hospital_id,
            )
            .order_by(
                Match.created_at.desc(),
            )
            .all()
        )

    def get_by_patient_and_trial(
        self,
        patient_id: UUID,
        trial_id: UUID,
        hospital_id: UUID,
    ) -> Match | None:
        """
        Retrieve an existing match for a specific patient and trial inside a hospital.
        """

        return (
            self.db.query(Match)
            .filter(
                Match.patient_id == patient_id,
                Match.trial_id == trial_id,
                Match.hospital_id == hospital_id,
            )
            .first()
        )

    def count_positive_matches_for_patient(
        self,
        patient_id: UUID,
        hospital_id: UUID,
    ) -> int:
        """
        Count matches for a patient that are Eligible or Possibly Eligible.
        """

        return (
            self.db.query(Match)
            .filter(
                Match.patient_id == patient_id,
                Match.hospital_id == hospital_id,
                Match.overall_status.in_(["Eligible", "Possibly Eligible"]),
            )
            .count()
        )

    def get_hospital_summary(
        self,
        hospital_id: UUID,
        start_dt: datetime | None = None,
        end_dt: datetime | None = None,
    ) -> dict[str, int]:
        """
        Aggregate persisted eligibility match statistics for a hospital.
        """

        query = self.db.query(
            func.count(Match.id),
            func.coalesce(
                func.sum(case((Match.overall_status == "Eligible", 1), else_=0)),
                0,
            ),
            func.coalesce(
                func.sum(
                    case((Match.overall_status == "Possibly Eligible", 1), else_=0)
                ),
                0,
            ),
            func.coalesce(
                func.sum(case((Match.overall_status == "Not Eligible", 1), else_=0)),
                0,
            ),
            func.count(
                func.distinct(
                    case(
                        (
                            Match.overall_status.in_(
                                ["Eligible", "Possibly Eligible"]
                            ),
                            Match.patient_id,
                        )
                    )
                )
            ),
        ).filter(Match.hospital_id == hospital_id)

        if start_dt is not None:
            query = query.filter(Match.created_at >= start_dt)

        if end_dt is not None:
            query = query.filter(Match.created_at <= end_dt)

        row = query.one()
        return {
            "total_evaluations": int(row[0] or 0),
            "eligible_count": int(row[1] or 0),
            "possibly_eligible_count": int(row[2] or 0),
            "not_eligible_count": int(row[3] or 0),
            "patients_matched_count": int(row[4] or 0),
        }

    def commit(self) -> None:
        """
        Commit database transaction.
        """

        self.db.commit()

    def rollback(self) -> None:
        """
        Rollback database transaction.
        """

        self.db.rollback()

    def refresh(
        self,
        instance: Any,
    ) -> None:
        """
        Refresh entity from database.
        """

        self.db.refresh(instance)
