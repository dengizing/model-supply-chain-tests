import json
import shutil
import subprocess

import pytest

from mscheck.cli import main
from mscheck.files import git_blob_sha1, sha256_file
from mscheck.integrity import compare_hub, compare_lock, make_lock, manifest_from_api


def flip_pooling(folder):
    p = folder / "1_Pooling" / "config.json"
    p.write_text(p.read_text().replace('"pooling_mode_cls_token": false', '"pooling_mode_cls_token": true')
                 .replace('"pooling_mode_mean_tokens": true', '"pooling_mode_mean_tokens": false'))


def statuses(rows):
    return {p: s for s, p, _ in rows if s != "OK"}


@pytest.mark.skipif(shutil.which("git") is None, reason="git not installed")
def test_git_blob_sha1_matches_git(tmp_path):
    f = tmp_path / "a.json"
    f.write_text('{"x": 1}\n')
    out = subprocess.run(["git", "hash-object", str(f)], capture_output=True, text=True, check=True).stdout.strip()
    assert git_blob_sha1(f) == out


def test_lock_then_verify_detects_each_kind_of_change(st_model):
    lock = make_lock(st_model)
    assert statuses(compare_lock(st_model, lock)) == {}
    flip_pooling(st_model)
    (st_model / "config_sentence_transformers.json").unlink()
    (st_model / "extra.py").write_text("print('hi')\n")
    assert statuses(compare_lock(st_model, lock)) == {
        "1_Pooling/config.json": "MODIFIED", "config_sentence_transformers.json": "MISSING", "extra.py": "EXTRA"}


def test_hub_manifest_comparison(st_model):
    api = {"sha": "abc", "siblings": [
        {"rfilename": "model.safetensors", "size": 1,
         "lfs": {"sha256": sha256_file(st_model / "model.safetensors")}},
        *({"rfilename": r, "blobId": git_blob_sha1(st_model / r), "size": 1}
          for r in ("config.json", "modules.json", "1_Pooling/config.json", "config_sentence_transformers.json"))]}
    man = manifest_from_api(api)
    assert statuses(compare_hub(st_model, man)) == {}
    flip_pooling(st_model)
    assert statuses(compare_hub(st_model, man)) == {"1_Pooling/config.json": "MODIFIED"}


def test_cli_exit_codes(st_model, tmp_path, capsys):
    lock = tmp_path / "lock.json"
    assert main(["scan", str(st_model)]) == 0
    assert main(["lock", str(st_model), "-o", str(lock)]) == 0
    assert main(["verify", str(st_model), "--lock", str(lock)]) == 0
    flip_pooling(st_model)
    assert main(["verify", str(st_model), "--lock", str(lock)]) == 1
    assert "MODIFIED" in capsys.readouterr().out
    assert main(["scan", str(st_model), "--json"]) == 0
    data = json.loads(capsys.readouterr().out)
    assert data["summary"]["files"] == 5
    assert main(["verify", str(tmp_path / "nope")]) == 2
