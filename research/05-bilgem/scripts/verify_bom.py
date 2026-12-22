#!/usr/bin/env python3
"""BİLGEM: BOM'daki dosya hash'lerini diskteki dosyalarla karşılaştırır.

Kullanım: python3 verify_bom.py <bom.json> <model_adi>=<klasor> [...]
Diskte olmayan dosyalar (indirilmemiş ağırlıklar) "yok" olarak sayılır, hata sayılmaz.
Klasörde olup BOM'da olmayan dosyalar "fazla" olarak raporlanır (.cache hariç).
Çıkış kodu: uyuşmazlık veya fazla dosya varsa 1.
"""
import hashlib
import json
import sys
from pathlib import Path

bom = json.load(open(sys.argv[1]))
dirs = dict(a.split("=", 1) for a in sys.argv[2:])


def sha256(p):
    h = hashlib.sha256()
    with open(p, "rb") as f:
        while c := f.read(8 << 20):
            h.update(c)
    return h.hexdigest()


bad = 0
for comp in bom["components"]:
    if comp["name"] not in dirs:
        continue
    root = Path(dirs[comp["name"]])
    ok = miss = 0
    listed = set()
    for f in comp["components"]:
        listed.add(f["name"])
        p = root / f["name"]
        if not p.exists():
            miss += 1
            continue
        if sha256(p) == f["hashes"][0]["content"]:
            ok += 1
        else:
            bad += 1
            print(f"  UYUSMAZ  {comp['name']}/{f['name']}")
    extra = [str(p.relative_to(root)) for p in root.rglob("*")
             if p.is_file() and ".cache" not in p.parts and str(p.relative_to(root)) not in listed]
    for e in extra:
        bad += 1
        print(f"  FAZLA    {comp['name']}/{e}")
    print(f"{comp['name']}: eslesen {ok}, diskte yok {miss}, fazla {len(extra)}")
print("SONUC:", "TEMIZ" if bad == 0 else f"{bad} SORUN")
sys.exit(1 if bad else 0)
