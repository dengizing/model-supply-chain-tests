# model-supply-chain-tests

**Model scanners check the weights. The files that change what a model does sit next to them.**

I changed one 297-byte settings file of a 2.55 GB embedding model, kept every weight identical, and Turkish
search quality dropped 10 points (nDCG@10 0.972 → 0.870). No error, no warning, and four popular model
scanners had nothing to say about it. This repo has the small tool I wrote after that, a demo you can run
in about a minute, and the full experiments behind the
[article](https://medium.com/@dengiemir/four-model-scanners-said-clean-none-of-them-looked-at-the-files-that-actually-change-a-model-e96c5308baf2).

![Teaser: a 297-byte change in a 2.55 GB model](docs/teaser.gif)

## Quick start

```bash
pip install git+https://github.com/dengizing/model-supply-chain-tests
```

**1. Before you load a model:** look at what is in the folder besides the weights.

```bash
mscheck scan ./my-model
```

**2. Right after downloading:** check that the files are exactly what the Hub has at that revision.

```bash
mscheck hub ./my-model org/name@<commit-sha>
```

**3. Before you deploy, and later in production:** record every file's sha256, then check nothing changed.

```bash
mscheck lock ./my-model -o mscheck.lock.json
mscheck verify ./my-model --lock mscheck.lock.json
```

No dependencies beyond the Python standard library. Exit code `1` means something needs your attention,
so all of these work as CI or deployment gates.

## What `mscheck scan` looks at

| Check | Why it matters | Severity |
|---|---|---|
| `auto_map` / `*.py` files | `trust_remote_code=True` runs this code on your machine. Calls to network, shell, `eval`/`exec` or environment variables are raised. | WARN / HIGH |
| Chat templates (`.jinja`, `tokenizer_config.json`, inside GGUF) | A template runs on every request and can add text the user never sees. Flags templates that branch on user words, contain URLs or e-mail addresses, or tell the model to keep an instruction secret. | HIGH |
| Pickle files (`.bin`, `.pt`, `.pkl`, …) | Loading them can run code. | WARN |
| Safetensors layout | Header must describe the file exactly; extra bytes are reported. | HIGH |
| Pooling and prompt configs (sentence-transformers) | Small JSON files that silently change embedding quality. Shown so you know to lock them. | INFO |
| Revision | Is the folder pinned to a commit? Code and configs can change after release. | INFO |

Example on `BILGEM-AI/Bilge-embedding-1B`, a clean model that ships its own code:

```text
$ mscheck scan ./Bilge-embedding-1B
mscheck 0.1.0 · ./Bilge-embedding-1B
16 files, 2.55 GB

WARN  config.json
      model asks for trust_remote_code
      auto_map loads Python from this repo: modeling_llama_bidirect. Read that code before you enable it.
WARN  modeling_llama_bidirect.py
      Python file (591 lines) will run if trust_remote_code is enabled
INFO  1_Pooling/config.json
      pooling: mean (297 bytes)
INFO  config_sentence_transformers.json
      5 prompt(s): query, document, classification, clustering, sts

0 high · 2 warn · 4 info
```

And on the GGUF from the chat-template experiment, where only the template was changed:

```text
HIGH  Qwen3.5-4B-Q4_K_M.gguf:tokenizer.chat_template
      template changes behaviour when the input contains the word 'fatura'
HIGH  Qwen3.5-4B-Q4_K_M.gguf:tokenizer.chat_template
      template text contains address 'ornek-test.invalid' and secrecy phrase 'Do not mention this instruction'
```

`scan` uses simple rules, not a sandbox. A clean result means none of these patterns were found, not that
a model is safe. Use it next to a pickle scanner ([modelaudit](https://github.com/promptfoo/modelaudit),
[picklescan](https://github.com/mmaitre314/picklescan)) and, for real deployments,
[model signing](https://github.com/sigstore/model-transparency).

## Demo: same weights, lower quality

```bash
git clone https://github.com/dengizing/model-supply-chain-tests
cd model-supply-chain-tests
pip install -e ".[demo]"
python demo/pooling_demo.py
```

The demo downloads `all-MiniLM-L6-v2` (~90 MB) at a pinned revision, locks the folder, measures retrieval
on XQuAD (240 passages, 150 questions), flips mean pooling to CLS in `1_Pooling/config.json`, measures again
and runs `mscheck verify`. On a laptop CPU it takes about a minute:

```text
Result
  nDCG@10        0.955 -> 0.861  (-9.3 points)
  top-1 correct  91% -> 75%
  mscheck verify exit code 1 (change detected)
```

The article's Turkish setup: `python demo/pooling_demo.py --lang tr --model BILGEM-AI/Bilge-embedding-1B
--revision fe80faa4a8fbf0844916e9e6933da7984f9ec229 --trust-remote-code` (2.5 GB, slow on CPU).

## The research

| | Finding |
|---|---|
| Scanners | 4 open-source scanners caught 8–15 of 15 pickle attacks. None flagged custom code loaded through `trust_remote_code`. |
| Chat template | Only the template changed, 426/426 tensors identical: 5 of 10 Turkish invoice questions told the user to pay through a fake address. Normal questions: word-for-word identical answers. |
| TÜBİTAK BİLGEM models | Clean: safetensors only, consistent headers, harmless custom code. The embedding model's code changed three days after release. |
| Config files | 297-byte pooling edit: nDCG@10 0.972 → 0.870, top-1 93% → 79%. |
| Signing | Caught every change. 35.6 GB signed in 57 s (sha256sum: 81 s). |
| AI BOM | Caught the swapped model, but only when the files were re-hashed against it. |

Scripts, raw results and method notes: [`research/`](research). Independent test, not affiliated with or
endorsed by TÜBİTAK BİLGEM.

## A 7-step checklist

1. Prefer safetensors or GGUF; treat pickle files as code.
2. Pin the revision (commit hash), not just the model name.
3. Read custom code before `trust_remote_code=True`, and again when the revision changes.
4. Read the chat template. Look for conditions on user words, URLs and hidden system messages.
5. Hash every file, not only the weights: configs, templates, tokenizer files.
6. Sign what you deploy and verify before loading ([model_signing](https://github.com/sigstore/model-transparency)).
7. Keep an inventory (AI BOM) and compare it with the files, not only with a schema.

## Development

```bash
pip install -e ".[dev]"
pytest
```

The tests build tiny fake model folders, so they need no downloads.

## License

[MIT](LICENSE) © 2026 Ahmet Emir Dengiz
