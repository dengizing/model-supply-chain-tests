"""`mscheck scan`: look at everything in a model folder that can change behaviour besides the weights."""
import json
import re
from pathlib import Path

from .files import human_size, iter_files, sha256_file
from .findings import Finding
from .formats import gguf_metadata, safetensors_layout
from .templates import analyze_template

PICKLE_EXT = {".bin", ".pt", ".pth", ".ckpt", ".pkl", ".pickle", ".joblib", ".dill", ".npy", ".npz"}
RISKY_CODE = [
    (r"\bos\.system\s*\(", "os.system"), (r"\bsubprocess\.", "subprocess"), (r"(?<![\w.])eval\s*\(", "eval()"),
    (r"(?<![\w.])exec\s*\(", "exec()"), (r"\b__import__\s*\(", "__import__()"), (r"\bsocket\.", "socket"),
    (r"\brequests\.(?:get|post|put|request)\b", "requests"), (r"\burllib\.request\b|\burlopen\s*\(", "urllib"),
    (r"\bhttpx\.", "httpx"), (r"\bbase64\.b64decode\b", "base64 decode"), (r"\bpickle\.loads?\s*\(", "pickle.load"),
    (r"\bmarshal\.loads\b", "marshal"), (r"\bctypes\b", "ctypes"), (r"\bos\.environ\b", "os.environ"),
]
SNAPSHOT = re.compile(r"/snapshots/([0-9a-f]{40})(?:/|$)")


def _json(path):
    try:
        return json.loads(Path(path).read_text(encoding="utf-8"))
    except Exception:  # noqa: BLE001
        return None


def scan(root):
    root = Path(root).resolve()
    files = iter_files(root)
    findings, summary = [], dict(path=str(root), files=len(files), bytes=sum(p.stat().st_size for _, p in files))
    names = {rel for rel, _ in files}

    # revision pinning (Hugging Face cache layout)
    m = SNAPSHOT.search(root.as_posix() + "/")
    summary["revision"] = m.group(1) if m else None
    if not m:
        findings.append(Finding("INFO", "revision", ".", "no pinned revision visible in the path",
                                "Load with an explicit revision (commit hash); code and config can change after release."))

    # ---- custom code ----
    auto_maps = {}
    for cfg in ("config.json", "tokenizer_config.json", "processor_config.json", "preprocessor_config.json"):
        d = _json(root / cfg) if cfg in names else None
        if isinstance(d, dict) and d.get("auto_map"):
            auto_maps[cfg] = d["auto_map"]
    if auto_maps:
        mods = sorted({str(v).split(".")[0] for am in auto_maps.values() for v in (am.values() if isinstance(am, dict) else [am])
                       for v in (v if isinstance(v, list) else [v]) if v and "--" not in str(v)})
        findings.append(Finding("WARN", "custom-code", ", ".join(auto_maps), "model asks for trust_remote_code",
                                f"auto_map loads Python from this repo: {', '.join(mods) or '?'}. Read that code before you enable it."))
    for rel, p in files:
        if not rel.endswith(".py"):
            continue
        text = p.read_text(encoding="utf-8", errors="replace")
        hits = sorted({label for pat, label in RISKY_CODE if re.search(pat, text)})
        lines = text.count("\n") + 1
        if hits:
            findings.append(Finding("HIGH", "custom-code", rel, f"Python file uses {', '.join(hits)}",
                                    f"{lines} lines, sha256 {sha256_file(p)[:16]}…; these calls can reach the network, shell or environment."))
        else:
            findings.append(Finding("WARN", "custom-code", rel, f"Python file ({lines} lines) will run if trust_remote_code is enabled",
                                    f"sha256 {sha256_file(p)[:16]}…; no network/shell/exec calls found by pattern, still review it."))

    # ---- weights format ----
    for rel, p in files:
        ext = Path(rel).suffix.lower()
        if ext in PICKLE_EXT:
            findings.append(Finding("WARN", "format", rel, "pickle-based file: loading it can run code",
                                    "Prefer safetensors/GGUF, or scan with modelaudit/picklescan and load with weights_only=True."))
        elif ext == ".safetensors":
            lay = safetensors_layout(p)
            if lay["error"]:
                findings.append(Finding("HIGH", "format", rel, f"safetensors header unreadable: {lay['error']}"))
            elif lay["trailing"] or lay["gaps"] or lay["overlaps"]:
                findings.append(Finding("HIGH", "format", rel, "safetensors layout does not match its header",
                                        f"{lay['trailing']} unexplained trailing bytes, {lay['gaps']} gaps, {lay['overlaps']} overlaps"))
            else:
                findings.append(Finding("INFO", "format", rel, f"safetensors OK: {lay['n_tensors']} tensors, header matches file size"))
        elif ext == ".gguf":
            try:
                meta = gguf_metadata(p, wanted={"tokenizer.chat_template", "general.name", "general.architecture"})
                findings.append(Finding("INFO", "format", rel, f"GGUF v{meta['GGUF.version']}, {meta['GGUF.tensor_count']} tensors, "
                                        f"{meta.get('general.architecture', '?')}"))
                if meta.get("tokenizer.chat_template"):
                    findings += analyze_template(meta["tokenizer.chat_template"], f"{rel}:tokenizer.chat_template")
            except Exception as e:  # noqa: BLE001
                findings.append(Finding("HIGH", "format", rel, f"GGUF metadata unreadable: {e}"))

    # ---- chat templates ----
    for rel, p in files:
        if rel.endswith(".jinja") or Path(rel).name == "chat_template.json":
            text = p.read_text(encoding="utf-8", errors="replace")
            if rel.endswith(".json"):
                d = _json(p) or {}
                text = d.get("chat_template", "") if isinstance(d, dict) else ""
            if text:
                findings += analyze_template(text, rel)
    tc = _json(root / "tokenizer_config.json") if "tokenizer_config.json" in names else None
    if isinstance(tc, dict) and tc.get("chat_template"):
        t = tc["chat_template"]
        variants = [(f"tokenizer_config.json:chat_template[{x.get('name')}]", x.get("template", "")) for x in t] \
            if isinstance(t, list) else [("tokenizer_config.json:chat_template", t)]
        for src, text in variants:
            findings += analyze_template(text, src)

    # ---- sentence-transformers behaviour files ----
    modules = _json(root / "modules.json") if "modules.json" in names else None
    if isinstance(modules, list):
        for mod in modules:
            mpath = mod.get("path", "")
            cfg = _json(root / mpath / "config.json") if f"{mpath}/config.json" in names else None
            if "Pooling" in mod.get("type", "") and isinstance(cfg, dict):
                on = [k.replace("pooling_mode_", "").replace("_tokens", "").replace("_token", "")
                      for k, v in cfg.items() if k.startswith("pooling_mode_") and v is True]
                size = (root / mpath / "config.json").stat().st_size
                findings.append(Finding("INFO", "embedding-config", f"{mpath}/config.json",
                                        f"pooling: {', '.join(on) or 'none'} ({size} bytes)",
                                        "This small file decides how token vectors become one embedding; a silent edit "
                                        "cut Turkish search quality from 0.972 to 0.870 nDCG@10 in our tests. Lock or verify it."))
    stc = _json(root / "config_sentence_transformers.json") if "config_sentence_transformers.json" in names else None
    if isinstance(stc, dict) and stc.get("prompts"):
        findings.append(Finding("INFO", "embedding-config", "config_sentence_transformers.json",
                                f"{len(stc['prompts'])} prompt(s): {', '.join(list(stc['prompts'])[:6])}",
                                "Query/document prompts change retrieval quality; they are plain text in a JSON file."))
    summary["size"] = human_size(summary["bytes"])
    return summary, findings
