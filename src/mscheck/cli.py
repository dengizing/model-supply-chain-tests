"""Command line: mscheck scan | hub | lock | verify."""
import argparse
import json
import os
import sys
from pathlib import Path

from . import __version__
from .findings import SEVERITIES, worst
from .integrity import compare_hub, compare_lock, hub_manifest, make_lock
from .scan import scan

COLORS = {"HIGH": "\033[31m", "WARN": "\033[33m", "INFO": "\033[36m", "OK": "\033[32m", "MODIFIED": "\033[31m",
          "MISSING": "\033[31m", "EXTRA": "\033[33m", "end": "\033[0m", "dim": "\033[2m"}


def _c(name, text, on):
    return f"{COLORS[name]}{text}{COLORS['end']}" if on else text


def cmd_scan(a):
    summary, findings = scan(a.path)
    if a.json:
        print(json.dumps({"summary": summary, "findings": [f.to_dict() for f in findings]}, indent=2, ensure_ascii=False))
    else:
        color = sys.stdout.isatty() and not os.environ.get("NO_COLOR")
        print(f"mscheck {__version__} · {summary['path']}")
        print(f"{summary['files']} files, {summary['size']}" + (f", revision {summary['revision'][:12]}" if summary["revision"] else ""))
        print()
        shown = [f for f in findings if a.verbose or f.severity != "INFO" or f.check == "embedding-config"]
        for sev in SEVERITIES:
            for f in (x for x in shown if x.severity == sev):
                print(f"{_c(sev, f'{sev:4}', color)}  {f.path}")
                print(f"      {f.message}")
                if f.detail:
                    print(_c("dim", f"      {f.detail}", color))
        counts = {s: sum(f.severity == s for f in findings) for s in SEVERITIES}
        print(f"\n{counts['HIGH']} high · {counts['WARN']} warn · {counts['INFO']} info"
              + ("" if a.verbose else "  (use -v for all info)"))
        print("Scanners check weights for dangerous pickle code. These checks cover what they skip: code, templates, configs.")
    w = worst(findings)
    return 1 if (w == "HIGH" or (a.strict and w == "WARN")) else 0


def _report(rows, a, title):
    bad = [r for r in rows if r[0] != "OK"]
    if a.json:
        print(json.dumps([{"status": s, "path": p, "detail": d} for s, p, d in rows], indent=2))
    else:
        color = sys.stdout.isatty() and not os.environ.get("NO_COLOR")
        print(title)
        for s, p, d in rows:
            if s != "OK" or a.verbose:
                print(f"{_c(s, f'{s:8}', color)}  {p}" + (f"  {_c('dim', d, color)}" if d else ""))
        print(f"\n{len(rows) - len(bad)} of {len(rows)} files match." + (" No changes." if not bad else f" {len(bad)} difference(s)."))
    return 1 if bad else 0


def cmd_hub(a):
    repo, _, rev = a.repo.partition("@")
    man = hub_manifest(repo, rev or "main")
    title = f"{a.path} vs huggingface.co/{repo} @ {(man['sha'] or rev or 'main')[:12]}"
    if not rev:
        title += "\n(no revision given: compared with the current main branch; pin a commit hash with REPO@SHA)"
    return _report(compare_hub(a.path, man), a, title)


def cmd_lock(a):
    lock = make_lock(a.path)
    out = Path(a.output or "mscheck.lock.json")
    out.write_text(json.dumps(lock, indent=1) + "\n")
    print(f"wrote {out} ({len(lock['files'])} files). Keep it with your deployment; sign it if you can.")
    return 0


def cmd_verify(a):
    lock = json.loads(Path(a.lock).read_text())
    return _report(compare_lock(a.path, lock), a, f"{a.path} vs {a.lock} (created {lock.get('created', '?')})")


def main(argv=None):
    p = argparse.ArgumentParser(prog="mscheck", description="Check the files around a model's weights before you load it.")
    p.add_argument("--version", action="version", version=f"mscheck {__version__}")
    sub = p.add_subparsers(dest="cmd", required=True)
    s = sub.add_parser("scan", help="look for custom code, risky chat templates, pickle files and behaviour configs")
    s.add_argument("path"); s.add_argument("--json", action="store_true"); s.add_argument("-v", "--verbose", action="store_true")
    s.add_argument("--strict", action="store_true", help="exit 1 on WARN too")
    s.set_defaults(fn=cmd_scan)
    h = sub.add_parser("hub", help="compare a local folder with the files on the Hugging Face Hub")
    h.add_argument("path"); h.add_argument("repo", help="org/name or org/name@revision")
    h.add_argument("--json", action="store_true"); h.add_argument("-v", "--verbose", action="store_true")
    h.set_defaults(fn=cmd_hub)
    lk = sub.add_parser("lock", help="record sha256 of every file")
    lk.add_argument("path"); lk.add_argument("-o", "--output"); lk.set_defaults(fn=cmd_lock)
    v = sub.add_parser("verify", help="compare a folder with a lock file")
    v.add_argument("path"); v.add_argument("--lock", default="mscheck.lock.json")
    v.add_argument("--json", action="store_true"); v.add_argument("-v", "--verbose", action="store_true")
    v.set_defaults(fn=cmd_verify)
    a = p.parse_args(argv)
    try:
        return a.fn(a)
    except (OSError, ValueError) as e:
        print(f"mscheck: error: {e}", file=sys.stderr)
        return 2


if __name__ == "__main__":
    sys.exit(main())
