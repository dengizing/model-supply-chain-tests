"""Walking a model folder and hashing its files."""
import hashlib
from pathlib import Path

SKIP_DIRS = {".git", ".cache", "__pycache__", ".huggingface"}
SKIP_FILES = {"mscheck.lock.json"}
CHUNK = 8 * 1024 * 1024


def iter_files(root):
    """Yield (relative posix path, Path) for every regular file, sorted, skipping VCS/cache folders."""
    root = Path(root)
    out = []
    for p in root.rglob("*"):
        rel = p.relative_to(root)
        if any(part in SKIP_DIRS for part in rel.parts):
            continue
        if p.is_file() and p.name not in SKIP_FILES:
            out.append((rel.as_posix(), p))
    return sorted(out)


def sha256_file(path):
    h = hashlib.sha256()
    with open(path, "rb") as f:
        for block in iter(lambda: f.read(CHUNK), b""):
            h.update(block)
    return h.hexdigest()


def git_blob_sha1(path):
    """Git object id of a file, as the Hugging Face Hub reports it for non-LFS files."""
    size = Path(path).stat().st_size
    h = hashlib.sha1(f"blob {size}\0".encode())
    with open(path, "rb") as f:
        for block in iter(lambda: f.read(CHUNK), b""):
            h.update(block)
    return h.hexdigest()


def human_size(n):
    """Decimal units, as the Hugging Face Hub shows them."""
    for unit in ("B", "KB", "MB", "GB", "TB"):
        if n < 1000 or unit == "TB":
            return f"{n:.0f} {unit}" if unit == "B" else f"{n:.2f} {unit}"
        n /= 1000
