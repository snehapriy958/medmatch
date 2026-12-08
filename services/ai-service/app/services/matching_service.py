import logging
from uuid import UUID

from app.cache.cache_keys import CacheKeys
from app.cache.cache_service import CacheService
from app.config.settings import settings
from app.exceptions.api_exceptions import NotFoundException
from app.metrics.metrics import (
    EMBEDDING_REQUESTS,
    LLM_CACHE_HITS,
    LLM_CACHE_MISSES,
    LLM_REQUESTS,
    MATCH_DURATION,
    MATCH_FAILURE,
    MATCH_REQUESTS,
    MATCH_SUCCESS,
    RETRIEVAL_CACHE_HITS,
    RETRIEVAL_CACHE_MISSES,
)
from app.models.match import Match
from app.rag.prompt_builder import PromptBuilder
from app.repositories.hospital_repository import HospitalRepository
from app.repositories.match_repository import MatchRepository
from app.repositories.matching_repository import MatchingRepository
from app.repositories.patient_repository import PatientRepository
from app.repositories.patient_note_repository import PatientNoteRepository
from app.repositories.trial_criteria_repository import (
    TrialCriteriaRepository,
)
from app.schemas import (
    MatchingResponse,
    MatchingResult,
)
from app.schemas.eligibility import (
    EligibilityEvaluationResponse,
    EligibilityResponse,
)
from app.services.audit_service import AuditService
from app.services.embedding_service import EmbeddingService
from app.services.llm_service import LLMService
from app.services.matching_postprocess import (
    build_abstention_response,
    enrich_results_with_trial_metadata,
    extract_trial_metadata,
    fuse_rrf_candidates,
    ground_criterion_evidence,
    normalize_evidence_text,
    validate_llm_trial_results,
)

logger = logging.getLogger(__name__)


class MatchingService:
    """
    Business logic for semantic clinical trial matching and
    eligibility evaluation.

    Retrieval is tenant-isolated by hospital and eligibility
    evaluations are validated against the exact trials retrieved
    before results are returned or cached.
    """

    def __init__(
        self,
        repository: MatchingRepository,
        trial_criteria_repository: TrialCriteriaRepository,
        hospital_repository: HospitalRepository,
        embedding_service: EmbeddingService,
        llm_service: LLMService,
        audit_service: AuditService,
        match_repository: MatchRepository | None = None,
        patient_repository: PatientRepository | None = None,
        patient_note_repository: PatientNoteRepository | None = None,
    ) -> None:
        self.repository = repository
        self.trial_criteria_repository = (
            trial_criteria_repository
        )
        self.hospital_repository = hospital_repository
        self.embedding_service = embedding_service
        self.llm_service = llm_service
        self.audit_service = audit_service
        self.match_repository = match_repository
        self.patient_repository = patient_repository
        self.patient_note_repository = patient_note_repository
        self.cache = CacheService()

    @staticmethod
    def _normalize_evidence_text(value: str) -> str:
        return normalize_evidence_text(value)

    def _verify_source_note(
        self,
        *,
        patient_note: str,
        hospital_id: UUID,
        note_id: UUID | None,
        patient_id: UUID | None,
    ) -> UUID | None:
        if (
            note_id is None
            or patient_id is None
            or self.patient_note_repository is None
        ):
            return None
        note = self.patient_note_repository.get_by_id(note_id, hospital_id)
        if note is None or note.patient_id != patient_id:
            return None
        if self._normalize_evidence_text(note.note) != self._normalize_evidence_text(patient_note):
            return None
        return note.id

    @classmethod
    def _ground_criterion_evidence(
        cls,
        results: list[EligibilityResponse],
        *,
        patient_note: str,
        verified_note_id: UUID | None,
        note_id_was_supplied: bool,
    ) -> None:
        ground_criterion_evidence(
            results,
            patient_note=patient_note,
            verified_note_id=verified_note_id,
            note_id_was_supplied=note_id_was_supplied,
        )

    def _log_matching_audit(
        self,
        result: EligibilityResponse,
        current_user: dict,
        hospital_name: str,
        filtered_criteria: list[dict],
        patient_note: str,
    ) -> None:
        """
        Write an audit log for an eligibility evaluation.

        The patient note itself is intentionally not written to the
        audit details to avoid storing unnecessary clinical content.
        """

        try:
            self.audit_service.log(
                action="ELIGIBILITY_EVALUATED",
                resource_type="Matching",
                performed_by_id=UUID(current_user["sub"]),
                performed_by_username=current_user["email"],
                performed_by_role=current_user["role"],
                hospital_id=UUID(current_user["hospital_id"]),
                hospital_name=hospital_name,
                resource_id=None,
                details=(
                    f"Eligibility={result.eligibility}; "
                    f"Confidence={result.confidence}; "
                    f"MatchedInclusion={len(result.matched_inclusion)}; "
                    f"FailedInclusion={len(result.failed_inclusion)}; "
                    f"TriggeredExclusion={len(result.triggered_exclusion)}; "
                    f"MissingInfo={len(result.missing_information)}; "
                    f"TopMatches={len(filtered_criteria)}"
                ),
            )

        except Exception:
            logger.exception(
                "Failed to write eligibility audit log."
            )

    def _validate_user_hospital(
        self,
        hospital_id: UUID,
        current_user: dict,
    ) -> UUID:
        """
        Ensure the hospital supplied to the service matches the
        authenticated user's hospital.

        This provides a defensive tenant-isolation check before
        retrieval, LLM evaluation, caching, or audit logging.
        """

        try:
            user_hospital_id = UUID(
                current_user["hospital_id"]
            )

        except (KeyError, ValueError, TypeError) as exc:
            logger.error(
                "Invalid or missing hospital_id in current user."
            )

            raise ValueError(
                "Current user does not contain a valid hospital ID."
            ) from exc

        if user_hospital_id != hospital_id:
            logger.error(
                "Hospital mismatch during eligibility evaluation. "
                "requested_hospital=%s user_hospital=%s",
                hospital_id,
                user_hospital_id,
            )

            raise ValueError(
                "Hospital access mismatch."
            )

        return user_hospital_id

    def _retrieve_matching_criteria(
        self,
        patient_note: str,
        hospital_id: UUID,
        limit: int,
    ) -> list[dict]:
        """
        Retrieve candidate clinical trials using trial-level
        semantic similarity ranking.

        Results are tenant-isolated and cached per hospital.
        """

        limit = max(1, min(limit, 100))

        retrieval_mode = getattr(settings, "RETRIEVAL_MODE", "dense")
        cache_note = (
            f"{hospital_id}:{patient_note}"
            if retrieval_mode == "dense"
            else f"{hospital_id}:{retrieval_mode}:{patient_note}"
        )
        cache_key = CacheKeys.retrieval(
            patient_note=cache_note,
            top_k=limit,
        )

        cached_results = self.cache.get(
            cache_key
        )

        if cached_results is not None:
            RETRIEVAL_CACHE_HITS.inc()

            logger.info(
                "Retrieval cache HIT (hospital=%s)",
                hospital_id,
            )

            return cached_results

        RETRIEVAL_CACHE_MISSES.inc()

        logger.info(
            "Retrieval cache MISS (hospital=%s)",
            hospital_id,
        )

        EMBEDDING_REQUESTS.inc()

        embedding = (
            self.embedding_service.generate_embedding(
                patient_note
            )
        )

        criteria = (
            self.repository.find_similar_criteria(
                embedding=embedding,
                hospital_id=hospital_id,
                limit=limit,
            )
        )

        filtered_results = [
            criterion
            for criterion in criteria
            if criterion["distance"]
            <= settings.SIMILARITY_THRESHOLD
        ]

        if retrieval_mode == "hybrid":
            filtered_results = self._apply_hybrid_fusion(
                dense_rows=filtered_results,
                patient_note=patient_note,
                embedding=embedding,
                hospital_id=hospital_id,
                limit=limit,
            )

        self.cache.set(
            key=cache_key,
            value=filtered_results,
            ttl=settings.RETRIEVAL_CACHE_TTL,
        )

        return filtered_results

    def _apply_hybrid_fusion(
        self,
        *,
        dense_rows: list[dict],
        patient_note: str,
        embedding: list[float],
        hospital_id: UUID,
        limit: int,
    ) -> list[dict]:
        """Fuse dense vector candidates with lexical candidates using RRF k=60."""
        try:
            lexical_trials = self.repository.find_lexical_trials(
                query_text=patient_note,
                hospital_id=hospital_id,
                limit=limit,
            )
        except Exception as exc:
            logger.warning(
                "Lexical retrieval stage failed (hospital=%s); falling back to dense retrieval.",
                hospital_id,
                exc_info=exc,
            )
            return dense_rows

        fused_pairs = fuse_rrf_candidates(
            dense_rows=dense_rows,
            lexical_rows=lexical_trials,
            limit=limit,
            k=60,
        )
        dense_by_trial: dict[UUID, dict] = {}
        for row in dense_rows:
            tid = row["trial_id"]
            if tid not in dense_by_trial:
                dense_by_trial[tid] = row

        missing_ids = [tid for tid, _ in fused_pairs if tid not in dense_by_trial]
        hydrated_by_trial: dict[UUID, dict] = {}
        if missing_ids:
            hydrated_rows = self.repository.get_representative_criteria_for_trials(
                trial_ids=missing_ids,
                embedding=embedding,
                hospital_id=hospital_id,
            )
            for row in hydrated_rows:
                tid = row["trial_id"]
                if tid not in hydrated_by_trial:
                    hydrated_by_trial[tid] = row

        fused_results: list[dict] = []
        for tid, rrf_score in fused_pairs:
            row = dense_by_trial.get(tid) or hydrated_by_trial.get(tid)
            if row is not None:
                enriched = dict(row)
                enriched["rrf_score"] = rrf_score
                fused_results.append(enriched)
        return fused_results

    def _get_retrieved_trial_ids(
        self,
        filtered_criteria: list[dict],
    ) -> set[str]:
        """
        Return the unique clinical trial IDs represented by the
        retrieved criteria.

        These IDs define the exact set of trials that Gemini is
        permitted to evaluate.
        """

        trial_ids: set[str] = set()

        for criterion in filtered_criteria:

            trial_id = criterion.get(
                "trial_id"
            )

            if trial_id is None:
                continue

            trial_ids.add(
                str(trial_id)
            )

        return trial_ids

    @staticmethod
    def _extract_trial_metadata(
        filtered_criteria: list[dict],
    ) -> dict[str, dict[str, str | None]]:
        """Map trial_id -> display metadata from retrieved criteria rows."""
        return extract_trial_metadata(filtered_criteria)

    @staticmethod
    def _enrich_results_with_trial_metadata(
        results: list[EligibilityResponse],
        trial_metadata: dict[str, dict[str, str | None]],
    ) -> None:
        """Attach trial title/condition/phase/status to each evaluation result."""
        enrich_results_with_trial_metadata(results, trial_metadata)

    def _persist_patient_matches(
        self,
        patient_id: UUID,
        hospital_id: UUID,
        results: list[EligibilityResponse],
    ) -> None:
        """Upsert evaluated trial matches for the given patient and refresh match_count."""
        if self.patient_repository is None or self.match_repository is None:
            return

        patient = self.patient_repository.get_patient_by_id(
            patient_id=patient_id,
            hospital_id=hospital_id,
        )
        if patient is None:
            return

        for evaluation in results:
            if len(evaluation.trial_ids_evaluated) != 1:
                continue
            try:
                trial_uuid = UUID(evaluation.trial_ids_evaluated[0])
            except ValueError:
                continue

            existing = self.match_repository.get_by_patient_and_trial(
                patient_id=patient_id,
                trial_id=trial_uuid,
                hospital_id=hospital_id,
            )

            overall_status = (
                evaluation.eligibility.value
                if hasattr(evaluation.eligibility, "value")
                else str(evaluation.eligibility)
            )
            matched_list = list(evaluation.matched_inclusion or evaluation.matched_criteria or [])
            failed_list = list(evaluation.failed_inclusion or evaluation.failed_criteria or [])
            missing_list = list(evaluation.missing_information or [])

            if existing is not None:
                existing.confidence = evaluation.confidence
                existing.overall_status = overall_status
                existing.matched_criteria = matched_list
                existing.failed_criteria = failed_list
                existing.missing_information = missing_list
                existing.explanation = evaluation.reasoning
                existing.model_version = settings.LLM_MODEL
            else:
                self.match_repository.create_match(
                    Match(
                        patient_id=patient_id,
                        trial_id=trial_uuid,
                        hospital_id=hospital_id,
                        confidence=evaluation.confidence,
                        overall_status=overall_status,
                        matched_criteria=matched_list,
                        failed_criteria=failed_list,
                        missing_information=missing_list,
                        explanation=evaluation.reasoning,
                        model_version=settings.LLM_MODEL,
                    )
                )

        self.match_repository.db.flush()
        patient.match_count = self.match_repository.count_positive_matches_for_patient(
            patient_id=patient_id,
            hospital_id=hospital_id,
        )
        self.match_repository.commit()

    def _get_complete_trial_criteria(
        self,
        trial_ids: set[str],
        trial_metadata: dict[str, dict[str, str | None]] | None = None,
    ) -> list[dict]:
        """
        Fetch every inclusion and exclusion criterion for the candidate
        trials identified during semantic retrieval using a batched query.

        Semantic retrieval is used only to discover candidate trials.
        Eligibility evaluation must use the complete criterion set for
        each candidate trial.
        """
        if not trial_ids:
            return []

        sorted_trial_ids = sorted(trial_ids)
        uuids = [UUID(tid) for tid in sorted_trial_ids]

        trial_meta = trial_metadata or {}

        def _build_entry(criterion, tid_str: str) -> dict:
            meta = trial_meta.get(tid_str, {})
            return {
                "id": str(criterion.id),
                "trial_id": tid_str,
                "criteria_type": criterion.criteria_type,
                "description": criterion.description,
                "title": meta.get("title"),
                "condition": meta.get("condition"),
                "phase": meta.get("phase"),
                "status": meta.get("status"),
                "brief_summary": meta.get("brief_summary"),
            }

        # Use set-based batched retrieval if available on repository
        if hasattr(self.trial_criteria_repository, "list_by_trial_ids"):
            criteria_records = (
                self.trial_criteria_repository.list_by_trial_ids(uuids)
            )

            # Group criteria by trial_id to maintain deterministic trial ordering
            criteria_by_trial: dict[str, list[dict]] = {
                tid: [] for tid in sorted_trial_ids
            }

            for criterion in criteria_records:
                crit_trial_id = str(criterion.trial_id)
                if crit_trial_id in criteria_by_trial:
                    criteria_by_trial[crit_trial_id].append(
                        _build_entry(criterion, crit_trial_id)
                    )

            complete_criteria: list[dict] = []
            for trial_id in sorted_trial_ids:
                complete_criteria.extend(criteria_by_trial[trial_id])

            return complete_criteria

        # Fallback for mock environments that only mock list_by_trial
        complete_criteria: list[dict] = []
        for trial_id in sorted_trial_ids:
            criteria = (
                self.trial_criteria_repository.list_by_trial(
                    UUID(trial_id)
                )
            )
            for criterion in criteria:
                complete_criteria.append(
                    _build_entry(criterion, str(criterion.trial_id))
                )

        return complete_criteria

    def _validate_llm_trial_results(
        self,
        llm_results: list[EligibilityResponse],
        expected_trial_ids: set[str],
    ) -> None:
        """
        Validate that Gemini returned exactly one evaluation for
        every retrieved clinical trial.
        """
        validate_llm_trial_results(
            llm_results=llm_results,
            expected_trial_ids=expected_trial_ids,
        )

    def find_matching_criteria(
        self,
        patient_note: str,
        hospital_id: UUID,
        limit: int = 10,
    ) -> MatchingResponse:
        """
        Generate an embedding for the patient note, retrieve the top
        candidate trials, and return one representative criterion
        per trial.

        The retrieval layer may contain multiple criteria for each
        trial, but the search API represents each trial only once.
        """

        if not patient_note.strip():
            raise ValueError(
                "Patient note cannot be empty."
            )

        limit = max(
            1,
            min(limit, 100),
        )

        filtered_results = (
            self._retrieve_matching_criteria(
                patient_note=patient_note,
                hospital_id=hospital_id,
                limit=limit,
            )
        )

        # Deduplicate by trial ID and retain the criterion with
        # the smallest cosine distance.
        best_by_trial: dict[UUID, dict] = {}

        for result in filtered_results:

            trial_id = result[
                "trial_id"
            ]

            existing = best_by_trial.get(
                trial_id
            )

            if (
                existing is None
                or result["distance"]
                < existing["distance"]
            ):
                best_by_trial[trial_id] = result

        ranked_results = sorted(
            best_by_trial.values(),
            key=lambda result: (
                -float(result["rrf_score"]) if "rrf_score" in result else 0.0,
                result["distance"],
            ),
        )

        ranked_results = ranked_results[
            :limit
        ]

        matches = [
            MatchingResult(
                **{k: v for k, v in result.items() if k != "rrf_score"}
            )
            for result in ranked_results
        ]

        return MatchingResponse(
            query=patient_note,
            total_matches=len(
                ranked_results
            ),
            returned_matches=len(
                matches
            ),
            similarity_threshold=(
                settings.SIMILARITY_THRESHOLD
            ),
            matches=matches,
        )

    def evaluate_eligibility(
        self,
        patient_note: str,
        hospital_id: UUID,
        current_user: dict,
        limit: int = 10,
        patient_id: UUID | None = None,
        note_id: UUID | None = None,
    ) -> EligibilityEvaluationResponse:
        """
        Evaluate patient eligibility using condition-aware semantic
        retrieval followed by independent LLM reasoning for each
        retrieved clinical trial.
        """

        if not patient_note.strip():
            raise ValueError(
                "Patient note cannot be empty."
            )

        limit = max(
            1,
            min(limit, 100),
        )

        validated_hospital_id = (
            self._validate_user_hospital(
                hospital_id=hospital_id,
                current_user=current_user,
            )
        )
        verified_note_id = self._verify_source_note(
            patient_note=patient_note,
            hospital_id=validated_hospital_id,
            note_id=note_id,
            patient_id=patient_id,
        )

        MATCH_REQUESTS.inc()

        with MATCH_DURATION.time():

            try:

                if patient_id is not None and self.patient_repository is not None:
                    patient_record = self.patient_repository.get_patient_by_id(
                        patient_id=patient_id,
                        hospital_id=validated_hospital_id,
                    )
                    if patient_record is None:
                        raise NotFoundException("Patient not found.")

                filtered_criteria = (
                    self._retrieve_matching_criteria(
                        patient_note=patient_note,
                        hospital_id=validated_hospital_id,
                        limit=limit,
                    )
                )

                trial_metadata = self._extract_trial_metadata(filtered_criteria)

                expected_trial_ids = (
                    self._get_retrieved_trial_ids(
                        filtered_criteria
                    )
                )

                complete_trial_criteria = (
                    self._get_complete_trial_criteria(
                        expected_trial_ids,
                        trial_metadata=trial_metadata,
                    )
                )

                if expected_trial_ids and not complete_trial_criteria:
                    raise ValueError(
                        "Candidate trials were retrieved, but no complete "
                        "trial criteria could be loaded."
                    )

                logger.info(
                    "Eligibility retrieval completed. "
                    "hospital=%s retrieved_criteria_count=%d "
                    "complete_criteria_count=%d trial_count=%d",
                    validated_hospital_id,
                    len(filtered_criteria),
                    len(complete_trial_criteria),
                    len(expected_trial_ids),
                )

                # No criteria means there is no specific trial
                # against which eligibility can safely be evaluated.
                if not filtered_criteria:

                    logger.info(
                        "No matching trial criteria found. "
                        "Skipping Gemini eligibility evaluation. "
                        "hospital=%s",
                        validated_hospital_id,
                    )

                    response = build_abstention_response(
                        summary=(
                            "No matching clinical trial criteria were retrieved. "
                            "Eligibility cannot be determined."
                        ),
                        missing_information=[
                            "No matching clinical trial criteria available."
                        ],
                        recommendation=(
                            "Retrieve additional clinical trial criteria before making "
                            "an eligibility determination."
                        ),
                        reasoning=(
                            "No trial criteria were retrieved for this patient. "
                            "Therefore, eligibility cannot be determined for a specific "
                            "clinical trial."
                        ),
                    )

                    MATCH_SUCCESS.inc()

                    return response

                prompt = (
                    PromptBuilder.build_matching_prompt(
                        patient_note=patient_note,
                        retrieved_criteria=complete_trial_criteria,
                    )
                )

                # Do not log the full prompt because it may contain
                # sensitive clinical information.
                logger.info(
                    "Eligibility prompt built. "
                    "hospital=%s trial_count=%d criteria_count=%d",
                    validated_hospital_id,
                    len(expected_trial_ids),
                    len(filtered_criteria),
                )

                hospital = (
                    self.hospital_repository.get_by_id(
                        validated_hospital_id
                    )
                )

                hospital_name = (
                    hospital.name
                    if hospital is not None
                    else "Unknown Hospital"
                )

                cache_key = CacheKeys.llm(
                    f"{validated_hospital_id}:{verified_note_id or ''}:{prompt}",
                )

                cached_result = (
                    self.cache.get(
                        cache_key
                    )
                )

                if cached_result is not None:

                    LLM_CACHE_HITS.inc()

                    logger.info(
                        "LLM cache HIT (hospital=%s)",
                        validated_hospital_id,
                    )

                    response = (
                        EligibilityEvaluationResponse(
                            **cached_result
                        )
                    )

                    self._validate_llm_trial_results(
                        llm_results=response.results,
                        expected_trial_ids=expected_trial_ids,
                    )
                    self._enrich_results_with_trial_metadata(
                        response.results,
                        trial_metadata,
                    )
                    self._ground_criterion_evidence(
                        response.results,
                        patient_note=patient_note,
                        verified_note_id=verified_note_id,
                        note_id_was_supplied=note_id is not None,
                    )
                    self._persist_and_audit_results(
                        results=response.results,
                        patient_id=patient_id,
                        hospital_id=validated_hospital_id,
                        current_user=current_user,
                        hospital_name=hospital_name,
                        filtered_criteria=filtered_criteria,
                        patient_note=patient_note,
                    )
                    return response

                LLM_CACHE_MISSES.inc()

                logger.info(
                    "LLM cache MISS (hospital=%s)",
                    validated_hospital_id,
                )

                LLM_REQUESTS.inc()

                llm_results = (
                    self.llm_service
                    .evaluate_eligibility(
                        prompt=prompt
                    )
                )

                try:

                    self._validate_llm_trial_results(
                        llm_results=llm_results,
                        expected_trial_ids=(
                            expected_trial_ids
                        ),
                    )

                except ValueError as exc:

                    logger.warning(
                        "LLM eligibility response failed trial validation. "
                        "Returning safe abstention. reason=%s",
                        str(exc),
                    )

                    MATCH_SUCCESS.inc()

                    return build_abstention_response(
                        summary=(
                            "No reliable clinical trial eligibility "
                            "evaluation could be produced for the "
                            "retrieved candidate trials."
                        ),
                        missing_information=[
                            "Reliable trial-specific eligibility evaluation"
                        ],
                        recommendation=(
                            "Do not treat this as an eligibility decision. "
                            "Review the candidate trials manually."
                        ),
                        reasoning=(
                            "The AI response failed validation against "
                            "the exact clinical trials retrieved by the "
                            "system. The result was therefore rejected "
                            "instead of returning an ungrounded decision."
                        ),
                    )

                self._ground_criterion_evidence(
                    llm_results,
                    patient_note=patient_note,
                    verified_note_id=verified_note_id,
                    note_id_was_supplied=note_id is not None,
                )
                self._enrich_results_with_trial_metadata(
                    llm_results,
                    trial_metadata,
                )

                response = EligibilityEvaluationResponse(results=llm_results)

                # Only validated responses are cached.
                self.cache.set(
                    key=cache_key,
                    value=response.model_dump(mode="json"),
                    ttl=settings.LLM_CACHE_TTL,
                )

                self._persist_and_audit_results(
                    results=response.results,
                    patient_id=patient_id,
                    hospital_id=validated_hospital_id,
                    current_user=current_user,
                    hospital_name=hospital_name,
                    filtered_criteria=filtered_criteria,
                    patient_note=patient_note,
                )

                return response

            except Exception:

                MATCH_FAILURE.inc()

                logger.exception(
                    "Eligibility evaluation failed. "
                    "hospital=%s",
                    validated_hospital_id,
                )

                raise

    def _persist_and_audit_results(
        self,
        *,
        results: list[EligibilityResponse],
        patient_id: UUID | None,
        hospital_id: UUID,
        current_user: dict,
        hospital_name: str,
        filtered_criteria: list[dict],
        patient_note: str,
    ) -> None:
        if patient_id is not None:
            self._persist_patient_matches(
                patient_id=patient_id,
                hospital_id=hospital_id,
                results=results,
            )

        for evaluation in results:
            self._log_matching_audit(
                result=evaluation,
                current_user=current_user,
                hospital_name=hospital_name,
                filtered_criteria=filtered_criteria,
                patient_note=patient_note,
            )

        MATCH_SUCCESS.inc()
