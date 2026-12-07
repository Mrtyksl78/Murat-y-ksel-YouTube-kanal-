"""Lisanslı (CC) bir maç klibinden seslendirmeli dikey Short üretir.

Kullanım: python3 tools/make_clip.py shorts/024-.../spec.json

spec:
  clip            : kaynak video (yatay)
  timeline        : [[başlangıç, bitiş, hız], ...] klipten parçalar (hız 0.5 = ağır çekim)
  title / subtitle: üst bant yazıları
  credit          : alt kaynak satırı (lisans gereği)
  clip_volume     : klibin kendi sesi (0-1); music varsa anlatım sırasındaki seviye
  music / music_volume : anlatım altı müzik (anlatım bitince söner)
  crowd_after     : anlatım bittikten sonra saha sesinin seviyesi (varsayılan 1.0)
  tail            : anlatım bittikten sonra videonun devam süresi (sn)
  scenes          : [{"say": ..., "cap": ...}]  cap = alttaki altyazı kutusu
"""
import json
import subprocess
import sys
from pathlib import Path

from PIL import Image, ImageDraw, ImageFont

sys.path.insert(0, str(Path(__file__).parent))
import make_short as ms  # noqa: E402

W, H, FPS = 1080, 1920, 30
F_BLACK = ms.FONT_BLACK
F_BOLD = ms.FONT_BOLD


def txt(d, s, y, size, fnt=F_BLACK, fill=(255, 255, 255), maxw=W - 100, stroke=6):
    f = ImageFont.truetype(fnt, size)
    while d.textlength(s, font=f) > maxw and size > 20:
        size -= 3
        f = ImageFont.truetype(fnt, size)
    x = (W - d.textlength(s, font=f)) / 2
    d.text((x + 5, y + 6), s, font=f, fill=(120, 120, 120), stroke_width=stroke, stroke_fill=(120, 120, 120))
    d.text((x, y), s, font=f, fill=fill, stroke_width=stroke, stroke_fill=(0, 0, 0))
    return f.size


def frame_png(spec, out):
    im = Image.new("RGBA", (W, H), (0, 0, 0, 0))
    d = ImageDraw.Draw(im)
    d.rounded_rectangle([50, 150, W - 50, 470], 40, fill=(0, 220, 205, 140), outline=(0, 0, 0), width=6)
    txt(d, spec["title"], 195, 120)
    txt(d, spec["subtitle"], 355, 56)
    txt(d, spec.get("handle", "@mrtyksl"), 1735, 52, fnt=F_BOLD, stroke=4)
    txt(d, spec["credit"], 1815, 30, fnt=F_BOLD, fill=(220, 220, 220), stroke=3)
    im.save(out)


def cap_png(text, out):
    im = Image.new("RGBA", (W, H), (0, 0, 0, 0))
    d = ImageDraw.Draw(im)
    lines = text.split("\n")
    size = 78
    top = 1300
    hgt = len(lines) * (size + 22) + 50
    d.rounded_rectangle([50, top, W - 50, top + hgt], 36, fill=(0, 0, 0, 150))
    y = top + 30
    for ln in lines:
        txt(d, ln, y, size)
        y += size + 22
    im.save(out)


def run(cmd):
    subprocess.run(cmd, check=True, stdout=subprocess.DEVNULL, stderr=subprocess.PIPE)


def main(spec_path):
    spec_path = Path(spec_path)
    base = spec_path.parent
    spec = json.loads(spec_path.read_text(encoding="utf-8"))
    work = base / "build"
    work.mkdir(exist_ok=True)

    # 1) Seslendirme (önbellekli)
    tag = spec.get("tone_tag", "[excited]")
    offsets, parts, pos = [], [], 0
    last = len(spec["scenes"]) - 1
    for i, sc in enumerate(spec["scenes"]):
        s = f"{tag} {ms.abone_ekle(spec, sc['say']) if i == last else sc['say']}".strip()
        offsets.append(pos)
        parts.append(s)
        pos += len(s) + 1
    text = " ".join(parts)
    mp3, cache = work / "voice.mp3", work / "alignment.json"
    if mp3.exists() and cache.exists() and json.loads(cache.read_text())["text"] == text:
        align = json.loads(cache.read_text())["alignment"]
    else:
        align = ms.tts(text, ms.SETTINGS["voice_id"], mp3)
        cache.write_text(json.dumps({"text": text, "alignment": align}))
    starts = align["character_start_times_seconds"]
    dur = float(subprocess.check_output(
        ["ffprobe", "-v", "error", "-show_entries", "format=duration", "-of", "csv=p=0", str(mp3)]))
    total = dur + spec.get("tail", 0.8)
    times = [0.0] + [starts[o] for o in offsets[1:]] + [total]

    # 2) Grafikler
    frame_png(spec, work / "frame.png")
    for i, sc in enumerate(spec["scenes"]):
        cap_png(sc["cap"], work / f"cap{i}.png")

    # 3) Klip zaman çizelgesi
    clip = str(base / spec["clip"])
    tl = spec["timeline"]
    chains, labels = [], []
    for i, (a, b, sp) in enumerate(tl):
        chains.append(f"[0:v]trim={a}:{b},setpts=(PTS-STARTPTS)/{sp},fps={FPS}[p{i}]")
        labels.append(f"[p{i}]")
    fc = ";".join(chains)
    fc += f";{''.join(labels)}concat=n={len(tl)}:v=1:a=0,tpad=stop_mode=clone:stop_duration=60,split[bg0][fg0]"
    fc += (";[bg0]scale=-2:1920,crop=1080:1920,boxblur=24:2,eq=brightness=-0.22[bg]"
           ";[fg0]scale=1080:-2[fg];[bg][fg]overlay=0:620[v0]")
    inputs = ["-i", clip, "-loop", "1", "-i", str(work / "frame.png")]
    fc += ";[v0][1:v]overlay=0:0[v1]"
    last = "v1"
    for i in range(len(spec["scenes"])):
        inputs += ["-loop", "1", "-i", str(work / f"cap{i}.png")]
        fc += (f";[{last}][{i + 2}:v]overlay=0:0:enable='between(t,{times[i]:.2f},{times[i + 1]:.2f})'[c{i}]")
        last = f"c{i}"
    na = len(spec["scenes"]) + 2
    inputs += ["-i", str(mp3)]
    cv = spec.get("clip_volume", 0.25)
    mix = ["[va]", "[ca]"]
    if spec.get("music"):
        # Anlatım boyunca müzik + kısık saha sesi; anlatım bitince müzik söner, saha sesi (gol gürültüsü) öne çıkar
        T = dur + 0.1
        up = spec.get("crowd_after", 1.0)
        inputs += ["-stream_loop", "-1", "-i", str(base / spec["music"])]
        clip_vol = (f"volume='if(lt(t,{T:.2f}),{cv},if(lt(t,{T + 0.8:.2f}),"
                    f"{cv}+({up}-{cv})*(t-{T:.2f})/0.8,{up}))':eval=frame")
        music = (f";[{na + 1}:a]volume={spec.get('music_volume', 0.14)},"
                 f"afade=t=out:st={T:.2f}:d=1.2,atrim=0:{total:.2f}[ma]")
        mix.append("[ma]")
    else:
        clip_vol, music = f"volume={cv}", ""
    fc += (f";[{last}]format=yuv420p[vout]"
           f";[{na}:a]{ms.SETTINGS['voice_fx']},apad[va]"
           f";[0:a]{clip_vol},apad[ca]{music};{''.join(mix)}amix=inputs={len(mix)}:duration=first:normalize=0,alimiter=limit=0.79:level=false,"
           f"afade=t=out:st={total - 1:.2f}:d=1[aout]")
    out = base / spec["output"]
    run(["ffmpeg", "-y", *inputs, "-filter_complex", fc, "-map", "[vout]", "-map", "[aout]",
         "-t", f"{total:.2f}", "-r", str(FPS), "-c:v", "libx264", "-crf", "20", "-preset", "veryfast",
         "-c:a", "aac", "-b:a", "192k", "-movflags", "+faststart", str(out)])
    print(f"OK {out}  süre={total:.1f} sn  sahne başları={[round(t, 1) for t in times]}")


if __name__ == "__main__":
    main(sys.argv[1])
