#!/usr/bin/env python3
"""Deney 3: 12 açık GGUF modeli için CycloneDX AI BOM üretir.

Girdiler (hepsi açık veri):
  ../models.lock.tsv : repo, dosya, boyut, sha256, revision (indirirken doğrulandı)
  raw/gguf_meta.json                  : GGUF içindeki metadata (extract_gguf_meta.py)
  raw/hf_api.json                     : Hugging Face public API (cardData: lisans, base_model, gated)
Çıktı: results/bom-1.6.json, results/bom-1.7.json (içerik aynı, specVersion farklı)
"""
import copy
import csv
import json
import uuid
from datetime import datetime, timezone
from pathlib import Path

HERE = Path(__file__).resolve().parent
LOCK = HERE.parents[1] / "models.lock.tsv"
META = json.load(open(HERE / "raw" / "gguf_meta.json"))
HF = json.load(open(HERE / "raw" / "hf_api.json"))
QUANT = {"Q4_K_M", "Q3_K_M", "Q4_0", "Q6_K", "Q8_0"}

SPDX = {"apache-2.0": "Apache-2.0", "mit": "MIT"}


def prop(name, value):
    return {"name": f"sec02:{name}", "value": str(value)}


def quant_of(fname):
    return next((q for q in QUANT if q in fname), "bilinmiyor")


comps, findings = [], []
for row in csv.DictReader(open(LOCK), delimiter="\t"):
    repo, fname, rev = row["repo"], row["file"], row["revision"]
    m = META[fname]
    card = (HF.get(f"{repo}@{rev}") or {}).get("cardData") or {}
    org, rname = repo.split("/")
    lic_gguf = m.get("general.license")
    lic_card = card.get("license")
    lic = lic_card or lic_gguf
    licenses = [{"license": {"id": SPDX[lic]}}] if lic in SPDX else [{"license": {"name": str(lic)}}]
    link = m.get("general.license.link")
    if link:
        licenses[0]["license"]["url"] = link

    issues = []
    card_base = card.get("base_model")
    card_base = card_base[0] if isinstance(card_base, list) else card_base
    gguf_base = (m.get("general.base_model.0.repo_url") or "").replace("https://huggingface.co/", "") or None
    if not gguf_base:
        issues.append("GGUF metadata'sında base model (köken) bilgisi yok")
    if gguf_base and card_base and gguf_base != card_base:
        issues.append(f"Köken çelişkisi: GGUF '{gguf_base}' diyor, model kartı '{card_base}' diyor")
    if lic_gguf and lic_card and lic_gguf != lic_card:
        issues.append(f"Lisans çelişkisi: GGUF '{lic_gguf}', kart '{lic_card}'")
    if link and lic_gguf == "apache-2.0" and "apache" not in link.lower() and "LICENSE" not in link:
        issues.append(f"Lisans adı apache-2.0 ama lisans linki başka bir sayfaya gidiyor: {link}")
    if not m.get("general.quantized_by") and "unsloth" not in repo.lower():
        issues.append("quantized_by (kimin dönüştürdüğü) bilgisi yok")
    issues.append("Köken modelinin revision'ı (commit) hiçbir yerde sabitlenmemiş")
    for i in issues:
        findings.append((fname, i))

    base = card_base or gguf_base
    ancestors = []
    if base:
        b_org, b_name = base.split("/")
        ancestors.append({
            "type": "machine-learning-model",
            "bom-ref": f"base:{base}#for:{fname}",
            "group": b_org, "name": b_name,
            "purl": f"pkg:huggingface/{b_org}/{b_name}",
            "externalReferences": [{"type": "website", "url": f"https://huggingface.co/{base}"}],
            "properties": [prop("revision_sabit", "hayir")],
        })

    comps.append({
        "type": "machine-learning-model",
        "bom-ref": f"gguf:{repo}@{rev}/{fname}",
        "group": org,
        "name": fname,
        "version": rev,
        "publisher": m.get("general.quantized_by") or org,
        "hashes": [{"alg": "SHA-256", "content": row["sha256"]}],
        "licenses": licenses,
        "purl": f"pkg:huggingface/{org}/{rname}@{rev}",
        "externalReferences": [
            {"type": "distribution", "url": f"https://huggingface.co/{repo}/resolve/{rev}/{fname}",
             "hashes": [{"alg": "SHA-256", "content": row["sha256"]}]},
            {"type": "model-card", "url": f"https://huggingface.co/{repo}/blob/{rev}/README.md"},
        ],
        "modelCard": {"modelParameters": {
            "task": "text-generation",
            "architectureFamily": m.get("general.architecture", "bilinmiyor"),
            "modelArchitecture": f"{m.get('general.architecture')} {m.get('general.size_label', '')} GGUF {quant_of(fname)}",
        }},
        "pedigree": {"ancestors": ancestors},
        "properties": [
            prop("boyut_byte", row["size_bytes"]),
            prop("format", f"GGUF v{m.get('sec02.gguf_version')}"),
            prop("quantization", quant_of(fname)),
            prop("gguf_file_type", m.get("general.file_type")),
            prop("tensor_sayisi", m.get("sec02.tensor_count")),
            prop("chat_template_sha256", m.get("sec02.chat_template_sha256", "yok")),
            prop("quantized_by", m.get("general.quantized_by", "belirtilmemis")),
            prop("gguf_base_model_beyani", gguf_base or "yok"),
            prop("kart_base_model_beyani", card_base or "yok"),
            prop("hf_gated", (HF.get(f"{repo}@{rev}") or {}).get("gated")),
        ] + [prop("koken_sorunu", i) for i in issues],
    })

bom = {
    "bomFormat": "CycloneDX",
    "specVersion": "1.6",
    "serialNumber": f"urn:uuid:{uuid.uuid5(uuid.NAMESPACE_URL, 'cpu-model-set/2026-12-10')}",
    "version": 1,
    "metadata": {
        "timestamp": datetime.now(timezone.utc).replace(microsecond=0).isoformat().replace("+00:00", "Z"),
        "tools": {"components": [{"type": "application", "name": "sec02-build_bom.py", "version": "1"}]},
        "component": {"type": "application", "bom-ref": "cpu-model-set",
                      "name": "CPU model seti (12 GGUF)", "version": "2026-12-10"},
    },
    "components": comps,
    "dependencies": [{"ref": "cpu-model-set", "dependsOn": [c["bom-ref"] for c in comps]}],
}
out = HERE / "results"
json.dump(bom, open(out / "bom-1.6.json", "w"), indent=1, ensure_ascii=False)
b17 = copy.deepcopy(bom)
b17["specVersion"] = "1.7"
json.dump(b17, open(out / "bom-1.7.json", "w"), indent=1, ensure_ascii=False)
with open(out / "koken_bulgulari.md", "w") as f:
    f.write("| Dosya | Bulgu |\n|---|---|\n")
    for fn, i in findings:
        if "revision'ı" not in i:
            f.write(f"| {fn} | {i} |\n")
    f.write("| (12 dosyanın hepsi) | Köken modelinin revision'ı (commit) hiçbir yerde sabitlenmemiş |\n")
print(f"{len(comps)} bileşen yazıldı; {len(findings)} köken notu")
