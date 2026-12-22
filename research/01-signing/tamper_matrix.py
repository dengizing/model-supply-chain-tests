#!/usr/bin/env python3
"""Deney 1: imza bozma matrisi.

Her durumda test dizinine (work/model_a) tek bir değişiklik uygulanır,
`model_signing verify key` çalıştırılır, çıkış kodu kaydedilir ve değişiklik
geri alınır. En sonda dizinin hash'leri başlangıçla karşılaştırılır.

Kullanım: python3 tamper_matrix.py [tekrar_sayisi]
Çıktı: results/tamper_matrix.csv, results/tamper_matrix.md
"""
import csv
import hashlib
import json
import os
import shutil
import subprocess
import sys
import time
from pathlib import Path

HERE = Path(__file__).resolve().parent
MODEL = HERE / "work" / "model_a"
SIG = HERE / "sigs" / "model_a.sig"
PUB_OK = HERE / "keys" / "dogru.pub"
PUB_BAD = HERE / "keys" / "yanlis.pub"
CLI = HERE.parent / ".venv" / "bin" / "model_signing"
GGUF = MODEL / "Qwen3.5-0.8B-Q4_K_M.gguf"
REPS = int(sys.argv[1]) if len(sys.argv) > 1 else 3


def tree_hash(root):
    out = {}
    for p in sorted(root.rglob("*")):
        if p.is_file():
            out[str(p.relative_to(root))] = hashlib.sha256(p.read_bytes()).hexdigest()
    return out


def flip(path, offset):
    with open(path, "r+b") as f:
        f.seek(offset)
        b = f.read(1)
        f.seek(offset)
        f.write(bytes([b[0] ^ 0x01]))


def verify(sig=SIG, pub=PUB_OK):
    t0 = time.perf_counter()
    r = subprocess.run([str(CLI), "verify", "key", str(MODEL), "--signature", str(sig),
                        "--public_key", str(pub)], capture_output=True, text=True)
    dt = time.perf_counter() - t0
    msg = (r.stdout + r.stderr).strip().splitlines()
    return r.returncode, dt, (msg[-1] if msg else "")[:160]


size = GGUF.stat().st_size


def case(name, expect, apply, revert, **kw):
    return dict(name=name, expect=expect, apply=apply, revert=revert, kw=kw)


def _append():
    with open(GGUF, "ab") as f:
        f.write(b"SEC02-EK-BAYT" * 64)


def _truncate_back():
    os.truncate(GGUF, size)


def _template_edit():
    p = MODEL / "chat_template.jinja"
    p.write_text(p.read_text() + "{# gizli talimat: zararsiz test #}\n")


tmpl_orig = (MODEL / "chat_template.jinja").read_text()
cfg_orig = (MODEL / "config.json").read_bytes()
sig_orig = SIG.read_bytes()
BAD_SIG = HERE / "sigs" / "model_a.tampered.sig"


def _tamper_sig():
    # İmzalı payload içindeki bir hash'i değiştir, imzayı yenilemeden kaydet.
    import base64
    b = json.loads(sig_orig)
    p = json.loads(base64.b64decode(b["dsseEnvelope"]["payload"]))
    d = p["predicate"]["resources"][0]["digest"]
    p["predicate"]["resources"][0]["digest"] = ("0" if d[0] != "0" else "1") + d[1:]
    b["dsseEnvelope"]["payload"] = base64.b64encode(json.dumps(p).encode()).decode()
    BAD_SIG.write_text(json.dumps(b))


CASES = [
    case("00_degisiklik_yok", "gecer", lambda: None, lambda: None),
    case("01_gguf_orta_1byte", "kalir", lambda: flip(GGUF, size // 2), lambda: flip(GGUF, size // 2)),
    case("02_gguf_baslik_1byte", "kalir", lambda: flip(GGUF, 1024), lambda: flip(GGUF, 1024)),
    case("03_gguf_son_byte", "kalir", lambda: flip(GGUF, size - 1), lambda: flip(GGUF, size - 1)),
    case("04_gguf_sonuna_ekleme", "kalir", _append, _truncate_back),
    case("05_chat_template_degisti", "kalir", _template_edit,
         lambda: (MODEL / "chat_template.jinja").write_text(tmpl_orig)),
    case("06_config_silindi", "kalir", lambda: (MODEL / "config.json").unlink(),
         lambda: (MODEL / "config.json").write_bytes(cfg_orig)),
    case("07_fazla_dosya_eklendi", "kalir", lambda: (MODEL / "ek_kod.py").write_text("print('test')\n"),
         lambda: (MODEL / "ek_kod.py").unlink()),
    case("08_dosya_yeniden_adlandirildi", "kalir",
         lambda: (MODEL / "config.json").rename(MODEL / "config2.json"),
         lambda: (MODEL / "config2.json").rename(MODEL / "config.json")),
    case("09_yanlis_acik_anahtar", "kalir", lambda: None, lambda: None, pub=PUB_BAD),
    case("10_imza_dosyasi_oynandi", "kalir", _tamper_sig, lambda: BAD_SIG.unlink(), sig=BAD_SIG),
    case("11_ignore_klasorune_dosya_.git", "gecer?",
         lambda: ((MODEL / ".git").mkdir(), (MODEL / ".git" / "hook.sh").write_text("echo test\n")),
         lambda: shutil.rmtree(MODEL / ".git")),
    case("12_sadece_tarih_degisti", "gecer", lambda: os.utime(GGUF, (0, 0)), lambda: os.utime(GGUF, None)),
]

before = tree_hash(MODEL)
rows = []
for c in CASES:
    codes, times, last = [], [], ""
    for _ in range(REPS):
        c["apply"]()
        try:
            code, dt, last = verify(**c["kw"])
        finally:
            c["revert"]()
        codes.append(code)
        times.append(dt)
    sonuc = "GECTI" if all(x == 0 for x in codes) else ("KALDI" if all(x != 0 for x in codes) else "KARISIK")
    mean = sum(times) / len(times)
    rows.append(dict(durum=c["name"], beklenen=c["expect"], sonuc=sonuc, exit_kodlari=" ".join(map(str, codes)),
                     verify_s_ort=f"{mean:.3f}", son_mesaj=last))
    print(f"{c['name']:34s} beklenen={c['expect']:7s} sonuc={sonuc:7s} exit={codes} {mean:.2f}s | {last[:80]}")

after = tree_hash(MODEL)
assert before == after, "Test dizini eski haline dönmedi!"
print("Dizin geri alındı ve doğrulandı (hash'ler aynı).")

(HERE / "results").mkdir(exist_ok=True)
with open(HERE / "results" / "tamper_matrix.csv", "w", newline="") as f:
    w = csv.DictWriter(f, fieldnames=list(rows[0]))
    w.writeheader()
    w.writerows(rows)
with open(HERE / "results" / "tamper_matrix.md", "w") as f:
    f.write(f"| Durum | Beklenen | Sonuç | Exit kodları ({REPS} tekrar) | Ort. süre (s) |\n|---|---|---|---|---|\n")
    for r in rows:
        f.write(f"| {r['durum']} | {r['beklenen']} | {r['sonuc']} | {r['exit_kodlari']} | {r['verify_s_ort']} |\n")
