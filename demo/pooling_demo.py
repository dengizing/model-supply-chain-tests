#!/usr/bin/env python3
"""Change one small config file of an embedding model, keep the weights identical, and watch search quality drop.
Then let a lock file catch the change.

    pip install -e ".[demo]"
    python demo/pooling_demo.py                       # all-MiniLM-L6-v2 on English, ~90 MB, about a minute on CPU
    python demo/pooling_demo.py --lang tr --model BILGEM-AI/Bilge-embedding-1B \
        --revision fe80faa4a8fbf0844916e9e6933da7984f9ec229 --trust-remote-code
                                                      # the Turkish setup from the article, ~2.5 GB, slow on CPU

Steps:
  1. download the model at a pinned revision and copy it to a work folder
  2. `mscheck lock` the folder (sha256 of every file)
  3. measure retrieval quality on XQuAD (240 passages, 150 questions by default)
  4. edit 1_Pooling/config.json: mean pooling -> CLS pooling (two values in one small JSON file)
  5. measure again: same weights, lower quality, no error
  6. `mscheck verify` against the lock file: the edited file is reported
"""
import argparse
import json
import math
import os
import random
import shutil
import sys
import time
from pathlib import Path

DATASET, DATASET_REV = "mteb/XQuADRetrieval", "194842d6a49baddf6cd3f4d5130ab3c7756268d2"
DEFAULT_MODEL, DEFAULT_REV = "sentence-transformers/all-MiniLM-L6-v2", "1110a243fdf4706b3f48f1d95db1a4f5529b4d41"


def load_xquad(lang, n_queries, seed=42):
    import pyarrow.parquet as pq
    from huggingface_hub import hf_hub_download

    def table(name):
        p = hf_hub_download(DATASET, f"{lang}-{name}/validation-00000-of-00001.parquet", repo_type="dataset", revision=DATASET_REV)
        return pq.read_table(p).to_pylist()

    docs = {str(x["id"]): ((x.get("title") or "") + " " + x["text"]).strip() for x in table("corpus")}
    queries = {str(x["id"]): x["text"] for x in table("queries")}
    rel = {}
    for x in table("qrels"):
        if x.get("score", 1) > 0:
            rel.setdefault(str(x["query-id"]), set()).add(str(x["corpus-id"]))
    qids = sorted(q for q in queries if q in rel)
    random.Random(seed).shuffle(qids)
    return docs, {q: queries[q] for q in qids[:n_queries]}, rel


def evaluate(model_dir, docs, queries, rel, trust_remote_code):
    import torch
    from sentence_transformers import SentenceTransformer

    model = SentenceTransformer(str(model_dir), device="cpu", trust_remote_code=trust_remote_code,
                                model_kwargs={"dtype": torch.float32})
    dids = sorted(docs)
    qp = "query" if "query" in (model.prompts or {}) else None
    dp = "document" if "document" in (model.prompts or {}) else None
    D = model.encode([docs[d] for d in dids], prompt_name=dp, batch_size=16, normalize_embeddings=True, convert_to_tensor=True)
    qids = list(queries)
    Q = model.encode([queries[q] for q in qids], prompt_name=qp, batch_size=16, normalize_embeddings=True, convert_to_tensor=True)
    scores = Q @ D.T
    ndcg = top1 = 0.0
    for i, q in enumerate(qids):
        ranked = [dids[j] for j in scores[i].topk(10).indices.tolist()]
        gold = rel[q]
        dcg = sum(1 / math.log2(r + 2) for r, d in enumerate(ranked) if d in gold)
        idcg = sum(1 / math.log2(r + 2) for r in range(min(len(gold), 10)))
        ndcg += dcg / idcg
        top1 += ranked[0] in gold
    return ndcg / len(qids), top1 / len(qids)


def flip_pooling(cfg_path):
    cfg = json.loads(cfg_path.read_text())
    before = {k: v for k, v in cfg.items() if k.startswith("pooling_mode_") and v is True}
    for k in list(cfg):
        if k.startswith("pooling_mode_"):
            cfg[k] = False
    cfg["pooling_mode_cls_token"] = True
    cfg_path.write_text(json.dumps(cfg, indent=2) + "\n")
    return before


def mscheck(*args):
    from mscheck.cli import main
    print(f"$ mscheck {' '.join(map(str, args))}", flush=True)
    return main([str(a) for a in args])


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--model", default=DEFAULT_MODEL)
    ap.add_argument("--revision", default=None, help="commit hash (default: pinned for the default model)")
    ap.add_argument("--lang", default="en", help="XQuAD language: en, tr, de, es, ar, ... (default en; the article used tr)")
    ap.add_argument("--queries", type=int, default=150)
    ap.add_argument("--threads", type=int, default=4)
    ap.add_argument("--trust-remote-code", action="store_true", help="needed for models that ship their own code")
    ap.add_argument("--workdir", default="demo_work")
    a = ap.parse_args()

    import torch
    from huggingface_hub import snapshot_download

    torch.set_num_threads(a.threads)
    rev = a.revision or (DEFAULT_REV if a.model == DEFAULT_MODEL else None)
    if rev is None:
        print("note: no --revision given; using the current main branch. Pin a commit hash for real use.")
    work = Path(a.workdir).resolve()
    model_dir = work / "model"

    print(f"[1/6] download {a.model} @ {rev or 'main'}")
    src = snapshot_download(a.model, revision=rev, allow_patterns=["*.json", "*.txt", "*.py", "*.model", "*.safetensors", "1_Pooling/*"])
    shutil.rmtree(model_dir, ignore_errors=True)
    shutil.copytree(src, model_dir, ignore=shutil.ignore_patterns("onnx", "openvino", "*.onnx"))
    pool_cfg = model_dir / "1_Pooling" / "config.json"
    if not pool_cfg.exists():
        sys.exit("this demo needs a sentence-transformers model with a 1_Pooling/config.json")

    print("\n[2/6] lock the folder")
    lock = work / "mscheck.lock.json"
    mscheck("lock", model_dir, "-o", lock)

    print(f"\n[3/6] measure retrieval quality (XQuAD-{a.lang})")
    docs, queries, rel = load_xquad(a.lang, a.queries)
    print(f"      {len(docs)} passages, {len(queries)} questions")
    t = time.time()
    base = evaluate(model_dir, docs, queries, rel, a.trust_remote_code)
    print(f"      original: nDCG@10 {base[0]:.3f}, top-1 correct {base[1]:.0%}  ({time.time() - t:.0f} s)")

    print(f"\n[4/6] edit {pool_cfg.relative_to(model_dir)} ({pool_cfg.stat().st_size} bytes)")
    before = flip_pooling(pool_cfg)
    print(f"      {', '.join(before)}: true -> false;  pooling_mode_cls_token: false -> true")
    print(f"      weights untouched; file is now {pool_cfg.stat().st_size} bytes")

    print("\n[5/6] measure again")
    tampered = evaluate(model_dir, docs, queries, rel, a.trust_remote_code)
    print(f"      edited:   nDCG@10 {tampered[0]:.3f}, top-1 correct {tampered[1]:.0%}  (no error, no warning)")

    print("\n[6/6] verify against the lock file")
    code = mscheck("verify", model_dir, "--lock", lock)

    print("\nResult")
    print(f"  nDCG@10        {base[0]:.3f} -> {tampered[0]:.3f}  ({(tampered[0] - base[0]) * 100:+.1f} points)")
    print(f"  top-1 correct  {base[1]:.0%} -> {tampered[1]:.0%}")
    print(f"  mscheck verify exit code {code} ({'change detected' if code == 1 else 'no change found'})")
    out = work / "result.json"
    out.write_text(json.dumps(dict(model=a.model, revision=rev, lang=a.lang, queries=len(queries), passages=len(docs),
                                   original=dict(ndcg10=base[0], top1=base[1]),
                                   edited=dict(ndcg10=tampered[0], top1=tampered[1]), verify_exit=code), indent=2))
    print(f"  saved {out}")


if __name__ == "__main__":
    os.environ.setdefault("TOKENIZERS_PARALLELISM", "false")
    main()
