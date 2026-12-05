import math
import re
from uuid import UUID

from sqlalchemy import bindparam, text
from sqlalchemy.orm import Session

from app.config.settings import settings
from app.rag.query_preprocessing import preprocess_query_tokens


class MatchingRepository:
    """
    Repository responsible for tenant-isolated clinical trial retrieval.

    Retrieval strategy:

    1. Enforce hospital isolation.
    2. Retrieve candidate trials using trial-level semantic embeddings.
    3. Select one representative criterion for each candidate trial.
    4. Never retrieve trials from another hospital.
    """

    def __init__(
        self,
        db: Session,
    ) -> None:
        self.db = db

    @staticmethod
    def _parse_pgvector_version(extversion: object) -> tuple[int, int] | None:
        if not isinstance(extversion, str):
            return None
        match = re.match(r"^\s*(\d+)\.(\d+)", extversion)
        if not match:
            return None
        return (int(match.group(1)), int(match.group(2)))

    def _maybe_apply_hnsw_search_settings(
        self,
        *,
        limit: int,
        has_hospital_filter: bool,
    ) -> None:
        """Apply transaction-local HNSW GUC settings when PostgreSQL has an HNSW index."""
        bind = getattr(self.db, "bind", None)
        dialect_name = getattr(getattr(bind, "dialect", None), "name", None)
        if dialect_name != "postgresql":
            return

        has_hnsw = self.db.execute(
            text(
                """
                SELECT EXISTS (
                    SELECT 1
                    FROM pg_indexes
                    WHERE tablename = 'trial_embeddings'
                      AND indexdef ILIKE '%using hnsw%'
                )
                """
            )
        ).scalar()
        if not has_hnsw:
            return

        configured_ef = int(getattr(settings, "HNSW_EF_SEARCH", 100))
        ef_search = max(1, configured_ef, int(limit))
        self.db.execute(
            text("SELECT set_config('hnsw.ef_search', :ef_search, true)"),
            {"ef_search": str(ef_search)},
        )

        if not has_hospital_filter:
            return

        extversion = self.db.execute(
            text("SELECT extversion FROM pg_extension WHERE extname = 'vector'")
        ).scalar()
        parsed_ver = self._parse_pgvector_version(extversion)
        if parsed_ver is None or parsed_ver < (0, 8):
            return

        iterative_mode = str(
            getattr(settings, "HNSW_ITERATIVE_SCAN", "relaxed_order") or "off"
        ).strip().lower()
        if iterative_mode not in ("off", "relaxed_order", "strict_order"):
            return

        self.db.execute(
            text("SELECT set_config('hnsw.iterative_scan', :iterative_scan, true)"),
            {"iterative_scan": iterative_mode},
        )

    def find_similar_criteria(
        self,
        embedding: list[float],
        hospital_id: UUID,
        limit: int = 10,
    ) -> list[dict]:
        """
        Retrieve candidate trials using trial-level semantic similarity.

        Trial embeddings are used only to identify candidate trials.
        A representative criterion is returned for each trial so the
        existing matching service can preserve its current interface.

        Complete trial criteria are loaded later by MatchingService
        before LLM eligibility evaluation.
        """

        limit = max(
            1,
            min(limit, 100),
        )

        self._maybe_apply_hnsw_search_settings(
            limit=limit,
            has_hospital_filter=hospital_id is not None,
        )

        query = text(
            """
            WITH ranked_trials AS (

                SELECT
                    t.id AS trial_id,
                    t.title,
                    t.condition,
                    t.phase,
                    t.status,
                    t.brief_summary,

                    te.embedding <=> CAST(
                        :embedding AS vector
                    ) AS distance

                FROM trials t

                JOIN trial_embeddings te
                    ON te.trial_id = t.id

                WHERE
                    t.hospital_id = :hospital_id
                    AND EXISTS (
                        SELECT 1
                        FROM trial_criteria tc
                        WHERE tc.trial_id = t.id
                    )

                ORDER BY
                    te.embedding <=> CAST(
                        :embedding AS vector
                    ) ASC,
                    t.id ASC

                LIMIT :trial_limit
            ),

            ranked_criteria AS (

                SELECT
                    rt.trial_id,

                    rt.title,
                    rt.condition,
                    rt.phase,
                    rt.status,
                    rt.brief_summary,

                    tc.id,
                    tc.criteria_type,
                    tc.description,

                    rt.distance,

                    ROW_NUMBER() OVER (
                        PARTITION BY rt.trial_id
                        ORDER BY
                            ce.embedding <=> CAST(
                                :embedding AS vector
                            ) ASC,
                            tc.id ASC
                    ) AS criterion_rank

                FROM ranked_trials rt

                JOIN trial_criteria tc
                    ON tc.trial_id = rt.trial_id

                JOIN criteria_embeddings ce
                    ON ce.criteria_id = tc.id
            )

            SELECT
                id,
                trial_id,
                title,
                condition,
                phase,
                status,
                brief_summary,
                criteria_type,
                description,
                distance

            FROM ranked_criteria

            WHERE criterion_rank = 1

            ORDER BY
                distance ASC,
                trial_id ASC,
                id ASC
            """
        )
        result = self.db.execute(
            query,
            {
                "embedding": embedding,
                "hospital_id": hospital_id,
                "trial_limit": limit,
            },
        )

        return [
            dict(
                row._mapping
            )
            for row in result
        ]

    def find_similar_trials(
        self,
        embedding: list[float],
        hospital_id: UUID,
        limit: int = 10,
    ) -> list[dict]:
        """
        Return retrieved trials grouped by trial ID.

        The representative criterion is retained for compatibility
        with existing consumers.
        """

        criteria = self.find_similar_criteria(
            embedding=embedding,
            hospital_id=hospital_id,
            limit=limit,
        )

        grouped_trials: dict[UUID, dict] = {}

        for criterion in criteria:

            trial_id = criterion[
                "trial_id"
            ]

            if trial_id not in grouped_trials:

                grouped_trials[trial_id] = {
                    "trial_id": trial_id,
                    "title": criterion["title"],
                    "condition": criterion["condition"],
                    "phase": criterion["phase"],
                    "status": criterion["status"],
                    "brief_summary": (
                        criterion["brief_summary"]
                    ),
                    "criteria": [],
                }

            grouped_trials[trial_id][
                "criteria"
            ].append(
                {
                    "criteria_type": (
                        criterion["criteria_type"]
                    ),
                    "description": (
                        criterion["description"]
                    ),
                    "distance": (
                        criterion["distance"]
                    ),
                }
            )

        return list(
            grouped_trials.values()
        )

    def find_lexical_trials(
        self,
        query_text: str,
        hospital_id: UUID,
        limit: int = 10,
    ) -> list[dict]:
        """Retrieve tenant-isolated candidate trials using IDF-pruned GIN lookup and SQL BM25."""
        raw_tokens = preprocess_query_tokens(
            query_text=query_text,
            dedup=True,
            use_extended_stopwords=True,
        )
        cleaned_tokens: list[str] = []
        seen_tok: set[str] = set()
        for tok in raw_tokens:
            alnum = re.sub(r"[^a-z0-9]+", "", tok.lower())
            if len(alnum) < 2 or alnum.isdigit() or alnum in seen_tok:
                continue
            seen_tok.add(alnum)
            cleaned_tokens.append(alnum)

        if not cleaned_tokens:
            return []

        limit = max(1, min(limit, 100))

        n_trials_row = self.db.execute(
            text(
                """
                SELECT COUNT(*)
                FROM trials t
                WHERE t.hospital_id = :hospital_id
                """
            ),
            {"hospital_id": hospital_id},
        ).scalar()
        n_trials = int(n_trials_row or 0)
        if n_trials <= 0:
            return []

        stemmed_raw = self.db.execute(
            text("SELECT tsvector_to_array(to_tsvector('english', :q_text))"),
            {"q_text": " ".join(cleaned_tokens)},
        ).scalar()
        lexemes: list[str] = []
        seen_lex: set[str] = set()
        for lx in stemmed_raw or []:
            alnum = re.sub(r"[^a-z0-9]+", "", str(lx).lower())
            if len(alnum) < 2 or alnum.isdigit() or alnum in seen_lex:
                continue
            seen_lex.add(alnum)
            lexemes.append(alnum)

        if not lexemes:
            return []

        common_freqs: dict[str, float] = {}
        if n_trials >= 500:
            try:
                stats_row = self.db.execute(
                    text(
                        """
                        SELECT most_common_elems::text, most_common_elem_freqs
                        FROM pg_stats
                        WHERE tablename = 'trials'
                          AND attname = 'search_vector'
                        """
                    )
                ).first()
                if stats_row and stats_row[0] and stats_row[1]:
                    elems = [
                        e.strip('"')
                        for e in str(stats_row[0]).strip("{}").split(",")
                    ]
                    for elem, freq in zip(elems, stats_row[1]):
                        if elem:
                            common_freqs[elem] = float(freq)
            except Exception:
                common_freqs = {}

        rare_lexemes = [lx for lx in lexemes if lx not in common_freqs]
        if len(rare_lexemes) < 8:
            lexemes_sorted = sorted(
                lexemes,
                key=lambda lx: common_freqs.get(lx, 0.0),
            )
            rare_lexemes = lexemes_sorted[:18]

        df_cap = 3000
        known_dfs: list[tuple[str, int]] = []
        unknown_lexemes: list[str] = []
        for lx in rare_lexemes:
            if lx in common_freqs:
                known_dfs.append((lx, max(1, int(common_freqs[lx] * n_trials))))
            else:
                unknown_lexemes.append(lx)

        if unknown_lexemes:
            select_parts: list[str] = []
            df_params: dict[str, object] = {"hospital_id": hospital_id}
            for idx, lx in enumerate(unknown_lexemes):
                param_key = f"lex_{idx}"
                select_parts.append(
                    f"(SELECT COUNT(*) FROM ("
                    f"SELECT 1 FROM trials t "
                    f"WHERE t.hospital_id = :hospital_id "
                    f"AND t.search_vector @@ to_tsquery('simple', :{param_key}) "
                    f"LIMIT {df_cap}) sub_{idx}) AS c_{idx}"
                )
                df_params[param_key] = lx
            counts_row = self.db.execute(
                text("SELECT " + ", ".join(select_parts)),
                df_params,
            ).first()
            if counts_row:
                for lx, cnt in zip(unknown_lexemes, counts_row):
                    if int(cnt or 0) > 0:
                        known_dfs.append((lx, int(cnt)))

        filtered_dfs = [p for p in known_dfs if 0 < p[1] < df_cap]
        if len(filtered_dfs) < 5:
            pairs = sorted(
                [p for p in known_dfs if p[1] > 0],
                key=lambda item: item[1],
            )
        else:
            pairs = sorted(filtered_dfs, key=lambda item: item[1])
        pairs = pairs[:18]
        if not pairs:
            return []

        lex_list = [p[0] for p in pairs]
        idf_list = [
            math.log(
                (n_trials - min(p[1], n_trials) + 0.5)
                / (min(p[1], n_trials) + 0.5)
                + 1.0
            )
            for p in pairs
        ]
        tsquery_str = " | ".join(lex_list)

        query = text(
            """
            WITH q AS (
                SELECT lex, idf
                FROM unnest(
                    CAST(:lex_list AS text[]),
                    CAST(:idf_list AS float8[])
                ) AS q(lex, idf)
            ),
            candidates AS (
                SELECT t.id, t.search_vector
                FROM trials t
                WHERE
                    t.hospital_id = :hospital_id
                    AND t.search_vector IS NOT NULL
                    AND t.search_vector @@ to_tsquery('simple', :tsquery)
            ),
            scored AS (
                SELECT
                    c.id AS trial_id,
                    SUM(
                        q.idf * (
                            (COALESCE(array_length(uv.positions, 1), 1)::float8 * 2.5) /
                            (
                                COALESCE(array_length(uv.positions, 1), 1)::float8 +
                                1.5 * (0.25 + 0.75 * (length(c.search_vector)::float8 / 70.0))
                            )
                        )
                    ) AS lexical_score
                FROM candidates c
                CROSS JOIN LATERAL unnest(c.search_vector) AS uv(lexeme, positions, weights)
                JOIN q ON q.lex = uv.lexeme
                GROUP BY c.id
            )
            SELECT
                t.id AS trial_id,
                t.title,
                t.condition,
                t.phase,
                t.status,
                t.brief_summary,
                s.lexical_score
            FROM scored s
            JOIN trials t
                ON t.id = s.trial_id
            WHERE
                t.hospital_id = :hospital_id
                AND EXISTS (
                    SELECT 1
                    FROM trial_criteria tc
                    WHERE tc.trial_id = t.id
                )
            ORDER BY
                s.lexical_score DESC,
                t.id ASC
            LIMIT :trial_limit
            """
        )
        result = self.db.execute(
            query,
            {
                "lex_list": lex_list,
                "idf_list": idf_list,
                "tsquery": tsquery_str,
                "hospital_id": hospital_id,
                "trial_limit": limit,
            },
        )
        return [dict(row._mapping) for row in result]

    def get_representative_criteria_for_trials(
        self,
        trial_ids: list[UUID],
        embedding: list[float],
        hospital_id: UUID,
    ) -> list[dict]:
        """Hydrate one closest representative criterion and vector distance for tenant trials."""
        if not trial_ids:
            return []

        query = text(
            """
            WITH ranked_criteria AS (
                SELECT
                    t.id AS trial_id,
                    t.title,
                    t.condition,
                    t.phase,
                    t.status,
                    t.brief_summary,
                    tc.id,
                    tc.criteria_type,
                    tc.description,
                    te.embedding <=> CAST(:embedding AS vector) AS distance,
                    ROW_NUMBER() OVER (
                        PARTITION BY t.id
                        ORDER BY
                            ce.embedding <=> CAST(:embedding AS vector) ASC,
                            tc.id ASC
                    ) AS criterion_rank
                FROM trials t
                JOIN trial_embeddings te
                    ON te.trial_id = t.id
                JOIN trial_criteria tc
                    ON tc.trial_id = t.id
                JOIN criteria_embeddings ce
                    ON ce.criteria_id = tc.id
                WHERE
                    t.hospital_id = :hospital_id
                    AND t.id IN :trial_ids
            )
            SELECT
                id,
                trial_id,
                title,
                condition,
                phase,
                status,
                brief_summary,
                criteria_type,
                description,
                distance
            FROM ranked_criteria
            WHERE criterion_rank = 1
            ORDER BY trial_id ASC, id ASC
            """
        ).bindparams(bindparam("trial_ids", expanding=True))

        result = self.db.execute(
            query,
            {
                "embedding": embedding,
                "hospital_id": hospital_id,
                "trial_ids": list(trial_ids),
            },
        )
        return [dict(row._mapping) for row in result]