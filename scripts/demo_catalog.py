"""Deterministic, clearly fictional catalog data for local demos only."""

from __future__ import annotations

import random
from typing import Any

_SEED = 2026
_CONDITION_GROUPS = [
    ("EGFR-mutated non-small cell lung cancer", "oncology", "Stage III or IV disease with an eligible EGFR alteration"),
    ("Hormone-receptor-positive breast cancer", "oncology", "ER-positive, HER2-negative advanced breast cancer"),
    ("Type 2 diabetes with chronic kidney disease", "diabetes", "Type 2 diabetes with eGFR 30 to 75 mL/min/1.73m²"),
    ("Resistant hypertension", "hypertension", "Blood pressure above target despite stable combination therapy"),
    ("Heart failure with preserved ejection fraction", "cardiology", "Symptomatic heart failure with LVEF at least 50%"),
    ("Atrial fibrillation", "cardiology", "Non-valvular atrial fibrillation with stroke-risk factors"),
    ("Relapsing-remitting multiple sclerosis", "neurology", "Relapsing disease with recent clinical or MRI activity"),
    ("Early Parkinson disease", "neurology", "Diagnosed Parkinson disease with stable symptomatic therapy"),
    ("Moderate persistent asthma", "respiratory", "Asthma with persistent symptoms despite inhaled controller therapy"),
]
_PHASES = ("PHASE 1", "PHASE 2", "PHASE 3", "PHASE 4")
_STATUSES = ("RECRUITING", "ACTIVE", "COMPLETED")


def generate_trial_catalog() -> list[dict[str, Any]]:
    """Return 27 API-ready synthetic trials with four criteria per type."""
    trials: list[dict[str, Any]] = []
    for group_index, (condition, category, focus) in enumerate(_CONDITION_GROUPS):
        for variant in range(3):
            cohort = ("precision", "combination", "longitudinal")[variant]
            number = group_index * 3 + variant + 1
            trials.append({
                "title": f"DEMO-{number:02d}: {cohort.title()} study in {condition}",
                "brief_summary": f"Fictional {cohort} study evaluating a research intervention for {focus.lower()}. Synthetic protocol; no real sponsor or registry record.",
                "condition": condition,
                "phase": _PHASES[(number - 1) % len(_PHASES)],
                "status": _STATUSES[(number - 1) % len(_STATUSES)],
                "category": category,
                "inclusion_criteria": [
                    "Age 18 years or older at the time of consent.",
                    f"Confirmed diagnosis of {condition} documented in the medical record.",
                    f"Meets the protocol-defined disease profile: {focus}.",
                    "Able to complete study visits and provide informed consent.",
                ],
                "exclusion_criteria": [
                    "Unstable condition requiring urgent treatment or inpatient care.",
                    "Known serious hypersensitivity to the investigational study treatment.",
                    "Concurrent participation in another interventional study that could affect safety or outcomes.",
                    "Pregnancy or breastfeeding when incompatible with the study intervention.",
                ],
            })
    return trials


_FIRST_NAMES = ("Avery", "Jordan", "Riley", "Morgan", "Casey", "Quinn", "Taylor", "Rowan", "Skyler", "Reese", "Cameron", "Sage", "Jamie")
_LAST_NAMES = ("Parker", "Ellis", "Morgan", "Hayden", "Blake", "Reed", "Lane", "Brooks", "Rivera", "Kim", "Patel", "Nguyen", "Cruz")
_PATIENT_PROFILES = (
    ("Type 2 diabetes mellitus", "Non-Oncology (Endocrinology)", "Metabolic"),
    ("Essential hypertension", "Non-Oncology (Cardiology)", "Cardiovascular"),
    ("Heart failure with preserved ejection fraction", "Non-Oncology (Cardiology)", "Cardiovascular"),
    ("Atrial fibrillation", "Non-Oncology (Cardiology)", "Cardiovascular"),
    ("Moderate persistent asthma", "Non-Oncology (Respiratory)", "Respiratory"),
    ("Chronic obstructive pulmonary disease", "Non-Oncology (Respiratory)", "Respiratory"),
    ("Relapsing-remitting multiple sclerosis", "Non-Oncology (Neurology)", "Neurologic"),
    ("Early Parkinson disease", "Non-Oncology (Neurology)", "Neurologic"),
    ("Stage II breast cancer", "Breast Cancer", "II"),
    ("Stage III colorectal cancer", "Colorectal Cancer", "III"),
    ("Stage IV non-small cell lung cancer", "Lung Cancer", "IV"),
    ("Localized prostate cancer", "Prostate Cancer", "Localized"),
    ("Stage II ovarian cancer", "Ovarian Cancer", "II"),
)
_HOSPITALS = ("HOSP001", "HOSP002", "FORTIS001")


def generate_patient_catalog(count: int = 26, seed: int = _SEED) -> list[dict[str, Any]]:
    """Return deterministic fictional patient records to extend the 22 existing demos."""
    rng = random.Random(seed)
    patients: list[dict[str, Any]] = []
    for index in range(count):
        diagnosis, cancer_type, stage = _PATIENT_PROFILES[index % len(_PATIENT_PROFILES)]
        first = _FIRST_NAMES[index % len(_FIRST_NAMES)]
        last = _LAST_NAMES[(index * 5) % len(_LAST_NAMES)]
        mrn = f"SYN-{index + 1:03d}"
        age = rng.randint(28, 82)
        gender = ("Female", "Male", "Non-binary")[index % 3]
        notes = [
            f"Synthetic demo note for {mrn}: {age}-year-old {gender.lower()} with {diagnosis}. Current symptoms and treatment are stable for routine outpatient follow-up.",
            f"Fictional follow-up for {mrn}: review of {diagnosis}, medication tolerance, and recent functional status. No urgent change in the documented care plan.",
        ]
        patients.append({
            "hospital_code": _HOSPITALS[index % len(_HOSPITALS)],
            "mrn": mrn,
            "first_name": first,
            "last_name": last,
            "age": age,
            "gender": gender,
            "diagnosis": diagnosis,
            "cancer_type": cancer_type,
            "stage": stage,
            "status": ("ACTIVE", "INACTIVE", "ACTIVE")[index % 3],
            "phone": f"555-{1000 + index:04d}",
            "email": f"demo-contact-{100 + index:03d}@example.com",
            "notes": notes[: 1 + index % 2],
        })
    return patients