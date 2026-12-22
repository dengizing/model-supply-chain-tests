#!/usr/bin/env python3
"""Deney 3: GGUF metadata'sını okur (ağırlıkları okumaz).
sec02-lab konteynerinde: python extract_gguf_meta.py /models > raw/gguf_meta.json
"""
import hashlib, json, sys
from pathlib import Path
import gguf

KEYS_PREFIX = ("general.", "tokenizer.ggml.model", "tokenizer.ggml.pre")
out = {}
for p in sorted(Path(sys.argv[1]).glob("*.gguf")):
    r = gguf.GGUFReader(str(p))
    meta = {}
    for k, f in r.fields.items():
        if k.startswith(KEYS_PREFIX) or k.endswith(".context_length") or k.endswith(".block_count"):
            try:
                v = f.contents()
            except Exception:
                v = None
            if isinstance(v, (str, int, float, bool)) or v is None:
                meta[k] = v
            elif isinstance(v, list) and len(v) <= 16:
                meta[k] = v
    if "tokenizer.chat_template" in r.fields:
        f = r.fields["tokenizer.chat_template"]
        t = bytes(f.parts[f.data[0]])
        meta["sec02.chat_template_sha256"] = hashlib.sha256(t).hexdigest()
        meta["sec02.chat_template_len"] = len(t)
    meta["sec02.tensor_count"] = len(r.tensors)
    meta["sec02.gguf_version"] = int(r.fields["GGUF.version"].contents())
    out[p.name] = meta
print(json.dumps(out, indent=1, ensure_ascii=False))
