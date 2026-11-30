"""Yatay (16:9) uzun video üretir: bölüm bölüm seslendirme (ElevenLabs, klon ses)
+ sahne kartları + fon müziği -> 1920x1080 MP4. Ayrıca bölüm zamanlarını yazar.

Kullanım: python3 tools/make_long.py uzun-videolar/001-metin-ali-feyyaz/spec.json
"""
import json
import subprocess
import sys
import textwrap
from pathlib import Path

from PIL import Image, ImageDraw

sys.path.insert(0, str(Path(__file__).parent))
from make_short import FONT_BLACK, FONT_BOLD, font, run, tts  # noqa: E402

W, H, FPS = 1920, 1080, 30
YELLOW, GREEN1, GREEN2 = (255, 204, 0), (22, 92, 48), (27, 104, 55)


def background():
    img = Image.new("RGB", (W, H))
    d = ImageDraw.Draw(img)
    s = W // 12
    for i in range(12):
        d.rectangle([i * s, 0, (i + 1) * s, H], fill=GREEN1 if i % 2 == 0 else GREEN2)
    over = Image.new("RGBA", (W, H), (0, 0, 0, 0))
    o = ImageDraw.Draw(over)
    c = (255, 255, 255, 60)
    o.rectangle([50, 50, W - 50, H - 50], outline=c, width=6)
    o.line([W // 2, 50, W // 2, H - 50], fill=c, width=6)
    o.ellipse([W // 2 - 180, H // 2 - 180, W // 2 + 180, H // 2 + 180], outline=c, width=6)
    img = Image.alpha_composite(img.convert("RGBA"), over)
    return Image.alpha_composite(img, Image.new("RGBA", (W, H), (0, 0, 0, 120)))


def ctext(d, y, text, fnt, fill, stroke=0):
    w = d.textlength(text, font=fnt)
    d.text(((W - w) / 2, y), text, font=fnt, fill=fill, stroke_width=stroke, stroke_fill=(0, 0, 0))


def card(spec, chapter, scene, out):
    img = background()
    d = ImageDraw.Draw(img)
    # Bölüm etiketi (sol üst)
    lf = font(FONT_BLACK, 40)
    lw = d.textlength(chapter["label"], font=lf)
    d.rounded_rectangle([80, 80, 80 + lw + 60, 150], radius=35, fill=YELLOW)
    d.text((110, 92), chapter["label"], font=lf, fill=(20, 20, 20))
    # İmza (sağ alt)
    hf = font(FONT_BOLD, 36)
    d.text((W - 80 - d.textlength(spec["handle"], font=hf), H - 120), spec["handle"], font=hf, fill=(255, 255, 255))
    if scene.get("stat"):
        ctext(d, 300, scene["stat"], font(FONT_BLACK, scene.get("stat_size", 260)), YELLOW, 8)
        lines = textwrap.wrap(scene.get("big", ""), 34)
        y = 640
        for ln in lines:
            ctext(d, y, ln, font(FONT_BLACK, 64), (255, 255, 255), 5)
            y += 80
    else:
        size = scene.get("size", 92)
        lines = textwrap.wrap(scene["big"], scene.get("wrap", 26))
        y = H / 2 - len(lines) * size * 0.6 + 20
        for ln in lines:
            ctext(d, y, ln, font(FONT_BLACK, size), (255, 255, 255), 6)
            y += int(size * 1.2)
    img.convert("RGB").save(out)


def fmt(t):
    return f"{int(t // 60):02d}:{int(t % 60):02d}"


def main(spec_path):
    spec_path = Path(spec_path)
    spec = json.loads(spec_path.read_text(encoding="utf-8"))
    work = spec_path.parent / "build"
    work.mkdir(exist_ok=True)
    tag = spec.get("tone_tag", "")
    segs, audios, chapters_out, clock = [], [], [], 0.0
    for ci, ch in enumerate(spec["chapters"]):
        offsets, parts, pos = [], [], 0
        for sc in ch["scenes"]:
            say = f"{tag} {sc['say']}".strip() if tag else sc["say"]
            offsets.append(pos)
            parts.append(say)
            pos += len(say) + 1
        text = " ".join(parts)
        mp3 = work / f"ch{ci:02d}.mp3"
        cache = work / f"ch{ci:02d}.json"
        if mp3.exists() and cache.exists() and json.loads(cache.read_text())["text"] == text:
            align = json.loads(cache.read_text())["alignment"]
        else:
            align = tts(text, spec["voice_id"], mp3, None, spec.get("model_id", "eleven_v3"))
            cache.write_text(json.dumps({"text": text, "alignment": align}))
        starts = align["character_start_times_seconds"]
        dur = float(subprocess.check_output(
            ["ffprobe", "-v", "error", "-show_entries", "format=duration", "-of", "csv=p=0", str(mp3)]))
        pad = 0.7
        times = [0.0] + [starts[o] for o in offsets[1:]] + [dur + pad]
        chapters_out.append((fmt(clock), ch["title"]))
        for si, sc in enumerate(ch["scenes"]):
            png = work / f"c{ci:02d}s{si:02d}.png"
            card(spec, ch, sc, png)
            frames = max(1, round((times[si + 1] - times[si]) * FPS))
            mp4 = work / f"c{ci:02d}s{si:02d}.mp4"
            run(["ffmpeg", "-y", "-loop", "1", "-i", str(png), "-vf",
                 f"scale=2112:1188,zoompan=z='min(zoom+0.0004,1.06)':d={frames}"
                 f":x='iw/2-(iw/zoom/2)':y='ih/2-(ih/zoom/2)':s={W}x{H}:fps={FPS},format=yuv420p",
                 "-frames:v", str(frames), "-c:v", "libx264", "-preset", "veryfast", str(mp4)])
            segs.append(mp4)
        # bölüm sesi + sondaki kısa sessizlik
        padded = work / f"ch{ci:02d}_pad.wav"
        run(["ffmpeg", "-y", "-i", str(mp3), "-af", f"apad=pad_dur={pad}", "-ar", "44100", "-ac", "2", str(padded)])
        audios.append(padded)
        clock += dur + pad

    (work / "v.txt").write_text("".join(f"file '{p.name}'\n" for p in segs))
    (work / "a.txt").write_text("".join(f"file '{p.name}'\n" for p in audios))
    run(["ffmpeg", "-y", "-f", "concat", "-safe", "0", "-i", str(work / "v.txt"), "-c", "copy", str(work / "video.mp4")])
    run(["ffmpeg", "-y", "-f", "concat", "-safe", "0", "-i", str(work / "a.txt"), "-c", "pcm_s16le", str(work / "voice.wav")])
    out = spec_path.parent / spec["output"]
    mvol = spec.get("music_volume", 0.10)
    run(["ffmpeg", "-y", "-i", str(work / "video.mp4"), "-i", str(work / "voice.wav"),
         "-stream_loop", "-1", "-i", str(spec_path.parent / spec["music"]),
         "-filter_complex",
         f"[2:a]volume={mvol},afade=t=out:st={clock - 2:.2f}:d=2[m];"
         "[1:a][m]amix=inputs=2:duration=first:normalize=0[a]",
         "-map", "0:v", "-map", "[a]", "-c:v", "copy", "-c:a", "aac", "-b:a", "192k",
         "-t", f"{clock:.2f}", str(out)])
    chap = "\n".join(f"{t} {title}" for t, title in chapters_out)
    (spec_path.parent / "bolumler.txt").write_text(chap + "\n", encoding="utf-8")
    print(f"OK {out} süre={fmt(clock)}\n{chap}")


if __name__ == "__main__":
    main(sys.argv[1])
