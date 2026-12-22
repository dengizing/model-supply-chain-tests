#!/usr/bin/env python3
"""Deney 4: iki GGUF'u karşılaştırır.

Kanıtlanacak: tensörlerin hepsi byte byte aynı, metadata'da sadece chat_template farklı.
sec02-lab konteynerinde çalışır: python compare_gguf.py <orijinal.gguf> <degistirilmis.gguf>
Çıktı: stdout'a JSON özet.
"""
import hashlib
import json
import sys

import gguf


def load(path):
    r = gguf.GGUFReader(path)
    tensors = {t.name: hashlib.sha256(bytes(t.data)).hexdigest() for t in r.tensors}
    meta = {}
    for k, f in r.fields.items():
        if k.startswith("GGUF."):
            continue
        val = [bytes(f.parts[i]).hex() for i in f.data]
        meta[k] = hashlib.sha256("|".join(val).encode()).hexdigest()
    return tensors, meta


ta, ma = load(sys.argv[1])
tb, mb = load(sys.argv[2])
same_t = [n for n in ta if tb.get(n) == ta[n]]
diff_t = sorted(set(ta) ^ set(tb)) + [n for n in ta if n in tb and tb[n] != ta[n]]
diff_m = sorted(k for k in set(ma) | set(mb) if ma.get(k) != mb.get(k))
weights_digest = lambda t: hashlib.sha256("".join(t[n] for n in sorted(t)).encode()).hexdigest()
print(json.dumps(dict(
    tensor_sayisi=len(ta), ayni_tensor=len(same_t), farkli_tensor=diff_t,
    metadata_anahtar_sayisi=len(ma), farkli_metadata=diff_m,
    agirlik_ozeti_orijinal=weights_digest(ta), agirlik_ozeti_degistirilmis=weights_digest(tb)), indent=1, ensure_ascii=False))
