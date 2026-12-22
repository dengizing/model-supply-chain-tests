#!/usr/bin/env python3
"""Deney 3: BOM'u resmi CycloneDX JSON şemasına göre doğrular + negatif testler.
Kullanım: ../.venv/bin/python validate_bom.py  -> results/validation.md
"""
import copy, json
from pathlib import Path
from cyclonedx.schema import SchemaVersion
from cyclonedx.validation.json import JsonStrictValidator

HERE = Path(__file__).resolve().parent
V = {"1.6": JsonStrictValidator(SchemaVersion.V1_6), "1.7": JsonStrictValidator(SchemaVersion.V1_7)}


def check(ver, bom):
    err = V[ver].validate_str(json.dumps(bom))
    return ("GECERLI", "") if err is None else ("GECERSIZ", str(getattr(err, "data", err)).splitlines()[0][:150])


base = {v: json.load(open(HERE / "results" / f"bom-{v}.json")) for v in V}


def mutate(b, fn):
    b = copy.deepcopy(b)
    fn(b)
    return b


NEG = [
    ("bomFormat alanı silindi", lambda b: b.pop("bomFormat")),
    ("hash uzunluğu bozuk (63 karakter)", lambda b: b["components"][0]["hashes"][0].__setitem__("content", b["components"][0]["hashes"][0]["content"][:-1])),
    ("geçersiz bileşen tipi 'ml-model'", lambda b: b["components"][0].__setitem__("type", "ml-model")),
    ("geçersiz SPDX lisans kimliği 'Apache2'", lambda b: b["components"][0]["licenses"][0]["license"].__setitem__("id", "Apache2")),
    ("hash formatı doğru ama DEĞERİ yanlış", lambda b: b["components"][0]["hashes"][0].__setitem__("content", "0" * 64)),
]
rows = []
for v in V:
    rows.append((v, "Üretilen BOM (değişiklik yok)", *check(v, base[v])))
    for name, fn in NEG:
        rows.append((v, name, *check(v, mutate(base[v], fn))))
with open(HERE / "results" / "validation.md", "w") as f:
    f.write("| Şema | Test | Sonuç | Hata (ilk satır) |\n|---|---|---|---|\n")
    for r in rows:
        f.write("| " + " | ".join(r) + " |\n")
for r in rows:
    print(r)
