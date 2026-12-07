"""Geri sayımlı "Top 10" sıralama Shorts'u üretir (1080x1920).

Akış: spec.json -> ElevenLabs (klon ses, zaman damgalı) -> PIL ile arka plan + kayan oyuncu kartı
-> ffmpeg (kart sağdan kayarak girer) -> müzik + ses miksajı.

Kullanım:  python3 tools/make_ranking.py shorts/sira-001-bjk-forma/spec.json
"""
import json
import subprocess
import sys
from pathlib import Path

from PIL import Image, ImageDraw, ImageFilter, ImageFont, ImageOps

sys.path.insert(0, str(Path(__file__).parent))
from make_short import SETTINGS, tts, abone_ekle  # noqa: E402

W, H, FPS = 1080, 1920, 30
F_BLACK = "/usr/share/fonts/opentype/inter/InterDisplay-Black.otf"
F_BOLD = "/usr/share/fonts/opentype/inter/Inter-Bold.otf"
F_SEMI = "/usr/share/fonts/opentype/inter/Inter-SemiBold.otf"

CLUBS = {
    "tr": {"a": (14, 16, 24), "b": (40, 44, 60), "accent": (255, 204, 0), "badge": (255, 204, 0)},  # (koyu, açık/vurgu, metin rengi vurgusu)
    "bjk": {"a": (12, 12, 14), "b": (58, 58, 64), "accent": (255, 255, 255), "badge": (230, 30, 40)},
    "gs": {"a": (120, 8, 24), "b": (168, 22, 38), "accent": (253, 185, 19), "badge": (253, 185, 19)},
    "fb": {"a": (10, 22, 64), "b": (24, 44, 110), "accent": (255, 221, 0), "badge": (255, 221, 0)},
    "ts": {"a": (88, 12, 40), "b": (120, 22, 56), "accent": (110, 190, 240), "badge": (110, 190, 240)},
}

ONES = ["", "bir", "iki", "üç", "dört", "beş", "altı", "yedi", "sekiz", "dokuz"]
TENS = ["", "on", "yirmi", "otuz", "kırk", "elli", "altmış", "yetmiş", "seksen", "doksan"]
ORD = {1: "Birinci", 2: "İkinci", 3: "Üçüncü", 4: "Dördüncü", 5: "Beşinci", 6: "Altıncı",
       7: "Yedinci", 8: "Sekizinci", 9: "Dokuzuncu", 10: "Onuncu"}


def words(n):
    """Türkçe sayı okunuşu (0-9999)."""
    if n == 0:
        return "sıfır"
    out = []
    th, n = divmod(n, 1000)
    if th:
        out.append("bin" if th == 1 else words(th) + " bin")
    h, n = divmod(n, 100)
    if h:
        out.append("yüz" if h == 1 else ONES[h] + " yüz")
    t, o = divmod(n, 10)
    if t:
        out.append(TENS[t])
    if o:
        out.append(ONES[o])
    return " ".join(out)


def f(path, size):
    return ImageFont.truetype(path, size)


def fit_font(d, text, path, size, max_w):
    while d.textlength(text, font=f(path, size)) > max_w and size > 20:
        size -= 2
    return f(path, size)


def center(d, y, text, fnt, fill, stroke=0, sfill=(0, 0, 0)):
    w = d.textlength(text, font=fnt)
    d.text(((W - w) / 2, y), text, font=fnt, fill=fill, stroke_width=stroke, stroke_fill=sfill)


def background(spec, active=None, total=10):
    c = CLUBS[spec["club"]]
    img = Image.new("RGB", (W, H))
    px = img.load()
    for y in range(H):
        k = y / H
        col = tuple(int(c["b"][i] * (1 - k) + c["a"][i] * k) for i in range(3))
        for x in range(W):
            px[x, y] = col
    over = Image.new("RGBA", (W, H), (0, 0, 0, 0))
    o = ImageDraw.Draw(over)
    for x in range(-H, W, 90):  # ince çapraz çizgiler
        o.line([(x, H), (x + H, 0)], fill=(255, 255, 255, 10), width=28)
    img = Image.alpha_composite(img.convert("RGBA"), over)
    d = ImageDraw.Draw(img)
    # Başlık
    center(d, 120, spec["title1"], fit_font(d, spec["title1"], F_BLACK, 62, W - 120), (255, 255, 255))
    center(d, 200, spec["title2"], fit_font(d, spec["title2"], F_BLACK, 86, W - 100), c["accent"])
    center(d, 318, spec["subtitle"], f(F_SEMI, 36), (225, 225, 225))
    # İlerleme noktaları
    if active is not None:
        gap = 70
        x0 = W / 2 - gap * (total - 1) / 2
        for i in range(total):
            r = total - i  # soldan sağa 10 ... 1
            x = x0 + i * gap
            on = r >= active
            fill = c["badge"] if r == active else ((255, 255, 255) if on else (255, 255, 255, 60))
            rad = 22 if r == active else 15
            d.ellipse([x - rad, 1620 - rad, x + rad, 1620 + rad], fill=fill)
    # Alt bilgi
    center(d, 1700, spec.get("source_note", "Veri: Wikipedia • Foto: Wikimedia Commons"),
           f(F_SEMI, 30), (210, 210, 210))
    center(d, 1760, spec["handle"], f(F_BOLD, 48), (255, 255, 255))
    return img


def silhouette(size, color):
    w, h = size
    img = Image.new("RGB", size, tuple(max(0, v - 25) for v in color))
    d = ImageDraw.Draw(img)
    fg = tuple(min(255, v + 45) for v in color)
    d.ellipse([w / 2 - 120, h * 0.18, w / 2 + 120, h * 0.18 + 240], fill=fg)
    d.rounded_rectangle([w / 2 - 260, h * 0.18 + 270, w / 2 + 260, h + 200], radius=200, fill=fg)
    return img


def photo_panel(base, item, size, color):
    pw, ph = size
    p = item.get("photo")
    if not p or not (base / p).exists():
        return silhouette(size, color)
    try:
        src = Image.open(base / p).convert("RGB")
    except OSError:
        print(f"UYARI: fotoğraf okunamadı, siluet kullanıldı: {p}")
        return silhouette(size, color)
    if item.get("crop"):  # oran olarak [x0, y0, x1, y1]
        x0, y0, x1, y1 = item["crop"]
        src = src.crop((int(x0 * src.width), int(y0 * src.height), int(x1 * src.width), int(y1 * src.height)))
    if item.get("bw"):
        src = ImageOps.grayscale(src).convert("RGB")
    # Bulanık dolgu + tam görünen fotoğraf (yüzler kesilmesin)
    bg = ImageOps.fit(src, size, Image.LANCZOS, centering=(0.5, 0.3)).filter(ImageFilter.GaussianBlur(30))
    bg = Image.alpha_composite(bg.convert("RGBA"), Image.new("RGBA", size, (0, 0, 0, 90)))
    s = min(pw / src.width, ph / src.height)
    if src.width * s < pw * 0.75:  # dar foto: genişliğe biraz daha yakınlaş
        s = min(pw * 0.75 / src.width, 1.6 * ph / src.height)
    fg = src.resize((round(src.width * s), round(src.height * s)), Image.LANCZOS)
    top = 0 if fg.height > ph else (ph - fg.height) // 2
    crop_top = int(max(0, fg.height - ph) * item.get("focus_y", 0.15))
    fg = fg.crop((0, crop_top, fg.width, crop_top + min(ph, fg.height)))
    bg.paste(fg, ((pw - fg.width) // 2, top))
    return bg.convert("RGB")


def card(spec, item, base):
    c = CLUBS[item.get("club", spec["club"])]
    cw, chh = 960, 1110
    img = Image.new("RGBA", (cw, chh), (0, 0, 0, 0))
    mask = Image.new("L", (cw, chh), 0)
    ImageDraw.Draw(mask).rounded_rectangle([0, 0, cw, chh], radius=46, fill=255)
    body = Image.new("RGBA", (cw, chh), (18, 18, 22, 255))
    ph = 760
    body.paste(photo_panel(base, item, (cw, ph), c["b"]), (0, 0))
    # Fotoğrafın altına yumuşak geçiş
    grad = Image.new("RGBA", (cw, 220), (0, 0, 0, 0))
    gd = ImageDraw.Draw(grad)
    for y in range(220):
        gd.line([(0, y), (cw, y)], fill=(18, 18, 22, int(255 * y / 220)))
    body.alpha_composite(grad, (0, ph - 220))
    img.paste(body, (0, 0), mask)
    d = ImageDraw.Draw(img)
    d.rounded_rectangle([1, 1, cw - 2, chh - 2], radius=46, outline=c["badge"], width=6)
    # Sıra rozeti
    rank = item.get("label", f"#{item['rank']}")
    d.rounded_rectangle([30, 30, 30 + 64 + d.textlength(rank, font=f(F_BLACK, 96)), 160],
                        radius=34, fill=c["badge"])
    tc = (15, 15, 15) if sum(c["badge"]) > 380 else (255, 255, 255)
    d.text((62, 34), rank, font=f(F_BLACK, 96), fill=tc)
    if item.get("flag"):
        fl = item["flag"]
        fw = d.textlength(fl, font=f(F_BOLD, 40))
        d.rounded_rectangle([cw - fw - 80, 40, cw - 30, 110], radius=24, fill=(0, 0, 0, 170))
        d.text((cw - fw - 55, 50), fl, font=f(F_BOLD, 40), fill=(255, 255, 255))
    # İsim + yıllar
    name = item["name"].upper()
    nf = fit_font(d, name, F_BLACK, 84, 560)
    d.text((44, ph + 30), name, font=nf, fill=(255, 255, 255))
    d.text((48, ph + 160), item.get("years", ""), font=f(F_SEMI, 44), fill=(200, 200, 200))
    # İstatistik kutusu
    bx0, by0, bx1, by1 = cw - 330, ph + 10, cw - 30, chh - 40
    d.rounded_rectangle([bx0, by0, bx1, by1], radius=30, fill=c["badge"])
    num = str(item["stat"])
    nfnt = fit_font(d, num, F_BLACK, 150, bx1 - bx0 - 30)
    nw = d.textlength(num, font=nfnt)
    d.text((bx0 + (bx1 - bx0 - nw) / 2, by0 + 40), num, font=nfnt, fill=tc)
    unit = item.get("unit", spec["unit"])
    uw = d.textlength(unit, font=f(F_BLACK, 54))
    d.text((bx0 + (bx1 - bx0 - uw) / 2, by1 - 100), unit, font=f(F_BLACK, 54), fill=tc)
    if item.get("caption"):
        d.text((48, ph + 240), item["caption"], font=fit_font(d, item["caption"], F_SEMI, 36, 560), fill=c["accent"])
    return img


def intro_card(spec):
    c = CLUBS[spec["club"]]
    img = Image.new("RGBA", (960, 1110), (0, 0, 0, 0))
    d = ImageDraw.Draw(img)
    d.rounded_rectangle([0, 0, 960, 1110], radius=46, fill=(18, 18, 22, 235), outline=c["badge"], width=6)
    y = 240
    for ln in spec["intro_big"]:
        fnt = fit_font(d, ln, F_BLACK, 120, 860)
        w = d.textlength(ln, font=fnt)
        d.text(((960 - w) / 2, y), ln, font=fnt, fill=(255, 255, 255))
        y += 150
    q = spec.get("intro_question", "1 numara kim? Yoruma yaz!")
    fnt = fit_font(d, q, F_BLACK, 64, 860)
    w = d.textlength(q, font=fnt)
    d.rounded_rectangle([(960 - w) / 2 - 30, 840, (960 + w) / 2 + 30, 950], radius=40, fill=c["badge"])
    d.text(((960 - w) / 2, 855), q, font=fnt, fill=(15, 15, 15) if sum(c["badge"]) > 380 else (255, 255, 255))
    return img


def outro_card(spec):
    c = CLUBS[spec["club"]]
    img = Image.new("RGBA", (960, 1110), (0, 0, 0, 0))
    d = ImageDraw.Draw(img)
    d.rounded_rectangle([0, 0, 960, 1110], radius=46, fill=(18, 18, 22, 235), outline=c["badge"], width=6)
    items = sorted(spec["items"], key=lambda i: i["rank"], reverse=spec.get("outro_desc", False))
    rowh = min(92, 900 // len(items))
    y = 40 + max(0, (900 - rowh * len(items)) / 2)
    labels = [it.get("label", f"#{it['rank']}").lstrip("#") + ("." if "label" not in it else "") for it in items]
    lx = 40 + max(d.textlength(lb, font=f(F_BLACK, 52)) for lb in labels) + 30
    for it, lb in zip(items, labels):
        top = it["rank"] == 1 and "label" not in it
        d.text((40, y), lb, font=f(F_BLACK, 52), fill=CLUBS[it.get("club", spec["club"])]["badge"])
        nm = it["name"]
        s = f"{it['stat']} {it.get('unit', '')}".strip()
        sw = d.textlength(s, font=f(F_BLACK, 52))
        d.text((lx, y), nm, font=fit_font(d, nm, F_BOLD, 52, 920 - sw - lx - 20),
               fill=(255, 255, 255) if not top else c["accent"])
        d.text((920 - sw, y), s, font=f(F_BLACK, 52), fill=(255, 255, 255))
        y += rowh
    q = spec.get("outro_question", "Listede eksik var mı? Yoruma yaz!")
    fnt = fit_font(d, q, F_BLACK, 52, 880)
    w = d.textlength(q, font=fnt)
    d.rounded_rectangle([(960 - w) / 2 - 24, 975, (960 + w) / 2 + 24, 1070], radius=36, fill=c["badge"])
    d.text(((960 - w) / 2, 990), q, font=fnt, fill=(15, 15, 15) if sum(c["badge"]) > 380 else (255, 255, 255))
    return img


def run(cmd):
    r = subprocess.run(cmd, stdout=subprocess.DEVNULL, stderr=subprocess.PIPE)
    if r.returncode:
        raise SystemExit(r.stderr.decode()[-2000:])


def item_say(spec, it):
    if it.get("say"):
        return it["say"]
    return f"{ORD[it['rank']]} sırada... {it['name']}! {words(it['stat'])} {spec['unit_word']}."


def main(spec_path):
    spec_path = Path(spec_path)
    base = spec_path.parent
    spec = json.loads(spec_path.read_text(encoding="utf-8"))
    work = base / "build"
    work.mkdir(exist_ok=True)
    items = sorted(spec["items"], key=lambda i: -i["rank"])  # 10 -> 1

    tag = spec.get("tone_tag", "[excited]")
    says = [spec["intro_say"]] + [item_say(spec, it) for it in items] + [abone_ekle(spec, spec["outro_say"])]
    offsets, parts, pos = [], [], 0
    for s in says:
        s = f"{tag} {s}".strip()
        offsets.append(pos)
        parts.append(s)
        pos += len(s) + 1
    text = " ".join(parts)
    mp3, cache = work / "voice.mp3", work / "alignment.json"
    if mp3.exists() and cache.exists() and json.loads(cache.read_text())["text"] == text:
        align = json.loads(cache.read_text())["alignment"]
    else:
        align = tts(text, spec.get("voice_id", SETTINGS["voice_id"]), mp3, None, "eleven_v3")
        if len(align["characters"]) != len(text):
            print(f"UYARI: zamanlama {len(align['characters'])} karakter, metin {len(text)}")
        cache.write_text(json.dumps({"text": text, "alignment": align}))
    starts = align["character_start_times_seconds"]
    dur = float(subprocess.check_output(
        ["ffprobe", "-v", "error", "-show_entries", "format=duration", "-of", "csv=p=0", str(mp3)]))
    tail = 1.2
    times = [0.0] + [max(0.0, starts[o] - 0.15) for o in offsets[1:]] + [dur + tail]

    total = len(items)
    scenes = [(background(spec), intro_card(spec))]
    scenes += [(background(spec, it["rank"], total), card(spec, it, base)) for it in items]
    scenes += [(background(spec), outro_card(spec))]

    segs = []
    for i, (bg, fg) in enumerate(scenes):
        bgp, fgp = work / f"bg{i:02d}.png", work / f"fg{i:02d}.png"
        bg.convert("RGB").save(bgp)
        fg.save(fgp)
        length = times[i + 1] - times[i]
        mp4 = work / f"s{i:02d}.mp4"
        # Kart sağdan kayarak girer (ease-out), sonra çok hafif büyür
        x = "60+1080*pow(max(0\\,1-t/0.45)\\,3)"
        run(["ffmpeg", "-y", "-loop", "1", "-t", f"{length:.3f}", "-i", str(bgp),
             "-loop", "1", "-t", f"{length:.3f}", "-i", str(fgp), "-filter_complex",
             f"[0:v]fps={FPS},format=rgba[b];[1:v]fps={FPS},format=rgba[c];"
             f"[b][c]overlay=x='{x}':y=470:shortest=1,format=yuv420p[v]",
             "-map", "[v]", "-r", str(FPS), "-c:v", "libx264", "-preset", "veryfast", "-crf", "20",
             "-t", f"{length:.3f}", str(mp4)])
        segs.append(mp4)

    lst = work / "list.txt"
    lst.write_text("".join(f"file '{p.name}'\n" for p in segs))
    silent = work / "video.mp4"
    run(["ffmpeg", "-y", "-f", "concat", "-safe", "0", "-i", str(lst), "-c", "copy", str(silent)])
    out = base / spec["output"]
    full = dur + tail
    mvol = spec.get("music_volume", 0.12)
    run(["ffmpeg", "-y", "-i", str(silent), "-i", str(mp3),
         "-stream_loop", "-1", "-i", str(base / spec["music"]), "-filter_complex",
         f"[1:a]{spec.get('voice_fx', SETTINGS['voice_fx'])},apad[v];"
         f"[2:a]volume={mvol},afade=t=out:st={full - 1.5:.2f}:d=1.5[m];"
         "[v][m]amix=inputs=2:duration=first:normalize=0,loudnorm=I=-14:TP=-1.5[a]",
         "-map", "0:v", "-map", "[a]", "-c:v", "copy", "-c:a", "aac", "-b:a", "192k",
         "-t", f"{full:.2f}", str(out)])
    print(f"OK {out}  süre={full:.1f} sn  karakter={len(text)}")


if __name__ == "__main__":
    main(sys.argv[1])
