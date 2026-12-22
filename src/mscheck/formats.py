"""Minimal, dependency-free readers for the parts of model files we check."""
import json
import struct

# ---------- safetensors ----------

def safetensors_layout(path):
    """Check that the header describes the file exactly: no gaps, overlaps or trailing bytes.

    Returns dict(n_tensors, header_bytes, data_bytes, file_bytes, gaps, overlaps, trailing, error).
    """
    out = dict(n_tensors=0, header_bytes=0, data_bytes=0, file_bytes=0, gaps=0, overlaps=0, trailing=0, error="")
    with open(path, "rb") as f:
        f.seek(0, 2); size = f.tell(); f.seek(0)
        out["file_bytes"] = size
        if size < 8:
            out["error"] = "file too small"; return out
        n = struct.unpack("<Q", f.read(8))[0]
        if n > min(size - 8, 100_000_000):
            out["error"] = "invalid header length"; return out
        try:
            header = json.loads(f.read(n))
        except Exception as e:  # noqa: BLE001
            out["error"] = f"header is not JSON ({e.__class__.__name__})"; return out
    out["header_bytes"] = n
    spans = sorted(tuple(v["data_offsets"]) for k, v in header.items() if k != "__metadata__")
    out["n_tensors"] = len(spans)
    pos = 0
    for a, b in spans:
        if a > pos:
            out["gaps"] += 1
        elif a < pos:
            out["overlaps"] += 1
        pos = max(pos, b)
    out["data_bytes"] = pos
    out["trailing"] = size - 8 - n - pos
    return out


# ---------- GGUF ----------
_SCALAR = {0: "B", 1: "b", 2: "H", 3: "h", 4: "I", 5: "i", 6: "f", 7: "?", 10: "Q", 11: "q", 12: "d"}


class _Reader:
    def __init__(self, f):
        self.f = f

    def unpack(self, fmt):
        size = struct.calcsize("<" + fmt)
        data = self.f.read(size)
        if len(data) != size:
            raise ValueError("truncated GGUF")
        return struct.unpack("<" + fmt, data)[0]

    def string(self, keep=True):
        n = self.unpack("Q")
        if not keep:
            self.f.seek(n, 1); return None
        return self.f.read(n).decode("utf-8", "replace")

    def value(self, t, keep=True):
        if t == 8:
            return self.string(keep)
        if t == 9:
            it, count = self.unpack("I"), self.unpack("Q")
            if it in _SCALAR and not keep:
                self.f.seek(struct.calcsize("<" + _SCALAR[it]) * count, 1); return None
            vals = [self.value(it, keep) for _ in range(count)]
            return vals if keep else None
        if t in _SCALAR:
            return self.unpack(_SCALAR[t])
        raise ValueError(f"unknown GGUF value type {t}")


def gguf_metadata(path, wanted=None):
    """Read GGUF key/values. Large arrays (token lists) are skipped unless their key is wanted."""
    with open(path, "rb") as f:
        if f.read(4) != b"GGUF":
            raise ValueError("not a GGUF file")
        r = _Reader(f)
        version = r.unpack("I")
        n_tensors, n_kv = r.unpack("Q"), r.unpack("Q")
        meta = {"GGUF.version": version, "GGUF.tensor_count": n_tensors}
        for _ in range(n_kv):
            key = r.string()
            t = r.unpack("I")
            keep = wanted is None and t != 9 or (wanted is not None and key in wanted)
            v = r.value(t, keep)
            if keep:
                meta[key] = v
        return meta
