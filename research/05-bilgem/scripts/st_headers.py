#!/usr/bin/env python3
"""BİLGEM: safetensors başlıklarını ağırlıkları indirmeden okur (HTTP Range).

Her dosya için yalnızca ilk 8 byte (başlık uzunluğu) + JSON başlık indirilir.
Kontroller:
  - başlık geçerli JSON mu, __metadata__ içinde ne var
  - tensörlerin byte aralıkları boşluksuz/çakışmasız mı ve tam olarak dosya sonuna mı varıyor
    (sonda gizli ek veri yok mu)
  - dtype dağılımı, tensör sayısı
  - index.json varsa: index'teki tensör→dosya eşlemesi başlıklarla birebir aynı mı
Kullanım: python3 st_headers.py <repo> <revision> <çıktı.json> [index.json]
Token: ~/.cache/huggingface/token (değeri hiçbir yere yazılmaz).
"""
import json
import struct
import sys
import urllib.request
from collections import Counter
from pathlib import Path

repo, rev, out = sys.argv[1], sys.argv[2], Path(sys.argv[3])
index = json.load(open(sys.argv[4])) if len(sys.argv) > 4 else None
TOKEN = (Path.home() / ".cache/huggingface/token").read_text().strip()
DT = {"F64": 8, "F32": 4, "F16": 2, "BF16": 2, "I64": 8, "I32": 4, "I16": 2, "I8": 1, "U8": 1, "BOOL": 1,
      "F8_E4M3": 1, "F8_E5M2": 1}


def api(url):
    req = urllib.request.Request(url, headers={"Authorization": f"Bearer {TOKEN}"})
    return json.load(urllib.request.urlopen(req))


def rng(fname, a, b):
    url = f"https://huggingface.co/{repo}/resolve/{rev}/{fname}"
    req = urllib.request.Request(url, headers={"Authorization": f"Bearer {TOKEN}", "Range": f"bytes={a}-{b}"})
    return urllib.request.urlopen(req).read()


info = api(f"https://huggingface.co/api/models/{repo}/revision/{rev}?blobs=true")
files = {s["rfilename"]: s for s in info["siblings"] if s["rfilename"].endswith(".safetensors")}
res = {"repo": repo, "revision": rev, "files": {}}
tensor_file = {}
for fname, s in sorted(files.items()):
    size = s["size"]
    n = struct.unpack("<Q", rng(fname, 0, 7))[0]
    hdr = json.loads(rng(fname, 8, 8 + n - 1))
    meta = hdr.pop("__metadata__", None)
    spans, dtypes, bad_size = [], Counter(), []
    for name, t in hdr.items():
        a, b = t["data_offsets"]
        spans.append((a, b, name))
        dtypes[t["dtype"]] += 1
        numel = 1
        for d in t["shape"]:
            numel *= d
        if numel * DT.get(t["dtype"], 0) != b - a:
            bad_size.append(name)
        tensor_file[name] = fname
    spans.sort()
    gaps = [(spans[i][1], spans[i + 1][0]) for i in range(len(spans) - 1) if spans[i][1] != spans[i + 1][0]]
    data_end = 8 + n + (spans[-1][1] if spans else 0)
    res["files"][fname] = {
        "size": size, "lfs_sha256": (s.get("lfs") or {}).get("sha256"), "header_bytes": n,
        "metadata": meta, "tensors": len(hdr), "dtypes": dict(dtypes),
        "first_offset_zero": bool(spans) and spans[0][0] == 0, "gaps_or_overlaps": gaps[:5],
        "shape_dtype_mismatch": bad_size[:5], "data_end": data_end, "trailing_bytes": size - data_end,
    }
    print(fname, res["files"][fname]["tensors"], dict(dtypes), "trailing", size - data_end, "meta", meta)
if index:
    wm = index["weight_map"]
    res["index_check"] = {
        "index_tensors": len(wm), "header_tensors": len(tensor_file),
        "only_in_index": sorted(set(wm) - set(tensor_file))[:10],
        "only_in_headers": sorted(set(tensor_file) - set(wm))[:10],
        "wrong_file": [k for k in wm if k in tensor_file and wm[k] != tensor_file[k]][:10],
    }
    print("index:", res["index_check"])
res["total_tensors"] = len(tensor_file)
out.write_text(json.dumps(res, indent=1, ensure_ascii=False))
