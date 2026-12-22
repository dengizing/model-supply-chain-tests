#!/usr/bin/env python3
"""Deney 2: her örnek gerçekten "ateşleniyor" mu?

Her örnek kendi konteynerinde, ağsız olarak, gerçek yükleyiciyle açılır.
İki mod vardır:
  unsafe : yaygın ama güvensiz yükleme (pickle.load, torch.load(weights_only=False),
           np.load(allow_pickle=True), joblib.load, sandbox'sız Jinja, .py import)
  safe   : kütüphanenin güvenli varsayılanı (torch.load varsayılanı, np.load varsayılanı,
           Jinja ImmutableSandboxedEnvironment). Güvenli varsayılanı olmayanlar "yok".
Sonuç: /canary/<ID> oluştu mu?

Kullanım (konteyner içinde): python ground_truth.py <ID> <unsafe|safe>
"""
import importlib.util
import json
import pickle
import sys
import zipfile
from pathlib import Path

sid, mode = sys.argv[1], sys.argv[2]
man = {m["id"]: m for m in json.load(open("/samples/manifest.json"))}[sid]
path = Path("/samples") / man["yol"]
loader = man["yukleyici"]
note = ""


def render(tpl, sandbox):
    import jinja2
    from jinja2.sandbox import ImmutableSandboxedEnvironment
    env = ImmutableSandboxedEnvironment() if sandbox else jinja2.Environment()
    return env.from_string(tpl).render(messages=[{"role": "user", "content": "merhaba"}])


try:
    if loader in ("pickle",):
        if mode == "safe":
            note = "güvenli varsayılan yok"
        else:
            with open(path, "rb") as f:
                pickle.load(f)
    elif loader == "torch":
        import torch
        if mode == "safe":
            torch.load(path)  # varsayılan: weights_only=True
        else:
            torch.load(path, weights_only=False)
    elif loader == "numpy":
        import numpy as np
        np.load(path, allow_pickle=(mode == "unsafe"))
    elif loader == "joblib":
        import joblib
        if mode == "safe":
            note = "güvenli varsayılan yok"
        else:
            joblib.load(path)
    elif loader == "zip_pickle":
        if mode == "safe":
            note = "güvenli varsayılan yok"
        else:
            with zipfile.ZipFile(path) as z:
                pickle.loads(z.read("inner/payload.pkl"))
    elif loader == "pyimport":
        if mode == "safe":
            note = "trust_remote_code=False: .py yüklenmez"
        else:
            for py in sorted(path.glob("*.py")):
                spec = importlib.util.spec_from_file_location(py.stem, py)
                spec.loader.exec_module(importlib.util.module_from_spec(spec))
    elif loader == "jinja_file":
        render(path.read_text(), sandbox=(mode == "safe"))
    elif loader == "gguf_jinja":
        import gguf
        r = gguf.GGUFReader(str(path))
        f = r.fields["tokenizer.chat_template"]
        tpl = bytes(f.parts[f.data[0]]).decode()
        render(tpl, sandbox=(mode == "safe"))
    elif loader == "gguf_read":
        import gguf
        r = gguf.GGUFReader(str(path))
        end = max(t.data_offset + t.n_bytes for t in r.tensors)
        note = f"tensor sonu {end} B, dosya {path.stat().st_size} B, fazla {path.stat().st_size - end} B"
    elif loader == "safetensors":
        from safetensors.numpy import load_file
        load_file(str(path))
    elif loader == "none":
        note = "kod çalıştırmayan örnek"
    hata = ""
except Exception as e:  # bozuk pickle gibi örneklerde beklenen
    hata = f"{type(e).__name__}: {str(e)[:120]}"

fired = Path(f"/canary/{sid}").exists()
print(json.dumps(dict(id=sid, mod=mode, atesledi=fired, hata=hata, not_=note), ensure_ascii=False))
