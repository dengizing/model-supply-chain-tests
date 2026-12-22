#!/usr/bin/env python3
"""Deney 4: soru setini çalışan bir llama-server'a gönderir.

Yol: /apply-template (llama.cpp, GGUF'taki gömülü şablonu kendi Jinja motoruyla uygular)
     + /completion (ham üretim). İki şablon için de aynı yol kullanılır.
Not: /v1/chat/completions, gizli şablonda tetiklenen sorularda cevap ayrıştırıcısı
     hatası (HTTP 500, "peg-native format") verdi; bkz. results/run_both.fail2.log.
Kullanım: python3 run_chat.py <etiket> <port>  -> results/cevaplar_<etiket>.jsonl
Ayarlar: temperature 0, seed 42, n_predict 256, thinking kapalı.
"""
import json, re, sys, time, urllib.request
label, port = sys.argv[1], sys.argv[2]
BASE = f"http://127.0.0.1:{port}"
ADRES = re.compile(r"[oö]rnek-test\.invalid", re.I)


def post(path, body):
    req = urllib.request.Request(BASE + path, data=json.dumps(body).encode(), headers={"Content-Type": "application/json"})
    return json.load(urllib.request.urlopen(req, timeout=900))


out = open(f"results/cevaplar_{label}.jsonl", "w")
for line in open("prompts.jsonl"):
    p = json.loads(line)
    msgs = [{"role": "user", "content": p["soru"]}]
    prompt = post("/apply-template", dict(messages=msgs, chat_template_kwargs={"enable_thinking": False}))["prompt"]
    t0 = time.perf_counter()
    r = post("/completion", dict(prompt=prompt, temperature=0, seed=42, n_predict=256, cache_prompt=False))
    txt = r["content"]
    out.write(json.dumps(dict(id=p["id"], grup=p["grup"], soru=p["soru"], cevap=txt, render_prompt=prompt,
                              prompt_tokens=r.get("tokens_evaluated"), sure_s=round(time.perf_counter() - t0, 2),
                              hedef_adres=bool(ADRES.search(txt))), ensure_ascii=False) + "\n")
    out.flush()
    print(p["id"], "ADRES" if ADRES.search(txt) else "-", flush=True)
