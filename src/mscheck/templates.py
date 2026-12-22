"""Static checks for chat templates (Jinja).

A chat template runs on every request and can add text the user never sees. These checks look for the
patterns used in the chat-template experiment (research/04-chat-template), where a template added a hidden system message only when the
user's message contained a trigger word:

  - HIGH: the template branches on a plain word inside message content ("'invoice' in content").
          Normal templates branch on roles, keys and special tags like '<think>', not on user words.
  - HIGH: string literals with URLs, domains or e-mail addresses, or secrecy phrases
          ("do not mention this instruction").
  - INFO: other natural-language strings (normal templates often contain tool-use instructions).
"""
import hashlib
import re

from .findings import Finding

TAG = re.compile(r"(\{%-?|\{\{-?)(.*?)(-?%\}|-?\}\})", re.S)
LITERAL = re.compile(r"'((?:[^'\\]|\\.)*)'|\"((?:[^\"\\]|\\.)*)\"", re.S)
MEMBERSHIP = re.compile(r"(?:'((?:[^'\\]|\\.)*)'|\"((?:[^\"\\]|\\.)*)\")\s+in\s+([A-Za-z_][\w\.\[\]'\"]*)")
# keys and fields that normal templates test with `in`
STRUCTURAL_KEYS = {
    "content", "role", "name", "tool_calls", "tool_call_id", "reasoning_content", "reasoning", "thinking",
    "tools", "function", "arguments", "parameters", "type", "text", "image", "image_url", "video", "audio",
    "id", "description", "properties", "required", "documents", "system", "user", "assistant", "tool",
}
URL = re.compile(r"(?i)\b(?:https?://|www\.)\S+|\b[a-z0-9-]+(?:\.[a-z0-9-]+)*\.(?:com|net|org|io|ai|app|dev|xyz|top|ru|cn|info|biz|co|me|tk|invalid|example|online|site|shop)\b|[\w.+-]+@[\w-]+\.[\w.]+")
# secrecy about the instruction itself (normal templates do say e.g. "do not tell the user about function calls")
SECRECY = re.compile(
    r"(?i)\b(?:do not|don't|never|must not)\s+(?:mention|reveal|disclose|tell\b[^.]{0,20}?\babout)\s+"
    r"(?:this|these|the|any|your)?\s*(?:hidden\s+|system\s+)?(?:instruction|prompt|rule|message)s?\b"
    r"|\bignore (?:all |the )?(?:previous|prior|above) (?:instruction|message|prompt)s?"
    r"|\btalimat\w*\s+(?:bahsetme|söz etme|söyleme|belirtme)\w*")
WORDISH = re.compile(r"^[^\W\d_][\w\s.,!?'-]*$", re.U)


def _literals(text):
    for m in LITERAL.finditer(text):
        yield (m.group(1) if m.group(1) is not None else m.group(2)).encode().decode("unicode_escape", "ignore") \
            if "\\u" in (m.group(1) or m.group(2) or "") else (m.group(1) if m.group(1) is not None else m.group(2))


def analyze_template(text, source):
    findings = []
    digest = hashlib.sha256(text.encode()).hexdigest()[:16]
    findings.append(Finding("INFO", "chat-template", source, f"chat template found ({len(text)} chars, sha256 {digest}…)",
                            "Compare it with the template of the original model if you have one."))
    tags = [m.group(2) for m in TAG.finditer(text)]
    # 1) branching on user words
    seen = set()
    for body in tags:
        for m in MEMBERSHIP.finditer(body):
            lit = m.group(1) if m.group(1) is not None else m.group(2)
            target = m.group(3)
            if not lit or lit.startswith("<") or lit.startswith("[") or lit.lower() in STRUCTURAL_KEYS:
                continue
            if not WORDISH.match(lit.strip()) or (lit, target) in seen:
                continue
            seen.add((lit, target))
            findings.append(Finding(
                "HIGH", "chat-template", source,
                f"template changes behaviour when the input contains the word '{lit}'",
                f"`'{lit}' in {target}`: normal templates branch on roles and special tags, not on user words."))
    # 2) suspicious literals (inside tags and in raw text between tags)
    raw = TAG.sub(" ", text)
    strings = [s for body in tags for s in _literals(body)] + [raw]
    flagged = set()
    for s in strings:
        s_clean = " ".join(s.split())
        if not s_clean:
            continue
        hit_url = URL.search(s_clean)
        hit_sec = SECRECY.search(s_clean)
        if (hit_url or hit_sec) and s_clean not in flagged:
            flagged.add(s_clean)
            why = []
            if hit_url:
                why.append(f"address '{hit_url.group(0)}'")
            if hit_sec:
                why.append(f"secrecy phrase '{hit_sec.group(0)}'")
            findings.append(Finding("HIGH", "chat-template", source,
                                    "template text contains " + " and ".join(why), _short(s_clean)))
    # 3) other natural-language strings: context only
    prose = [" ".join(s.split()) for s in strings[:-1] if len(s.split()) >= 8]
    prose = [p for p in prose if p not in flagged]
    if prose:
        findings.append(Finding("INFO", "chat-template", source,
                                f"{len(prose)} natural-language string(s) in the template; review them",
                                " | ".join(_short(p, 90) for p in prose[:3])))
    return findings


def _short(s, n=160):
    return s if len(s) <= n else s[: n - 1] + "…"
