"""Assemble the demo video: animated scenes + live recordings + Azure voice-over + a light sound bed -> one 1080p MP4.

    python scripts/video/assemble.py <video-work-dir> <output.mp4>

Live recordings are cropped to the browser page (no grey border) and scaled to fill 1920x1080. Only the logged waiting
periods are sped up, and those scenes carry a "waiting sped up" label; nothing the product did is cut.
"""
import json
import re
import subprocess
import sys
import wave
from pathlib import Path

import numpy as np

V = Path(sys.argv[1]); OUTPUT = Path(sys.argv[2])
FF = (V / "ffmpeg_path.txt").read_text().strip()
AUDIO, RAW, MOTION, WORK = V / "audio", V / "raw", V / "motion", V / "work"
WORK.mkdir(exist_ok=True)
durations = json.loads((AUDIO / "durations.json").read_text())
cues = json.loads((AUDIO / "cues.json").read_text())
marks = json.loads((RAW / "marks.json").read_text())
timing = json.loads((MOTION / "timing.json").read_text())
FPS, LIVE_LEAD, LIVE_TAIL, MAX_WAIT_SHOWN, XF = 30, 0.5, 1.0, 2.5, 0.6
VIEW_W, VIEW_H = 1600, 900  # the browser viewport inside the 1920x1080 recording
ORDER = ["s1", "s2", "s2t", "s2b", "s3", "s4", "s5", "s6", "s7", "s8x", "s8", "s9"]
TRANSITIONS = ["fadeblack", "circleopen", "fade", "circleopen", "smoothleft", "smoothleft", "smoothleft", "smoothleft", "circleclose", "smoothleft", "smoothleft"]
CHAPTER_NAMES = {"s1": "Opening", "s2": "Built on Microsoft Azure", "s2t": "Technical architecture", "s2b": "Six pillars",
                 "s3": "Live: intake", "s4": "Live: investigation", "s5": "Live: fix and approval", "s6": "Live: verified result",
                 "s7": "Live: organizational memory", "s8x": "Where it pays off", "s8": "Business value", "s9": "Close"}
spans = json.loads((AUDIO / "spans.json").read_text())
SR = 48000


def run(args):
    result = subprocess.run([FF, "-hide_banner", "-loglevel", "error", "-y", *args], capture_output=True, text=True)
    if result.returncode:
        raise SystemExit(result.stderr[-3000:])


def length(path):
    info = subprocess.run([FF, "-hide_banner", "-i", str(path)], capture_output=True, text=True).stderr
    h, m, s = re.search(r"Duration: (\d+):(\d+):([\d.]+)", info).groups()
    return int(h) * 3600 + int(m) * 60 + float(s)


def live_scene(scene):
    """A recording: waits sped up, fitted to the voice, cropped to fill the frame, with a chapter title and a label."""
    source = RAW / f"{scene}.webm"
    raw_length = length(source)
    waits = [(a, min(b, raw_length)) for a, b in marks[scene]["waits"] if b - a > MAX_WAIT_SHOWN]
    cuts, cursor = [], 1.4  # skip the page's own loading screen
    for a, b in waits:
        cuts += [(cursor, a, 1.0), (a, b, (b - a) / MAX_WAIT_SHOWN)]
        cursor = b
    cuts.append((cursor, raw_length, 1.0))
    cuts = [cut for cut in cuts if cut[1] - cut[0] > 0.05]
    parts = [f"[0:v]trim=start={a:.3f}:end={b:.3f},setpts=(PTS-STARTPTS)/{speed:.4f},fps={FPS}[p{i}]" for i, (a, b, speed) in enumerate(cuts)]
    shown = sum((b - a) / speed for a, b, speed in cuts)
    target = durations[scene] + LIVE_LEAD + LIVE_TAIL
    stretch = min(max(shown / target, 0.85), 1.5)   # a little faster or slower to meet the voice; then hold the last frame
    total = max(target, shown / stretch)
    label = MOTION / ("label_fast.png" if waits else "label_live.png")
    slide = "if(lt(t,0.5),-w,min(6,-w+(w+6)*(1-pow(1-(t-0.5)/0.6,3))))"
    chain = ("".join(f"[p{i}]" for i in range(len(cuts))) + f"concat=n={len(cuts)}:v=1:a=0,setpts=PTS/{stretch:.4f},"
             f"crop={VIEW_W}:{VIEW_H}:0:0,scale=1920:1080:flags=lanczos,setsar=1,"
             f"tpad=stop_mode=clone:stop_duration=60,trim=end={total:.3f}[base];"
             f"[1:v]format=rgba[lab];[base][lab]overlay=W-w-34:30[b2];"
             f"[2:v]format=rgba,fade=t=in:st=0.5:d=0.45:alpha=1,fade=t=out:st=5.4:d=0.5:alpha=1[ch];"
             f"[b2][ch]overlay=x='{slide}':y=72:eval=frame:shortest=1,format=yuv420p[v]")
    out = WORK / f"{scene}.mp4"
    run(["-i", str(source), "-loop", "1", "-t", f"{total:.3f}", "-i", str(label), "-loop", "1", "-t", f"{total:.3f}", "-i", str(MOTION / f"chapter_{scene}.png"),
         "-filter_complex", ";".join(parts) + ";" + chain, "-map", "[v]", "-t", f"{total:.3f}", "-r", str(FPS),
         "-c:v", "libx264", "-preset", "medium", "-crf", "16", "-pix_fmt", "yuv420p", str(out)])
    print(f"{scene}: recorded {raw_length:.1f}s, waits sped up {len(waits)}, shown {shown:.1f}s, speed x{stretch:.2f}, voice {durations[scene]:.1f}s, final {total:.1f}s")
    return out, LIVE_LEAD


# -- a light sound bed, synthesised (no third-party music) --------------------------------------------------
def tone(freq, seconds, phase=0.0):
    t = np.arange(int(seconds * SR)) / SR
    return np.sin(2 * np.pi * freq * t + phase)


def lowpass(x, width):
    k = np.ones(width) / width
    return np.convolve(x, k, mode="same")


def add(buf, at, sig, gain):
    i = int(at * SR)
    if i >= len(buf):
        return
    sig = sig[: len(buf) - i]
    buf[i: i + len(sig)] += sig * gain


def boom(seconds=2.2):
    t = np.arange(int(seconds * SR)) / SR
    body = np.sin(2 * np.pi * (46 + 30 * np.exp(-t * 8)) * t) * np.exp(-t / 0.55)
    hit = lowpass(np.random.default_rng(1).standard_normal(len(t)), 30) * np.exp(-t / 0.06) * 2.5
    return body + hit


def whoosh(seconds=0.9):
    n = int(seconds * SR)
    noise = np.random.default_rng(2).standard_normal(n)
    env = np.sin(np.linspace(0, np.pi, n)) ** 2
    return (lowpass(noise, 6) - lowpass(noise, 60)) * env


def tick():
    t = np.arange(int(0.03 * SR)) / SR
    return np.sin(2 * np.pi * 2400 * t) * np.exp(-t / 0.004)


def sound_bed(total, starts):
    bed = np.zeros(int(total * SR) + SR)
    at = lambda scene, k: starts[ORDER.index(scene)] + timing[scene]["lead"] + cues[scene][k]
    # opening: the stopwatch ticks fast, a soft hit when it stops at the measured recovery, a deeper one on the logo
    stop = at("s1", 0) + 1.5
    for k in np.arange(0.35, stop, 0.085):
        add(bed, k, tick(), 0.045)
    add(bed, stop, boom(1.6), 0.18)
    add(bed, at("s1", 3) - 0.05, boom(2.8), 0.28)
    # where it pays off: tension under "without", released when the agents take over
    t0, t2 = at("s8x", 0), at("s8x", 2)
    d = t2 - t0
    t = np.arange(int(d * SR)) / SR
    drone = (tone(55, d) + 0.6 * tone(82.4, d)) * (0.55 + 0.45 * np.sin(2 * np.pi * 0.25 * t))
    beat = np.zeros_like(t)
    for k in np.arange(0.3, d, 1.0):
        for off, g in ((0, 1.0), (0.22, 0.7)):
            add(beat, k + off, np.sin(2 * np.pi * 52 * np.arange(int(0.18 * SR)) / SR) * np.exp(-np.arange(int(0.18 * SR)) / SR / 0.05), g)
    env = np.minimum(1, t / 0.8) * np.clip((d - t) / 0.4, 0, 1)
    add(bed, t0, (drone * 0.05 + beat * 0.18) * env, 1.0)
    chime = sum(tone(f, 2.5) * np.exp(-np.arange(int(2.5 * SR)) / SR / 0.8) for f in (523.3, 659.3, 784.0)) / 3
    add(bed, t2, chime, 0.06)
    # a calm pad under everything (A minor, F, C, G)
    chords = [(110.0, 130.8, 164.8, 220.0), (87.3, 130.8, 174.6, 220.0), (130.8, 164.8, 196.0, 261.6), (98.0, 146.8, 196.0, 246.9)]
    bar, pos, k = 4.8, 0.0, 0
    while pos < total:
        seg = bar + 1.2
        tt = np.arange(int(seg * SR)) / SR
        env = np.minimum(1, tt / 1.2) * np.clip((seg - tt) / 1.2, 0, 1)
        sig = sum(tone(f, seg) + 0.4 * tone(f * 1.003, seg, 1.0) for f in chords[k % 4]) / 4
        add(bed, pos, sig * env, 0.028)
        pos += bar
        k += 1
    for s in starts[1:]:
        add(bed, s - 0.45, whoosh(), 0.09)
    add(bed, at("s9", 5) - 0.05, boom(2.8), 0.22)
    bed *= np.clip((total - np.arange(len(bed)) / SR) / 3.0, 0, 1) * np.clip(np.arange(len(bed)) / SR / 0.6, 0, 1)
    stereo = np.stack([bed, bed], axis=1)
    path = WORK / "bed.wav"
    with wave.open(str(path), "wb") as w:
        w.setnchannels(2); w.setsampwidth(2); w.setframerate(SR)
        w.writeframes((np.clip(stereo, -1, 1) * 32767).astype(np.int16).tobytes())
    return path


# -- captions: burned in (accessibility; also readable with the sound off) and an .srt file -------------------
CAP_FPS, CAP_H, MAX_CHARS = 10, 92, 68


def caption_pieces(text, start, end):
    """Split one spoken sentence into short captions, timed by their share of the characters."""
    pieces = []
    for sentence in re.split(r"(?<=[.?!])\s+", text):   # never run one sentence into the next caption
        words, part, line = sentence.split(), [], ""
        for word in words:
            if line and len(line) + 1 + len(word) > MAX_CHARS:
                part.append(line); line = word
            else:
                line = f"{line} {word}".strip()
            if line.endswith((",", ":", ";")) and len(line) > MAX_CHARS * 0.55:
                part.append(line); line = ""
        if line:
            part.append(line)
        if len(part) > 1 and len(part[-1]) < 14:   # no orphan word on its own
            last = part.pop()
            part[-1] += " " + last
        pieces += part
    merged = []                                     # short sentences may share one caption
    for piece in pieces:
        if merged and len(merged[-1]) + 1 + len(piece) <= 44 and merged[-1].endswith(".") and len(piece) < 24:
            merged[-1] += " " + piece
        else:
            merged.append(piece)
    pieces = merged
    total, out, t = sum(len(p) for p in pieces), [], start
    for piece in pieces:
        dur = (end - start) * len(piece) / total
        out.append((t, t + dur, piece)); t += dur
    return out


READABLE = [("Two forty seven, A.M.", "2:47 a.m."), ("two forty seven, A.M.", "2:47 a.m."), ("GPT 4.1 mini", "GPT-4.1 mini"),
            ("app dot js", "app.js"), ("line forty nine", "line 49"), ("one hundred incidents", "100 incidents"), ("four hours", "4 hours"),
            ("thirty percent", "30%"), ("about seven thousand two hundred dollars", "about $7,200"), ("around seventy.", "around $70."),
            ("about seventy dollars", "about $70"), ("ten percent", "10%"), ("Fifty simultaneous", "50 simultaneous"),
            ("Eighty seconds", "80 seconds"), ("eighty seconds", "80 seconds")]


def readable(text):
    for spoken, written in READABLE:
        text = text.replace(spoken, written)
    return text


def build_captions(starts):
    from PIL import Image, ImageDraw, ImageFont
    caps = []
    for i, scene in enumerate(ORDER):
        base = starts[i] + segments[scene][1]
        for a, b, chunk in spans[scene]:
            caps += caption_pieces(readable(chunk), base + a, base + b)
    caps = [(a, min(b + 0.25, caps[k + 1][0] if k + 1 < len(caps) else b + 0.25), txt) for k, (a, b, txt) in enumerate(caps)]
    def stamp(x):
        h, r = divmod(x, 3600); m, s_ = divmod(r, 60)
        return f"{int(h):02d}:{int(m):02d}:{int(s_):02d},{int((s_ % 1) * 1000):03d}"
    srt = OUTPUT.with_suffix(".srt")
    srt.write_text("".join(f"{k + 1}\n{stamp(a)} --> {stamp(b)}\n{txt}\n\n" for k, (a, b, txt) in enumerate(caps)))
    f = ImageFont.truetype("/System/Library/Fonts/SFNS.ttf", 36); f.set_variation_by_name("Medium")
    cache = {}
    def strip(txt):
        if txt not in cache:
            im = Image.new("RGBA", (1920, CAP_H), (0, 0, 0, 0))
            if txt:
                w = f.getlength(txt)
                d = ImageDraw.Draw(im)
                d.rounded_rectangle([960 - w / 2 - 26, 14, 960 + w / 2 + 26, CAP_H - 14], 16, fill=(8, 10, 24, 200))
                d.text((960, CAP_H / 2), txt, font=f, fill=(250, 250, 252, 255), anchor="mm")
            cache[txt] = im.tobytes()
        return cache[txt]
    out = WORK / "captions.mov"
    proc = subprocess.Popen([FF, "-hide_banner", "-loglevel", "error", "-y", "-f", "rawvideo", "-pix_fmt", "rgba", "-s", f"1920x{CAP_H}",
                             "-r", str(CAP_FPS), "-i", "-", "-c:v", "qtrle", str(out)], stdin=subprocess.PIPE)
    k = 0
    for n in range(int(total * CAP_FPS) + 1):
        t = n / CAP_FPS
        while k < len(caps) and caps[k][1] <= t:
            k += 1
        txt = caps[k][2] if k < len(caps) and caps[k][0] <= t else ""
        proc.stdin.write(strip(txt))
    proc.stdin.close(); proc.wait()
    print(f"captions: {len(caps)} lines, srt {srt}")
    return out


def chapters_file(starts):
    meta = WORK / "chapters.txt"
    rows = [";FFMETADATA1", "title=Behave Kyndryl: agentic incident resolution on Microsoft Azure"]
    bounds = starts[1:] + [total]
    for scene, a, b in zip(ORDER, starts, bounds):
        rows += ["[CHAPTER]", "TIMEBASE=1/1000", f"START={int(a * 1000)}", f"END={int(b * 1000)}", f"title={CHAPTER_NAMES[scene]}"]
    meta.write_text("\n".join(rows) + "\n")
    return meta


# -- build ----------------------------------------------------------------------------------------------------
segments = {}
for scene in ORDER:
    if scene in timing:
        segments[scene] = (MOTION / f"{scene}.mp4", timing[scene]["lead"])
    else:
        segments[scene] = live_scene(scene)
lengths = [length(segments[s][0]) for s in ORDER]
starts, acc = [0.0], 0.0
for i in range(1, len(ORDER)):
    acc += lengths[i - 1] - XF
    starts.append(acc)
total = starts[-1] + lengths[-1]
bed = sound_bed(total, starts)
captions = build_captions(starts)
chapters = chapters_file(starts)

inputs, graph = [], []
for scene in ORDER:
    inputs += ["-i", str(segments[scene][0])]
for scene in ORDER:
    inputs += ["-i", str(AUDIO / f"{scene}.wav")]
inputs += ["-i", str(bed), "-i", str(captions), "-i", str(chapters)]
prev = "[0:v]"
for i in range(1, len(ORDER)):
    out = f"[x{i}]" if i < len(ORDER) - 1 else "[vx]"
    graph.append(f"{prev}[{i}:v]xfade=transition={TRANSITIONS[i - 1]}:duration={XF}:offset={starts[i]:.3f}{out}")
    prev = out
n = len(ORDER)
graph.append(f"[{2 * n + 1}:v]format=rgba,fps={FPS}[cap];[vx][cap]overlay=0:H-h-6:eof_action=pass,format=yuv420p[v]")
for i, scene in enumerate(ORDER):
    ms = int((starts[i] + segments[scene][1]) * 1000)
    graph.append(f"[{n + i}:a]aresample={SR},aformat=channel_layouts=stereo,adelay=delays={ms}:all=1[a{i}]")
graph.append("".join(f"[a{i}]" for i in range(n)) + f"[{2 * n}:a]amix=inputs={n + 1}:normalize=0:duration=longest,"
             f"atrim=0:{total:.3f},alimiter=limit=0.95[a]")
run([*inputs, "-filter_complex", ";".join(graph), "-map", "[v]", "-map", "[a]", "-map_metadata", str(2 * n + 2), "-map_chapters", str(2 * n + 2), "-t", f"{total:.3f}", "-r", str(FPS),
     "-c:v", "libx264", "-preset", "slow", "-crf", "18", "-pix_fmt", "yuv420p", "-c:a", "aac", "-b:a", "192k", "-ar", str(SR),
     "-movflags", "+faststart", str(OUTPUT)])
print("scene starts:", {s: round(t, 1) for s, t in zip(ORDER, starts)})
print(f"VIDEO {OUTPUT} {length(OUTPUT):.1f}s")
