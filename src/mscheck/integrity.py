"""Comparing a model folder with the Hugging Face Hub or with a lock file made earlier."""
import json
import os
import time
import urllib.parse
import urllib.request
from pathlib import Path

from . import __version__
from .files import git_blob_sha1, iter_files, sha256_file

HUB = os.environ.get("HF_ENDPOINT", "https://huggingface.co")


def hub_manifest(repo, revision="main", timeout=30):
    """File list with hashes for a model repo at a revision: {path: {size, blob, sha256?}}, resolved commit sha."""
    url = f"{HUB}/api/models/{repo}/revision/{urllib.parse.quote(revision, safe='')}?blobs=true"
    req = urllib.request.Request(url, headers={"User-Agent": f"mscheck/{__version__}"})
    token = os.environ.get("HF_TOKEN")
    if token:
        req.add_header("Authorization", f"Bearer {token}")
    with urllib.request.urlopen(req, timeout=timeout) as r:  # noqa: S310 (fixed https endpoint)
        return manifest_from_api(json.load(r))


def manifest_from_api(d):
    files = {}
    for s in d.get("siblings", []):
        e = {"size": s.get("size"), "blob": s.get("blobId")}
        if s.get("lfs"):
            e["sha256"] = s["lfs"].get("sha256")
        files[s["rfilename"]] = e
    return {"sha": d.get("sha"), "files": files}


def compare_hub(root, manifest):
    """Return list of (status, path, detail). status: OK, MODIFIED, MISSING, EXTRA."""
    root = Path(root)
    local = dict(iter_files(root))
    out = []
    for rel, e in sorted(manifest["files"].items()):
        p = local.pop(rel, None)
        if p is None:
            out.append(("MISSING", rel, "in the Hub repo, not in this folder"))
            continue
        if e.get("sha256"):
            ok = sha256_file(p) == e["sha256"]
        else:
            ok = git_blob_sha1(p) == e.get("blob")
        out.append(("OK", rel, "") if ok else ("MODIFIED", rel, f"differs from the Hub file ({p.stat().st_size} vs {e.get('size')} bytes)"))
    for rel in sorted(local):
        out.append(("EXTRA", rel, "not in the Hub repo"))
    return out


def make_lock(root):
    root = Path(root)
    files = {rel: {"sha256": sha256_file(p), "size": p.stat().st_size} for rel, p in iter_files(root)}
    return {"mscheck_lock": 1, "created": time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime()), "files": files}


def compare_lock(root, lock):
    root = Path(root)
    local = dict(iter_files(root))
    out = []
    for rel, e in sorted(lock["files"].items()):
        p = local.pop(rel, None)
        if p is None:
            out.append(("MISSING", rel, "in the lock file, not in this folder"))
        elif sha256_file(p) != e["sha256"]:
            out.append(("MODIFIED", rel, f"sha256 changed ({e['size']} → {p.stat().st_size} bytes)"))
        else:
            out.append(("OK", rel, ""))
    for rel in sorted(local):
        out.append(("EXTRA", rel, "not in the lock file"))
    return out
