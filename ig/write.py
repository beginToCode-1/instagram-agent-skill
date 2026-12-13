#!/usr/bin/env python3
"""Offline text tools for the ig-* skills. Prints JSON.
  python ig/write.py clean FILE      strip invisible/watermark characters and em dashes (in place), flag AI phrases
  python ig/write.py check FILE      caption check: text visible before "... more", length, hashtags, AI tells
  python ig/write.py hook "a" "b"    score hooks 0-100 (catches weak hooks; it does NOT predict winners)"""
import json, re, sys
from pathlib import Path

# zero-width, bidi-control and other invisible characters some AI tools use as watermarks
INVISIBLE = re.compile("[​‌‎‏⁠-⁤⁪-⁯﻿­᠎‪-‮⁦-⁩]")
# zero-width joiner is invisible too, but it glues multi-part emoji (e.g. family, heart-on-fire): keep it between emoji
EMOJI = "\U0001F000-\U0001FAFF☀-➿️"
STRAY_ZWJ = re.compile(f"(?<![{EMOJI}])‍|‍(?![{EMOJI}])")
ODD_SPACES = re.compile("[     　]")

AI_PHRASES = [
    "delve", "elevate", "unlock", "unleash", "game-changer", "game changer", "seamless", "leverage", "tapestry",
    "realm", "embark", "navigate the", "supercharge", "revolutionize", "cutting-edge", "in today's fast-paced",
    "in today's digital", "it's not just", "let's dive in", "dive into", "here's the thing", "buckle up",
    "it's important to note", "in conclusion", "a testament to", "look no further", "whether you're",
    "the power of", "take it to the next level", "harness", "robust", "furthermore", "moreover", "foster",
    "streamline your", "transformative", "ever-evolving", "landscape", "journey",
]


def clean(text):
    n_inv = len(INVISIBLE.findall(text)) + len(STRAY_ZWJ.findall(text))
    text = STRAY_ZWJ.sub("", INVISIBLE.sub("", text))
    text = ODD_SPACES.sub(" ", text)
    n_dash = text.count("—") + text.count("–")
    text = re.sub(r"(\d)\s*–\s*(\d)", r"\1-\2", text)        # 10–20 -> 10-20
    text = re.sub(r"(?m)^([ \t]*)[—–][ \t]*", r"\1- ", text)  # dash opening a line -> list dash
    text = re.sub(r"[ \t]*[—–][ \t]*", ", ", text)        # other dashes -> comma (skill rewrites if clumsy)
    text = re.sub(r",\s*([.!?])", r"\1", text)
    return text, {"invisible_removed": n_inv, "dashes_replaced": n_dash}


def flags(text):
    out = []
    for i, line in enumerate(text.splitlines(), 1):
        for ph in AI_PHRASES:
            if re.search(rf"(?<!\w){re.escape(ph)}", line, re.I):
                out.append({"line": i, "phrase": ph})
    return out


def check(text):
    lines = text.split("\n")
    # Instagram cuts the feed caption at about 125 characters or the second line break, whichever comes first
    preview = "\n".join(lines[:2])[:125]
    first = lines[0].strip()
    issues = []
    if len(text) > 2200: issues.append(f"{len(text)} characters: Instagram allows 2200")
    tags = re.findall(r"(?<!\w)#\w+", text)
    if len(tags) > 5: issues.append(f"{len(tags)} hashtags: Instagram allows 5")
    if len(re.findall(r"(?<!\w)@\w+", text)) > 20: issues.append("more than 20 @mentions: Instagram allows 20")
    if len(first) > 125: issues.append("first line runs past the '... more' cut: the hook gets truncated")
    if first[:1] in ("#", "@") or (first and ord(first[0]) > 0x2000): issues.append("starts with a hashtag, mention or emoji: start with words")
    if not first: issues.append("first line is empty")
    if INVISIBLE.search(text) or STRAY_ZWJ.search(text): issues.append("invisible characters present: run clean")
    if "—" in text: issues.append("em dash present: run clean")
    return {"visible_before_more": preview, "characters": len(text), "hashtags": tags,
            "issues": issues, "ai_phrases": flags(text)}


WEAK_OPENERS = ("in this video", "hey", "hi ", "hello", "today i", "today we", "so ", "welcome", "let me",
                "i want to", "this is a video", "quick video", "in this post")
TENSION = ("stop", "never", "don't", "nobody", "mistake", "wrong", "myth", "secret", "actually", "truth",
           "why", "how", "instead", "before", "after", "without", "only", "worst", "costing", "losing", "nobody")
VAGUE = ("things", "stuff", "tips", "some", "various", "amazing", "awesome", "great")


def score_hook(h):
    t, words = h.lower().strip(), re.findall(r"[\w'%$]+", h.lower())
    s, why = 40, []
    if 4 <= len(words) <= 12: s += 20; why.append("+20 tight length (4-12 words)")
    elif len(words) <= 16: s += 8; why.append("+8 okay length")
    else: s -= 10; why.append("-10 too long to read in 2 seconds")
    if re.search(r"\d", t): s += 10; why.append("+10 specific number")
    if re.search(r"\byou(r|'re)?\b", t): s += 10; why.append("+10 speaks to 'you'")
    if any(re.search(rf"\b{re.escape(w)}\b", t) for w in TENSION): s += 15; why.append("+15 tension or curiosity word")
    if t.endswith("?"): s += 5; why.append("+5 open question")
    if t.startswith(WEAK_OPENERS): s -= 25; why.append("-25 weak opener (greeting or 'in this video')")
    vague = [w for w in VAGUE if w in words]
    if vague: s -= 5 * len(vague); why.append(f"-{5 * len(vague)} vague words: {', '.join(vague)}")
    if flags(h): s -= 10; why.append("-10 sounds AI-written")
    return {"hook": h, "score": max(0, min(100, s)), "why": why}


def main():
    if len(sys.argv) < 3 or sys.argv[1] not in ("clean", "check", "hook"):
        sys.exit(__doc__)
    cmd, args = sys.argv[1], sys.argv[2:]
    if cmd == "hook":
        out = sorted((score_hook(h) for h in args), key=lambda r: -r["score"])
    else:
        f = Path(args[0]); text = f.read_text(encoding="utf-8")
        if cmd == "clean":
            text, out = clean(text)
            f.write_text(text, encoding="utf-8")
            out["ai_phrases_to_rewrite"] = flags(text)
        else:
            out = check(text)
    print(json.dumps(out, indent=2, ensure_ascii=False))


if __name__ == "__main__":
    sys.stdout.reconfigure(encoding="utf-8")
    main()
