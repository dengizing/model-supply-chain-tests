#!/usr/bin/env python3
"""Deney 3: BOM'daki hash'leri gerçek dosyalarla karşılaştırır.

Şema doğrulaması sadece biçimi kontrol eder; bu script değeri kontrol eder.
Kullanım: python3 verify_bom.py <bom.json> <model_dizini> [ek_dosya=bom_dosya_adi ...]
  ek_dosya: BOM'daki bir girdinin yerine konmuş başka bir dosya (ör. Deney 4'ün gizli şablonlu kopyası)
Şablon hash'i için GGUF metadata'sı ayrıca okunur (gguf paketi gerekir: sec02-lab konteyneri).
"""
import hashlib
import json
import sys
import time
from pathlib import Path

import gguf

bom = json.load(open(sys.argv[1]))
mdir = Path(sys.argv[2])
swaps = dict(a.split("=", 1) for a in sys.argv[3:])


def sha256(p):
    h = hashlib.sha256()
    with open(p, "rb") as f:
        while chunk := f.read(8 << 20):
            h.update(chunk)
    return h.hexdigest()


def tmpl_sha(p):
    r = gguf.GGUFReader(str(p))
    f = r.fields.get("tokenizer.chat_template")
    return hashlib.sha256(bytes(f.parts[f.data[0]])).hexdigest() if f else "yok"


rows = []
for c in bom["components"]:
    name = c["name"]
    want = c["hashes"][0]["content"]
    want_t = next(p["value"] for p in c["properties"] if p["name"] == "sec02:chat_template_sha256")
    targets = [(name, mdir / name)]
    for alt, orig in swaps.items():
        if orig == name:
            targets.append((f"{Path(alt).name} (yerine konan)", Path(alt)))
    for label, path in targets:
        t0 = time.perf_counter()
        got = sha256(path)
        got_t = tmpl_sha(path)
        rows.append(dict(dosya=label, bom_girdisi=name, dosya_hash=("UYUYOR" if got == want else "UYUSMUYOR"),
                         sablon_hash=("UYUYOR" if got_t == want_t else "UYUSMUYOR"),
                         sure_s=round(time.perf_counter() - t0, 1)))
        print(rows[-1], flush=True)
print(json.dumps(rows, ensure_ascii=False))
