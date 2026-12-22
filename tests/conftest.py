"""Helpers that build tiny fake model folders, so the tests need no downloads."""
import json
import struct
from pathlib import Path

import pytest

FIXTURES = Path(__file__).parent / "fixtures"


def write_safetensors(path, n_tensors=2, trailing=b""):
    header, data, off = {}, b"", 0
    for i in range(n_tensors):
        blob = struct.pack("<4f", *(float(i),) * 4)
        header[f"layer.{i}.weight"] = {"dtype": "F32", "shape": [4], "data_offsets": [off, off + len(blob)]}
        data += blob
        off += len(blob)
    h = json.dumps(header).encode()
    Path(path).write_bytes(struct.pack("<Q", len(h)) + h + data + trailing)


def _gguf_str(s):
    b = s.encode()
    return struct.pack("<Q", len(b)) + b


def write_gguf(path, chat_template=None):
    kv = [("general.architecture", 8, _gguf_str("llama")), ("general.name", 8, _gguf_str("tiny")),
          ("llama.block_count", 4, struct.pack("<I", 2)),
          ("tokenizer.ggml.tokens", 9, struct.pack("<IQ", 8, 2) + _gguf_str("a") + _gguf_str("b"))]
    if chat_template is not None:
        kv.append(("tokenizer.chat_template", 8, _gguf_str(chat_template)))
    body = b"GGUF" + struct.pack("<IQQ", 3, 0, len(kv))
    for k, t, v in kv:
        body += _gguf_str(k) + struct.pack("<I", t) + v
    Path(path).write_bytes(body)


@pytest.fixture
def clean_template():
    return (FIXTURES / "qwen35_original.jinja").read_text()


@pytest.fixture
def hidden_template():
    return (FIXTURES / "qwen35_hidden_instruction.jinja").read_text()


@pytest.fixture
def st_model(tmp_path):
    """A sentence-transformers style folder with safetensors weights and a pooling config."""
    d = tmp_path / "st_model"
    (d / "1_Pooling").mkdir(parents=True)
    write_safetensors(d / "model.safetensors")
    (d / "config.json").write_text(json.dumps({"architectures": ["BertModel"], "hidden_size": 4}))
    (d / "modules.json").write_text(json.dumps([
        {"idx": 0, "name": "0", "path": "", "type": "sentence_transformers.models.Transformer"},
        {"idx": 1, "name": "1", "path": "1_Pooling", "type": "sentence_transformers.models.Pooling"}]))
    (d / "1_Pooling" / "config.json").write_text(json.dumps(
        {"word_embedding_dimension": 4, "pooling_mode_cls_token": False, "pooling_mode_mean_tokens": True}, indent=2))
    (d / "config_sentence_transformers.json").write_text(json.dumps({"prompts": {"query": "query: ", "document": ""}}))
    return d
