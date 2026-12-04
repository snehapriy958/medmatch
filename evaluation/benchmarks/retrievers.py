"""Corpus-scale retrievers for benchmark evaluation, reusing scripts/retrieval_engine.py."""

from __future__ import annotations

import bisect
import hashlib
import json
import sys
import time
from collections import defaultdict
from pathlib import Path
from typing import Callable, Sequence

import numpy as np

REPO_ROOT = Path(__file__).resolve().parents[2]
AI_SERVICE_DIR = REPO_ROOT / "services" / "ai-service"
if str(REPO_ROOT) not in sys.path:
    sys.path.insert(0, str(REPO_ROOT))
if str(AI_SERVICE_DIR) not in sys.path:
    sys.path.insert(0, str(AI_SERVICE_DIR))

from evaluation.benchmarks.models import BenchmarkTrial
from scripts.retrieval_engine import (
    BM25Index,
    BaseRetriever,
    ClinicalTokenizer,
    HybridRRFRetriever,
)
from scripts.retrieval_schema import (
    CandidateTrialRecord,
    RetrievalRequest,
    RetrievalResponse,
    RetrievalResult,
    RetrievalStrategy,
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
        # Prepositions / adverbs / clinical note boilerplate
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
        # Generic EHR / clinical narrative boilerplate (negations like no/not/without/denies preserved)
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


class CorpusBM25Retriever:
    """Fast corpus-indexed BM25 retriever built on scripts/retrieval_engine.py BM25Index."""

    name = "bm25"

    def __init__(
        self,
        trials: dict[str, BenchmarkTrial],
        dedup_query: bool = False,
        use_extended_stopwords: bool = False,
        shared_from: CorpusBM25Retriever | None = None,
    ) -> None:
        self.dedup_query = dedup_query
        self.use_extended_stopwords = use_extended_stopwords
        if shared_from is not None:
            self.trials = shared_from.trials
            self.trial_ids = shared_from.trial_ids
            self.index = shared_from.index
            self._postings = shared_from._postings
        else:
            self.trials = trials
            self.trial_ids = sorted(trials.keys())
            self.index = BM25Index()
            docs = {tid: trials[tid].full_text() for tid in self.trial_ids}
            self.index.index_documents(docs)

            self._postings: dict[str, list[str]] = defaultdict(list)
            for tid in self.trial_ids:
                for term in self.index.doc_term_freqs.get(tid, ()):
                    self._postings[term].append(tid)

    def process_query(self, query_text: str) -> list[str]:
        """Tokenize query and apply optional stopword/deduplication transforms."""
        query_tokens = ClinicalTokenizer.tokenize(query_text)
        if self.use_extended_stopwords:
            filtered = [t for t in query_tokens if t not in EXTENDED_CLINICAL_STOPWORDS]
            if filtered:
                query_tokens = filtered
        if self.dedup_query:
            query_tokens = list(dict.fromkeys(query_tokens))
        return query_tokens

    def rank(self, query_text: str, top_k: int = 50) -> list[tuple[str, float]]:
        """Return up to top_k (trial_id, bm25_score) pairs sorted by (-score, trial_id)."""
        query_tokens = self.process_query(query_text)
        candidate_ids: set[str] = set()
        for term in query_tokens:
            candidate_ids.update(self._postings.get(term, ()))

        scored = [(self.index.score(query_tokens, tid), tid) for tid in candidate_ids]
        scored.sort(key=lambda item: (-item[0], item[1]))
        results = [(tid, float(score)) for score, tid in scored[:top_k]]

        if len(results) < min(top_k, len(self.trial_ids)):
            seen = {tid for tid, _ in results}
            for tid in self.trial_ids:
                if tid not in seen:
                    results.append((tid, 0.0))
                    if len(results) >= top_k:
                        break
        return results


def _default_minilm_encoder() -> tuple[Callable[[Sequence[str]], np.ndarray], str, int]:
    from app.embeddings.model import EmbeddingModel

    model = EmbeddingModel()
    raw_model = EmbeddingModel._model
    max_seq = int(getattr(raw_model, "max_seq_length", 512)) if raw_model is not None else 512

    def _encode_batch(texts: Sequence[str]) -> np.ndarray:
        active_model = EmbeddingModel._model
        if active_model is not None:
            arr = active_model.encode(
                list(texts),
                normalize_embeddings=True,
                show_progress_bar=False,
            )
            return np.asarray(arr, dtype=np.float32)
        vectors = [model.encode(t) for t in texts]
        return np.asarray(vectors, dtype=np.float32)

    return _encode_batch, EmbeddingModel.MODEL_NAME, max_seq


def make_medcpt_encoders(
    query_model_name: str = "ncbi/MedCPT-Query-Encoder",
    article_model_name: str = "ncbi/MedCPT-Article-Encoder",
    max_length: int = 512,
    query_max_length: int = 64,
    article_max_length: int | None = None,
) -> tuple[Callable[[Sequence[str]], np.ndarray], Callable[[Sequence[str]], np.ndarray]]:
    """Build CLS-pooled L2-normalized MedCPT query (max_length=64) and article (max_length=512) encoders."""
    import torch
    from transformers import AutoModel, AutoTokenizer

    eff_article_max_len = max_length if article_max_length is None else article_max_length

    q_tokenizer = AutoTokenizer.from_pretrained(query_model_name)
    q_model = AutoModel.from_pretrained(query_model_name)
    q_model.eval()

    a_tokenizer = AutoTokenizer.from_pretrained(article_model_name)
    a_model = AutoModel.from_pretrained(article_model_name)
    a_model.eval()

    def _encode(
        tokenizer: AutoTokenizer,
        model: AutoModel,
        texts: Sequence[str],
        tok_max_length: int,
    ) -> np.ndarray:
        with torch.no_grad():
            encoded = tokenizer(
                list(texts),
                truncation=True,
                padding=True,
                max_length=tok_max_length,
                return_tensors="pt",
            )
            outputs = model(**encoded)
            cls_vecs = outputs.last_hidden_state[:, 0, :].cpu().numpy().astype(np.float32)
            norms = np.linalg.norm(cls_vecs, axis=1, keepdims=True)
            norms = np.where(norms == 0.0, 1.0, norms)
            return cls_vecs / norms

    return (
        lambda texts: _encode(q_tokenizer, q_model, texts, query_max_length),
        lambda texts: _encode(a_tokenizer, a_model, texts, eff_article_max_len),
    )


def make_medcpt_cross_encoder(
    model_name: str = "ncbi/MedCPT-Cross-Encoder",
    max_length: int = 512,
) -> Callable[[str, Sequence[str]], list[float]]:
    """Build MedCPT Cross-Encoder scorer mapping (query, docs) -> logits."""
    import torch
    from transformers import AutoModelForSequenceClassification, AutoTokenizer

    tokenizer = AutoTokenizer.from_pretrained(model_name)
    model = AutoModelForSequenceClassification.from_pretrained(model_name)
    model.eval()

    def _score_pairs(query: str, docs: Sequence[str], batch_size: int = 32) -> list[float]:
        scores: list[float] = []
        doc_list = list(docs)
        with torch.no_grad():
            for start in range(0, len(doc_list), batch_size):
                batch_docs = doc_list[start : start + batch_size]
                pairs = [[query, doc] for doc in batch_docs]
                encoded = tokenizer(
                    pairs,
                    truncation=True,
                    padding=True,
                    max_length=max_length,
                    return_tensors="pt",
                )
                logits = model(**encoded).logits.squeeze(dim=1)
                scores.extend(float(x) for x in logits.cpu().tolist())
        return scores

    return _score_pairs


def compute_corpus_fingerprint(
    model_key: str,
    trials: dict[str, BenchmarkTrial],
    trial_ids: list[str] | None = None,
) -> str:
    """Compute canonical SHA-256[:16] cache fingerprint shared by DenseCorpusRetriever and embed_corpus."""
    ordered_ids = trial_ids if trial_ids is not None else sorted(trials.keys())
    h = hashlib.sha256()
    h.update(model_key.encode("utf-8"))
    for tid in ordered_ids:
        h.update(tid.encode("utf-8"))
        h.update(b"\x00")
        h.update(trials[tid].full_text().encode("utf-8"))
        h.update(b"\n")
    return h.hexdigest()[:16]


def corpus_cache_paths(
    cache_dir: str | Path,
    model_key: str,
    fingerprint: str,
) -> tuple[Path, Path]:
    """Return canonical (.npy, _ids.json) cache paths for a precomputed corpus embedding matrix."""
    root = Path(cache_dir)
    return (
        root / f"{model_key}_{fingerprint}.npy",
        root / f"{model_key}_{fingerprint}_ids.json",
    )


class DenseCorpusRetriever:
    """Dense cosine-similarity retriever with on-disk .npy corpus embedding cache."""

    def __init__(
        self,
        trials: dict[str, BenchmarkTrial],
        model_key: str = "all-MiniLM-L6-v2",
        encode_batch_fn: Callable[[Sequence[str]], np.ndarray] | None = None,
        query_encode_batch_fn: Callable[[Sequence[str]], np.ndarray] | None = None,
        cache_dir: str | Path | None = None,
        batch_size: int = 64,
        max_token_length: int | None = None,
        pooling: str = "mean",
        query_encoder_name: str | None = None,
        article_encoder_name: str | None = None,
    ) -> None:
        self.name = f"dense_{model_key}"
        self.model_key = model_key
        self.trials = trials
        self.trial_ids = sorted(trials.keys())

        if encode_batch_fn is None:
            encode_batch_fn, default_name, default_max_len = _default_minilm_encoder()
            max_token_length = max_token_length or default_max_len
            query_encoder_name = query_encoder_name or default_name
            article_encoder_name = article_encoder_name or default_name
        self.doc_encode_batch_fn = encode_batch_fn
        self.query_encode_batch_fn = query_encode_batch_fn or encode_batch_fn
        self.batch_size = batch_size
        self.embedding_metadata = {
            "model_key": model_key,
            "query_encoder": query_encoder_name or model_key,
            "article_encoder": article_encoder_name or model_key,
            "pooling": pooling,
            "max_token_length": max_token_length or 512,
            "embedded_fields": list(BenchmarkTrial.EMBEDDED_FIELDS),
        }

        self.corpus_matrix = self._load_or_compute_corpus_embeddings(
            trials=trials,
            cache_dir=Path(cache_dir) if cache_dir is not None else None,
        )

    def _corpus_fingerprint(self, trials: dict[str, BenchmarkTrial]) -> str:
        return compute_corpus_fingerprint(self.model_key, trials, self.trial_ids)

    def _encode_in_batches(
        self,
        texts: Sequence[str],
        encode_fn: Callable[[Sequence[str]], np.ndarray],
    ) -> np.ndarray:
        if not texts:
            return np.zeros((0, 0), dtype=np.float32)
        chunks: list[np.ndarray] = []
        for start in range(0, len(texts), self.batch_size):
            batch = texts[start : start + self.batch_size]
            arr = np.asarray(encode_fn(batch), dtype=np.float32)
            norms = np.linalg.norm(arr, axis=1, keepdims=True)
            norms = np.where(norms == 0.0, 1.0, norms)
            chunks.append(arr / norms)
        return np.vstack(chunks)

    def _load_or_compute_corpus_embeddings(
        self,
        trials: dict[str, BenchmarkTrial],
        cache_dir: Path | None,
    ) -> np.ndarray:
        fingerprint = self._corpus_fingerprint(trials)
        if cache_dir is not None:
            cache_dir.mkdir(parents=True, exist_ok=True)
            npy_path, ids_path = corpus_cache_paths(cache_dir, self.model_key, fingerprint)
            if npy_path.exists() and ids_path.exists():
                cached_ids = json.loads(ids_path.read_text(encoding="utf-8"))
                if cached_ids == self.trial_ids:
                    return np.load(npy_path)

        texts = [trials[tid].full_text() or tid for tid in self.trial_ids]
        matrix = self._encode_in_batches(texts, self.doc_encode_batch_fn)

        if cache_dir is not None:
            npy_path, ids_path = corpus_cache_paths(cache_dir, self.model_key, fingerprint)
            np.save(npy_path, matrix)
            ids_path.write_text(json.dumps(self.trial_ids), encoding="utf-8")

        return matrix

    def rank(self, query_text: str, top_k: int = 50) -> list[tuple[str, float]]:
        """Return up to top_k (trial_id, cosine_similarity) pairs sorted by (-sim, trial_id)."""
        if not self.trial_ids:
            return []
        q_vec = self._encode_in_batches([query_text], self.query_encode_batch_fn)[0]
        sims = self.corpus_matrix @ q_vec
        order = sorted(
            range(len(self.trial_ids)),
            key=lambda idx: (-float(sims[idx]), self.trial_ids[idx]),
        )
        return [(self.trial_ids[idx], float(sims[idx])) for idx in order[:top_k]]

    def score_pair(self, query_text: str, trial_id: str) -> float:
        """Compute cosine similarity between query_text and a specific trial_id."""
        pos = bisect.bisect_left(self.trial_ids, trial_id)
        if pos >= len(self.trial_ids) or self.trial_ids[pos] != trial_id:
            return 0.0
        q_vec = self._encode_in_batches([query_text], self.query_encode_batch_fn)[0]
        return float(self.corpus_matrix[pos] @ q_vec)


class _CorpusRetrieverAdapter(BaseRetriever):
    """Adapter exposing a corpus-indexed retriever via scripts/retrieval_engine.BaseRetriever."""

    def __init__(self, inner: CorpusBM25Retriever | DenseCorpusRetriever, method: str) -> None:
        self.inner = inner
        self.method = method

    def retrieve(
        self,
        request: RetrievalRequest,
        candidate_pool: list[CandidateTrialRecord],
    ) -> RetrievalResponse:
        start_time = time.perf_counter()
        ranked = self.inner.rank(request.query_text, top_k=request.top_k)
        title_map = {c.trial_id: c.title for c in candidate_pool}
        results = [
            RetrievalResult(
                trial_id=tid,
                rank=idx,
                score=round(score, 6),
                raw_distance=round(1.0 - score, 6) if self.method == "dense" else None,
                retrieval_method=self.method,
                trial_title=title_map.get(tid, tid),
                source_reference=f"trial:{tid}",
            )
            for idx, (tid, score) in enumerate(ranked, start=1)
        ]
        elapsed_ms = (time.perf_counter() - start_time) * 1000.0
        return RetrievalResponse(
            request_id=request.request_id,
            experiment_id=request.experiment_id,
            retrieval_strategy=request.retrieval_strategy,
            total_candidates_evaluated=len(self.inner.trial_ids),
            returned_count=len(results),
            results=results,
            execution_time_ms=round(elapsed_ms, 3),
        )


class CorpusHybridRRFRetriever:
    """Hybrid RRF retriever reusing HybridRRFRetriever from scripts/retrieval_engine.py."""

    name = "hybrid_rrf"

    def __init__(
        self,
        dense_retriever: DenseCorpusRetriever,
        bm25_retriever: CorpusBM25Retriever,
        rrf_constant: int = 60,
    ) -> None:
        self.dense_retriever = dense_retriever
        self.bm25_retriever = bm25_retriever
        self.rrf_constant = rrf_constant
        self.trials = dense_retriever.trials
        self._engine = HybridRRFRetriever(
            dense_retriever=_CorpusRetrieverAdapter(dense_retriever, method="dense"),
            lexical_retriever=_CorpusRetrieverAdapter(bm25_retriever, method="lexical_bm25"),
            rrf_constant=rrf_constant,
        )

    def rank(self, query_text: str, top_k: int = 50) -> list[tuple[str, float]]:
        """Fuse dense and BM25 rankings using Reciprocal Rank Fusion (1 / (k + rank))."""
        pool_size = max(top_k * 3, 50)
        dense_top = self.dense_retriever.rank(query_text, top_k=pool_size)
        bm25_top = self.bm25_retriever.rank(query_text, top_k=pool_size)

        rrf_scores: dict[str, float] = {}
        for rank_idx, (tid, _) in enumerate(dense_top, start=1):
            rrf_scores[tid] = rrf_scores.get(tid, 0.0) + (1.0 / (self.rrf_constant + rank_idx))
        for rank_idx, (tid, _) in enumerate(bm25_top, start=1):
            rrf_scores[tid] = rrf_scores.get(tid, 0.0) + (1.0 / (self.rrf_constant + rank_idx))

        ranked = sorted(
            rrf_scores.items(),
            key=lambda item: (-round(item[1], 6), item[0]),
        )
        return [(tid, round(score, 6)) for tid, score in ranked[:top_k]]


class MedCPTCandidateReranker:
    """Stage-2 dense MedCPT reranker over Stage-1 top-K candidate lists with on-disk doc vector cache."""

    def __init__(
        self,
        trials: dict[str, BenchmarkTrial],
        cache_dir: str | Path,
        query_encode_batch_fn: Callable[[Sequence[str]], np.ndarray] | None = None,
        article_encode_batch_fn: Callable[[Sequence[str]], np.ndarray] | None = None,
        batch_size: int = 32,
        max_token_length: int = 512,
    ) -> None:
        self.trials = trials
        self.cache_dir = Path(cache_dir)
        self.cache_dir.mkdir(parents=True, exist_ok=True)
        self.batch_size = batch_size
        self.embedding_metadata = {
            "stage": "reranker",
            "model_key": "ncbi-MedCPT",
            "query_encoder": "ncbi/MedCPT-Query-Encoder",
            "article_encoder": "ncbi/MedCPT-Article-Encoder",
            "pooling": "cls",
            "max_token_length": max_token_length,
            "embedded_fields": list(BenchmarkTrial.EMBEDDED_FIELDS),
        }
        if query_encode_batch_fn is None or article_encode_batch_fn is None:
            q_fn, a_fn = make_medcpt_encoders(max_length=max_token_length)
            self.query_encode_fn = query_encode_batch_fn or q_fn
            self.article_encode_fn = article_encode_batch_fn or a_fn
        else:
            self.query_encode_fn = query_encode_batch_fn
            self.article_encode_fn = article_encode_batch_fn

        self._npy_path = self.cache_dir / "medcpt_rerank_docs.npy"
        self._ids_path = self.cache_dir / "medcpt_rerank_docs_ids.json"
        self._doc_vecs: dict[str, np.ndarray] = {}
        self._load_cache()

    def _load_cache(self) -> None:
        if self._npy_path.exists() and self._ids_path.exists():
            ids = json.loads(self._ids_path.read_text(encoding="utf-8"))
            mat = np.load(self._npy_path)
            for idx, tid in enumerate(ids):
                if idx < len(mat):
                    self._doc_vecs[tid] = mat[idx]

    def _save_cache(self) -> None:
        if not self._doc_vecs:
            return
        ids = sorted(self._doc_vecs.keys())
        mat = np.vstack([self._doc_vecs[tid] for tid in ids]).astype(np.float32)
        tmp_npy = self._npy_path.with_suffix(".npy.tmp")
        with open(tmp_npy, "wb") as f:
            np.save(f, mat)
        tmp_npy.replace(self._npy_path)
        self._ids_path.write_text(json.dumps(ids), encoding="utf-8")

    def ensure_cached(self, candidate_ids: Sequence[str]) -> dict[str, int]:
        """Embed and persist any missing candidate trial vectors."""
        unique_ids = sorted(set(candidate_ids))
        missing = [tid for tid in unique_ids if tid not in self._doc_vecs and tid in self.trials]
        for start in range(0, len(missing), self.batch_size):
            batch_ids = missing[start : start + self.batch_size]
            texts = [self.trials[tid].full_text() or tid for tid in batch_ids]
            vecs = np.asarray(self.article_encode_fn(texts), dtype=np.float32)
            norms = np.linalg.norm(vecs, axis=1, keepdims=True)
            norms = np.where(norms == 0.0, 1.0, norms)
            vecs = vecs / norms
            for tid, vec in zip(batch_ids, vecs):
                self._doc_vecs[tid] = vec
        if missing:
            self._save_cache()
        return {
            "unique_candidates": len(unique_ids),
            "newly_embedded": len(missing),
            "cache_hits": len(unique_ids) - len(missing),
        }

    def rerank_topic(
        self,
        query_text: str,
        stage1_ranked_ids: Sequence[str],
        rerank_top_n: int = 100,
    ) -> list[tuple[str, float]]:
        """Rerank the top-N Stage-1 candidates by MedCPT CLS cosine similarity, keeping tail order."""
        head_ids = list(stage1_ranked_ids[:rerank_top_n])
        tail_ids = list(stage1_ranked_ids[rerank_top_n:])
        self.ensure_cached(head_ids)

        q_vec = np.asarray(self.query_encode_fn([query_text]), dtype=np.float32)[0]
        q_norm = float(np.linalg.norm(q_vec))
        if q_norm > 0.0:
            q_vec = q_vec / q_norm

        scored_head: list[tuple[float, str]] = []
        for tid in head_ids:
            d_vec = self._doc_vecs.get(tid)
            sim = float(d_vec @ q_vec) if d_vec is not None else -1.0
            scored_head.append((sim, tid))
        scored_head.sort(key=lambda item: (-item[0], item[1]))
        out = [(tid, sim) for sim, tid in scored_head]
        for tid in tail_ids:
            out.append((tid, -999.0))
        return out
