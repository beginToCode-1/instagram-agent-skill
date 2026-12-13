#!/usr/bin/env python3
"""Render Instagram slides (1080x1350 JPEG, 4:5) in the RevGrit Pro style from a JSON spec. Needs Pillow.
  python ig/carousel.py ig/out/my-post.json   -> writes ig/out/my-post/01.jpg ... and prints the paths
Spec: {"handle": "@revgritpro", "slides": [{"title": "...", "body": "...", "theme": "dark|light|brand"}]}
Body: "\\n" starts a new paragraph, lines starting "- " become bullets. Default theme: dark, last slide brand."""
import json, sys
from pathlib import Path
from PIL import Image, ImageDraw, ImageFont

W, H, PAD = 1080, 1350, 96
FONTS = Path(__file__).parent / "fonts"
THEMES = {  # RevGrit Pro palette from revgritpro.com
    "dark":  {"bg": "#071120", "title": "#ffffff", "body": "#d6e3e0", "accent": "#009983", "muted": "#8fa3ad"},
    "light": {"bg": "#eaf7f3", "title": "#071120", "body": "#485a66", "accent": "#006f61", "muted": "#485a66"},
    "brand": {"bg": "#009983", "title": "#071120", "body": "#071120", "accent": "#071120", "muted": "#071120"},
}
# characters the bundled Inter (latin subset) can draw; anything else would render as an empty box
SAFE = set(range(0x20, 0x100)) | {0x2013, 0x2014, 0x2018, 0x2019, 0x201C, 0x201D, 0x2022, 0x2026, 0x20AC, 0x2122}


def font(weight, size):
    for f in (FONTS / f"Inter-{weight}.ttf", Path("C:/Windows/Fonts/segoeuib.ttf" if weight >= 600 else "C:/Windows/Fonts/segoeui.ttf")):
        if f.exists():
            return ImageFont.truetype(str(f), size)
    return ImageFont.load_default(size)


def wrap(d, text, f, maxw):
    lines = []
    for para in text.split("\n"):
        line = ""
        for word in para.split():
            test = f"{line} {word}".strip()
            if d.textlength(test, font=f) <= maxw or not line:
                line = test
            else:
                lines.append(line); line = word
        lines.append(line)
    return lines


def fit(d, text, weight, big, small, maxw, maxh, lh):
    """Largest font size whose wrapped text fits the box."""
    for size in range(big, small - 1, -2):
        f = font(weight, size)
        lines = wrap(d, text, f, maxw)
        if len(lines) * size * lh <= maxh and all(d.textlength(l, font=f) <= maxw for l in lines):
            return f, lines, size
    f = font(weight, small)
    return f, wrap(d, text, f, maxw), small


def draw_block(d, x, y, lines, f, size, lh, color):
    for line in lines:
        d.text((x, y), line, font=f, fill=color)
        y += size * lh
    return y


def render(spec, out_dir):
    slides, handle = spec["slides"], spec.get("handle", "")
    if not 1 <= len(slides) <= 20:
        raise SystemExit("1-20 slides")
    out_dir.mkdir(parents=True, exist_ok=True)
    paths, warnings = [], []
    for i, s in enumerate(slides):
        title = s.get("title", "").replace("→", "->")
        body = "\n".join("\u2022 " + l[2:] if l.startswith("- ") else l for l in s.get("body", "").replace("→", "->").split("\n"))
        bad = sorted({c for c in title + body if ord(c) not in SAFE and c != "\n"})
        if bad:
            warnings.append(f"slide {i + 1}: removed characters the font can't draw: {''.join(bad)}")
            title, body = ("".join(c for c in t if ord(c) in SAFE or c == "\n") for t in (title, body))
        t = THEMES[s.get("theme") or ("brand" if i == len(slides) - 1 and len(slides) > 1 else "dark")]
        img = Image.new("RGB", (W, H), t["bg"]); d = ImageDraw.Draw(img)
        maxw = W - 2 * PAD
        d.rectangle((PAD, PAD, PAD + 72, PAD + 10), fill=t["accent"])
        if len(slides) > 1:
            small = font(600, 30); n = f"{i + 1}/{len(slides)}"
            d.text((W - PAD - d.textlength(n, font=small), PAD - 10), n, font=small, fill=t["muted"])
        if i == 0:  # cover: big title centred vertically
            tf, tl, ts = fit(d, title, 800, 112, 64, maxw, 620, 1.1)
            bf, bl, bs = fit(d, body, 400, 46, 32, maxw, 260, 1.35) if body else (None, [], 0)
            total = len(tl) * ts * 1.1 + (48 + len(bl) * bs * 1.35 if bl else 0)
            y = (H - total) / 2
        else:
            tf, tl, ts = fit(d, title, 800, 84, 52, maxw, 420, 1.12)
            bf, bl, bs = fit(d, body, 400, 46, 30, maxw, H - PAD * 2 - 200 - len(tl) * ts * 1.12, 1.4) if body else (None, [], 0)
            y = PAD + 90
        y = draw_block(d, PAD, y, tl, tf, ts, 1.1 if i == 0 else 1.12, t["title"])
        if bl:
            draw_block(d, PAD, y + 48, bl, bf, bs, 1.35 if i == 0 else 1.4, t["body"])
        foot = font(600, 30)
        d.text((PAD, H - PAD - 24), handle, font=foot, fill=t["muted"])
        if i < len(slides) - 1:
            sw = d.textlength("Swipe", font=foot); x = W - PAD - 44
            d.text((x - 16 - sw, H - PAD - 24), "Swipe", font=foot, fill=t["accent"])
            y0 = H - PAD - 4  # hand-drawn arrow: the font subset has no arrow glyph
            d.line((x, y0, x + 40, y0), fill=t["accent"], width=4)
            d.polygon([(x + 44, y0), (x + 30, y0 - 10), (x + 30, y0 + 10)], fill=t["accent"])
        path = out_dir / f"{i + 1:02d}.jpg"
        img.save(path, "JPEG", quality=92)
        paths.append(str(path))
    return {"slides": paths, "warnings": warnings}


if __name__ == "__main__":
    sys.stdout.reconfigure(encoding="utf-8")
    if len(sys.argv) != 2:
        sys.exit(__doc__)
    spec_path = Path(sys.argv[1])
    spec = json.loads(spec_path.read_text(encoding="utf-8"))
    out = Path(spec["out"]) if spec.get("out") else spec_path.with_suffix("")
    print(json.dumps(render(spec, out), indent=2, ensure_ascii=False))
