"""Assemble the restrained cut: title and diagram scenes (minimal.py) + framed live footage + voiceover only.

    python scripts/video/assemble_minimal.py <work-dir> <output.mp4> [review-dir]

- Live footage (raw/*.webm, 1600x900) sits in a plain browser frame on the near-black background, 96 px margins.
  Only recorded waits are sped up; scenes that contain them say so. A gentle zoom (max 1.1x) focuses on the element
  being discussed, using the positions logged during recording.
- Hard cuts between demo scenes; 250 ms fades to and from title scenes. No wipes.
- Captions: white Inter on a semi-transparent dark bar, sentence case. An .srt file is written next to the video.
- Audio: the Azure voiceover only (no music, no sound effects), loudness-normalised.
- With a review dir, one frame per scene is exported there.
"""
import json
import re
import subprocess
import sys
import wave
from pathlib import Path

import numpy as np
from PIL import Image, ImageDraw, ImageFont

V, OUTPUT = Path(sys.argv[1]), Path(sys.argv[2])
REVIEW = Path(sys.argv[3]) if len(sys.argv) > 3 else None
FF = (V / "ffmpeg_path.txt").read_text().strip()
AUDIO, RAW, MOTION, WORK = V / "audio", V / "raw", V / "motion", V / "work"
WORK.mkdir(exist_ok=True)
FONTS = Path(__file__).with_name("fonts")
durations = json.loads((AUDIO / "durations.json").read_text())
spans = json.loads((AUDIO / "spans.json").read_text())
marks = json.loads((RAW / "marks.json").read_text())

W, H, FPS, M, OVERLAP, SR = 1920, 1080, 30, 96, 0.6, 48000
BG, TEXT, GREY, ACCENT = (10, 10, 10), (250, 250, 250), (107, 107, 107), (255, 70, 45)
LEAD = {"s1": 0.6, "s2t": 1.0}
TAIL = {"s1": 1.8, "s2": 1.4, "s2t": 1.2, "s2b": 1.2, "s8x": 1.8, "s8": 1.4, "s9": 2.2}
ORDER = ["s1", "s2", "s2t", "s2b", "s3", "s4", "s5", "s6", "s7", "s7r", "s8x", "s8", "s9"]
LIVE = {"s3": "01  Intake", "s4": "02  Investigation", "s5": "03  Fix and approval", "s6": "04  Verified result", "s7": "05  Organizational memory", "s7r": "06  Incident report"}
CHAPTER_NAMES = ["Opening", "Built on Microsoft Azure", "Technical architecture", "Six pillars", "Live: intake", "Live: investigation",
                 "Live: fix and approval", "Live: verified result", "Live: organizational memory", "Live: incident report", "Where it pays off", "Business value", "Close"]
MAX_WAIT_SHOWN, FADE = 2.5, 0.25

# the browser frame: centred, 96 px from top and bottom
FRAME_H = H - 2 * M
BAR = 36
CONTENT_H = FRAME_H - BAR
CONTENT_W = round(CONTENT_H * 16 / 9)
FX, FY = (W - CONTENT_W) // 2, M


def run(args, **kw):
    result = subprocess.run([FF, "-hide_banner", "-loglevel", "error", "-y", *args], capture_output=True, text=True, **kw)
    if result.returncode:
        raise SystemExit(result.stderr[-3000:])


def frames(path):
    info = subprocess.run([FF, "-hide_banner", "-i", str(path), "-map", "0:v", "-c", "copy", "-f", "null", "-"], capture_output=True, text=True).stderr
    return int(re.findall(r"frame=\s*(\d+)", info)[-1])


def length(path):
    info = subprocess.run([FF, "-hide_banner", "-i", str(path)], capture_output=True, text=True).stderr
    h, m, s = re.search(r"Duration: (\d+):(\d+):([\d.]+)", info).groups()
    return int(h) * 3600 + int(m) * 60 + float(s)


def font(size, weight=400):
    return ImageFont.truetype(str(FONTS / ("Inter-SemiBold.ttf" if weight == 600 else "Inter-Regular.ttf")), size)


# -- live scenes ------------------------------------------------------------------------------------------------
def live_footage(scene):
    """Waits sped up, fitted to the voice (x0.85 to x1.5, then the last frame held). Returns file, length, time map."""
    source = RAW / f"{scene}.webm"
    raw_length = length(source)
    waits = [(a, min(b, raw_length)) for a, b in marks[scene]["waits"] if b - a > MAX_WAIT_SHOWN]
    cuts, cursor = [], 1.4   # skip the page's own loading screen
    for a, b in waits:
        cuts += [(cursor, a, 1.0), (a, b, (b - a) / MAX_WAIT_SHOWN)]
        cursor = b
    cuts.append((cursor, raw_length, 1.0))
    cuts = [c for c in cuts if c[1] - c[0] > 0.05]
    shown = sum((b - a) / sp for a, b, sp in cuts)
    target = durations[scene] + 0.5 + 1.0
    stretch = min(max(shown / target, 0.85), 1.5)
    total = max(target, shown / stretch)
    parts = [f"[0:v]trim=start={a:.3f}:end={b:.3f},setpts=(PTS-STARTPTS)/{sp:.4f},fps={FPS}[p{i}]" for i, (a, b, sp) in enumerate(cuts)]
    chain = ("".join(f"[p{i}]" for i in range(len(cuts))) + f"concat=n={len(cuts)}:v=1:a=0,setpts=PTS/{stretch:.4f},"
             f"tpad=stop_mode=clone:stop_duration=60,trim=end={total:.3f},format=yuv420p[v]")
    out = WORK / f"{scene}_footage.mp4"
    run(["-i", str(source), "-filter_complex", ";".join(parts) + ";" + chain, "-map", "[v]", "-r", str(FPS),
         "-c:v", "libx264", "-preset", "medium", "-crf", "12", "-pix_fmt", "yuv420p", str(out)])

    def to_output(t_raw):     # recording time -> time in this scene
        out_t = 0.0
        for a, b, sp in cuts:
            if t_raw <= a:
                break
            out_t += (min(t_raw, b) - a) / sp
        return out_t / stretch

    print(f"{scene}: recorded {raw_length:.1f}s, waits sped up {len(waits)}, shown {shown:.1f}s, x{stretch:.2f}, voice {durations[scene]:.1f}s, scene {total:.1f}s")
    return out, total, to_output, bool(waits)


def frame_chrome(label, sped_up):
    """Background with the browser frame and the one-line label above it (transparent where the footage goes)."""
    im = Image.new("RGBA", (W, H), BG + (255,))
    d = ImageDraw.Draw(im)
    x0, y0, x1, y1 = FX - 1, FY - 1, FX + CONTENT_W, FY + FRAME_H
    d.rounded_rectangle([x0 - 1, y0 + 1, x1 + 1, y1 + 2], 11, fill=(4, 4, 4))            # 1-2 px soft shadow
    d.rounded_rectangle([x0, y0, x1, y1], 10, fill=(22, 22, 22), outline=(48, 48, 48), width=1)
    for i in range(3):
        cx = FX + 20 + i * 18
        d.ellipse([cx - 5, FY + BAR / 2 - 5, cx + 5, FY + BAR / 2 + 5], fill=(58, 58, 58))
    d.line([(FX, FY + BAR - 1), (FX + CONTENT_W, FY + BAR - 1)], fill=(40, 40, 40))
    d.rectangle([FX, FY + BAR, FX + CONTENT_W - 1, FY + FRAME_H - 1], fill=(0, 0, 0, 0))   # hole for the footage
    f = font(22, 400)
    d.text((FX, M / 2), label, font=font(22, 600), fill=TEXT + (255,), anchor="lm")
    note = "Live product · waiting sped up" if sped_up else "Live product"
    d.text((FX + CONTENT_W, M / 2), note, font=f, fill=GREY + (255,), anchor="rm")
    return im


def zoom_plan(scene, to_output, total):
    """Gentle zoom keyframes: (time, zoom, centre x, centre y) in footage pixels."""
    plan = [(0.0, 1.0, 800.0, 450.0)]
    for f in marks[scene].get("focus", []):
        z = min(1.1, max(1.0, 0.9 * min(1600 / max(f["w"], 1), 900 / max(f["h"], 1))))
        if z <= 1.01:
            continue
        t = to_output(f["t"])
        plan.append((t, z, f["x"] + f["w"] / 2, f["y"] + f["h"] / 2))
    return plan


def view_at(plan, t):
    """Eased interpolation between keyframes over 1.2 s after each one starts."""
    z, cx, cy = plan[0][1:]
    for kt, kz, kx, ky in plan[1:]:
        if t < kt:
            break
        p = min(1.0, (t - kt) / 1.2)
        p = 1 - (1 - p) ** 3
        z, cx, cy = z + (kz - z) * p, cx + (kx - cx) * p, cy + (ky - cy) * p
    cw, ch = 1600 / z, 900 / z
    x0 = min(max(cx - cw / 2, 0), 1600 - cw)
    y0 = min(max(cy - ch / 2, 0), 900 - ch)
    return x0, y0, cw, ch


def compose_live(scene, prev_live, next_live):
    footage, total, to_output, sped = live_footage(scene)
    chrome = frame_chrome(LIVE[scene], sped)
    plan = zoom_plan(scene, to_output, total)
    n = int(round(total * FPS))
    dec = subprocess.Popen([FF, "-hide_banner", "-loglevel", "error", "-i", str(footage), "-f", "rawvideo", "-pix_fmt", "rgb24", "-"], stdout=subprocess.PIPE)
    out = WORK / f"{scene}.mp4"
    enc = subprocess.Popen([FF, "-hide_banner", "-loglevel", "error", "-y", "-f", "rawvideo", "-pix_fmt", "rgb24", "-s", f"{W}x{H}", "-r", str(FPS),
                            "-i", "-", "-c:v", "libx264", "-preset", "medium", "-crf", "15", "-pix_fmt", "yuv420p", str(out)], stdin=subprocess.PIPE)
    size = 1600 * 900 * 3
    last = None
    for i in range(n):
        buf = dec.stdout.read(size)
        if len(buf) == size:
            last = Image.frombytes("RGB", (1600, 900), buf)
        t = i / FPS
        x0, y0, cw, ch = view_at(plan, t)
        view = last.resize((CONTENT_W, CONTENT_H), Image.LANCZOS, box=(x0, y0, x0 + cw, y0 + ch))
        frame = Image.new("RGB", (W, H), BG)
        frame.paste(view, (FX, FY + BAR))
        frame.paste(chrome, (0, 0), chrome)
        enc.stdin.write(frame.tobytes())
    enc.stdin.close(); enc.wait(); dec.stdout.close(); dec.wait()
    return out, total


# -- build all scenes and the timeline -------------------------------------------------------------------------
segments = {}
for i, scene in enumerate(ORDER):
    if scene in LIVE:
        segments[scene] = compose_live(scene, ORDER[i - 1] in LIVE, i + 1 < len(ORDER) and ORDER[i + 1] in LIVE)
    else:
        path = MOTION / f"{scene}.mp4"
        segments[scene] = (path, frames(path) / FPS)
lead = {s: LEAD.get(s, 0.5) for s in ORDER}
starts, acc = [], 0.0
for i, s in enumerate(ORDER):
    starts.append(round(acc, 3))
    acc += segments[s][1] - (OVERLAP if i + 1 < len(ORDER) else 0)
total = round(acc, 3)
print("scene starts:", dict(zip(ORDER, starts)), "| total", total)

# -- voiceover only ---------------------------------------------------------------------------------------------
voice = np.zeros(int((total + 1) * SR), dtype=np.float64)
for s, t0 in zip(ORDER, starts):
    data = subprocess.run([FF, "-hide_banner", "-loglevel", "error", "-i", str(AUDIO / f"{s}.wav"), "-f", "s16le", "-ac", "1", "-ar", str(SR), "-"],
                          capture_output=True).stdout
    pcm = np.frombuffer(data, dtype=np.int16).astype(np.float64) / 32768
    i = int((t0 + lead[s]) * SR)
    voice[i:i + len(pcm)] += pcm[: len(voice) - i]
voice_path = WORK / "voice.wav"
with wave.open(str(voice_path), "wb") as w:
    w.setnchannels(1); w.setsampwidth(2); w.setframerate(SR)
    w.writeframes((np.clip(voice, -1, 1) * 32767).astype(np.int16).tobytes())


# -- captions ---------------------------------------------------------------------------------------------------
READABLE = [("Two forty seven, A.M.", "2:47 a.m."), ("GPT 4.1 mini", "GPT-4.1 mini"), ("app dot js", "app.js"), ("line forty nine", "line 49"),
            ("one hundred incidents", "100 incidents"), ("four hours", "4 hours"), ("thirty percent", "30%"),
            ("about seven thousand two hundred dollars", "about $7,200"), ("around seventy.", "around $70."), ("about seventy dollars", "about $70"),
            ("ten percent", "10%"), ("Fifty simultaneous", "50 simultaneous"), ("Eighty seconds", "80 seconds"), ("eighty seconds", "80 seconds")]
MAX_CHARS = 64


def readable(text):
    for spoken, written in READABLE:
        text = text.replace(spoken, written)
    return text


def pieces(text, start, end):
    out = []
    for sentence in re.split(r"(?<=[.?!])\s+", text):
        part, cur = [], ""
        for word in sentence.split():
            if cur and len(cur) + 1 + len(word) > MAX_CHARS:
                part.append(cur); cur = word
            else:
                cur = f"{cur} {word}".strip()
            if cur.endswith((",", ":", ";")) and len(cur) > MAX_CHARS * 0.55:
                part.append(cur); cur = ""
        if cur:
            part.append(cur)
        if len(part) > 1 and len(part[-1]) < 14:
            last = part.pop(); part[-1] += " " + last
        out += part
    merged = []
    for p in out:
        if merged and len(merged[-1]) + 1 + len(p) <= 44 and merged[-1].endswith(".") and len(p) < 24:
            merged[-1] += " " + p
        else:
            merged.append(p)
    total_chars, t, res = sum(len(p) for p in merged), start, []
    for p in merged:
        d = (end - start) * len(p) / total_chars
        res.append((t, t + d, p)); t += d
    return res


caps = []
for s, t0 in zip(ORDER, starts):
    for a, b, chunk in spans[s]:
        caps += pieces(readable(chunk), t0 + lead[s] + a, t0 + lead[s] + b)
caps = [(a, min(b + 0.25, caps[k + 1][0] if k + 1 < len(caps) else b + 0.25), x) for k, (a, b, x) in enumerate(caps)]


def stamp(x):
    h, r = divmod(x, 3600); m, s_ = divmod(r, 60)
    return f"{int(h):02d}:{int(m):02d}:{int(s_):02d},{int(round((s_ % 1) * 1000)) % 1000:03d}"


OUTPUT.with_suffix(".srt").write_text("".join(f"{k + 1}\n{stamp(a)} --> {stamp(b)}\n{x}\n\n" for k, (a, b, x) in enumerate(caps)))
CAP_H, CAP_FPS = 96, 10
cf = font(32, 400)
cache = {}


def strip(text):
    if text not in cache:
        im = Image.new("RGBA", (W, CAP_H), (0, 0, 0, 0))
        if text:
            w = cf.getlength(text)
            d = ImageDraw.Draw(im)
            d.rounded_rectangle([W / 2 - w / 2 - 22, 22, W / 2 + w / 2 + 22, CAP_H - 18], 6, fill=(0, 0, 0, 166))
            d.text((W / 2, (22 + CAP_H - 18) / 2), text, font=cf, fill=(255, 255, 255, 255), anchor="mm")
        cache[text] = im.tobytes()
    return cache[text]


cap_path = WORK / "captions.mov"
proc = subprocess.Popen([FF, "-hide_banner", "-loglevel", "error", "-y", "-f", "rawvideo", "-pix_fmt", "rgba", "-s", f"{W}x{CAP_H}", "-r", str(CAP_FPS),
                         "-i", "-", "-c:v", "qtrle", str(cap_path)], stdin=subprocess.PIPE)
k = 0
for n in range(int(total * CAP_FPS) + 1):
    t = n / CAP_FPS
    while k < len(caps) and caps[k][1] <= t:
        k += 1
    proc.stdin.write(strip(caps[k][2] if k < len(caps) and caps[k][0] <= t else ""))
proc.stdin.close(); proc.wait()

meta = WORK / "chapters.txt"
rows = [";FFMETADATA1", "title=Behave Kyndryl: agentic incident resolution on Microsoft Azure"]
for name, a, b in zip(CHAPTER_NAMES, starts, starts[1:] + [total]):
    rows += ["[CHAPTER]", "TIMEBASE=1/1000", f"START={int(a * 1000)}", f"END={int(b * 1000)}", f"title={name}"]
meta.write_text("\n".join(rows) + "\n")

# -- final: hard cuts, 250 ms fades only where a title scene meets anything -------------------------------------
inputs, g = [], []
for i, s in enumerate(ORDER):
    inputs += ["-i", str(segments[s][0])]
    shown = (starts[i + 1] - starts[i]) if i + 1 < len(ORDER) else segments[s][1]
    fades = []
    if i > 0 and not (s in LIVE and ORDER[i - 1] in LIVE):
        fades.append(f"fade=t=in:st=0:d={FADE}:color=0x0A0A0A")
    if i + 1 < len(ORDER) and not (s in LIVE and ORDER[i + 1] in LIVE):
        fades.append(f"fade=t=out:st={shown - FADE:.3f}:d={FADE}:color=0x0A0A0A")
    chain = ",".join([f"trim=end={shown:.3f}", "setpts=PTS-STARTPTS", f"fps={FPS}", "format=yuv420p"] + fades)
    g.append(f"[{i}:v]{chain}[c{i}]")
n = len(ORDER)
g.append("".join(f"[c{i}]" for i in range(n)) + f"concat=n={n}:v=1:a=0[vc]")
inputs += ["-i", str(cap_path), "-i", str(voice_path), "-i", str(meta)]
g.append(f"[{n}:v]format=rgba,fps={FPS}[cap];[vc][cap]overlay=0:H-h-8:eof_action=pass,format=yuv420p[v]")
g.append(f"[{n + 1}:a]loudnorm=I=-16:TP=-1.5:LRA=11,aresample={SR},aformat=channel_layouts=stereo[a]")
run([*inputs, "-filter_complex", ";".join(g), "-map", "[v]", "-map", "[a]", "-map_metadata", str(n + 2), "-map_chapters", str(n + 2),
     "-t", f"{total:.3f}", "-r", str(FPS), "-c:v", "libx264", "-preset", "slow", "-crf", "18", "-pix_fmt", "yuv420p",
     "-c:a", "aac", "-b:a", "160k", "-movflags", "+faststart", str(OUTPUT)])
print(f"VIDEO {OUTPUT} {frames(OUTPUT) / FPS:.2f}s")
json.dump({"starts": dict(zip(ORDER, starts)), "total": total}, open(WORK / "timeline.json", "w"), indent=1)

# -- review frames: one per scene -------------------------------------------------------------------------------
if REVIEW:
    REVIEW.mkdir(parents=True, exist_ok=True)
    picks = {"s1": 0.62, "s2": 0.97, "s2t": 0.62, "s2b": 0.55, "s3": 0.75, "s4": 0.45, "s5": 0.45, "s6": 0.4, "s7": 0.8, "s7r": 0.5,
             "s8x": 0.7, "s8": 0.55, "s9": 0.9}
    for i, (s, name) in enumerate(zip(ORDER, CHAPTER_NAMES)):
        end = starts[i + 1] if i + 1 < len(ORDER) else total
        t = starts[i] + (end - starts[i]) * picks[s]
        slug = re.sub(r"[^a-z0-9]+", "-", name.lower()).strip("-")
        run(["-ss", f"{t:.3f}", "-i", str(OUTPUT), "-frames:v", "1", str(REVIEW / f"{i + 1:02d}-{slug}.png")])
    print("review frames:", REVIEW)
