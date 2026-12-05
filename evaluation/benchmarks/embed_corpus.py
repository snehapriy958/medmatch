"""Resumable, GPU-portable chunked corpus embedder compatible with DenseCorpusRetriever."""

from __future__ import annotations

import argparse
import json
import shutil
import sys
import time
from pathlib import Path
from typing import Any, Callable, Sequence

import numpy as np

REPO_ROOT = Path(__file__).resolve().parents[2]
AI_SERVICE_DIR = REPO_ROOT / "services" / "ai-service"
if str(REPO_ROOT) not in sys.path:
    sys.path.insert(0, str(REPO_ROOT))
if str(AI_SERVICE_DIR) not in sys.path:
    sys.path.insert(0, str(AI_SERVICE_DIR))

from evaluation.benchmarks.loaders import (
    load_benchmark,
    load_clinical_trials_corpus,
    subset_corpus,
)
from evaluation.benchmarks.models import BenchmarkTrial
from evaluation.benchmarks.retrievers import (
    compute_corpus_fingerprint,
    corpus_cache_paths,
)


def resolve_device(requested: str = "auto") -> str:
    if requested != "auto":
        return requested
    try:
        import torch

        return "cuda" if torch.cuda.is_available() else "cpu"
    except Exception:
        return "cpu"


def build_doc_encoder(
    model_choice: str,
    device: str = "auto",
    batch_size: int = 64,
    max_length: int = 512,
) -> tuple[str, Callable[[Sequence[str]], np.ndarray]]:
    """Build portable GPU/CPU batch document encoder for MiniLM or MedCPT."""
    target_device = resolve_device(device)
    normalized = model_choice.strip().lower()

    if normalized in {"minilm", "all-minilm-l6-v2"}:
        from sentence_transformers import SentenceTransformer
        from app.embeddings.model import EmbeddingModel

        model_source = (
            str(EmbeddingModel.MODEL_PATH)
            if EmbeddingModel.MODEL_PATH.exists()
            else EmbeddingModel.MODEL_NAME
        )
        st_model = SentenceTransformer(model_source, device=target_device)

        def _encode_minilm(texts: Sequence[str]) -> np.ndarray:
            arr = st_model.encode(
                list(texts),
                batch_size=batch_size,
                normalize_embeddings=True,
                show_progress_bar=False,
            )
            return np.asarray(arr, dtype=np.float32)

        return "all-MiniLM-L6-v2", _encode_minilm

    if normalized in {"medcpt", "ncbi-medcpt"}:
        import torch
        from transformers import AutoModel, AutoTokenizer

        article_model_name = "ncbi/MedCPT-Article-Encoder"
        tokenizer = AutoTokenizer.from_pretrained(article_model_name)
        model = AutoModel.from_pretrained(article_model_name).to(target_device)
        model.eval()

        def _encode_medcpt(texts: Sequence[str]) -> np.ndarray:
            rows: list[np.ndarray] = []
            with torch.no_grad():
                for start in range(0, len(texts), batch_size):
                    batch = list(texts[start : start + batch_size])
                    encoded = tokenizer(
                        batch,
                        truncation=True,
                        padding=True,
                        max_length=max_length,
                        return_tensors="pt",
                    ).to(target_device)
                    outputs = model(**encoded)
                    cls_vecs = (
                        outputs.last_hidden_state[:, 0, :]
                        .detach()
                        .cpu()
                        .numpy()
                        .astype(np.float32)
                    )
                    norms = np.linalg.norm(cls_vecs, axis=1, keepdims=True)
                    norms = np.where(norms == 0.0, 1.0, norms)
                    rows.append(cls_vecs / norms)
            return np.vstack(rows) if rows else np.zeros((0, 768), dtype=np.float32)

        return "ncbi-MedCPT", _encode_medcpt

    raise ValueError(f"Unsupported model '{model_choice}'. Choose 'minilm' or 'medcpt'.")


def embed_corpus_resumable(
    trials: dict[str, BenchmarkTrial],
    model_key: str,
    encode_batch_fn: Callable[[Sequence[str]], np.ndarray],
    cache_dir: str | Path,
    chunk_size: int = 5000,
    batch_size: int = 64,
    keep_chunks: bool = False,
) -> dict[str, Any]:
    """Embed trials in chunks, saving per-chunk progress and writing DenseCorpusRetriever cache."""
    if chunk_size <= 0:
        raise ValueError(f"chunk_size must be positive, got {chunk_size}.")

    trial_ids = sorted(trials.keys())
    fingerprint = compute_corpus_fingerprint(model_key, trials, trial_ids)
    cache_root = Path(cache_dir)
    cache_root.mkdir(parents=True, exist_ok=True)
    npy_path, ids_path = corpus_cache_paths(cache_root, model_key, fingerprint)

    if npy_path.exists() and ids_path.exists():
        cached_ids = json.loads(ids_path.read_text(encoding="utf-8"))
        if cached_ids == trial_ids:
            return {
                "model_key": model_key,
                "fingerprint": fingerprint,
                "npy_path": str(npy_path),
                "ids_path": str(ids_path),
                "num_trials": len(trial_ids),
                "chunks_total": 0,
                "chunks_computed": 0,
                "chunks_resumed": 0,
                "already_complete": True,
            }

    chunks_dir = cache_root / f"chunks_{model_key}_{fingerprint}"
    chunks_dir.mkdir(parents=True, exist_ok=True)
    manifest_path = chunks_dir / "manifest.json"
    if manifest_path.exists():
        manifest = json.loads(manifest_path.read_text(encoding="utf-8"))
        if manifest.get("fingerprint") != fingerprint or manifest.get("chunk_size") != chunk_size:
            manifest = {"fingerprint": fingerprint, "chunk_size": chunk_size, "completed_chunks": []}
    else:
        manifest = {"fingerprint": fingerprint, "chunk_size": chunk_size, "completed_chunks": []}

    completed_set = set(manifest["completed_chunks"])
    total_chunks = max(1, (len(trial_ids) + chunk_size - 1) // chunk_size) if trial_ids else 0
    chunks_computed = 0
    chunks_resumed = 0
    t0 = time.perf_counter()

    chunk_arrays: list[np.ndarray] = []
    for chunk_idx in range(total_chunks):
        start = chunk_idx * chunk_size
        end = min(len(trial_ids), start + chunk_size)
        chunk_file = chunks_dir / f"chunk_{chunk_idx:05d}.npy"

        if chunk_idx in completed_set and chunk_file.exists():
            arr = np.load(chunk_file)
            if len(arr) == (end - start):
                chunk_arrays.append(arr)
                chunks_resumed += 1
                continue

        batch_texts = [trials[tid].full_text() or tid for tid in trial_ids[start:end]]
        sub_batches: list[np.ndarray] = []
        for b_start in range(0, len(batch_texts), batch_size):
            sub = batch_texts[b_start : b_start + batch_size]
            vec = np.asarray(encode_batch_fn(sub), dtype=np.float32)
            norms = np.linalg.norm(vec, axis=1, keepdims=True)
            norms = np.where(norms == 0.0, 1.0, norms)
            sub_batches.append(vec / norms)

        chunk_arr = np.vstack(sub_batches)
        tmp_chunk = chunk_file.with_suffix(".npy.tmp")
        with open(tmp_chunk, "wb") as f:
            np.save(f, chunk_arr)
        tmp_chunk.replace(chunk_file)

        completed_set.add(chunk_idx)
        manifest["completed_chunks"] = sorted(completed_set)
        manifest_path.write_text(json.dumps(manifest, indent=2), encoding="utf-8")

        chunk_arrays.append(chunk_arr)
        chunks_computed += 1

    full_matrix = np.vstack(chunk_arrays) if chunk_arrays else np.zeros((0, 0), dtype=np.float32)
    tmp_npy = npy_path.with_suffix(".npy.tmp")
    with open(tmp_npy, "wb") as f:
        np.save(f, full_matrix)
    tmp_npy.replace(npy_path)
    ids_path.write_text(json.dumps(trial_ids), encoding="utf-8")

    if not keep_chunks and chunks_dir.exists():
        shutil.rmtree(chunks_dir)

    return {
        "model_key": model_key,
        "fingerprint": fingerprint,
        "npy_path": str(npy_path),
        "ids_path": str(ids_path),
        "num_trials": len(trial_ids),
        "embedding_shape": list(full_matrix.shape),
        "chunks_total": total_chunks,
        "chunks_computed": chunks_computed,
        "chunks_resumed": chunks_resumed,
        "already_complete": False,
        "elapsed_seconds": round(time.perf_counter() - t0, 3),
    }


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(
        description="Resumable chunked corpus embedding generator for DenseCorpusRetriever."
    )
    parser.add_argument(
        "--dataset",
        default="trec_ct_2021",
        choices=["trec_ct_2021", "trec_ct_2022", "sigir_2016", "tiny_fixture"],
        help="Dataset name (determines cache subdirectory evaluation/.cache/<dataset>/).",
    )
    parser.add_argument(
        "--data-dir",
        default=None,
        help="Path to local benchmark directory.",
    )
    parser.add_argument(
        "--corpus-path",
        default=None,
        help="Optional direct path to corpus.jsonl or XML folder (bypasses topics/qrels loading).",
    )
    parser.add_argument(
        "--corpus-subset",
        type=int,
        default=None,
        help="Optional deterministic trial subset size (only applies when loading full dataset).",
    )
    parser.add_argument(
        "--model",
        default="minilm",
        choices=["minilm", "medcpt"],
        help="Encoder family to compute corpus embeddings for.",
    )
    parser.add_argument(
        "--device",
        default="auto",
        choices=["auto", "cuda", "cpu"],
        help="Compute device (default: auto-detect CUDA).",
    )
    parser.add_argument(
        "--chunk-size",
        type=int,
        default=5000,
        help="Trials embedded per resumable checkpoint chunk.",
    )
    parser.add_argument(
        "--batch-size",
        type=int,
        default=64,
        help="Inference batch size.",
    )
    parser.add_argument(
        "--cache-dir",
        default=None,
        help="Override cache directory (default: evaluation/.cache/<dataset>).",
    )
    parser.add_argument(
        "--keep-chunks",
        action="store_true",
        help="Keep intermediate chunk files after assembling final .npy.",
    )
    args = parser.parse_args(argv)

    if args.corpus_path is not None:
        trials = load_clinical_trials_corpus(args.corpus_path)
    else:
        ds = load_benchmark(args.dataset, data_dir=args.data_dir)
        ds, _ = subset_corpus(ds, max_trials=args.corpus_subset)
        trials = ds.trials

    model_key, encode_fn = build_doc_encoder(
        model_choice=args.model,
        device=args.device,
        batch_size=args.batch_size,
    )
    target_cache = (
        Path(args.cache_dir)
        if args.cache_dir
        else REPO_ROOT / "evaluation" / ".cache" / args.dataset
    )

    summary = embed_corpus_resumable(
        trials=trials,
        model_key=model_key,
        encode_batch_fn=encode_fn,
        cache_dir=target_cache,
        chunk_size=args.chunk_size,
        batch_size=args.batch_size,
        keep_chunks=args.keep_chunks,
    )
    print(json.dumps(summary, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
