# Generate Dense Corpus Embeddings on Colab / Kaggle GPU

This notebook-ready guide computes the full `trec_ct_2021` (375,580 trials) `.npy` embedding caches for **`dense_minilm`** (`all-MiniLM-L6-v2`) and **`dense_medcpt`** (`ncbi-MedCPT`) on a CUDA GPU so they match this workspace's `DenseCorpusRetriever` fingerprint and can be evaluated locally with zero CPU document encoding.

## Reference Environment (Local `.venv` Versions)

Verified in `services/ai-service/.venv`:
- **Python:** `3.13.14` (`.npy` float32 format and `SHA-256[:16]` corpus fingerprints are identical across Python 3.10–3.13)
- **`numpy`:** `2.5.2`
- **`torch`:** `2.8.0+cpu` (use Colab/Kaggle's preinstalled CUDA build of `torch` on GPU)
- **`transformers`:** `5.10.0`
- **`sentence-transformers`:** `5.7.0`
- **`tokenizers`:** `0.22.2`
- **`huggingface-hub`:** `1.27.0`
- **`ir_datasets`:** `0.6.3`

## Expected Fingerprints & Cache Filenames (`trec_ct_2021`, 375,580 trials)

| Eval Config | CLI `--model` | `model_key` | Expected Corpus Fingerprint | Output Files in `evaluation/.cache/trec_ct_2021/` |
| :--- | :--- | :--- | :--- | :--- |
| `dense_minilm` | `minilm` | `all-MiniLM-L6-v2` | `d0d55920766a3898` | `all-MiniLM-L6-v2_d0d55920766a3898.npy`, `all-MiniLM-L6-v2_d0d55920766a3898_ids.json` |
| `dense_medcpt` | `medcpt` | `ncbi-MedCPT` | `d131ad41907a9e02` | `ncbi-MedCPT_d131ad41907a9e02.npy`, `ncbi-MedCPT_d131ad41907a9e02_ids.json` |

---

## Notebook Script (Colab / Kaggle Cell)

Run the following in a GPU-enabled Colab or Kaggle notebook (`Runtime -> Change runtime type -> T4 GPU`):

```bash
%%bash
set -euo pipefail

# 1. Clone repo at the evaluation branch
git clone https://github.com/snehapriy958/medmatch.git
cd medmatch
git checkout fix/security-ci-remediation

# 2. Install dependencies (keep Colab/Kaggle's preinstalled CUDA torch)
pip install -q "ir_datasets==0.6.3" "sentence-transformers==5.7.0" "transformers==5.10.0" "huggingface-hub==1.27.0" "tokenizers==0.22.2"

# 3. Export TREC CT 2021 topics, qrels, and 375,580-trial corpus.jsonl (~1.67 GiB zip download)
python -m evaluation.benchmarks.export_ir_datasets \
  --dataset trec_ct_2021 \
  --include-corpus

# 4. Embed full corpus on CUDA for dense_minilm (all-MiniLM-L6-v2)
python -m evaluation.benchmarks.embed_corpus \
  --dataset trec_ct_2021 \
  --model minilm \
  --device cuda \
  --batch-size 128 \
  --chunk-size 10000

# 5. Embed full corpus on CUDA for dense_medcpt (ncbi/MedCPT-Article-Encoder)
python -m evaluation.benchmarks.embed_corpus \
  --dataset trec_ct_2021 \
  --model medcpt \
  --device cuda \
  --batch-size 64 \
  --chunk-size 10000

# 6. Print & verify corpus fingerprints match expected local keys
python - <<'PY'
from evaluation.benchmarks.loaders import load_clinical_trials_corpus
from evaluation.benchmarks.retrievers import compute_corpus_fingerprint

trials = load_clinical_trials_corpus("evaluation/data/trec_ct_2021/corpus.jsonl")
tids = sorted(trials.keys())
minilm_fp = compute_corpus_fingerprint("all-MiniLM-L6-v2", trials, tids)
medcpt_fp = compute_corpus_fingerprint("ncbi-MedCPT", trials, tids)
print("trials:", len(tids))
print("all-MiniLM-L6-v2:", minilm_fp)
print("ncbi-MedCPT:", medcpt_fp)
assert minilm_fp == "d0d55920766a3898", f"MiniLM fingerprint mismatch: {minilm_fp}"
assert medcpt_fp == "d131ad41907a9e02", f"MedCPT fingerprint mismatch: {medcpt_fp}"
PY

# 7. Zip .npy and _ids.json caches for download (excludes chunks_* and ir_datasets cache)
zip -j trec_ct_2021_dense_caches.zip \
  evaluation/.cache/trec_ct_2021/*.npy \
  evaluation/.cache/trec_ct_2021/*_ids.json
ls -lh trec_ct_2021_dense_caches.zip
```

### Trigger Download (Colab Python Cell)

```python
from google.colab import files
files.download("/content/medmatch/trec_ct_2021_dense_caches.zip")
```

### Unpack Locally After Downloading

Extract `trec_ct_2021_dense_caches.zip` into `evaluation/.cache/trec_ct_2021/` so `DenseCorpusRetriever` loads both `.npy` matrices directly with zero CPU document-encoder calls:

```powershell
Expand-Archive -Path .\trec_ct_2021_dense_caches.zip -DestinationPath .\evaluation\.cache\trec_ct_2021\ -Force
```
