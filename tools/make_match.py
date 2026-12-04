"""Maç öncesi karşılaştırma Short'u (iki takım, rakamlar).

Kullanım: python3 tools/make_match.py shorts/XXX/spec.json
Sahne tipleri: title, rows (karşılaştırma satırları), h2h, facts, outro.
Seslendirme, sahne süreleri ve birleştirme make_short.main ile aynı.
"""
import sys
from PIL import ImageDraw
import make_short as ms
from make_short import W, H, FONT_BLACK, FONT_BOLD, font, centered, pitch_background


def fit(d, text, path, size, maxw):
    while d.textlength(text, font=font(path, size)) > maxw and size > 20:
        size -= 2
    return font(path, size)


def team_badge(d, x0, x1, y, name, colors):
    colors = [tuple(c) for c in colors]
    d.rounded_rectangle([x0, y, x1, y + 120], radius=30, fill=colors[0])
    d.rounded_rectangle([x0, y + 96, x1, y + 120], radius=12, fill=colors[1])
    f = fit(d, name, FONT_BLACK, 56, x1 - x0 - 40)
    w = d.textlength(name, font=f)
    d.text(((x0 + x1 - w) / 2, y + 22), name, font=f, fill=colors[2])


def card(spec, sc, out_png, base_dir):
    img = pitch_background()
    d = ImageDraw.Draw(img)
    A, B = spec["home"], spec["away"]
    # üst bant
    d.rounded_rectangle([70, 150, W - 70, 300], radius=36, fill=(255, 204, 0))
    bf = fit(d, spec["banner"], FONT_BLACK, 70, W - 220)
    centered(d, 225 - bf.size * 0.6, spec["banner"], bf, (20, 20, 20))
    t = sc["type"]
    white = (255, 255, 255)
    if t in ("rows", "h2h", "facts") and sc.get("heading"):
        centered(d, 360, sc["heading"], fit(d, sc["heading"], FONT_BLACK, 72, W - 160), white, stroke=5)
    if t == "title":
        team_badge(d, 110, W - 110, 520, A["name"], A["colors"])
        centered(d, 690, "VS", font(FONT_BLACK, 150), (255, 204, 0), stroke=8)
        team_badge(d, 110, W - 110, 900, B["name"], B["colors"])
        y = 1110
        for ln in sc["lines"]:
            centered(d, y, ln, fit(d, ln, FONT_BLACK, 76, W - 160), white, stroke=5)
            y += 100
    elif t == "rows":
        team_badge(d, 80, 500, 480, A["short"], A["colors"])
        team_badge(d, 580, 1000, 480, B["short"], B["colors"])
        y = 680
        for label, a, b, better in sc["rows"]:
            d.rounded_rectangle([80, y, 1000, y + 150], radius=28, fill=(0, 0, 0, 0), outline=None)
            d.rounded_rectangle([80, y, 1000, y + 150], radius=28, fill=(15, 40, 25))
            lf = font(FONT_BOLD, 40)
            centered(d, y + 12, label, lf, (200, 230, 210))
            for val, cx, win in ((a, 290, better == "a"), (b, 790, better == "b")):
                vf = font(FONT_BLACK, 84)
                w = d.textlength(str(val), font=vf)
                d.text((cx - w / 2, y + 52), str(val), font=vf, fill=(255, 204, 0) if win else white)
            y += 175
    elif t == "h2h":
        y = 520
        for big, small, col in sc["boxes"]:
            d.rounded_rectangle([110, y, W - 110, y + 230], radius=34, fill=tuple(col))
            centered(d, y + 20, big, fit(d, big, FONT_BLACK, 110, W - 300), white, stroke=4)
            centered(d, y + 160, small, fit(d, small, FONT_BOLD, 46, W - 300), white)
            y += 260
        for ln in sc.get("lines", []):
            centered(d, y + 10, ln, fit(d, ln, FONT_BLACK, 60, W - 160), white, stroke=5)
            y += 85
    elif t == "facts":
        y = 520
        for title, body, col in sc["facts"]:
            d.rounded_rectangle([80, y, W - 80, y + 330], radius=34, fill=tuple(col))
            centered(d, y + 30, title, fit(d, title, FONT_BLACK, 64, W - 220), white, stroke=4)
            import textwrap
            yy = y + 130
            for ln in textwrap.wrap(body, 26):
                centered(d, yy, ln, font(FONT_BOLD, 56), white)
                yy += 70
            y += 370
    elif t == "outro":
        y = 760
        for ln in sc["lines"]:
            centered(d, y, ln, fit(d, ln, FONT_BLACK, 120, W - 160), white, stroke=7)
            y += 150
    centered(d, H - 260, spec["handle"], font(FONT_BOLD, 54), white)
    img.convert("RGB").save(out_png)


ms.card = card
if __name__ == "__main__":
    ms.main(sys.argv[1])
