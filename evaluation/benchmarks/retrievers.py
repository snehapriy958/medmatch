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


class CorpusBM25Retriever:
    """Fast corpus-indexed BM25 retriever built on scripts/retrieval_engine.py BM25Index."""

    name = "bm25"

    def __init__(self, trials: dict[str, BenchmarkTrial]) -> None:
        self.trials = trials
        self.trial_ids = sorted(trials.keys())
        self.index = BM25Index()
        docs = {tid: trials[tid].full_text() for tid in self.trial_ids}
        self.index.index_documents(docs)

        self._postings: dict[str, list[str]] = defaultdict(list)
        for tid in self.trial_ids:
            for term in self.index.doc_term_freqs.get(tid, ()):
                self._postings[term].append(tid)

    def rank(self, query_text: str, top_k: int = 50) -> list[tuple[str, float]]:
        """Return up to top_k (trial_id, bm25_score) pairs sorted by (-score, trial_id)."""
        query_tokens = ClinicalTokenizer.tokenize(query_text)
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
) -> tuple[Callable[[Sequence[str]], np.ndarray], Callable[[Sequence[str]], np.ndarray]]:
    """Build CLS-pooled L2-normalized MedCPT query and article batch encoders."""
    import torch
    from transformers import AutoModel, AutoTokenizer

    q_tokenizer = AutoTokenizer.from_pretrained(query_model_name)
    q_model = AutoModel.from_pretrained(query_model_name)
    q_model.eval()

    a_tokenizer = AutoTokenizer.from_pretrained(article_model_name)
    a_model = AutoModel.from_pretrained(article_model_name)
    a_model.eval()

    def _encode(tokenizer: AutoTokenizer, model: AutoModel, texts: Sequence[str]) -> np.ndarray:
        with torch.no_grad():
            encoded = tokenizer(
                list(texts),
                truncation=True,
                padding=True,
                max_length=max_length,
                return_tensors="pt",
            )
            outputs = model(**encoded)
            cls_vecs = outputs.last_hidden_state[:, 0, :].cpu().numpy().astype(np.float32)
            norms = np.linalg.norm(cls_vecs, axis=1, keepdims=True)
            norms = np.where(norms == 0.0, 1.0, norms)
            return cls_vecs / norms

    return (
        lambda texts: _encode(q_tokenizer, q_model, texts),
        lambda texts: _encode(a_tokenizer, a_model, texts),
    )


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
