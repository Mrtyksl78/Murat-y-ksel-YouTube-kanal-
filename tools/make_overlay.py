"""Hazır dikey (9:16) videoya seslendirme + altyazı kutusu + abone çağrısı ekler.

Kullanım: python3 tools/make_overlay.py shorts/XXX/spec.json
spec: source, timeline [[başla, bitir, hız]...], clip_volume, output, scenes [{say, cap}]
Son sahneye otomatik "Kanala destek için abone olmayı unutmayın!" eklenir.
"""
import json, subprocess, sys
from pathlib import Path
sys.path.insert(0, str(Path(__file__).parent))
import make_short as ms  # noqa: E402
import make_clip as mc  # noqa: E402

FPS = 30


def main(spec_path):
    spec_path = Path(spec_path); base = spec_path.parent
    spec = json.loads(spec_path.read_text(encoding="utf-8"))
    work = base / "build"; work.mkdir(exist_ok=True)
    tag = spec.get("tone_tag", "[excited]")
    last = len(spec["scenes"]) - 1
    offsets, parts, pos = [], [], 0
    for i, sc in enumerate(spec["scenes"]):
        s = f"{tag} {ms.abone_ekle(spec, sc['say']) if i == last else sc['say']}".strip()
        offsets.append(pos); parts.append(s); pos += len(s) + 1
    text = " ".join(parts)
    mp3, cache = work / "voice.mp3", work / "alignment.json"
    if mp3.exists() and cache.exists() and json.loads(cache.read_text())["text"] == text:
        align = json.loads(cache.read_text())["alignment"]
    else:
        align = ms.tts(text, ms.SETTINGS["voice_id"], mp3)
        cache.write_text(json.dumps({"text": text, "alignment": align}))
    starts = align["character_start_times_seconds"]
    dur = float(subprocess.check_output(["ffprobe", "-v", "error", "-show_entries", "format=duration", "-of", "csv=p=0", str(mp3)]))
    clip_len = sum((b - a) / sp for a, b, sp in spec["timeline"])
    total = max(dur + 0.8, clip_len)
    times = [0.0] + [starts[o] for o in offsets[1:]] + [total]
    for i, sc in enumerate(spec["scenes"]):
        mc.cap_png(sc["cap"], work / f"cap{i}.png")
    src = str(base / spec["source"])
    ch, la = [], []
    for i, (a, b, sp) in enumerate(spec["timeline"]):
        ch.append(f"[0:v]trim={a}:{b},setpts=(PTS-STARTPTS)/{sp},fps={FPS},scale=1080:1920,setsar=1[v{i}]")
        at = f"atempo={sp}" if sp >= 0.5 else "atempo=0.5"
        ch.append(f"[0:a]atrim={a}:{b},asetpts=PTS-STARTPTS,{at},aresample=48000[a{i}]")
        la.append(f"[v{i}][a{i}]")
    n = len(spec["timeline"])
    fc = ";".join(ch) + f";{''.join(la)}concat=n={n}:v=1:a=1[cv][ca];[cv]tpad=stop_mode=clone:stop_duration=30[bg]"
    inputs = ["-i", src]
    lastv = "bg"
    for i in range(len(spec["scenes"])):
        inputs += ["-loop", "1", "-i", str(work / f"cap{i}.png")]
        fc += f";[{lastv}][{i + 1}:v]overlay=0:0:enable='between(t,{times[i]:.2f},{times[i + 1]:.2f})'[o{i}]"
        lastv = f"o{i}"
    na = len(spec["scenes"]) + 1
    inputs += ["-i", str(mp3)]
    fc += (f";[{lastv}]format=yuv420p[vout];[{na}:a]{ms.SETTINGS['voice_fx']},apad[va]"
           f";[ca]volume={spec.get('clip_volume', 0.35)},apad[cb];[va][cb]amix=inputs=2:duration=first:normalize=0,"
           f"alimiter=limit=0.79:level=false,afade=t=out:st={total - 0.8:.2f}:d=0.8[aout]")
    out = base / spec["output"]
    subprocess.run(["ffmpeg", "-y", *inputs, "-filter_complex", fc, "-map", "[vout]", "-map", "[aout]", "-t", f"{total:.2f}",
                    "-r", str(FPS), "-c:v", "libx264", "-crf", "20", "-preset", "veryfast", "-c:a", "aac", "-b:a", "192k",
                    "-movflags", "+faststart", str(out)], check=True, stdout=subprocess.DEVNULL, stderr=subprocess.PIPE)
    print(f"OK {out} süre={total:.1f} sahneler={[round(t, 1) for t in times]}")


if __name__ == "__main__":
    main(sys.argv[1])
