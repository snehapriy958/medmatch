"""Shared clinical query preprocessing used by production retrieval and offline benchmarks."""

from __future__ import annotations

import re

_TOKEN_PATTERN = re.compile(r"[A-Za-z0-9]+(?:[\-_/][A-Za-z0-9]+)*")
_TSQUERY_PART_PATTERN = re.compile(r"[A-Za-z0-9]+")

CLINICAL_BASE_STOPWORDS: frozenset[str] = frozenset(
    {
        "a", "an", "the", "and", "or", "of", "to", "in", "is", "was", "for", "with", "by", "at",
        "from", "on", "as", "that", "this", "it", "are", "were", "be", "been", "have", "has", "had",
    }
)

EXTENDED_CLINICAL_STOPWORDS: frozenset[str] = frozenset(
    {
        # Personal/possessive/demonstrative pronouns & relative words
        "he", "him", "his", "himself", "she", "her", "hers", "herself",
        "they", "them", "their", "theirs", "we", "our", "you", "your",
        "who", "whom", "whose", "which", "what", "when", "where", "while",
        "these", "those", "there", "here",
        # Auxiliaries / modals / common narrative verbs
        "did", "do", "does", "done", "doing", "will", "would", "could",
        "should", "can", "may", "might", "must", "shall",
        "had", "has", "have", "having", "been", "being",
        "presented", "presents", "present", "reported", "reports", "report",
        "revealed", "reveals", "showed", "shows", "found", "noted", "seen",
        "continued", "continues", "continue", "developed", "started", "began",
        "received", "completed", "switched", "placed", "discharged", "admitted",
        "brought", "came", "went", "made", "took", "given",
        # Prepositions / adverbs / clinical note boilerplate (negations no/not/without/denies preserved)
        "about", "after", "again", "against", "all", "also", "although",
        "among", "any", "approximately", "around", "back", "because", "before",
        "between", "both", "but", "during", "each", "either", "else", "even",
        "few", "follow", "following", "further", "good", "however", "if", "into",
        "just", "last", "less", "many", "more", "most", "much", "near",
        "neither", "new", "next", "now", "off", "often", "once", "one",
        "only", "other", "others", "out", "over", "own", "per", "prior",
        "same", "several", "significant", "significantly", "since", "some",
        "still", "such", "than", "then", "though", "through", "time", "today",
        "too", "two", "under", "until", "up", "upon", "very", "well",
        "within", "yet",
        # Generic EHR / clinical narrative boilerplate
        "pt", "patient", "patients", "yo", "year", "years", "yr", "yrs",
        "month", "months", "mo", "week", "weeks", "wk", "day", "days",
        "hour", "hours", "hr", "hrs", "ago", "history", "hx", "pmh",
        "hospital", "ed", "er", "emergency", "department", "floor",
        "home", "exam", "examination", "physical", "test", "tests",
        "testing", "lab", "labs", "laboratory", "study", "workup",
        "evaluation", "findings", "impression", "plan", "stable",
        "normal", "mild", "mildly", "moderate", "moderately", "severe",
        "otherwise", "unremarkable", "concerning", "consistent", "due",
    }
)


def tokenize_clinical_terms(
    text: str,
    filter_base_stopwords: bool = True,
) -> list[str]:
    """Tokenize clinical text while preserving biomarkers, hyphens, and stage tokens."""
    if not text:
        return []
    tokens = [tok.lower() for tok in _TOKEN_PATTERN.findall(text)]
    if filter_base_stopwords:
        tokens = [
            tok for tok in tokens
            if tok not in CLINICAL_BASE_STOPWORDS and len(tok) > 1
        ]
    return tokens


def preprocess_query_tokens(
    query_text: str,
    dedup: bool = True,
    use_extended_stopwords: bool = True,
) -> list[str]:
    """Normalize a clinical query for lexical retrieval (optional extended stopwords + dedup)."""
    tokens = tokenize_clinical_terms(query_text, filter_base_stopwords=True)
    if use_extended_stopwords:
        filtered = [tok for tok in tokens if tok not in EXTENDED_CLINICAL_STOPWORDS]
        if filtered:
            tokens = filtered
    if dedup:
        tokens = list(dict.fromkeys(tokens))
    return tokens


def build_postgres_or_tsquery(
    query_text: str,
    dedup: bool = True,
    use_extended_stopwords: bool = True,
) -> str:
    """Build a Postgres `to_tsquery` OR string from deduplicated clinical query terms."""
    tokens = preprocess_query_tokens(
        query_text=query_text,
        dedup=dedup,
        use_extended_stopwords=use_extended_stopwords,
    )
    safe_terms: list[str] = []
    for tok in tokens:
        for part in _TSQUERY_PART_PATTERN.findall(tok):
            if len(part) > 1 and part not in CLINICAL_BASE_STOPWORDS:
                safe_terms.append(part)
    if dedup:
        safe_terms = list(dict.fromkeys(safe_terms))
    return " | ".join(safe_terms)
