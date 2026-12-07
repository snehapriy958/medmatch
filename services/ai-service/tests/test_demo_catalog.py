"""Contract tests for the deterministic, synthetic local demo catalog."""

import importlib.util
from pathlib import Path


ROOT = Path(__file__).resolve().parents[3]
CATALOG_PATH = ROOT / "scripts" / "demo_catalog.py"
SPEC = importlib.util.spec_from_file_location("demo_catalog", CATALOG_PATH)
assert SPEC is not None and SPEC.loader is not None
demo_catalog = importlib.util.module_from_spec(SPEC)
SPEC.loader.exec_module(demo_catalog)


def test_trial_catalog_has_varied_unique_records_and_real_criteria():
    trials = demo_catalog.generate_trial_catalog()

    assert len(trials) == 27
    assert len({trial["title"] for trial in trials}) == len(trials)
    assert {trial["phase"] for trial in trials} == {
        "PHASE 1", "PHASE 2", "PHASE 3", "PHASE 4"
    }
    assert {trial["status"] for trial in trials} == {
        "RECRUITING", "ACTIVE", "COMPLETED"
    }
    assert {trial["category"] for trial in trials} >= {
        "oncology", "diabetes", "hypertension", "cardiology", "neurology", "respiratory"
    }
    for trial in trials:
        assert 4 <= len(trial["inclusion_criteria"]) <= 8
        assert 4 <= len(trial["exclusion_criteria"]) <= 8
        assert all(len(item) > 20 for item in trial["inclusion_criteria"] + trial["exclusion_criteria"])


def test_patient_catalog_is_deterministic_and_uses_reserved_demo_contacts():
    patients = demo_catalog.generate_patient_catalog()
    assert patients == demo_catalog.generate_patient_catalog()
    assert len(patients) == 26  # Complements the 22 existing synthetic records.
    assert len({patient["mrn"] for patient in patients}) == len(patients)
    assert len({patient["email"] for patient in patients}) == len(patients)
    assert len({patient["phone"] for patient in patients}) == len(patients)
    assert {patient["hospital_code"] for patient in patients} == {
        "HOSP001", "HOSP002", "FORTIS001"
    }
    for patient in patients:
        assert patient["email"].endswith("@example.com")
        assert patient["phone"].startswith("555-")
        assert 1 <= len(patient["notes"]) <= 3
        assert patient["status"] in {"ACTIVE", "INACTIVE"}