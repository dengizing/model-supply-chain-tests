#!/usr/bin/env python3
"""BİLGEM ek, Deney 1: Bilge-embedding-1B klasörünü imzala, sonra bozma durumlarını dene.

Deney 1'in (deney1/tamper_matrix.py) aynı yöntemi; durumlar bu modele özgü:
özel kod dosyası (trust_remote_code), auto_map, sentence-transformers alt klasörü (1_Pooling),
ve 14 Aralık 2026'daki gerçek kod güncellemesinin geri alınması.
Anahtarlar deney1/keys (çevrimdışı, Sigstore yok). model-signing 1.1.1 (sec02/.venv).
Kullanım: python3 sign_emb.py [tekrar]
Çıktı: results/imza_matrisi.{csv,md}, results/imza_sure.md
"""
import csv
import hashlib
import os
import shutil
import subprocess
import sys
import time
from pathlib import Path

HERE = Path(__file__).resolve().parents[1]          # sec02/bilgem
SEC = HERE.parent
SRC = HERE / "models" / "emb1b"
OLD = HERE / "models" / "emb_old"                    # 2026-12-11 revizyonunun kod + config'i
WORK = HERE / "work" / "emb1b"
SIG = HERE / "work" / "emb1b.sig"
CLI = SEC / ".venv" / "bin" / "model_signing"
PRIV, PUB_OK, PUB_BAD = (SEC / "deney1" / "keys" / k for k in ("dogru.priv", "dogru.pub", "yanlis.pub"))
REPS = int(sys.argv[1]) if len(sys.argv) > 1 else 3
ST = WORK / "model.safetensors"
CODE = WORK / "modeling_llama_bidirect.py"
CFG = WORK / "config.json"
POOL = WORK / "1_Pooling" / "config.json"


def tree_hash(root):
    return {str(p.relative_to(root)): hashlib.sha256(p.read_bytes()).hexdigest()
            for p in sorted(root.rglob("*")) if p.is_file()}


def flip(path, off):
    with open(path, "r+b") as f:
        f.seek(off); b = f.read(1); f.seek(off); f.write(bytes([b[0] ^ 1]))


def run(args):
    t0 = time.perf_counter()
    r = subprocess.run([str(CLI), *args], capture_output=True, text=True)
    msg = (r.stdout + r.stderr).strip().splitlines()
    return r.returncode, time.perf_counter() - t0, (msg[-1] if msg else "")[:160]


def verify(pub=PUB_OK):
    return run(["verify", "key", str(WORK), "--signature", str(SIG), "--public_key", str(pub)])


# --- hazırlık: .cache olmadan temiz kopya, imzala, süreyi sha256sum ile karşılaştır
if not WORK.exists():
    shutil.copytree(SRC, WORK, ignore=shutil.ignore_patterns(".cache"))
size = ST.stat().st_size
sign_t = []
for _ in range(REPS):
    code, dt, last = run(["sign", "key", str(WORK), "--private_key", str(PRIV), "--signature", str(SIG)])
    assert code == 0, last
    sign_t.append(dt)
sha_t = []
for _ in range(REPS):
    t0 = time.perf_counter()
    subprocess.run(["sha256sum", *[str(p) for p in sorted(WORK.rglob("*")) if p.is_file()]],
                   capture_output=True, check=True)
    sha_t.append(time.perf_counter() - t0)

saved = {p: p.read_bytes() for p in (CODE, CFG, POOL)}


def restore():
    for p, b in saved.items():
        p.write_bytes(b)


def _code_append():
    with open(CODE, "a") as f:
        f.write("\n# zararsiz test satiri: buraya ag cagrisi eklenebilirdi\n")


def _old_code():
    shutil.copy(OLD / "modeling_llama_bidirect.py", CODE)


def _old_cfg():
    shutil.copy(OLD / "config.json", CFG)


def _auto_map_new_file():
    (WORK / "modeling_yeni.py").write_text("# zararsiz test\nfrom modeling_llama_bidirect import *\n")
    CFG.write_text(CFG.read_text().replace("modeling_llama_bidirect.LlamaModel", "modeling_yeni.LlamaModel"))


def _pool_cls():
    t = POOL.read_text()
    POOL.write_text(t.replace('"pooling_mode_cls_token": false', '"pooling_mode_cls_token": true')
                     .replace('"pooling_mode_mean_tokens": true', '"pooling_mode_mean_tokens": false'))


def _rm(*names):
    for n in names:
        p = WORK / n
        shutil.rmtree(p) if p.is_dir() else p.unlink(missing_ok=True)


CASES = [
    ("00_degisiklik_yok", "gecer", lambda: None, lambda: None, {}),
    ("01_safetensors_orta_1byte", "kalir", lambda: flip(ST, size // 2), lambda: flip(ST, size // 2), {}),
    ("02_safetensors_baslik_1byte", "kalir", lambda: flip(ST, 100), lambda: flip(ST, 100), {}),
    ("03_ozel_koda_satir_eklendi", "kalir", _code_append, restore, {}),
    ("04_ozel_kod_11aralik_surumu", "kalir", _old_code, restore, {}),
    ("05_config_11aralik_surumu", "kalir", _old_cfg, restore, {}),
    ("06_auto_map_yeni_dosyaya", "kalir", _auto_map_new_file, lambda: (restore(), _rm("modeling_yeni.py")), {}),
    ("07_pooling_mean_to_cls", "kalir", _pool_cls, restore, {}),
    ("08_fazla_py_eklendi", "kalir", lambda: (WORK / "ek_kod.py").write_text("print('test')\n"),
     lambda: _rm("ek_kod.py"), {}),
    ("09_yanlis_acik_anahtar", "kalir", lambda: None, lambda: None, {"pub": PUB_BAD}),
    ("10_.git_klasorune_dosya", "gecer?",
     lambda: ((WORK / ".git").mkdir(), (WORK / ".git" / "hook.sh").write_text("echo test\n")),
     lambda: _rm(".git"), {}),
]

before = tree_hash(WORK)
rows = []
for name, expect, apply, revert, kw in CASES:
    codes, times, last = [], [], ""
    for _ in range(REPS):
        apply()
        try:
            code, dt, last = verify(**kw)
        finally:
            revert()
        codes.append(code); times.append(dt)
    res = "GECTI" if all(c == 0 for c in codes) else ("KALDI" if all(c != 0 for c in codes) else "KARISIK")
    rows.append(dict(durum=name, beklenen=expect, sonuc=res, exit_kodlari=" ".join(map(str, codes)),
                     verify_s_ort=f"{sum(times) / len(times):.2f}", son_mesaj=last))
    print(f"{name:30s} {expect:7s} {res:7s} {codes} {sum(times) / len(times):.2f}s | {last[:90]}")
assert tree_hash(WORK) == before, "çalışma klasörü eski haline dönmedi"
print("Klasör geri alındı ve doğrulandı.")

out = HERE / "results"
with open(out / "imza_matrisi.csv", "w", newline="") as f:
    w = csv.DictWriter(f, fieldnames=list(rows[0])); w.writeheader(); w.writerows(rows)
with open(out / "imza_matrisi.md", "w") as f:
    f.write(f"# Bilge-embedding-1B imza bozma matrisi (model-signing 1.1.1, {REPS} tekrar)\n\n")
    f.write("| Durum | Beklenen | Sonuç | Exit | verify (s) |\n|---|---|---|---|---|\n")
    for r in rows:
        f.write(f"| {r['durum']} | {r['beklenen']} | {r['sonuc']} | {r['exit_kodlari']} | {r['verify_s_ort']} |\n")
gb = sum(p.stat().st_size for p in WORK.rglob("*") if p.is_file()) / 1e9
(out / "imza_sure.md").write_text(
    f"# İmza süresi ({gb:.2f} GB, {REPS} tekrar)\n\n- model_signing sign: "
    + ", ".join(f"{t:.1f}" for t in sign_t) + f" s (ort {sum(sign_t) / REPS:.1f})\n- sha256sum (tüm dosyalar): "
    + ", ".join(f"{t:.1f}" for t in sha_t) + f" s (ort {sum(sha_t) / REPS:.1f})\n")
print((out / "imza_sure.md").read_text())
