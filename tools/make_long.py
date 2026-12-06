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
from make_short import FONT_BLACK, FONT_BOLD, SETTINGS, font, run, tts  # noqa: E402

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


def ctext(d, y, text, fnt, fill, stroke=0, cx=None):
    w = d.textlength(text, font=fnt)
    cx = W / 2 if cx is None else cx
    d.text((cx - w / 2, y), text, font=fnt, fill=fill, stroke_width=stroke, stroke_fill=(0, 0, 0))


def image_base(path):
    """Görsel arka planı: aynı görselin bulanık, karartılmış hali + sağda net kart."""
    from PIL import ImageFilter
    src = Image.open(path).convert("RGB")
    sc = max(W / src.width, H / src.height)
    bg = src.resize((round(src.width * sc), round(src.height * sc)), Image.LANCZOS)
    l, t = (bg.width - W) // 2, (bg.height - H) // 2
    bg = bg.crop((l, t, l + W, t + H)).filter(ImageFilter.GaussianBlur(30))
    bg = Image.alpha_composite(bg.convert("RGBA"), Image.new("RGBA", (W, H), (0, 0, 0, 140)))
    ch = 820
    cw = round(src.width * ch / src.height)
    if cw > 860:
        cw = 860
        ch = round(src.height * cw / src.width)
    card = src.resize((cw, ch), Image.LANCZOS)
    x, y = W - 100 - cw, (H - ch) // 2
    d = ImageDraw.Draw(bg)
    d.rounded_rectangle([x - 8, y - 8, x + cw + 8, y + ch + 8], radius=24, fill=YELLOW)
    mask = Image.new("L", (cw, ch), 0)
    ImageDraw.Draw(mask).rounded_rectangle([0, 0, cw, ch], radius=18, fill=255)
    bg.paste(card, (x, y), mask)
    return bg, x


def layers(spec, chapter, scene, base_png, label_png, text_png):
    """Üç katman: zemin (+imza), bölüm etiketi, ana yazı. Animasyon ffmpeg'de yapılır."""
    img_path = scene.get("_image_path")
    if img_path:
        img, card_x = image_base(img_path)
    else:
        img, card_x = background(), None
    img.convert("RGB").save(base_png)
    lab = Image.new("RGBA", (W, H), (0, 0, 0, 0))
    d = ImageDraw.Draw(lab)
    lf = font(FONT_BLACK, 40)
    lw = d.textlength(chapter["label"], font=lf)
    d.rounded_rectangle([80, 80, 80 + lw + 60, 150], radius=35, fill=YELLOW)
    d.text((110, 92), chapter["label"], font=lf, fill=(20, 20, 20))
    hf = font(FONT_BOLD, 36)
    d.text((80, H - 110), spec["handle"], font=hf, fill=(255, 255, 255))
    if scene.get("note"):  # örn. görüntü kaynağı / "temsili görüntü"
        nf = font(FONT_BOLD, 28)
        nw = d.textlength(scene["note"], font=nf)
        d.rounded_rectangle([W - 80 - nw - 30, H - 118, W - 80, H - 68], radius=12, fill=(0, 0, 0, 160))
        d.text((W - 80 - nw - 15, H - 110), scene["note"], font=nf, fill=(230, 230, 230))
    lab.save(label_png)
    txt = Image.new("RGBA", (W, H), (0, 0, 0, 0))
    d = ImageDraw.Draw(txt)
    if scene.get("stat"):
        cx = None if card_x is None else card_x / 2 + 20
        ssize = scene.get("stat_size", 260)
        if card_x is not None:  # fotoğraf kartı varsa rakam soldaki alana sığsın
            while d.textlength(scene["stat"], font=font(FONT_BLACK, ssize)) > card_x - 140 and ssize > 80:
                ssize -= 6
        ctext(d, 300 + (260 - ssize) * 0.5, scene["stat"], font(FONT_BLACK, ssize), YELLOW, 8, cx=cx)
        y = 640
        for ln in textwrap.wrap(scene.get("big", ""), 34 if card_x is None else 26):
            ctext(d, y, ln, font(FONT_BLACK, 64), (255, 255, 255), 5, cx=cx)
            y += 80
    elif card_x is not None:
        size = min(scene.get("size", 74), 74)
        lines = textwrap.wrap(scene["big"], 19)
        y = H / 2 - len(lines) * size * 0.6 + 20
        for ln in lines:
            ctext(d, y, ln, font(FONT_BLACK, size), (255, 255, 255), 6, cx=card_x / 2 + 20)
            y += int(size * 1.2)
    else:
        size = scene.get("size", 92)
        lines = textwrap.wrap(scene["big"], scene.get("wrap", 26))
        y = H / 2 - len(lines) * size * 0.6 + 20
        for ln in lines:
            ctext(d, y, ln, font(FONT_BLACK, size), (255, 255, 255), 6)
            y += int(size * 1.2)
    txt.save(text_png)


def render_scene(base_png, label_png, text_png, frames, is_stat, animate_label, out, broll=None, broll_start=0.0,
                 fit=False, dim=0.35):
    """Zemin: yavaş yakınlaşma. Etiket: soldan kayarak girer. Yazı: aşağıdan kayıp belirir;
    rakam kartı: büyüyerek belirir."""
    dur = frames / FPS
    lab_x = "if(lt(t,0.4),-600*(1-t/0.4),0)" if animate_label else "0"
    if is_stat:
        txt = (f"[2:v]format=rgba,scale=w='trunc(iw*(0.6+0.4*min(1,t/0.35))/2)*2':h=-2:eval=frame,"
               "fade=t=in:st=0:d=0.3:alpha=1[t];")
        place = "x='(W-w)/2':y='(H-h)/2'"
    else:
        txt = "[2:v]format=rgba,fade=t=in:st=0.1:d=0.4:alpha=1[t];"
        place = "x=0:y='if(lt(t,0.5),70*(1-t/0.5),0)'"
    if broll:
        shade = (f"eq=brightness=-0.12:saturation=0.85,drawbox=x=0:y=0:w=iw:h=ih:color=black@{dim}:t=fill"
                 if dim > 0 else "null")
        if fit:  # görüntüyü kırpmadan ortala, kenarları aynı görüntünün bulanık hali doldursun
            bg = (f"[0:v]fps={FPS},setsar=1,split[a][b];"
                  f"[a]scale={W}:{H}:force_original_aspect_ratio=increase,crop={W}:{H},gblur=sigma=30,"
                  "eq=brightness=-0.25[ba];"
                  f"[b]scale={W}:{H}:force_original_aspect_ratio=decrease[fb];"
                  f"[ba][fb]overlay=x=(W-w)/2:y=(H-h)/2,{shade}[bg];")
        else:
            bg = (f"[0:v]fps={FPS},scale={W}:{H}:force_original_aspect_ratio=increase,crop={W}:{H},setsar=1,"
                  f"{shade}[bg];")
    else:
        bg = (f"[0:v]scale=2112:1188,zoompan=z='min(zoom+0.0004,1.06)':d={frames}"
              f":x='iw/2-(iw/zoom/2)':y='ih/2-(ih/zoom/2)':s={W}x{H}:fps={FPS}[bg];")
    fc = (bg +
          f"[1:v]format=rgba[l];{txt}"
          f"[bg][l]overlay=x='{lab_x}':y=0:eval=frame[b2];"
          f"[b2][t]overlay={place}:eval=frame,format=yuv420p[v]")
    src = (["-stream_loop", "-1", "-ss", f"{broll_start:.2f}", "-an", "-i", str(broll)] if broll
           else ["-loop", "1", "-i", str(base_png)])
    run(["ffmpeg", "-y", *src, "-loop", "1", "-framerate", str(FPS), "-i", str(label_png),
         "-loop", "1", "-framerate", str(FPS), "-i", str(text_png), "-filter_complex", fc, "-map", "[v]",
         "-frames:v", str(frames), "-t", f"{dur:.3f}", "-c:v", "libx264", "-preset", "veryfast", str(out)])


def fmt(t):
    return f"{int(t // 60):02d}:{int(t % 60):02d}"


def mix(spec, spec_path, work, clock):
    """Anlatım net ve önde; müzik konuşurken otomatik kısılır (sidechain ducking)."""
    out = spec_path.parent / spec["output"]
    mvol = spec.get("music_volume", 0.3)
    vvol = spec.get("voice_volume", 1.0)
    echo = spec.get("voice_echo", "")  # örn. "aecho=0.9:0.9:35|70:0.12|0.06," (out_gain 0.9: ses kısılmasın)
    fx = spec.get("voice_fx", SETTINGS["voice_fx"])
    amb_path = work / "amb.json"
    amb = json.loads(amb_path.read_text()) if amb_path.exists() else []
    amb_in, amb_fc, labels = [], "", []
    for i, (st, du, path, bs, vol) in enumerate(amb):
        amb_in += ["-stream_loop", "-1", "-ss", f"{bs:.2f}", "-i", path]
        fo = max(0.0, du - 0.4)
        amb_fc += (f"[{3 + i}:a]atrim=0:{du:.3f},asetpts=PTS-STARTPTS,aformat=sample_rates=44100:channel_layouts=stereo,"
                   f"volume={vol},afade=t=in:st=0:d=0.4,afade=t=out:st={fo:.3f}:d=0.4,"
                   f"adelay={int(st * 1000)}|{int(st * 1000)}[am{i}];")
        labels.append(f"[am{i}]")
    if labels:  # stadyum sesi de müziği kıssın: anahtar = anlatım + stadyum
        amb_fc += ("".join(labels) + f"amix=inputs={len(labels)}:duration=longest:normalize=0,"
                   "apad,asplit=2[amb][akey];")
    final = ("[v][md][amb]amix=inputs=3:duration=first:normalize=0" if labels
             else "[v][md]amix=inputs=2:duration=first:normalize=0")
    run(["ffmpeg", "-y", "-i", str(work / "video.mp4"), "-i", str(work / "voice.wav"),
         "-stream_loop", "-1", "-i", str(spec_path.parent / spec["music"]), *amb_in,
         "-filter_complex", (amb_fc +
         f"[1:a]{fx},acompressor=threshold=0.1:ratio=3:attack=10:release=200:makeup=2,{echo}"
         f"volume={vvol},asplit=2[v][key0];"
         + ("[key0][akey]amix=inputs=2:duration=first:normalize=0[key];" if labels else "[key0]anull[key];") +
         f"[2:a]volume={mvol},afade=t=out:st={clock - 2:.2f}:d=2[m];"
         "[m][key]sidechaincompress=threshold=0.03:ratio=10:attack=20:release=400[md];"
         + final + ",loudnorm=I=-14:TP=-1.5:LRA=11[a]"),
         "-map", "0:v", "-map", "[a]", "-c:v", "copy", "-c:a", "aac", "-b:a", "192k", "-ar", "48000",
         "-t", f"{clock:.2f}", str(out)])


def mix_only(spec_path):
    spec_path = Path(spec_path)
    spec = json.loads(spec_path.read_text(encoding="utf-8"))
    work = spec_path.parent / "build"
    clock = float(subprocess.check_output(
        ["ffprobe", "-v", "error", "-show_entries", "format=duration", "-of", "csv=p=0", str(work / "voice.wav")]))
    mix(spec, spec_path, work, clock)
    print("OK mix", spec["output"])


def main(spec_path):
    spec_path = Path(spec_path)
    spec = json.loads(spec_path.read_text(encoding="utf-8"))
    work = spec_path.parent / "build"
    work.mkdir(exist_ok=True)
    tag = spec.get("tone_tag", "")
    segs, audios, chapters_out, clock = [], [], [], 0.0
    amb = []  # (başlangıç, süre, dosya, klip_başı, ses) — b-roll'un kendi stadyum sesi
    for ci, ch in enumerate(spec["chapters"]):
        # "say" olan sahneler seslendirilir; "hold" (saniye) olan sahnelerde anlatım susar,
        # yalnız görüntü ve stadyum sesi oynar (gol anı vb.)
        narr = [sc for sc in ch["scenes"] if sc.get("say")]
        offsets, parts, pos = [], [], 0
        for sc in narr:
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
            align = tts(text, spec.get("voice_id", SETTINGS["voice_id"]), mp3, None, spec.get("model_id", "eleven_v3"))
            cache.write_text(json.dumps({"text": text, "alignment": align}))
        starts = align["character_start_times_seconds"]
        dur = float(subprocess.check_output(
            ["ffprobe", "-v", "error", "-show_entries", "format=duration", "-of", "csv=p=0", str(mp3)]))
        pad = 0.7
        times = [0.0] + [starts[o] for o in offsets[1:]] + [dur + pad]
        chapters_out.append((fmt(clock), ch["title"]))
        pieces, ni, ch_clock, last_end = [], 0, 0.0, 0.0
        for si, sc in enumerate(ch["scenes"]):
            base, lab, txt = (work / f"c{ci:02d}s{si:02d}_{k}.png" for k in ("bg", "lab", "txt"))
            if sc.get("image"):
                sc["_image_path"] = str(spec_path.parent / sc["image"])
            if "big" not in sc:
                sc["big"] = ""
            layers(spec, ch, sc, base, lab, txt)
            if sc.get("say"):
                a0, a1 = times[ni], times[ni + 1]
                ni += 1
                frames = max(1, round((a1 - a0) * FPS))
                pieces.append(("say", a0, frames / FPS))
            else:
                frames = max(1, round(sc["hold"] * FPS))
                pieces.append(("hold", 0, frames / FPS))
            mp4 = work / f"c{ci:02d}s{si:02d}.mp4"
            br = sc.get("broll")
            hold = not sc.get("say")
            if sc.get("broll_start") == "cont":  # bir önceki sahnenin klibi kaldığı yerden devam etsin
                sc["broll_start"] = last_end
            if br:
                last_end = float(sc.get("broll_start", 0.0)) + frames / FPS
            render_scene(base, lab, txt, frames, bool(sc.get("stat")), si == 0, mp4,
                         (spec_path.parent / spec.get("broll_dir", ".") / br) if br else None,
                         sc.get("broll_start", 0.0), sc.get("fit", spec.get("broll_fit", False)),
                         sc.get("dim", 0.0 if hold else 0.35))
            segs.append(mp4)
            vol = sc.get("broll_volume", 1.0 if hold else spec.get("broll_volume", 0))
            if br and vol > 0:
                amb.append((clock + ch_clock, frames / FPS,
                            str(spec_path.parent / spec.get("broll_dir", ".") / br),
                            sc.get("broll_start", 0.0), vol))
            ch_clock += frames / FPS
        # bölüm sesi: anlatım parçaları + gol anlarında sessizlik (sahne sürelerine birebir)
        chw = work / f"ch{ci:02d}_pad.wav"
        fc, ins = "", []
        for k, (kind, a0, d) in enumerate(pieces):
            if kind == "say":
                fc += (f"[0:a]atrim=start={a0:.3f}:end={a0 + d:.3f},asetpts=PTS-STARTPTS,"
                       f"aformat=sample_rates=44100:channel_layouts=stereo,apad,atrim=0:{d:.3f}[p{k}];")
            else:
                fc += (f"anullsrc=r=44100:cl=stereo,atrim=0:{d:.3f}[p{k}];")
            ins.append(f"[p{k}]")
        fc += "".join(ins) + f"concat=n={len(ins)}:v=0:a=1[out]"
        run(["ffmpeg", "-y", "-i", str(mp3), "-filter_complex", fc, "-map", "[out]", "-ar", "44100", "-ac", "2", str(chw)])
        audios.append(chw)
        clock += ch_clock

    (work / "v.txt").write_text("".join(f"file '{p.name}'\n" for p in segs))
    (work / "a.txt").write_text("".join(f"file '{p.name}'\n" for p in audios))
    run(["ffmpeg", "-y", "-f", "concat", "-safe", "0", "-i", str(work / "v.txt"), "-c", "copy", str(work / "video.mp4")])
    run(["ffmpeg", "-y", "-f", "concat", "-safe", "0", "-i", str(work / "a.txt"), "-c", "pcm_s16le", str(work / "voice.wav")])
    out = spec_path.parent / spec["output"]
    (work / "amb.json").write_text(json.dumps(amb))
    mix(spec, spec_path, work, clock)
    chap = "\n".join(f"{t} {title}" for t, title in chapters_out)
    (spec_path.parent / "bolumler.txt").write_text(chap + "\n", encoding="utf-8")
    print(f"OK {out} süre={fmt(clock)}\n{chap}")


if __name__ == "__main__":
    if "--mix-only" in sys.argv:
        mix_only(sys.argv[1])
    else:
        main(sys.argv[1])
