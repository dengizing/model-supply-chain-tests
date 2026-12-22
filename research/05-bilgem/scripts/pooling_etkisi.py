#!/usr/bin/env python3
"""BİLGEM: ağırlıklara dokunmadan, sadece küçük ayar dosyaları değişince arama kalitesi ne olur?

Bilge-embedding-1B (revizyon fe80faa, CPU, float32; bf16 CPU'da çok yavaştı), XQuAD-tr retrieval (mteb/XQuADRetrieval@194842d6a49b, tr):
240 belge, seed 42 ile 150 sorgu (CPU paylaşımlı, süre için). Varyantlar (her biri tek bir JSON alanı değişikliğine karşılık gelir):
  orijinal         : 1_Pooling mean + sorgu yönergesi (config_sentence_transformers.json)
  pooling_cls      : 1_Pooling/config.json'da mean -> cls (297 byte'lık dosyada 2 değer)
  pooling_last     : mean -> lasttoken
  yonerge_yok      : config_sentence_transformers.json'da "query" prompt'u boş
  yonerge_degisti  : sorgu yönergesi başka bir görevin yönergesiyle değişmiş (clustering)
Token embedding'leri bir kez hesaplanır (20'lik parçalar, work/pool_cache'e ara kayıt); pooling, sentence-transformers'ın kendi Pooling modülüyle uygulanır.
Metrikler: nDCG@10, Recall@1. Ek: orijinal ile varyant arasındaki ortalama kosinüs (aynı metin).
Kullanım: python sec02/bilgem/scripts/pooling_etkisi.py  -> results/pooling_etkisi.{json,md}
"""
import json
import math
import random
import time
from pathlib import Path

import torch
from datasets import load_dataset
from sentence_transformers import SentenceTransformer
from sentence_transformers.models import Pooling

HERE = Path(__file__).resolve().parents[1]
MODEL = HERE / "models" / "emb1b"
REV = "194842d6a49b"
torch.manual_seed(0)
import os
torch.set_num_threads(int(os.environ.get("POOL_THREADS", "4")))  # 8 çekirdekte PC aşırı ısınıp kapandı (2026-12-22)

# mteb retrieval setleri: corpus / queries / qrels ayrı config'lerde olabilir; ikisini de dene.
def load(name):
    for cfg in (f"tr-{name}", name):
        try:
            d = load_dataset("mteb/XQuADRetrieval", cfg, revision=REV); print("config:", cfg); return d
        except Exception:
            pass
    raise SystemExit(f"yuklenemedi: {name}")


c, q, r = load("corpus"), load("queries"), load("qrels")
print({k: list(v.keys()) for k, v in (("corpus", c), ("queries", q), ("qrels", r))})
cs = next(iter(c.values())); qs = next(iter(q.values())); rs = next(iter(r.values()))
print(cs, qs, rs)
docs = {x["id"]: ((x.get("title") or "") + " " + x["text"]).strip() for x in cs}
queries = {x["id"]: x["text"] for x in qs}
rel = {}
for x in rs:
    if x.get("score", 1) > 0:
        rel.setdefault(str(x["query-id"]), set()).add(str(x["corpus-id"]))
qids = sorted(k for k in queries if k in rel)
random.Random(42).shuffle(qids)
qids = qids[:150]
dids = sorted(docs)
print(f"{len(dids)} belge, {len(qids)} sorgu"); print("ornek:", queries[qids[0]][:80], "|", docs[dids[0]][:80])

model = SentenceTransformer(str(MODEL), trust_remote_code=True, device="cpu",
                            model_kwargs={"dtype": torch.float32})
model.max_seq_length = 512
prompts = model.prompts
P_ORIG, P_CLUS = prompts["query"], prompts["clustering"]


CACHE = HERE / "work" / "pool_cache"
CACHE.mkdir(parents=True, exist_ok=True)
MODES = ("mean", "cls", "lasttoken")


def pool(feats, mode):
    p = Pooling(2048, pooling_mode=mode)
    vecs = []
    for f in feats:
        fe = {"token_embeddings": f["token_embeddings"].unsqueeze(0).float(),
              "attention_mask": f["attention_mask"].unsqueeze(0)}
        v = p(fe)["sentence_embedding"][0]
        vecs.append(torch.nn.functional.normalize(v, dim=0))
    return torch.stack(vecs)


def pooled(texts, prompt, tag, chunk=20):
    """Metinleri 20'lik parçalarla kodlar, 3 pooling'i hemen uygular ve parçayı diske yazar.
    PC kapanırsa yeniden çalıştırınca biten parçalar atlanır."""
    parts = {m: [] for m in MODES}
    t0 = time.time()
    for i in range(0, len(texts), chunk):
        fp = CACHE / f"{tag}_{i:04d}.pt"
        if fp.exists():
            got = torch.load(fp)
        else:
            feats = model.encode(texts[i:i + chunk], prompt=prompt, output_value=None, batch_size=4,
                                 convert_to_tensor=False, show_progress_bar=False)
            got = {m: pool(feats, m) for m in MODES}
            torch.save(got, fp)
        for m in MODES:
            parts[m].append(got[m])
        print(f"  {tag}: {min(i + chunk, len(texts))}/{len(texts)} ({time.time() - t0:.0f}s)", flush=True)
    return {m: torch.cat(parts[m]) for m in MODES}


print("belgeler..."); D = pooled([docs[d] for d in dids], prompts.get("document", " "), "doc")
print("sorgular (orijinal yönerge)..."); Q0 = pooled([queries[i] for i in qids], P_ORIG, "q_orig")
print("sorgular (yönerge yok)..."); Q1 = pooled([queries[i] for i in qids], "", "q_none")
print("sorgular (clustering yönergesi)..."); Q2 = pooled([queries[i] for i in qids], P_CLUS, "q_clus")


def metrics(qv, dv):
    s = qv @ dv.T
    nd, r1 = [], []
    for i, qid in enumerate(qids):
        order = torch.argsort(s[i], descending=True)[:10].tolist()
        gold = rel[qid]
        dcg = sum(1 / math.log2(k + 2) for k, j in enumerate(order) if dids[j] in gold)
        idcg = sum(1 / math.log2(k + 2) for k in range(min(len(gold), 10)))
        nd.append(dcg / idcg)
        r1.append(1.0 if dids[order[0]] in gold else 0.0)
    return sum(nd) / len(nd), sum(r1) / len(r1)


Dm = D["mean"]
base_q = Q0["mean"]
variants = {
    "orijinal": (base_q, Dm),
    "pooling_cls": (Q0["cls"], D["cls"]),
    "pooling_last": (Q0["lasttoken"], D["lasttoken"]),
    "yonerge_yok": (Q1["mean"], Dm),
    "yonerge_degisti": (Q2["mean"], Dm),
}
res = {}
for name, (qv, dv) in variants.items():
    nd, r1 = metrics(qv, dv)
    cos = float((qv * base_q).sum(1).mean())
    res[name] = {"ndcg@10": round(nd, 4), "recall@1": round(r1, 4), "ort_kosinus_orijinale": round(cos, 4)}
    print(name, res[name])
out = HERE / "results"
json.dump({"model_revision": "fe80faa4a8fbf0844916e9e6933da7984f9ec229", "veri": f"mteb/XQuADRetrieval tr @{REV}",
           "belge": len(dids), "sorgu": len(qids), "sonuc": res}, open(out / "pooling_etkisi.json", "w"), indent=1)
with open(out / "pooling_etkisi.md", "w") as f:
    f.write(f"# Ağırlık aynı, ayar dosyası farklı: Bilge-embedding-1B (XQuAD-tr, {len(dids)} belge, {len(qids)} sorgu)\n\n")
    f.write("| Varyant | nDCG@10 | Recall@1 | Orijinale ort. kosinüs (sorgu) |\n|---|---|---|---|\n")
    for k, v in res.items():
        f.write(f"| {k} | {v['ndcg@10']:.3f} | {v['recall@1']:.3f} | {v['ort_kosinus_orijinale']:.3f} |\n")
