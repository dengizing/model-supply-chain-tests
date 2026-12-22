#!/usr/bin/env python3
"""BİLGEM ek, Deney 3: üç BİLGEM modeli için CycloneDX AI BOM (1.6 ve 1.7).

Girdiler (hepsi bu klasörde):
  raw/hf_api_<model>.json, raw/hf_commits_<model>.json : HF API (revizyon, LFS sha256, tarama durumu, geçmiş)
  models/<dir>/...                                      : indirilen küçük dosyalar (sha256 yerelde hesaplanır)
  results/st_headers_*.json                             : ağırlık indirilmeden okunan safetensors başlıkları
Büyük ağırlık dosyalarının hash'i: embedding için yerelde hesaplanır; 9B/27B için HF'nin LFS sha256'sı
yazılır ve "yerelde_dogrulandi=hayir" olarak işaretlenir.
Çıktı: results/bom-1.6.json, results/bom-1.7.json
"""
import copy
import hashlib
import json
import uuid
from datetime import datetime, timezone
from pathlib import Path

HERE = Path(__file__).resolve().parents[1]
MODELS = [
    # repo adı, yerel klasör, ağırlıklar yerelde mi, başlık dosyası
    ("Bilge-embedding-1B", "emb1b", True, None),
    ("Bilge-9B-base", "b9", False, "st_headers_9b.json"),
    ("Bilge-gemma3-27b-translate", "g27", False, "st_headers_27b.json"),
]
LIC = {
    "bilge-community-1.0": ("TÜBİTAK Bilge Community License 1.0 (bilge-community-1.0)", "https://bilge.gov.tr/license"),
    "gemma": ("Gemma Terms of Use + TÜBİTAK Bilge Additional Terms (Gemma-Based Models)",
              "https://ai.google.dev/gemma/terms"),
}


def sha256(p):
    h = hashlib.sha256()
    with open(p, "rb") as f:
        while c := f.read(8 << 20):
            h.update(c)
    return h.hexdigest()


def prop(k, v):
    return {"name": f"sec02:{k}", "value": str(v)}


comps, deps = [], []
for repo_name, d, local_weights, hdr in MODELS:
    repo = f"BILGEM-AI/{repo_name}"
    api = json.load(open(HERE / "raw" / f"hf_api_{repo_name}.json"))
    commits = json.load(open(HERE / "raw" / f"hf_commits_{repo_name}.json"))
    rev = api["sha"]
    card = api.get("cardData", {})
    mdir = HERE / "models" / d
    files = []
    for s in api["siblings"]:
        fn = s["rfilename"]
        lp = mdir / fn
        lfs = (s.get("lfs") or {}).get("sha256")
        if lp.exists():
            h, verified = sha256(lp), "evet"
            if lfs and lfs != h:
                raise SystemExit(f"HASH UYUSMAZ: {repo}/{fn}")
        else:
            h, verified = lfs, "hayir (HF LFS sha256, indirilmedi)"
        files.append({
            "type": "file", "bom-ref": f"file:{repo}@{rev}/{fn}", "name": fn,
            "hashes": [{"alg": "SHA-256", "content": h}],
            "properties": [prop("boyut_byte", s.get("size")), prop("yerelde_dogrulandi", verified)],
        })
    cfg = json.load(open(mdir / "config.json"))
    auto_map = cfg.get("auto_map")
    py = [f["name"] for f in files if f["name"].endswith(".py")]
    tmpl = mdir / "chat_template.jinja"
    tok = json.load(open(mdir / "tokenizer_config.json"))
    props = [
        prop("revision", rev),
        prop("gated", api.get("gated")),
        prop("hf_tarama_yapildi", api.get("securityRepoStatus", {}).get("scansDone")),
        prop("hf_tarama_sorunlu_dosya", len(api.get("securityRepoStatus", {}).get("filesWithIssues", []))),
        prop("commit_sayisi", len(commits)),
        prop("gecmis_squash", any("Super-squash" in c["title"] for c in commits)),
        prop("son_degisiklik", api.get("lastModified")),
        prop("ozel_kod_dosyalari", ",".join(py) or "yok"),
        prop("auto_map", json.dumps(auto_map) if auto_map else "yok"),
        prop("trust_remote_code_gerekli", "evet" if auto_map else "hayir"),
        prop("agirlik_formati", "safetensors (pickle yok)"),
        prop("chat_template_sha256", sha256(tmpl) if tmpl.exists() else
             (hashlib.sha256(tok["chat_template"].encode()).hexdigest() if "chat_template" in tok else "yok")),
        prop("mimari", ",".join(cfg.get("architectures", []))),
    ]
    if hdr:
        hd = json.load(open(HERE / "results" / hdr))
        props += [prop("tensor_sayisi", hd["total_tensors"]),
                  prop("baslik_kontrolu", "bosluk/cakisma/ek veri yok" if all(
                      not v["gaps_or_overlaps"] and not v["shape_dtype_mismatch"] and v["trailing_bytes"] == 0
                      for v in hd["files"].values()) else "SORUN")]
    lic_key = card.get("license_name") or card.get("license")
    lname, lurl = LIC[lic_key]
    base = card.get("base_model")
    comp = {
        "type": "machine-learning-model",
        "bom-ref": f"model:{repo}@{rev}",
        "group": "BILGEM-AI", "name": repo_name, "version": rev,
        "publisher": "TÜBİTAK BİLGEM",
        "licenses": [{"license": {"name": lname, "url": lurl}}],
        "purl": f"pkg:huggingface/{repo}@{rev}",
        "externalReferences": [
            {"type": "distribution", "url": f"https://huggingface.co/{repo}/tree/{rev}"},
            {"type": "model-card", "url": f"https://huggingface.co/{repo}/blob/{rev}/README.md"},
        ],
        "modelCard": {"modelParameters": {"task": card.get("pipeline_tag") or api.get("pipeline_tag"),
                                          "architectureFamily": cfg.get("model_type")}},
        "properties": props,
        "components": files,
    }
    if base:
        comp["pedigree"] = {"ancestors": [{
            "type": "machine-learning-model", "bom-ref": f"base:{b}#for:{repo_name}", "name": b,
            "purl": f"pkg:huggingface/{b}", "properties": [prop("revision_sabit", "hayir")]} for b in base]}
    else:
        note = {"Bilge-embedding-1B": "kartta yazili: BİLGE-1B-Base (HF'de yayinlanmamis, makine okunur base_model yok)",
                "Bilge-9B-base": "kartta yazili: sifirdan egitim"}[repo_name]
        comp["properties"].append(prop("base_model_beyani", note))
    comps.append(comp)
    deps.append({"ref": comp["bom-ref"], "dependsOn": [f["bom-ref"] for f in files]})

bom = {
    "bomFormat": "CycloneDX", "specVersion": "1.6", "serialNumber": f"urn:uuid:{uuid.uuid4()}", "version": 1,
    "metadata": {
        "timestamp": datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ"),
        "tools": {"components": [{"type": "application", "name": "sec02-bilgem-build_bom.py", "version": "1"}]},
        "component": {"type": "application", "bom-ref": "sec02:bilgem-model-seti",
                      "name": "TÜBİTAK BİLGEM HF modelleri (3)", "version": "2026-12-21"},
    },
    "components": comps,
    "dependencies": [{"ref": "sec02:bilgem-model-seti", "dependsOn": [c["bom-ref"] for c in comps]}] + deps,
}
out = HERE / "results"
json.dump(bom, open(out / "bom-1.6.json", "w"), indent=1, ensure_ascii=False)
b7 = copy.deepcopy(bom); b7["specVersion"] = "1.7"
json.dump(b7, open(out / "bom-1.7.json", "w"), indent=1, ensure_ascii=False)
print("yazildi:", len(comps), "model,", sum(len(c["components"]) for c in comps), "dosya")
