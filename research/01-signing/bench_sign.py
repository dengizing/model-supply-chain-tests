#!/usr/bin/env python3
"""Deney 1: imzalama süresi ve sha256sum karşılaştırması.

Tek dosyalar: 1 ısınma + N tekrar (sayfa önbelleği sıcak).
Tüm dizin (12 GGUF, ~35 GB > 32 GB RAM): 3 tekrar, önbellek kısmen soğuk.
Orijinal modeller sadece okunur; imzalar scratch/ klasörüne yazılır.
Çıktı: results/bench_sign.csv, results/bench_sign.md
"""
import csv
import statistics as st
import subprocess
import sys
import time
from pathlib import Path

HERE = Path(__file__).resolve().parent
MODELS = HERE.parents[1] / "models"  # folder with the 12 GGUF files listed in 03-ai-bom
CLI = HERE.parent / ".venv" / "bin" / "model_signing"
KEY = HERE / "keys" / "dogru.priv"
PUB = HERE / "keys" / "dogru.pub"
OUT = HERE / "work" / "bench_sigs"
OUT.mkdir(parents=True, exist_ok=True)
N = int(sys.argv[1]) if len(sys.argv) > 1 else 5

SINGLES = ["Qwen3.5-0.8B-Q4_K_M.gguf", "Qwen3.5-2B-Q4_K_M.gguf",
           "Qwen3.5-4B-Q4_K_M.gguf", "Qwen3.5-9B-Q4_K_M.gguf"]


def run(cmd):
    t0 = time.perf_counter()
    r = subprocess.run(cmd, capture_output=True, text=True)
    dt = time.perf_counter() - t0
    if r.returncode != 0:
        raise SystemExit(f"FAILED: {' '.join(map(str, cmd))}\n{r.stdout}{r.stderr}")
    return dt


def size_of(p):
    return sum(f.stat().st_size for f in p.glob("*.gguf")) if p.is_dir() else p.stat().st_size


def bench(label, target, reps, warm):
    sig = OUT / f"{label}.sig"
    tools = {
        "model_signing_sign": [str(CLI), "sign", "key", str(target), "--private_key", str(KEY), "--signature", str(sig)],
        "model_signing_verify": [str(CLI), "verify", "key", str(target), "--signature", str(sig), "--public_key", str(PUB)],
        "sha256sum": ["bash", "-c", f"sha256sum {target}/*.gguf >/dev/null" if target.is_dir() else f"sha256sum '{target}' >/dev/null"],
    }
    gb = size_of(target) / 1e9
    rows = []
    if warm:
        subprocess.run(["bash", "-c", f"cat {target if target.is_file() else str(target) + '/*.gguf'} >/dev/null"])
    for tool, cmd in tools.items():
        ts = [run(cmd) for _ in range(reps)]
        m = st.mean(ts)
        sd = st.stdev(ts) if len(ts) > 1 else 0.0
        rows.append(dict(hedef=label, boyut_gb=f"{gb:.2f}", arac=tool, tekrar=reps, ort_s=f"{m:.2f}",
                         std_s=f"{sd:.2f}", gb_per_s=f"{gb / m:.2f}"))
        print(f"{label:28s} {gb:6.2f} GB  {tool:22s} {m:7.2f} ± {sd:5.2f} s  ({gb / m:5.2f} GB/s)", flush=True)
    return rows


rows = []
for name in SINGLES:
    rows += bench(name.replace(".gguf", ""), MODELS / name, N, warm=True)
rows += bench("TUM_DIZIN_12_GGUF", MODELS, 3, warm=False)

(HERE / "results").mkdir(exist_ok=True)
with open(HERE / "results" / "bench_sign.csv", "w", newline="") as f:
    w = csv.DictWriter(f, fieldnames=list(rows[0]))
    w.writeheader()
    w.writerows(rows)
with open(HERE / "results" / "bench_sign.md", "w") as f:
    f.write("| Hedef | Boyut (GB) | Araç | Tekrar | Süre (s, ort ± std) | GB/s |\n|---|---|---|---|---|---|\n")
    for r in rows:
        f.write(f"| {r['hedef']} | {r['boyut_gb']} | {r['arac']} | {r['tekrar']} | {r['ort_s']} ± {r['std_s']} | {r['gb_per_s']} |\n")
