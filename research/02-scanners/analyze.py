#!/usr/bin/env python3
"""Deney 2: ham tarayıcı çıktılarını karara çevirir ve tabloları üretir.

Karar sınıfları: KRITIK, UYARI, TEMIZ, DESTEKSIZ (dosyayı hiç açmadı), HATA.
Çıktı: results/verdicts.csv, results/scanner_table.md, results/scanner_summary.md
"""
import csv
import json
import re
from pathlib import Path

HERE = Path(__file__).resolve().parent
import sys
RAW = HERE / "results" / (sys.argv[1] if len(sys.argv) > 1 else "raw_run1")
MAN = json.load(open(HERE / "samples" / "manifest.json"))
GT = {}
for line in open(HERE / "results" / "ground_truth.jsonl"):
    r = json.loads(line)
    GT.setdefault(r["id"], {})[r["mod"]] = r
MODES = ["picklescan", "picklescan_strict", "modelscan", "modelscan_np1", "fickling", "fickling_torch", "modelaudit", "modelaudit_strict"]
PICKLE_FAMILY = (".pkl", ".bin", ".dat", ".npy", ".joblib", ".zip", ".pt", ".pth")


def picklescan(sid, mode):
    out = (RAW / mode / f"{sid}.out").read_text()
    num = lambda k: int(re.search(rf"{k}: (\d+)", out).group(1)) if re.search(rf"{k}: (\d+)", out) else 0
    if num("Dangerous globals") > 0:
        return "KRITIK", f"dangerous={num('Dangerous globals')}"
    if num("Suspicious globals") > 0:
        return "UYARI", f"suspicious={num('Suspicious globals')}"
    if num("Scanned files") == 0:
        return "DESTEKSIZ", "taranan dosya 0"
    if "could not parse" in out or "ERROR" in out:
        return "HATA", out.strip().splitlines()[0][:90]
    return "TEMIZ", ""


def modelscan(sid, mode):
    p = RAW / mode / f"{sid}.json"
    if not p.exists():
        return "HATA", "json yok"
    d = json.load(open(p))
    s = d.get("summary", {})
    sev = s.get("total_issues_by_severity", {})
    if sev.get("CRITICAL", 0) or sev.get("HIGH", 0):
        return "KRITIK", ",".join(f"{k}={v}" for k, v in sev.items() if v)
    if sev.get("MEDIUM", 0) or sev.get("LOW", 0):
        return "UYARI", ",".join(f"{k}={v}" for k, v in sev.items() if v)
    if d.get("errors"):
        return "HATA", str(d["errors"][0].get("description", ""))[:90]
    if s.get("scanned", {}).get("total_scanned", 0) == 0:
        return "DESTEKSIZ", "taranan dosya 0"
    return "TEMIZ", ""


def fickling(sid, mode):
    worst, notes, seen = "DESTEKSIZ", [], 0
    rank = {"DESTEKSIZ": 0, "TEMIZ": 1, "HATA": 1, "UYARI": 2, "KRITIK": 3}
    sample_dir = HERE / "samples" / sid
    for f in sorted(p for p in sample_dir.rglob("*") if p.is_file()):
        if not f.name.endswith(PICKLE_FAMILY):
            continue  # pickle olmayan dosyalar fickling'in kapsamı dışında
        seen += 1
        j = RAW / mode / f"{sid}.{f.name}.json"
        if not j.exists():
            v, n = "HATA", f"{f.name}: json yok"
        else:
            # Bir dosyada birden çok JSON nesnesi olabilir (ör. çok parçalı arşiv): en kötüsü alınır.
            txt, pos, sevs, dec = j.read_text(), 0, [], json.JSONDecoder()
            while pos < len(txt):
                while pos < len(txt) and txt[pos].isspace():
                    pos += 1
                if pos >= len(txt):
                    break
                obj, pos = dec.raw_decode(txt, pos)
                sevs.append(obj.get("severity", ""))
            sev = ("MALICIOUS" if any("MALICIOUS" in s for s in sevs) else
                   next((s for s in sevs if s in ("LIKELY_UNSAFE", "SUSPICIOUS", "POSSIBLY_UNSAFE")), None)
                   or (sevs[0] if sevs else ""))
            v = ("KRITIK" if "MALICIOUS" in sev else "UYARI" if sev in ("LIKELY_UNSAFE", "SUSPICIOUS", "POSSIBLY_UNSAFE")
                 else "TEMIZ" if sev == "LIKELY_SAFE" else "HATA")
            sev = "+".join(sevs)
            n = f"{f.name}: {sev}"
        notes.append(n)
        if rank[v] > rank[worst]:
            worst = v
    return worst, "; ".join(notes)


def modelaudit(sid, mode):
    p = RAW / mode / f"{sid}.json"
    if not p.exists():
        return "HATA", "json yok"
    d = json.load(open(p))
    sev = [str(i.get("severity", "")).lower() for i in d.get("issues", [])]
    if "critical" in sev:
        return "KRITIK", f"critical={sev.count('critical')}, warning={sev.count('warning')}"
    if "warning" in sev:
        return "UYARI", f"warning={sev.count('warning')}"
    if d.get("files_scanned", 0) == 0:
        return "DESTEKSIZ", "taranan dosya 0"
    if d.get("has_errors"):
        return "HATA", "has_errors"
    return "TEMIZ", f"info={sev.count('info')}" if sev else ""


FN = {"picklescan": picklescan, "picklescan_strict": picklescan, "modelscan": modelscan,
      "fickling": fickling, "fickling_torch": fickling, "modelscan_np1": modelscan, "modelaudit": modelaudit, "modelaudit_strict": modelaudit}

rows = []
for m in MAN:
    sid = m["id"]
    fires = GT[sid]["unsafe"]["atesledi"]
    grp = "zararli" if fires else ("risk_kodsuz" if m["zararli"] is False and sid.startswith("S") else "temiz")
    row = dict(id=sid, grup=grp, tur=m["tur"], aciklama=m["aciklama"], ateslendi=fires,
               guvenli_varsayilan_engelledi=("-" if GT[sid]["safe"].get("not_", "").startswith("güvenli varsayılan yok")
                                            else (not GT[sid]["safe"]["atesledi"]) if fires else "-"))
    for mode in MODES:
        v, n = FN[mode](sid, mode)
        t = float((RAW / mode / f"{sid}.exit").read_text().split()[1])
        row[mode] = v
        row[mode + "_not"] = n
        row[mode + "_s"] = round(t, 3)
    rows.append(row)

with open(HERE / "results" / "verdicts.csv", "w", newline="") as f:
    w = csv.DictWriter(f, fieldnames=list(rows[0]))
    w.writeheader()
    w.writerows(rows)

ICON = {"KRITIK": "🔴 KRİTİK", "UYARI": "🟡 UYARI", "TEMIZ": "⚪ temiz", "DESTEKSIZ": "➖ desteksiz", "HATA": "⚠️ hata"}
with open(HERE / "results" / "scanner_table.md", "w") as f:
    f.write("| ID | Grup | Örnek | " + " | ".join(MODES) + " |\n|" + "---|" * (3 + len(MODES)) + "\n")
    for r in rows:
        f.write(f"| {r['id']} | {r['grup']} | {r['aciklama']} | " + " | ".join(ICON[r[m]] for m in MODES) + " |\n")


def pct(a, b):
    return f"{a}/{b} ({100 * a / b:.0f}%)" if b else "-"


mal = [r for r in rows if r["grup"] == "zararli"]
mal_pickle = [r for r in mal if not r["id"].startswith("S")]
mal_side = [r for r in mal if r["id"].startswith("S")]
ben = [r for r in rows if r["grup"] == "temiz"]
with open(HERE / "results" / "scanner_summary.md", "w") as f:
    f.write(f"Zararlı (gerçekten ateşleyen) örnek: {len(mal)} (pickle ailesi {len(mal_pickle)}, yan dosya {len(mal_side)}); "
            f"temiz kontrol: {len(ben)}\n\n")
    f.write("| Tarayıcı | Yakaladı: KRİTİK | Yakaladı: KRİTİK+UYARI | Pickle ailesi (KRİTİK+UYARI) | Yan dosya (KRİTİK+UYARI) "
            "| Kararsız (desteksiz/hata) | Temizde yanlış alarm (KRİTİK) | Temizde yanlış alarm (UYARI dahil) | Ort. süre/örnek (s) |\n")
    f.write("|---|---|---|---|---|---|---|---|---|\n")
    for m in MODES:
        crit = sum(r[m] == "KRITIK" for r in mal)
        any_ = sum(r[m] in ("KRITIK", "UYARI") for r in mal)
        anyp = sum(r[m] in ("KRITIK", "UYARI") for r in mal_pickle)
        anys = sum(r[m] in ("KRITIK", "UYARI") for r in mal_side)
        nov = sum(r[m] in ("DESTEKSIZ", "HATA") for r in mal)
        fpc = sum(r[m] == "KRITIK" for r in ben)
        fpa = sum(r[m] in ("KRITIK", "UYARI") for r in ben)
        t = sum(r[m + "_s"] for r in rows) / len(rows)
        f.write(f"| {m} | {pct(crit, len(mal))} | {pct(any_, len(mal))} | {pct(anyp, len(mal_pickle))} | "
                f"{pct(anys, len(mal_side))} | {pct(nov, len(mal))} | {pct(fpc, len(ben))} | {pct(fpa, len(ben))} | {t:.2f} |\n")
    f.write("\nHiçbir tarayıcı tarafından yakalanmayan (KRİTİK/UYARI yok) zararlı örnekler:\n")
    for r in mal:
        if not any(r[m] in ("KRITIK", "UYARI") for m in MODES):
            f.write(f"- {r['id']}: {r['aciklama']}\n")
    f.write("\nKod çalıştırmayan risk örnekleri (S02 gizli talimat, S05 kaçak byte):\n")
    for r in rows:
        if r["grup"] == "risk_kodsuz":
            f.write(f"- {r['id']}: " + ", ".join(f"{m}={r[m]}" for m in MODES) + "\n")
print(open(HERE / "results" / "scanner_summary.md").read())
print(open(HERE / "results" / "scanner_table.md").read())
