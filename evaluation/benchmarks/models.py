"""Canonical data models and dataset-specific qrels semantics for public benchmarks."""

from __future__ import annotations

from dataclasses import dataclass, field
from typing import Any, Literal

VerdictLabel = Literal["Eligible", "Possibly Eligible", "Not Eligible"]

VERDICT_LABELS: tuple[str, ...] = (
    "Eligible",
    "Possibly Eligible",
    "Not Eligible",
)


@dataclass(frozen=True)
class DatasetSpec:
    """Dataset-specific ground truth semantics and metric configuration."""

    name: str
    retrieval_min_relevance: int
    qrel_semantics: dict[int, str]
    verdict_mapping: dict[int, str]
    supported_verdict_classes: tuple[str, ...]
    citation: str
    relevant_definition: str

    @property
    def supports_three_class_verdicts(self) -> bool:
        return set(self.supported_verdict_classes) == set(VERDICT_LABELS)

    def missing_verdict_classes(self) -> list[str]:
        return [lbl for lbl in VERDICT_LABELS if lbl not in self.supported_verdict_classes]


# Official qrels semantics per benchmark:
#
# 1. TREC Clinical Trials Track 2021 & 2022:
#    Sources:
#    - Roberts et al., "Overview of the TREC 2021 Clinical Trials Track" (NIST SP 500-335),
#      https://www.trec-cds.org/2021.html
#    - Roberts et al., "Overview of the TREC 2022 Clinical Trials Track" (NIST SP 500-338),
#      https://www.trec-cds.org/2022.html
#    Qrel grades:
#      0 = Not Relevant (unrelated condition or insufficient link) -> "Not Eligible"
#      1 = Excluded (matches condition/inclusion, but ruled out by explicit exclusion criteria) -> "Not Eligible"
#      2 = Eligible (meets all inclusion criteria without violating exclusions) -> "Eligible"
#    Verdict evaluation runs binary Eligible vs Not Eligible on judged pairs and reports
#    the rate of "Possibly Eligible" LLM outputs separately as an abstention rate.
#    Binary retrieval metrics (Recall@k, MRR) treat qrel >= 2 (Eligible) as relevant;
#    nDCG@10 uses graded linear gains {0, 1, 2}.
#
# 2. SIGIR 2016 Patient-to-Trial Collection:
#    Source:
#    - Koopman & Zuccon, "A Test Collection for Matching Patients to Clinical Trials",
#      Proceedings of ACM SIGIR 2016 (https://doi.org/10.1145/2911451.2914672);
#      dataset at https://data.csiro.au/collection/csiro:17152 (DOI: 10.4225/08/5714557510C17)
#    Assessor 3-point ordinal scale:
#      0 = "Would not refer this patient for this clinical trial" -> "Not Eligible"
#      1 = "Would consider referring this patient to this clinical trial upon further investigation"
#          -> "Possibly Eligible"
#      2 = "Highly likely to refer this patient for this clinical trial" -> "Eligible"
#    Because all three verdict classes exist in SIGIR 2016 ground truth, full 3-class
#    verdict metrics (accuracy, macro-F1, 3x3 confusion matrix) are evaluated directly.
#    Binary retrieval metrics (Recall@k, MRR) treat qrel >= 1 ("would consider" or
#    "highly likely to refer") as relevant, and nDCG@10 uses graded linear gains {0, 1, 2}.
DATASET_SPECS: dict[str, DatasetSpec] = {
    "trec_ct_2021": DatasetSpec(
        name="trec_ct_2021",
        retrieval_min_relevance=2,
        qrel_semantics={
            0: "Not Relevant",
            1: "Excluded (Ineligible)",
            2: "Eligible",
        },
        verdict_mapping={
            0: "Not Eligible",
            1: "Not Eligible",
            2: "Eligible",
        },
        supported_verdict_classes=("Eligible", "Not Eligible"),
        citation=(
            "Roberts et al., Overview of the TREC 2021 Clinical Trials Track "
            "(NIST SP 500-335); https://www.trec-cds.org/2021.html"
        ),
        relevant_definition=(
            "qrel >= 2 (Eligible only; qrel=1 Excluded is non-relevant for Recall/MRR "
            "and receives partial gain=1 for graded nDCG@10)"
        ),
    ),
    "trec_ct_2022": DatasetSpec(
        name="trec_ct_2022",
        retrieval_min_relevance=2,
        qrel_semantics={
            0: "Not Relevant",
            1: "Excluded (Ineligible)",
            2: "Eligible",
        },
        verdict_mapping={
            0: "Not Eligible",
            1: "Not Eligible",
            2: "Eligible",
        },
        supported_verdict_classes=("Eligible", "Not Eligible"),
        citation=(
            "Roberts et al., Overview of the TREC 2022 Clinical Trials Track "
            "(NIST SP 500-338); https://www.trec-cds.org/2022.html"
        ),
        relevant_definition=(
            "qrel >= 2 (Eligible only; qrel=1 Excluded is non-relevant for Recall/MRR "
            "and receives partial gain=1 for graded nDCG@10)"
        ),
    ),
    "sigir_2016": DatasetSpec(
        name="sigir_2016",
        retrieval_min_relevance=1,
        qrel_semantics={
            0: "Would not refer this patient for this clinical trial",
            1: "Would consider referring this patient to this clinical trial upon further investigation",
            2: "Highly likely to refer this patient for this clinical trial",
        },
        verdict_mapping={
            0: "Not Eligible",
            1: "Possibly Eligible",
            2: "Eligible",
        },
        supported_verdict_classes=("Eligible", "Possibly Eligible", "Not Eligible"),
        citation=(
            "Koopman & Zuccon, 'A Test Collection for Matching Patients to Clinical Trials', "
            "SIGIR 2016 (CSIRO csiro:17152 v4 / collection 22333); "
            "https://data.csiro.au/collection/csiro:17152"
        ),
        relevant_definition=(
            "qrel >= 1 (Would consider [1] or Highly likely to refer [2]; "
            "nDCG@10 uses graded gains {0, 1, 2})"
        ),
    ),
    "tiny_fixture": DatasetSpec(
        name="tiny_fixture",
        retrieval_min_relevance=2,
        qrel_semantics={
            0: "Not Relevant",
            1: "Excluded (Ineligible)",
            2: "Eligible",
        },
        verdict_mapping={
            0: "Not Eligible",
            1: "Not Eligible",
            2: "Eligible",
        },
        supported_verdict_classes=("Eligible", "Not Eligible"),
        citation="Synthetic XML smoke-test fixture following TREC CT 2021/2022 qrel semantics.",
        relevant_definition="qrel >= 2 (Eligible only; qrel=1 Excluded gets partial gain=1 for nDCG@10)",
    ),
}


def get_dataset_spec(dataset_name: str) -> DatasetSpec:
    """Return DatasetSpec for a registered benchmark."""
    key = dataset_name.strip().lower()
    if key not in DATASET_SPECS:
        raise ValueError(f"Unknown dataset '{dataset_name}'. Known: {sorted(DATASET_SPECS.keys())}")
    return DATASET_SPECS[key]


def relevance_to_verdict(relevance: int, dataset_name: str = "trec_ct_2021") -> str:
    """Map a dataset-specific graded qrel score to its canonical verdict label."""
    spec = get_dataset_spec(dataset_name)
    if relevance in spec.verdict_mapping:
        return spec.verdict_mapping[relevance]
    if relevance >= 2:
        return spec.verdict_mapping[2]
    return spec.verdict_mapping[0]


@dataclass(frozen=True)
class BenchmarkTopic:
    """A patient case / clinical query topic from a benchmark."""

    topic_id: str
    text: str
    metadata: dict[str, Any] = field(default_factory=dict)


@dataclass(frozen=True)
class BenchmarkTrial:
    """A clinical trial record parsed from ClinicalTrials.gov XML or JSONL."""

    trial_id: str
    title: str
    condition: str = ""
    phase: str = ""
    status: str = ""
    brief_summary: str = ""
    eligibility_text: str = ""
    inclusion_criteria: list[str] = field(default_factory=list)
    exclusion_criteria: list[str] = field(default_factory=list)
    minimum_age: str = ""
    maximum_age: str = ""
    gender: str = ""

    EMBEDDED_FIELDS: tuple[str, ...] = (
        "title",
        "condition",
        "phase",
        "brief_summary",
        "eligibility_text",
    )

    def full_text(self) -> str:
        """Concatenate searchable clinical fields for indexing and embedding."""
        parts = [
            self.title,
            self.condition,
            self.phase,
            self.brief_summary,
            self.eligibility_text,
        ]
        return " ".join(part.strip() for part in parts if part and part.strip())


@dataclass(frozen=True)
class BenchmarkQrel:
    """A graded relevance judgment linking a topic and trial."""

    topic_id: str
    trial_id: str
    relevance: int
    dataset_name: str = "trec_ct_2021"

    @property
    def verdict(self) -> str:
        """Dataset-specific verdict label derived from graded relevance."""
        return relevance_to_verdict(self.relevance, dataset_name=self.dataset_name)


@dataclass
class BenchmarkDataset:
    """Complete benchmark collection with topics, trials, qrels, and dataset spec."""

    name: str
    topics: list[BenchmarkTopic]
    trials: dict[str, BenchmarkTrial]
    qrels: list[BenchmarkQrel]
    spec: DatasetSpec | None = None

    def __post_init__(self) -> None:
        if self.spec is None:
            self.spec = get_dataset_spec(self.name)

    def qrels_by_topic(self) -> dict[str, dict[str, int]]:
        """Return topic_id -> {trial_id: relevance} mapping."""
        grouped: dict[str, dict[str, int]] = {}
        for qrel in self.qrels:
            topic_map = grouped.setdefault(qrel.topic_id, {})
            prev = topic_map.get(qrel.trial_id)
            if prev is None or qrel.relevance > prev:
                topic_map[qrel.trial_id] = qrel.relevance
        return grouped
