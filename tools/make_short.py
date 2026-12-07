"""Bir Shorts videosunu spec.json dosyasından üretir.

Akış: metin -> ElevenLabs (klonlanmış ses, zaman damgalı) -> sahne kartları (PIL)
-> ffmpeg ile 1080x1920 dikey MP4.

Kullanım:  python3 tools/make_short.py shorts/001-hagi/spec.json
ElevenLabs anahtarı ağ proxy'si tarafından eklenir; koda anahtar yazılmaz.
"""
import base64
import json
import subprocess
import sys
import textwrap
import urllib.request
from pathlib import Path

from PIL import Image, ImageDraw, ImageFont

W, H, FPS = 1080, 1920, 30
FONT_BLACK = "/usr/share/fonts/opentype/inter/InterDisplay-Black.otf"
FONT_BOLD = "/usr/share/fonts/opentype/inter/Inter-Bold.otf"
EL_URL = "https://api.elevenlabs.io/v1/text-to-speech/{voice}/with-timestamps"
SETTINGS = json.loads((Path(__file__).parent / "ayarlar.json").read_text(encoding="utf-8"))


DEFAULT_VOICE = {"stability": 0.28, "similarity_boost": 0.9, "style": 0.65,
                 "use_speaker_boost": True, "speed": 1.05}


def tts(text, voice_id, out_mp3, settings=None, model="eleven_v3"):
    body = {"text": text, "model_id": model}
    if model != "eleven_v3":  # v3 tonu metindeki [excited] gibi etiketlerden alır
        body["voice_settings"] = settings or DEFAULT_VOICE
    body = json.dumps(body).encode()
    req = urllib.request.Request(
        EL_URL.format(voice=voice_id), data=body, method="POST",
        headers={"Content-Type": "application/json", "xi-api-key": "proxy-injected"},
    )
    with urllib.request.urlopen(req, timeout=180) as r:
        data = json.load(r)
    out_mp3.write_bytes(base64.b64decode(data["audio_base64"]))
    return data["alignment"]


def font(path, size):
    return ImageFont.truetype(path, size)


def pitch_background():
    img = Image.new("RGB", (W, H))
    d = ImageDraw.Draw(img)
    stripe = H // 10
    for i in range(10):
        d.rectangle([0, i * stripe, W, (i + 1) * stripe],
                    fill=(22, 92, 48) if i % 2 == 0 else (27, 104, 55))
    line = (255, 255, 255, 70)
    over = Image.new("RGBA", (W, H), (0, 0, 0, 0))
    o = ImageDraw.Draw(over)
    o.rectangle([60, 60, W - 60, H - 60], outline=line, width=8)
    o.line([60, H // 2, W - 60, H // 2], fill=line, width=8)
    o.ellipse([W // 2 - 220, H // 2 - 220, W // 2 + 220, H // 2 + 220], outline=line, width=8)
    o.rectangle([W // 2 - 300, 60, W // 2 + 300, 380], outline=line, width=8)
    o.rectangle([W // 2 - 300, H - 380, W // 2 + 300, H - 60], outline=line, width=8)
    img = Image.alpha_composite(img.convert("RGBA"), over)
    shade = Image.new("RGBA", (W, H), (0, 0, 0, 110))
    return Image.alpha_composite(img, shade)


def photo_background(path, block, fit_top=None):
    """Fotoğrafı 9:16 doldurur; block>1 ise mozaik (piksel) uygular, sonra karartır.
    fit_top verilirse fotoğraf tam genişlikte o yüksekliğe yerleşir, boşluk bulanık dolguyla kapanır."""
    from PIL import ImageFilter
    src = Image.open(path).convert("RGB")
    scale = max(W / src.width, H / src.height)
    big = src.resize((round(src.width * scale), round(src.height * scale)), Image.LANCZOS)
    left, top = (big.width - W) // 2, (big.height - H) // 2
    img = big.crop((left, top, left + W, top + H))
    if fit_top is not None:
        img = img.filter(ImageFilter.GaussianBlur(40))
        fw = W
        fitted = src.resize((fw, round(src.height * fw / src.width)), Image.LANCZOS)
        img.paste(fitted, (0, fit_top))
    if block > 1:
        small = img.resize((max(1, W // block), max(1, H // block)), Image.BILINEAR)
        img = small.resize((W, H), Image.NEAREST)
    shade = Image.new("RGBA", (W, H), (0, 0, 0, 120))
    return Image.alpha_composite(img.convert("RGBA"), shade)


def centered(d, y, text, fnt, fill, stroke=0):
    w = d.textlength(text, font=fnt)
    d.text(((W - w) / 2, y), text, font=fnt, fill=fill,
           stroke_width=stroke, stroke_fill=(0, 0, 0))


def card(spec, scene, out_png, base_dir):
    if spec.get("photo"):
        img = photo_background(base_dir / spec["photo"], scene.get("mosaic", 1),
                               spec.get("photo_top"))
    else:
        img = pitch_background()
    d = ImageDraw.Draw(img)
    # Üst bant
    d.rounded_rectangle([70, 150, W - 70, 330], radius=36, fill=(255, 204, 0))
    bsize = 76
    while d.textlength(spec["banner"], font=font(FONT_BLACK, bsize)) > W - 220:
        bsize -= 2
    centered(d, 240 - bsize * 0.6, spec["banner"], font(FONT_BLACK, bsize), (20, 20, 20))
    # Etiket
    if scene.get("label"):
        lf = font(FONT_BLACK, 64)
        lw = d.textlength(scene["label"], font=lf)
        d.rounded_rectangle([(W - lw) / 2 - 40, 620, (W + lw) / 2 + 40, 730],
                            radius=55, fill=(255, 255, 255))
        centered(d, 635, scene["label"], lf, (22, 92, 48))
    # Ana metin
    big = scene.get("big", "")
    size = scene.get("size", 92)
    lines = textwrap.wrap(big, width=scene.get("wrap", 16))
    fnt = font(FONT_BLACK, size)
    total = len(lines) * int(size * 1.2)
    y = 1000 - total / 2 + 80
    for ln in lines:
        centered(d, y, ln, fnt, (255, 255, 255), stroke=6)
        y += int(size * 1.2)
    # Alt imza
    centered(d, H - 260, spec["handle"], font(FONT_BOLD, 54), (255, 255, 255))
    img.convert("RGB").save(out_png)


def run(cmd):
    subprocess.run(cmd, check=True, stdout=subprocess.DEVNULL, stderr=subprocess.PIPE)


ABONE_SAY = "Kanala destek için abone olmayı unutmayın!"


def abone_ekle(spec, say):
    """Her Short'un son cümlesine abone çağrısı ekler (spec'te "abone_cagrisi": false ile kapanır)."""
    if not spec.get("abone_cagrisi", True) or "abone olmayı unutma" in say.lower():
        return say
    return f"{say.rstrip()} {spec.get('abone_say', ABONE_SAY)}"


def main(spec_path):
    spec_path = Path(spec_path)
    spec = json.loads(spec_path.read_text(encoding="utf-8"))
    work = spec_path.parent / "build"
    work.mkdir(exist_ok=True)

    # 1) Seslendirme: tüm sahneler tek seferde, karakter zaman damgalarıyla
    model = spec.get("model_id", "eleven_v3")
    tag = spec.get("tone_tag", "[excited]") if model == "eleven_v3" else ""
    offsets, parts, pos = [], [], 0
    last = len(spec["scenes"]) - 1
    for i, sc in enumerate(spec["scenes"]):
        raw = abone_ekle(spec, sc["say"]) if i == last else sc["say"]
        say = f"{tag} {raw}".strip() if tag else raw
        offsets.append(pos)
        parts.append(say)
        pos += len(say) + 1
    text = " ".join(parts)
    mp3 = work / "voice.mp3"
    cache = work / "alignment.json"
    if mp3.exists() and cache.exists() and json.loads(cache.read_text())["text"] == text:
        align = json.loads(cache.read_text())["alignment"]  # metin değişmediyse tekrar ödeme yok
    else:
        align = tts(text, spec.get("voice_id", SETTINGS["voice_id"]), mp3, spec.get("voice_settings"), model)
        if len(align["characters"]) != len(text):
            print(f"UYARI: zamanlama {len(align['characters'])} karakter, metin {len(text)}")
        cache.write_text(json.dumps({"text": text, "alignment": align}))
    starts = align["character_start_times_seconds"]
    dur = float(subprocess.check_output(
        ["ffprobe", "-v", "error", "-show_entries", "format=duration", "-of", "csv=p=0", str(mp3)]))

    # 2) Sahne süreleri
    times = [0.0] + [starts[o] for o in offsets[1:]] + [dur + 0.8]
    segs = []
    for i, sc in enumerate(spec["scenes"]):
        png = work / f"scene{i:02d}.png"
        card(spec, sc, png, spec_path.parent)
        length = times[i + 1] - times[i]
        frames = max(1, round(length * FPS))
        mp4 = work / f"scene{i:02d}.mp4"
        run(["ffmpeg", "-y", "-loop", "1", "-i", str(png), "-vf",
             f"scale=1188:2112,zoompan=z='min(zoom+0.0007,1.08)':d={frames}"
             f":x='iw/2-(iw/zoom/2)':y='ih/2-(ih/zoom/2)':s={W}x{H}:fps={FPS},format=yuv420p",
             "-frames:v", str(frames), "-c:v", "libx264", "-preset", "veryfast", str(mp4)])
        segs.append(mp4)

    # 3) Birleştir + ses
    lst = work / "list.txt"
    lst.write_text("".join(f"file '{p.name}'\n" for p in segs))
    silent = work / "video.mp4"
    run(["ffmpeg", "-y", "-f", "concat", "-safe", "0", "-i", str(lst), "-c", "copy", str(silent)])
    out = spec_path.parent / spec["output"]
    total = dur + 0.8
    if spec.get("music"):
        mvol = spec.get("music_volume", 0.14)
        run(["ffmpeg", "-y", "-i", str(silent), "-i", str(mp3),
             "-stream_loop", "-1", "-i", str(spec_path.parent / spec["music"]),
             "-filter_complex",
             f"[1:a]{spec.get('voice_fx', SETTINGS['voice_fx'])},apad,volume=1.0[v];[2:a]volume={mvol},"
             f"afade=t=out:st={total - 1.2:.2f}:d=1.2[m];"
             "[v][m]amix=inputs=2:duration=first:normalize=0[a]",
             "-map", "0:v", "-map", "[a]", "-c:v", "copy", "-c:a", "aac", "-b:a", "192k",
             "-t", f"{total:.2f}", str(out)])
    else:
        run(["ffmpeg", "-y", "-i", str(silent), "-i", str(mp3), "-c:v", "copy", "-c:a", "aac",
             "-b:a", "192k", "-af", spec.get("voice_fx", SETTINGS["voice_fx"]) + ",apad", "-shortest", str(out)])
    print(f"OK {out}  süre={dur + 0.8:.1f} sn  karakter={len(text)}")


if __name__ == "__main__":
    main(sys.argv[1])
