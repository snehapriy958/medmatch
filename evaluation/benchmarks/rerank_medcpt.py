"""Stage-1.5 MedCPT bi-encoder / cross-encoder top-N candidate reranking script."""

from __future__ import annotations

import argparse
import json
import sys
import time
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parents[2]
AI_SERVICE_DIR = REPO_ROOT / "services" / "ai-service"
if str(REPO_ROOT) not in sys.path:
    sys.path.insert(0, str(REPO_ROOT))
if str(AI_SERVICE_DIR) not in sys.path:
    sys.path.insert(0, str(AI_SERVICE_DIR))

from evaluation.benchmarks.loaders import load_benchmark
from evaluation.benchmarks.metrics import compute_retrieval_metrics, paired_bootstrap_ndcg10
from evaluation.benchmarks.retrievers import (
    MedCPTCandidateReranker,
    make_medcpt_cross_encoder,
    make_medcpt_encoders,
)
from evaluation.benchmarks.run_benchmark import get_or_create_split


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Rerank Stage-1 top-N candidates with MedCPT")
    parser.add_argument("--dataset", default="trec_ct_2021")
    parser.add_argument("--data-dir", default="evaluation/data/trec_ct_2021")
    parser.add_argument(
        "--rankings-file",
        default="evaluation/.cache/trec_ct_2021/rankings_hybrid_rrf_dedup_stop.json",
    )
    parser.add_argument("--stage1-config", default="hybrid_rrf_dedup_stop")
    parser.add_argument("--split-file", default=None)
    parser.add_argument("--cache-dir", default="evaluation/.cache/trec_ct_2021")
    parser.add_argument(
        "--mode",
        default="biencoder",
        choices=["biencoder", "cross_encoder"],
        help="MedCPT reranker architecture: biencoder (CLS) or cross_encoder (logits).",
    )
    parser.add_argument(
        "--query-model", default="evaluation/.cache/hf_models/medcpt-query"
    )
    parser.add_argument(
        "--article-model", default="evaluation/.cache/hf_models/medcpt-article"
    )
    parser.add_argument(
        "--cross-model", default="evaluation/.cache/hf_models/medcpt-cross"
    )
    parser.add_argument("--query-max-length", type=int, default=64)
    parser.add_argument("--article-max-length", type=int, default=512)
    parser.add_argument("--rerank-top-n", type=int, default=100)
    parser.add_argument("--batch-size", type=int, default=32)
    parser.add_argument("--save-every", type=int, default=512)
    parser.add_argument("--output", default="evaluation/results/trec_ct_2021_medcpt_rerank.json")
    args = parser.parse_args(argv)

    dataset = load_benchmark(args.dataset, data_dir=args.data_dir)
    assert dataset.spec is not None
    min_rel = dataset.spec.retrieval_min_relevance
    _, test_topics, split_meta = get_or_create_split(
        dataset=dataset,
        split_path=args.split_file,
        dev_ratio=0.4,
        seed=42,
    )

    stage1_rankings: dict[str, list[str]] = json.loads(
        Path(args.rankings_file).read_text(encoding="utf-8")
    )

    cache_path = Path(args.cache_dir)
    cache_path.mkdir(parents=True, exist_ok=True)

    if args.mode == "biencoder":
        cfg_label = f"{args.stage1_config}_medcpt_rerank{args.rerank_top_n}"
        q_fn, a_fn = make_medcpt_encoders(
            query_model_name=args.query_model,
            article_model_name=args.article_model,
            query_max_length=args.query_max_length,
            article_max_length=args.article_max_length,
        )
        reranker = MedCPTCandidateReranker(
            trials=dataset.trials,
            cache_dir=cache_path,
            query_encode_batch_fn=q_fn,
            article_encode_batch_fn=a_fn,
            batch_size=args.batch_size,
            max_token_length=args.article_max_length,
        )
        unique_candidates = sorted(
            {
                tid
                for t in dataset.topics
                for tid in stage1_rankings[t.topic_id][: args.rerank_top_n]
            }
        )
        t_embed0 = time.perf_counter()
        newly_embedded_total = 0
        for start in range(0, len(unique_candidates), args.save_every):
            stats = reranker.ensure_cached(unique_candidates[start : start + args.save_every])
            newly_embedded_total += stats["newly_embedded"]
            elapsed = max(time.perf_counter() - t_embed0, 1e-6)
            done = min(start + args.save_every, len(unique_candidates))
            print(
                f"[MedCPT biencoder cache] {done}/{len(unique_candidates)} "
                f"(+{stats['newly_embedded']} new, {done/elapsed:.2f} total_docs/s)",
                flush=True,
            )
        embed_seconds = round(time.perf_counter() - t_embed0, 2)

        t_query0 = time.perf_counter()
        reranked_all: dict[str, list[str]] = {}
        for topic in dataset.topics:
            pairs = reranker.rerank_topic(
                topic.text,
                stage1_rankings[topic.topic_id],
                rerank_top_n=args.rerank_top_n,
            )
            reranked_all[topic.topic_id] = [tid for tid, _ in pairs]
        query_seconds = round(time.perf_counter() - t_query0, 2)
        extra_meta = {
            "mode": "biencoder",
            "query_max_length": args.query_max_length,
            "article_max_length": args.article_max_length,
            "unique_candidates_embedded": len(unique_candidates),
            "newly_embedded_docs": newly_embedded_total,
            "embed_seconds": embed_seconds,
            "query_seconds": query_seconds,
        }
    else:
        cfg_label = f"{args.stage1_config}_medcpt_cross_rerank{args.rerank_top_n}"
        score_fn = make_medcpt_cross_encoder(
            model_name=args.cross_model,
            max_length=args.article_max_length,
        )
        ckpt_path = cache_path / f"medcpt_cross_top{args.rerank_top_n}_ckpt.json"
        if ckpt_path.exists():
            reranked_all = json.loads(ckpt_path.read_text(encoding="utf-8"))
        else:
            reranked_all = {}

        t0 = time.perf_counter()
        scored_topics = 0
        for idx, topic in enumerate(dataset.topics, start=1):
            if topic.topic_id in reranked_all:
                continue
            stage1_ids = list(stage1_rankings[topic.topic_id])
            head_ids = stage1_ids[: args.rerank_top_n]
            tail_ids = stage1_ids[args.rerank_top_n :]
            head_texts = [dataset.trials[tid].full_text() or tid for tid in head_ids]
            logits = score_fn(topic.text, head_texts, batch_size=args.batch_size)
            rescored = sorted(
                zip(logits, head_ids),
                key=lambda item: (-float(item[0]), item[1]),
            )
            reranked_all[topic.topic_id] = [tid for _, tid in rescored] + tail_ids
            scored_topics += 1
            ckpt_tmp = ckpt_path.with_suffix(".tmp")
            ckpt_tmp.write_text(json.dumps(reranked_all), encoding="utf-8")
            ckpt_tmp.replace(ckpt_path)
            elapsed = time.perf_counter() - t0
            rate = (scored_topics * args.rerank_top_n) / max(elapsed, 1e-6)
            print(
                f"[MedCPT cross-encoder] {idx}/{len(dataset.topics)} topics "
                f"({scored_topics} new, {rate:.2f} pairs/s)",
                flush=True,
            )
        total_seconds = round(time.perf_counter() - t0, 2)
        extra_meta = {
            "mode": "cross_encoder",
            "max_length": args.article_max_length,
            "total_pairs": len(dataset.topics) * args.rerank_top_n,
            "newly_scored_topics": scored_topics,
            "score_seconds": total_seconds,
        }

    qrels_by_topic = dataset.qrels_by_topic()
    test_ids = [t.topic_id for t in test_topics]
    test_qrels = {tid: qrels_by_topic.get(tid, {}) for tid in test_ids}
    stage1_test_ranked = {tid: stage1_rankings[tid] for tid in test_ids}
    medcpt_test_ranked = {tid: reranked_all[tid] for tid in test_ids}

    stage1_test_metrics = compute_retrieval_metrics(
        ranked_by_topic=stage1_test_ranked,
        qrels_by_topic=test_qrels,
        ks=(10, 20, 50, 100, 500),
        min_relevance=min_rel,
    )
    medcpt_test_metrics = compute_retrieval_metrics(
        ranked_by_topic=medcpt_test_ranked,
        qrels_by_topic=test_qrels,
        ks=(10, 20, 50, 100, 500),
        min_relevance=min_rel,
    )
    medcpt_all_metrics = compute_retrieval_metrics(
        ranked_by_topic=reranked_all,
        qrels_by_topic=qrels_by_topic,
        ks=(10, 20, 50, 100, 500),
        min_relevance=min_rel,
    )
    paired_vs_stage1 = paired_bootstrap_ndcg10(
        scores_a=stage1_test_metrics["per_topic"],
        scores_b=medcpt_test_metrics["per_topic"],
        config_a=args.stage1_config,
        config_b=cfg_label,
        seed=42,
    )

    out_payload = {
        "dataset": dataset.name,
        "stage1_config": args.stage1_config,
        "rerank_top_n": args.rerank_top_n,
        **extra_meta,
        "split": split_meta,
        "runs": [
            {
                "config": cfg_label,
                "split": "test",
                "topics_evaluated": len(test_topics),
                "retrieval": medcpt_test_metrics,
            },
            {
                "config": cfg_label,
                "split": "all_topics",
                "topics_evaluated": len(dataset.topics),
                "retrieval": medcpt_all_metrics,
            },
        ],
        "paired_vs_stage1_test": paired_vs_stage1,
    }
    out_path = Path(args.output)
    out_path.parent.mkdir(parents=True, exist_ok=True)
    out_path.write_text(json.dumps(out_payload, indent=2), encoding="utf-8")
    print(f"Wrote MedCPT rerank results to {out_path}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
