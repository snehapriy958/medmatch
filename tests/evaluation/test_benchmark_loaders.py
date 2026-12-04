"""Unit tests for TREC CT 2021/2022, SIGIR 2016 loaders, splits, RRF, MedCPT flag, and threshold sweep."""

from __future__ import annotations

import json
from pathlib import Path

import numpy as np
import pytest

from evaluation.benchmarks.check_loader import inspect_dataset
from evaluation.benchmarks.embed_corpus import embed_corpus_resumable
from evaluation.benchmarks.loaders import (
    get_or_create_split,
    load_benchmark,
    load_sigir_2016,
    load_trec_ct_2021,
    load_trec_ct_2022,
    subset_corpus,
)
from evaluation.benchmarks.retrievers import (
    CorpusBM25Retriever,
    CorpusHybridRRFRetriever,
    DenseCorpusRetriever,
    MedCPTCandidateReranker,
)
from evaluation.benchmarks.run_benchmark import run_evaluation, sweep_similarity_threshold


def test_load_tiny_fixture_end_to_end():
    dataset = load_benchmark("tiny_fixture")
    assert dataset.name == "tiny_fixture"
    assert len(dataset.topics) == 3
    assert len(dataset.trials) == 6
    assert len(dataset.qrels) == 10
    assert dataset.spec.retrieval_min_relevance == 2

    trial1 = dataset.trials["NCT00000001"]
    assert "Osimertinib" in trial1.title
    assert len(trial1.inclusion_criteria) == 3
    assert len(trial1.exclusion_criteria) == 2
    assert trial1.minimum_age == "18 Years"


def test_load_trec_ct_2021_and_2022_layouts(tmp_path: Path):
    for year, fn in ((2021, load_trec_ct_2021), (2022, load_trec_ct_2022)):
        root = tmp_path / f"trec_{year}"
        corpus_sub = root / "corpus" / "NCT0001xxxx"
        corpus_sub.mkdir(parents=True)

        (root / f"topics{year}.xml").write_text(
            '<topics><topic number="101">Patient with BRAF V600E melanoma.</topic></topics>',
            encoding="utf-8",
        )
        (root / f"qrels{year}.txt").write_text("101 0 NCT00010001 2\n101 0 NCT00010002 1\n", encoding="utf-8")
        (corpus_sub / "NCT00010001.xml").write_text(
            """<clinical_study>
              <id_info><nct_id>NCT00010001</nct_id></id_info>
              <brief_title>Dabrafenib in BRAF Melanoma</brief_title>
              <condition>Melanoma</condition>
              <eligibility>
                <criteria><textblock>Inclusion Criteria:\n- BRAF V600E positive\nExclusion Criteria:\n- Prior BRAF inhibitor</textblock></criteria>
              </eligibility>
            </clinical_study>""",
            encoding="utf-8",
        )

        ds = fn(data_dir=root)
        assert ds.topics[0].topic_id == "101"
        assert "NCT00010001" in ds.trials
        assert ds.qrels[0].verdict == "Eligible"
        assert ds.qrels[1].verdict == "Not Eligible"
        assert ds.spec.retrieval_min_relevance == 2


def test_load_sigir_2016_layout_and_three_class_semantics(tmp_path: Path):
    root = tmp_path / "sigir_2016"
    root.mkdir()
    (root / "topics-2014_2015-description.xml").write_text(
        """<TOPICS>
          <TOP>
            <NUM>20141</NUM>
            <TITLE>Chest pain</TITLE>
            <DESC>58-year-old male with acute chest pain and elevated troponin.</DESC>
          </TOP>
        </TOPICS>""",
        encoding="utf-8",
    )
    (root / "qrels-clinical_trials.txt").write_text(
        "20141 0 NCT01234567 1\n20141 0 NCT01234568 2\n20141 0 NCT01234569 0\n",
        encoding="utf-8",
    )
    (root / "corpus.jsonl").write_text(
        json.dumps(
            {
                "nct_id": "NCT01234567",
                "title": "Acute Coronary Syndrome Biomarker Study",
                "condition": "Acute Coronary Syndrome",
                "eligibility_text": "Inclusion Criteria:\n- Elevated troponin\n",
            }
        )
        + "\n",
        encoding="utf-8",
    )

    ds = load_sigir_2016(data_dir=root)
    assert ds.name == "sigir_2016"
    assert ds.topics[0].topic_id == "20141"
    assert "elevated troponin" in ds.topics[0].text
    assert ds.qrels[0].verdict == "Possibly Eligible"  # qrel=1: "Would consider"
    assert ds.qrels[1].verdict == "Eligible"  # qrel=2: "Highly likely to refer"
    assert ds.qrels[2].verdict == "Not Eligible"  # qrel=0: "Would not refer"
    assert ds.spec.supports_three_class_verdicts is True
    assert ds.spec.retrieval_min_relevance == 1

    # Verify CSIRO DAP .topics SGML format (unclosed <TITLE> and raw '<' characters)
    sgml_dir = tmp_path / "sigir_sgml"
    (sgml_dir / "corpus").mkdir(parents=True)
    (sgml_dir / "topics-2014_2015-description.topics").write_text(
        "<TOP>\n\t<NUM>20141</NUM>\n\t<TITLE>58yo woman with iron < 2.0 and chest pain.\n</TOP>\n",
        encoding="utf-8",
    )
    (sgml_dir / "qrels-clinical_trials.txt").write_text("20141 0 NCT1 2\n", encoding="utf-8")
    (sgml_dir / "corpus" / "NCT1.xml").write_text(
        "<clinical_study><id_info><nct_id>NCT1</nct_id></id_info><brief_title>T</brief_title></clinical_study>",
        encoding="utf-8",
    )
    sgml_ds = load_sigir_2016(data_dir=sgml_dir)
    assert sgml_ds.topics[0].topic_id == "20141"
    assert "iron < 2.0" in sgml_ds.topics[0].text


def test_missing_benchmark_directory_raises_clear_error(tmp_path: Path):
    with pytest.raises(FileNotFoundError, match="MEDMATCH_EVAL_DATA_DIR"):
        load_trec_ct_2021(data_dir=tmp_path / "does_not_exist")


def test_split_persistence_and_corpus_subset_warns_when_smaller(tmp_path: Path):
    ds = load_benchmark("tiny_fixture")
    split_file = tmp_path / "split.json"

    dev1, test1, meta1 = get_or_create_split(ds, split_path=split_file, dev_ratio=0.4, seed=42)
    assert split_file.exists()
    assert len(dev1) == 1
    assert len(test1) == 2
    assert set(meta1["dev_topic_ids"]).isdisjoint(set(meta1["test_topic_ids"]))

    dev2, test2, _ = get_or_create_split(ds, split_path=split_file, dev_ratio=0.4, seed=999)
    assert [t.topic_id for t in dev2] == [t.topic_id for t in dev1]
    assert [t.topic_id for t in test2] == [t.topic_id for t in test1]

    sub_ds, corpus_meta = subset_corpus(ds, max_trials=6, seed=42)
    assert corpus_meta["corpus_size_total"] == 6
    assert corpus_meta["corpus_size_used"] == 6
    assert corpus_meta["judged_trials_count"] == 6

    with pytest.warns(UserWarning, match="smaller than judged_trials_count"):
        sub_small, small_meta = subset_corpus(ds, max_trials=3, seed=42)
    assert small_meta["judged_trials_count"] == 6
    assert small_meta["corpus_size_used"] == 6
    assert set(sub_small.trials.keys()) == {q.trial_id for q in ds.qrels}


def test_bm25_dense_cache_hybrid_rrf_and_threshold_sweep(tmp_path: Path):
    ds = load_benchmark("tiny_fixture")
    bm25 = CorpusBM25Retriever(ds.trials)

    vocab = ["egfr", "osimertinib", "colorectal", "msi-h", "brca1", "tnbc"]
    calls = {"doc": 0, "query": 0}

    def fake_doc_encode(texts):
        calls["doc"] += len(texts)
        rows = [[1.0 if w in t.lower() else 0.0 for w in vocab] for t in texts]
        return np.asarray(rows, dtype=np.float32)

    def fake_query_encode(texts):
        calls["query"] += len(texts)
        rows = [[1.0 if w in t.lower() else 0.0 for w in vocab] for t in texts]
        return np.asarray(rows, dtype=np.float32)

    cache_dir = tmp_path / "emb_cache"
    dense_1 = DenseCorpusRetriever(
        trials=ds.trials,
        model_key="unit-medcpt",
        encode_batch_fn=fake_doc_encode,
        query_encode_batch_fn=fake_query_encode,
        cache_dir=cache_dir,
        max_token_length=512,
        pooling="cls",
        query_encoder_name="ncbi/MedCPT-Query-Encoder",
        article_encoder_name="ncbi/MedCPT-Article-Encoder",
    )
    assert calls["doc"] == len(ds.trials)
    assert len(list(cache_dir.glob("*.npy"))) == 1
    assert dense_1.embedding_metadata["pooling"] == "cls"
    assert dense_1.embedding_metadata["max_token_length"] == 512
    assert "eligibility_text" in dense_1.embedding_metadata["embedded_fields"]

    dense_2 = DenseCorpusRetriever(
        trials=ds.trials,
        model_key="unit-medcpt",
        encode_batch_fn=fake_doc_encode,
        query_encode_batch_fn=fake_query_encode,
        cache_dir=cache_dir,
        max_token_length=512,
        pooling="cls",
        query_encoder_name="ncbi/MedCPT-Query-Encoder",
        article_encoder_name="ncbi/MedCPT-Article-Encoder",
    )
    assert calls["doc"] == len(ds.trials)

    hybrid = CorpusHybridRRFRetriever(dense_retriever=dense_2, bm25_retriever=bm25, rrf_constant=60)
    hybrid_ranked = hybrid.rank(ds.topics[0].text, top_k=6)
    assert len(hybrid_ranked) == 6
    assert hybrid_ranked[0][0] == "NCT00000001"
    # Verify top_k > 100 works cleanly without RetrievalRequest(le=100) validation failure
    hybrid_ranked_500 = hybrid.rank(ds.topics[0].text, top_k=500)
    assert len(hybrid_ranked_500) == 6

    sweep = sweep_similarity_threshold(
        retriever=dense_2,
        dev_topics=ds.topics[:1],
        qrels_by_topic=ds.qrels_by_topic(),
        min_relevance=2,
        top_k=6,
    )
    assert sweep["evaluated_split"] == "dev"
    assert sweep["applies_to"] == "dense_retrieval_only"
    assert "cosine_distance" in sweep["distance_metric"]
    assert sweep["default_threshold"] == 0.75
    assert len(sweep["curve"]) == 19
    assert 0.10 <= sweep["recommended_threshold"] <= 1.00


def test_run_evaluation_skips_medcpt_when_disabled(tmp_path: Path):
    report = run_evaluation(
        dataset_name="tiny_fixture",
        configs=["bm25", "dense_medcpt"],
        split_path=tmp_path / "split.json",
        cache_dir=tmp_path / "cache",
        enable_medcpt=False,
        run_threshold_sweep=False,
    )
    assert report["corpus_size_total"] == 6
    assert report["corpus_size_used"] == 6
    assert report["judged_trials_count"] == 6
    bm25_test = next(
        r for r in report["runs"] if r["config"] == "bm25" and r["split"] == "test"
    )
    bm25_all = next(
        r for r in report["runs"] if r["config"] == "bm25" and r["split"] == "all_topics"
    )
    assert bm25_test["topics_evaluated"] == 2
    assert bm25_all["topics_evaluated"] == 3
    assert "ci_95" in bm25_all["retrieval"]
    medcpt_run = next(r for r in report["runs"] if r["config"] == "dense_medcpt")
    assert medcpt_run["skipped"] is True


def test_run_evaluation_paired_comparison_between_two_configs(tmp_path: Path):
    report = run_evaluation(
        dataset_name="tiny_fixture",
        configs=["bm25", "dense_minilm"],
        split_path=tmp_path / "split.json",
        cache_dir=tmp_path / "cache",
        enable_medcpt=False,
        run_threshold_sweep=False,
    )
    assert len(report["paired_comparisons"]) == 1
    cmp = report["paired_comparisons"][0]
    assert cmp["config_a"] == "bm25"
    assert cmp["config_b"] == "dense_minilm"
    assert cmp["metric"] == "ndcg_at_10"
    assert cmp["num_topics"] == 2
    assert len(cmp["ci_95"]) == 2
    assert isinstance(cmp["ci_excludes_zero"], bool)
    assert 0.0 < cmp["p_value"] <= 1.0


def test_check_loader_counts_and_fails_loudly_on_malformed_files(tmp_path: Path):
    summary = inspect_dataset("tiny_fixture")
    assert summary["topics_count"] == 3
    assert summary["trials_count"] == 6
    assert summary["qrels_count"] == 10
    assert summary["judged_trials_in_corpus"] == 6
    assert summary["verdict_label_distribution"] == {"Eligible": 3, "Not Eligible": 7}

    bad_dir = tmp_path / "bad_trec"
    (bad_dir / "corpus").mkdir(parents=True)
    (bad_dir / "topics2021.xml").write_text("<topics><topic>unclosed", encoding="utf-8")
    (bad_dir / "qrels2021.txt").write_text("1 0 NCT1 2\n", encoding="utf-8")
    (bad_dir / "corpus" / "NCT1.xml").write_text(
        "<clinical_study><id_info><nct_id>NCT1</nct_id></id_info><brief_title>T</brief_title></clinical_study>",
        encoding="utf-8",
    )

    import xml.etree.ElementTree as ET

    with pytest.raises(ET.ParseError):
        inspect_dataset("trec_ct_2021", data_dir=bad_dir)

    # Fix XML, break qrels (2 columns instead of 4) -> must fail loudly
    (bad_dir / "topics2021.xml").write_text('<topics><topic number="1">Note</topic></topics>', encoding="utf-8")
    (bad_dir / "qrels2021.txt").write_text("1 NCT1\n", encoding="utf-8")
    with pytest.raises(ValueError, match="Malformed qrels"):
        inspect_dataset("trec_ct_2021", data_dir=bad_dir)


def test_embed_corpus_resumable_and_zero_doc_encoder_calls_on_cache_hit(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
):
    dataset = load_benchmark("tiny_fixture")
    cache_dir = tmp_path / "cache"
    doc_calls_embed = {"count": 0, "batches": 0}

    def _deterministic_vec(text: str) -> np.ndarray:
        lowered = text.lower()
        return np.array(
            [
                float("egfr" in lowered or "osimertinib" in lowered or "lung" in lowered),
                float("brca" in lowered or "olaparib" in lowered or "breast" in lowered),
                float("kras" in lowered or "sotorasib" in lowered),
                1.0,
            ],
            dtype=np.float32,
        )

    def flaky_doc_encoder(texts):
        doc_calls_embed["batches"] += 1
        doc_calls_embed["count"] += len(texts)
        if doc_calls_embed["batches"] == 2:
            raise RuntimeError("Simulated preemption after chunk 0")
        return np.vstack([_deterministic_vec(t) for t in texts])

    # 1. Start chunked embedding (6 trials, chunk_size=2 -> 3 chunks); fails on chunk 1.
    with pytest.raises(RuntimeError, match="Simulated preemption"):
        embed_corpus_resumable(
            trials=dataset.trials,
            model_key="ncbi-MedCPT",
            encode_batch_fn=flaky_doc_encoder,
            cache_dir=cache_dir,
            chunk_size=2,
            batch_size=2,
        )

    # Chunk 0 checkpoint and manifest must exist on disk.
    chunk_dirs = list(cache_dir.glob("chunks_ncbi-MedCPT_*"))
    assert len(chunk_dirs) == 1
    manifest = json.loads((chunk_dirs[0] / "manifest.json").read_text(encoding="utf-8"))
    assert manifest["completed_chunks"] == [0]
    assert (chunk_dirs[0] / "chunk_00000.npy").exists()

    # 2. Resume embedding; chunk 0 is loaded from disk, chunks 1 and 2 are computed.
    def healthy_doc_encoder(texts):
        return np.vstack([_deterministic_vec(t) for t in texts])

    summary = embed_corpus_resumable(
        trials=dataset.trials,
        model_key="ncbi-MedCPT",
        encode_batch_fn=healthy_doc_encoder,
        cache_dir=cache_dir,
        chunk_size=2,
        batch_size=2,
    )
    assert summary["chunks_total"] == 3
    assert summary["chunks_resumed"] == 1
    assert summary["chunks_computed"] == 2
    assert Path(summary["npy_path"]).exists()
    assert Path(summary["ids_path"]).exists()

    # 3. Run benchmark retrieval using the precomputed cache -> ZERO doc-encoder calls.
    eval_calls = {"doc": 0, "query": 0}

    def failing_doc_spy(texts):
        eval_calls["doc"] += len(texts)
        raise AssertionError("Document encoder must not be called when cache exists")

    def query_spy(texts):
        eval_calls["query"] += len(texts)
        return np.vstack([_deterministic_vec(t) for t in texts])

    monkeypatch.setattr(
        "evaluation.benchmarks.run_benchmark.make_medcpt_encoders",
        lambda: (query_spy, failing_doc_spy),
    )

    report = run_evaluation(
        dataset_name="tiny_fixture",
        configs=["dense_medcpt"],
        split_path=tmp_path / "split.json",
        cache_dir=cache_dir,
        enable_medcpt=True,
        run_threshold_sweep=False,
    )
    medcpt_run = next(r for r in report["runs"] if r["config"] == "dense_medcpt")
    assert medcpt_run.get("skipped") is not True
    assert medcpt_run["embedding_metadata"]["model_key"] == "ncbi-MedCPT"
    assert eval_calls["doc"] == 0
    assert eval_calls["query"] >= 1

    # Calling embed_corpus_resumable again is a no-op cache hit as well.
    repeat_summary = embed_corpus_resumable(
        trials=dataset.trials,
        model_key="ncbi-MedCPT",
        encode_batch_fn=failing_doc_spy,
        cache_dir=cache_dir,
        chunk_size=2,
        batch_size=2,
    )
    assert repeat_summary["already_complete"] is True
    assert eval_calls["doc"] == 0


def test_bm25_dedup_and_stopwords_variants_and_budget_threshold_sweep(tmp_path: Path):
    from evaluation.benchmarks.models import BenchmarkTrial

    trials = {
        "T_BOILER": BenchmarkTrial(
            trial_id="T_BOILER",
            title="She did her back visit for healthy control study",
            condition="Healthy",
            brief_summary="She received routine follow up while she waited.",
        ),
        "T_TARGET": BenchmarkTrial(
            trial_id="T_TARGET",
            title="Targeted Therapy for Richter Transformation in CLL",
            condition="Chronic Lymphocytic Leukemia",
            brief_summary="Patients with Richter transformation and bulky lymphadenopathy.",
        ),
    }
    base = CorpusBM25Retriever(trials)
    dedup = CorpusBM25Retriever(trials, dedup_query=True, shared_from=base)
    dedup_stop = CorpusBM25Retriever(
        trials, dedup_query=True, use_extended_stopwords=True, shared_from=base
    )

    assert dedup.index is base.index  # zero extra index memory
    assert dedup_stop._postings is base._postings

    # Repeated narrative pronouns overwhelm rare clinical term in raw BM25,
    # whereas dedup + extended stopwords suppress narrative noise and rank T_TARGET first.
    narrative_query = (
        "She presented she reported she did she continued her follow up "
        "she had richter transformation"
    )
    assert dedup_stop.process_query(narrative_query) == ["richter", "transformation"]
    # Preserve negations (not/without/denies)
    assert "not" in dedup_stop.process_query("Patient did not respond without surgery")
    assert base.rank(narrative_query, top_k=2)[0][0] == "T_BOILER"
    assert dedup_stop.rank(narrative_query, top_k=2)[0][0] == "T_TARGET"

    # Dev-only selection + uncapped sweep check on tiny_fixture
    dev_report = run_evaluation(
        dataset_name="tiny_fixture",
        configs=["bm25", "bm25_dedup", "bm25_dedup_stop", "hybrid_rrf_dedup_stop"],
        split_path=tmp_path / "split.json",
        cache_dir=tmp_path / "cache",
        enable_medcpt=False,
        run_threshold_sweep=True,
        eval_split="dev",
    )
    assert dev_report["dev_threshold_sweep"]["top_k_pool"] == 500
    assert "mean_eligible_retrieved" in dev_report["dev_threshold_sweep"]["curve"][0]
    assert dev_report["dev_threshold_sweep"]["budget_max_candidates"] == 20
    assert all(r["split"] == "dev" for r in dev_report["runs"])


def test_medcpt_candidate_reranker_caches_only_stage1_candidates(tmp_path: Path):
    dataset = load_benchmark("tiny_fixture")
    doc_calls = {"n": 0}
    q_calls = {"n": 0}

    def fake_article(texts):
        doc_calls["n"] += len(texts)
        return np.array(
            [
                [1.0, 0.0] if ("egfr" in t.lower() or "lung" in t.lower()) else [0.0, 1.0]
                for t in texts
            ],
            dtype=np.float32,
        )

    def fake_query(texts):
        q_calls["n"] += len(texts)
        return np.array([[1.0, 0.0] for _ in texts], dtype=np.float32)

    reranker = MedCPTCandidateReranker(
        trials=dataset.trials,
        cache_dir=tmp_path / "medcpt_rerank",
        query_encode_batch_fn=fake_query,
        article_encode_batch_fn=fake_article,
    )
    stage1_subset = ["NCT00000002", "NCT00000001", "NCT00000003"]
    reranked = reranker.rerank_topic(
        query_text="NSCLC EGFR mutation",
        stage1_ranked_ids=stage1_subset,
        rerank_top_n=2,
    )
    # Only the top-2 stage1 candidates should be embedded (NCT00000003 stays in tail)
    assert doc_calls["n"] == 2
    assert reranked[0][0] == "NCT00000001"
    assert reranked[2][0] == "NCT00000003"

    # Re-loading cache and reranking same candidates makes ZERO article encoder calls
    reranker_2 = MedCPTCandidateReranker(
        trials=dataset.trials,
        cache_dir=tmp_path / "medcpt_rerank",
        query_encode_batch_fn=fake_query,
        article_encode_batch_fn=fake_article,
    )
    reranker_2.rerank_topic(
        query_text="NSCLC EGFR mutation",
        stage1_ranked_ids=stage1_subset,
        rerank_top_n=2,
    )
    assert doc_calls["n"] == 2
    assert q_calls["n"] == 2


def test_make_medcpt_encoders_uses_query_max_64_and_article_max_512(monkeypatch):
    import sys
    import types
    import torch

    from evaluation.benchmarks.retrievers import make_medcpt_encoders

    seen_max_lengths: list[tuple[str, int]] = []

    class _FakeTok:
        def __init__(self, tag: str):
            self.tag = tag

        def __call__(self, texts, truncation=True, padding=True, max_length=512, return_tensors="pt"):
            seen_max_lengths.append((self.tag, max_length))
            return {"input_ids": torch.ones((len(texts), 2), dtype=torch.long)}

    class _FakeOut:
        def __init__(self, n: int):
            self.last_hidden_state = torch.ones((n, 2, 4), dtype=torch.float32)

    class _FakeModel:
        def eval(self):
            return self

        def __call__(self, **kwargs):
            return _FakeOut(kwargs["input_ids"].shape[0])

    fake_tf = types.ModuleType("transformers")
    fake_tf.AutoTokenizer = types.SimpleNamespace(from_pretrained=lambda name: _FakeTok(name))
    fake_tf.AutoModel = types.SimpleNamespace(from_pretrained=lambda name: _FakeModel())
    monkeypatch.setitem(sys.modules, "transformers", fake_tf)

    q_fn, a_fn = make_medcpt_encoders("q-model", "a-model")
    q_fn(["short query"])
    a_fn(["long trial document"])
    assert seen_max_lengths == [("q-model", 64), ("a-model", 512)]


def test_stage2_isolated_only_skips_end_to_end_and_tracks_grade1_recall(tmp_path: Path):
    from evaluation.benchmarks.llm_provider import BaseLLMProvider, LLMDiskCache

    class _StaticProvider(BaseLLMProvider):
        provider_name = "gemini"

        def _invoke_live(self, prompt, response_schema=None, temperature=0.0):
            import re

            m = re.search(r"Trial ID:\s*(NCT\d+)", prompt)
            tid = m.group(1) if m else "NCT00000001"
            payload = [
                {
                    "trial_ids_evaluated": [tid],
                    "eligibility": "Not Eligible",
                    "confidence": 0.9,
                    "reasoning": "Excluded in isolated mock.",
                }
            ]
            return json.dumps(payload), 10, 5

    provider = _StaticProvider(
        model_name="mock-gemini", cache=LLMDiskCache(tmp_path / "llm_cache")
    )
    report = run_evaluation(
        dataset_name="tiny_fixture",
        configs=["bm25"],
        split_path=tmp_path / "split.json",
        cache_dir=tmp_path / "cache",
        enable_medcpt=False,
        with_llm=True,
        llm_provider=provider,
        stage2_isolated_size=2,
        stage2_isolated_only=True,
        output_path=tmp_path / "out.json",
    )
    assert report["runs"] == []
    assert report["stage2_isolated"]["sample_size_evaluated"] == 2
    assert report["stage2_isolated"]["llm_usage"]["live_calls"] == 2



