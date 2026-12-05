from unittest.mock import Mock
from uuid import uuid4

from app.config.settings import Settings, settings
from app.rag.query_preprocessing import (
    build_postgres_or_tsquery,
    preprocess_query_tokens,
)
from app.repositories.matching_repository import MatchingRepository
from app.services.matching_service import MatchingService, fuse_rrf_candidates


def _build_matching_service():
    repository = Mock()
    trial_criteria_repository = Mock()
    hospital_repository = Mock()
    embedding_service = Mock()
    llm_service = Mock()
    audit_service = Mock()

    service = MatchingService(
        repository=repository,
        trial_criteria_repository=trial_criteria_repository,
        hospital_repository=hospital_repository,
        embedding_service=embedding_service,
        llm_service=llm_service,
        audit_service=audit_service,
    )
    return service, repository, embedding_service


def test_default_retrieval_mode_stays_dense():
    assert Settings.model_fields["RETRIEVAL_MODE"].default == "dense"


def test_shared_query_preprocessing_dedup_stopwords_and_tsquery():
    query = (
        "She presented she reported her EGFR L858R non-small-cell lung cancer "
        "without prior osimertinib therapy; EGFR!"
    )
    tokens = preprocess_query_tokens(query, dedup=True, use_extended_stopwords=True)
    assert "she" not in tokens
    assert "presented" not in tokens
    assert "without" in tokens
    assert tokens.count("egfr") == 1
    tsq = build_postgres_or_tsquery(query)
    assert " | " in tsq
    assert "egfr" in tsq
    assert "l858r" in tsq
    assert "she" not in tsq.split(" | ")


def test_rrf_fusion_matches_k60_formula_and_limit_cap():
    t1, t2, t3 = uuid4(), uuid4(), uuid4()
    dense = [{"trial_id": t1}, {"trial_id": t2}]
    lexical = [{"trial_id": t2}, {"trial_id": t3}, {"trial_id": t1}]
    fused = fuse_rrf_candidates(dense, lexical, limit=150, k=60)
    score_map = dict(fused)
    assert abs(score_map[t2] - (1.0 / 62.0 + 1.0 / 61.0)) < 1e-12
    assert abs(score_map[t1] - (1.0 / 61.0 + 1.0 / 63.0)) < 1e-12
    assert fused[0][0] == t2
    # Limit over 100 capped identically to production ceiling
    many = [{"trial_id": uuid4()} for _ in range(120)]
    assert len(fuse_rrf_candidates(many, [], limit=150)) == 100


def test_hybrid_mode_fuses_dense_and_lexical_and_hydrates_missing(monkeypatch):
    monkeypatch.setattr(settings, "RETRIEVAL_MODE", "hybrid")
    service, repository, embedding_service = _build_matching_service()
    hospital_id = uuid4()
    t_dense = uuid4()
    t_both = uuid4()
    t_lex = uuid4()

    embedding_service.generate_embedding.return_value = [0.1] * 384
    repository.find_similar_criteria.return_value = [
        {
            "id": uuid4(),
            "trial_id": t_dense,
            "title": "Dense Only Trial",
            "condition": "Asthma",
            "phase": "Phase 2",
            "status": "Recruiting",
            "brief_summary": "Summary A",
            "criteria_type": "INCLUSION",
            "description": "Asthma",
            "distance": 0.12,
        },
        {
            "id": uuid4(),
            "trial_id": t_both,
            "title": "Both Trial",
            "condition": "NSCLC",
            "phase": "Phase 3",
            "status": "Recruiting",
            "brief_summary": "Summary B",
            "criteria_type": "INCLUSION",
            "description": "EGFR+",
            "distance": 0.25,
        },
    ]
    repository.find_lexical_trials.return_value = [
        {"trial_id": t_both, "lexical_score": 0.9},
        {"trial_id": t_lex, "lexical_score": 0.7},
    ]
    repository.get_representative_criteria_for_trials.return_value = [
        {
            "id": uuid4(),
            "trial_id": t_lex,
            "title": "Lex Only Trial",
            "condition": "NSCLC",
            "phase": "Phase 1",
            "status": "Recruiting",
            "brief_summary": "Summary C",
            "criteria_type": "INCLUSION",
            "description": "Osimertinib",
            "distance": 0.45,
        }
    ]

    resp = service.find_matching_criteria(
        patient_note="Patient with EGFR NSCLC without prior osimertinib",
        hospital_id=hospital_id,
        limit=3,
    )
    assert [m.trial_id for m in resp.matches] == [t_both, t_dense, t_lex]
    repository.find_lexical_trials.assert_called_once()
    assert repository.find_lexical_trials.call_args.kwargs["hospital_id"] == hospital_id
    repository.get_representative_criteria_for_trials.assert_called_once()
    assert (
        repository.get_representative_criteria_for_trials.call_args.kwargs["hospital_id"]
        == hospital_id
    )


def test_hybrid_lexical_stage_falls_back_gracefully_to_dense(monkeypatch):
    monkeypatch.setattr(settings, "RETRIEVAL_MODE", "hybrid")
    service, repository, embedding_service = _build_matching_service()
    hospital_id = uuid4()
    t_dense = uuid4()

    embedding_service.generate_embedding.return_value = [0.2] * 384
    repository.find_similar_criteria.return_value = [
        {
            "id": uuid4(),
            "trial_id": t_dense,
            "title": "Fallback Trial",
            "condition": "Diabetes",
            "phase": "Phase 2",
            "status": "Recruiting",
            "brief_summary": "Summary",
            "criteria_type": "INCLUSION",
            "description": "A1c >= 7%",
            "distance": 0.15,
        }
    ]
    repository.find_lexical_trials.side_effect = RuntimeError("tsvector index missing")

    resp = service.find_matching_criteria(
        patient_note="Type 2 diabetes mellitus patient",
        hospital_id=hospital_id,
        limit=5,
    )
    assert len(resp.matches) == 1
    assert resp.matches[0].trial_id == t_dense


def test_lexical_repository_enforces_hospital_tenant_isolation():
    hospital_a = uuid4()
    hospital_b = uuid4()
    captured_sql: list[str] = []
    captured_params: list[dict] = []

    fake_db = Mock()

    class _FakeResult:
        def __init__(self, scalar_val=None, first_val=None, rows=None):
            self._scalar_val = scalar_val
            self._first_val = first_val
            self._rows = rows or []

        def scalar(self):
            return self._scalar_val

        def first(self):
            return self._first_val

        def __iter__(self):
            return iter(self._rows)

    def _fake_execute(statement, params=None):
        sql = str(statement)
        captured_sql.append(sql)
        captured_params.append(dict(params or {}))
        if "SELECT COUNT(*)" in sql and "FROM trials t" in sql and "sub_" not in sql:
            return _FakeResult(scalar_val=100)
        if "tsvector_to_array" in sql:
            return _FakeResult(scalar_val=["egfr", "lung", "adenocarcinoma"])
        if "sub_0" in sql:
            return _FakeResult(first_val=(5, 10, 4))
        return _FakeResult(rows=[])

    fake_db.execute.side_effect = _fake_execute
    repo = MatchingRepository(fake_db)

    repo.find_lexical_trials(query_text="EGFR lung adenocarcinoma", hospital_id=hospital_a, limit=10)
    trials_queries = [
        (sql, params)
        for sql, params in zip(captured_sql, captured_params)
        if "FROM trials t" in sql
    ]
    assert len(trials_queries) >= 2
    for sql, params in trials_queries:
        assert "t.hospital_id = :hospital_id" in sql
        assert params["hospital_id"] == hospital_a
        assert params["hospital_id"] != hospital_b

    repo.get_representative_criteria_for_trials(
        trial_ids=[uuid4()],
        embedding=[0.0] * 384,
        hospital_id=hospital_a,
    )
    assert "t.hospital_id = :hospital_id" in captured_sql[-1]
    assert captured_params[-1]["hospital_id"] == hospital_a
