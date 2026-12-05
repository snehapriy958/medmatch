from unittest.mock import MagicMock
from uuid import uuid4

from app.schemas.trial import TrialCreate
from app.services.trial_service import TrialService


def test_trial_create_persists_and_embeds_supplied_criteria():
    trial_repository = MagicMock()
    criteria_repository = MagicMock()
    embedding_service = MagicMock()
    audit_service = MagicMock()
    trial_repository.find_existing_trial.return_value = None
    trial_repository.create_trial.side_effect = lambda trial: setattr(trial, "id", uuid4())
    criteria_repository.create.side_effect = lambda item: setattr(item, "id", uuid4())

    service = TrialService(
        trial_repository,
        criteria_repository,
        pdf_service=None,
        text_cleaner=None,
        llm_service=None,
        embedding_service=embedding_service,
        audit_service=audit_service,
    )
    payload = TrialCreate(
        title="Synthetic trial",
        condition="Type 2 diabetes",
        phase="PHASE 2",
        status="RECRUITING",
        criteria=[
            {"criteria_type": "INCLUSION", "description": "Adults with confirmed type 2 diabetes."},
            {"criteria_type": "EXCLUSION", "description": "Unstable condition requiring inpatient care."},
        ],
    )

    result = service.create_trial(payload, hospital_id=uuid4())

    assert result.title == "Synthetic trial"
    assert criteria_repository.create.call_count == 2
    assert embedding_service.create_trial_embedding.call_count == 2
    embedding_text = embedding_service.create_or_update_trial_embedding.call_args.kwargs["text"]
    assert "Inclusion criteria:" in embedding_text
    assert "Exclusion criteria:" in embedding_text
    trial_repository.commit.assert_called_once()


def test_trial_create_accepts_no_criteria_for_existing_clients():
    payload = TrialCreate(title="Metadata-only trial")
    assert payload.criteria == []