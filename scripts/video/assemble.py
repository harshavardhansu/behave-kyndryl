"""Assemble the demo video: animated scenes + live recordings + Azure voice-over + a light sound bed -> one 1080p MP4.

    VIDEO_THEME=sea python scripts/video/assemble.py <video-work-dir> <output.mp4>

Three kinds of scene:
- animated (motion.py): opening, Azure, architecture, pillars, the 2:47 a.m. story, business value, close;
- live recordings of the real product (record.mjs, record_report.mjs): only the logged waiting periods are sped up,
  and those scenes carry a "waiting sped up" label; nothing the product did is cut;
- narration-timed recordings (record_tour.mjs): the platform tour, the API reference, PageSpeed Insights and the
  two-device scene. Each step was filmed when the voice reached its cue, and is lined up with that cue here.
"""
import json
import os
import re
import subprocess
import sys
import wave
from pathlib import Path

import numpy as np
from PIL import Image, ImageDraw, ImageFilter

sys.path.insert(0, str(Path(__file__).parent))
from ios_chrome import chrome, safe_insets  # noqa: E402

V = Path(sys.argv[1]); OUTPUT = Path(sys.argv[2])
FF = (V / "ffmpeg_path.txt").read_text().strip()
AUDIO, RAW, MOTION, WORK = V / "audio", V / "raw", V / "motion", V / "work"
WORK.mkdir(exist_ok=True)
durations = json.loads((AUDIO / "durations.json").read_text())
cues = json.loads((AUDIO / "cues.json").read_text())
spans = json.loads((AUDIO / "spans.json").read_text())
marks = json.loads((RAW / "marks.json").read_text())
tour = json.loads((RAW / "tour-marks.json").read_text())
timing = json.loads((MOTION / "timing.json").read_text())
FPS, LIVE_LEAD, LIVE_TAIL, MAX_WAIT_SHOWN, XF, SR = 30, 0.5, 1.0, 2.5, 0.6, 48000
VIEW_W, VIEW_H = 1600, 900  # the browser viewport inside the recordings
SEA = os.environ.get("VIDEO_THEME", "dark") == "sea"
PANEL = (2, 12, 30) if SEA else (12, 24, 27)

ORDER = ["s1", "s2", "s2t", "s2b", "s3", "s4", "s5", "s6", "s7", "s7r", "t1", "t2", "t3", "api", "mob", "psi", "s8x", "s8", "s9"]
TIMED = {"t1", "t2", "t3", "api"}
INTO = {"s2": "fadeblack", "s2t": "circleopen", "s2b": "fade", "s3": "circleopen", "t1": "fadeblack", "mob": "fade",
        "s8x": "circleclose"}   # the transition into each scene; smoothleft otherwise
CHAPTER_NAMES = {"s1": "Opening", "s2": "Built on Microsoft Azure", "s2t": "Technical architecture", "s2b": "Six pillars",
                 "s3": "Live: intake", "s4": "Live: investigation", "s5": "Live: fix and approval", "s6": "Live: verified result",
                 "s7": "Live: organizational memory", "s7r": "Live: incident report", "t1": "Platform: operations",
                 "t2": "Platform: engineering", "t3": "Platform: governance", "api": "API reference", "mob": "Any device",
                 "psi": "Quality: Lighthouse scores", "s8x": "Where it pays off", "s8": "Business value", "s9": "Close"}


def run(args):
    result = subprocess.run([FF, "-hide_banner", "-loglevel", "error", "-y", *args], capture_output=True, text=True)
    if result.returncode:
        raise SystemExit(result.stderr[-3000:])


def length(path):
    info = subprocess.run([FF, "-hide_banner", "-i", str(path)], capture_output=True, text=True).stderr
    h, m, s = re.search(r"Duration: (\d+):(\d+):([\d.]+)", info).groups()
    return int(h) * 3600 + int(m) * 60 + float(s)


SLIDE = "if(lt(t,0.5),-w,min(6,-w+(w+6)*(1-pow(1-(t-0.5)/0.6,3))))"


def overlays_chain(base, total, label, chapter):
    """The 'live product' label (top right) and the chapter card that slides in (top left)."""
    return (f"[1:v]format=rgba[lab];[{base}][lab]overlay=W-w-34:30[b2];"
            f"[2:v]format=rgba,fade=t=in:st=0.5:d=0.45:alpha=1,fade=t=out:st=5.4:d=0.5:alpha=1[ch];"
            f"[b2][ch]overlay=x='{SLIDE}':y=72:eval=frame:shortest=1,format=yuv420p[v]")


def encode(scene, source_args, filters, total, label):
    out = WORK / f"{scene}.mp4"
    run([*source_args, "-loop", "1", "-t", f"{total:.3f}", "-i", str(MOTION / label), "-loop", "1", "-t", f"{total:.3f}",
         "-i", str(MOTION / f"chapter_{scene}.png"), "-filter_complex", filters, "-map", "[v]", "-t", f"{total:.3f}", "-r", str(FPS),
         "-c:v", "libx264", "-preset", "medium", "-crf", "16", "-pix_fmt", "yuv420p", str(out)])
    return out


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
    chain = ("".join(f"[p{i}]" for i in range(len(cuts))) + f"concat=n={len(cuts)}:v=1:a=0,setpts=PTS/{stretch:.4f},"
             f"crop={VIEW_W}:{VIEW_H}:0:0,scale=1920:1080:flags=lanczos,setsar=1,tpad=stop_mode=clone:stop_duration=60,trim=end={total:.3f}[base];"
             + overlays_chain("base", total, None, None))
    out = encode(scene, ["-i", str(source)], ";".join(parts) + ";" + chain, total, "label_fast.png" if waits else "label_live.png")
    print(f"{scene}: recorded {raw_length:.1f}s, waits sped up {len(waits)}, shown {shown:.1f}s, speed x{stretch:.2f}, voice {durations[scene]:.1f}s, final {total:.1f}s")
    return out, LIVE_LEAD


def timed_parts(scene, recording, inp=0):
    """Line each filmed step up with the sentence that names it: step k fills the time from cue k to cue k+1."""
    starts, raw_length = tour[recording]["starts"], length(RAW / f"{recording}.webm")
    c, total = cues[scene], durations[scene] + LIVE_LEAD + LIVE_TAIL
    target = [0.0] + [LIVE_LEAD + x for x in c[1:]] + [total]
    source = [max(0.0, starts[0] - LIVE_LEAD)] + starts[1:] + [min(raw_length, starts[-1] + total - (LIVE_LEAD + c[-1]))]
    parts = []
    for k in range(len(target) - 1):
        speed = max(0.25, (source[k + 1] - source[k]) / (target[k + 1] - target[k]))
        parts.append(f"[{inp}:v]trim=start={source[k]:.3f}:end={source[k + 1]:.3f},setpts=(PTS-STARTPTS)/{speed:.4f},fps={FPS}[{recording}{k}]")
    chain = "".join(f"[{recording}{k}]" for k in range(len(parts))) + f"concat=n={len(parts)}:v=1:a=0,tpad=stop_mode=clone:stop_duration=30,trim=end={total:.3f}"
    return parts, chain, total


def timed_scene(scene):
    parts, chain, total = timed_parts(scene, scene)
    filters = ";".join(parts) + f";{chain},crop={VIEW_W}:{VIEW_H}:0:0,scale=1920:1080:flags=lanczos,setsar=1[base];" + overlays_chain("base", total, None, None)
    out = encode(scene, ["-i", str(RAW / f"{scene}.webm")], filters, total, "label_live.png")
    print(f"{scene}: timed to {len(cues[scene])} cues, final {total:.1f}s")
    return out, LIVE_LEAD


# -- the two-device scene: the laptop and the phone, each showing its own recording --------------------------------
LAP = (150, 205, 1120, 630)        # the laptop's screen: x, y, w, h
PHONE = (1385, 150, 372, 805)      # the phone's screen


def device_frames():
    """One transparent overlay: a laptop lid and base around LAP, a phone bezel around PHONE (corners masked).
    The phone also gets iOS chrome (phone_chrome.png); the recording sits in the safe area below the Dynamic Island."""
    im = Image.new("RGBA", (1920, 1080), (0, 0, 0, 0))
    d = ImageDraw.Draw(im)
    x, y, w, h = LAP
    shadow = Image.new("L", im.size, 0)
    sd = ImageDraw.Draw(shadow)
    sd.rounded_rectangle([x - 26, y - 26 + 24, x + w + 26, y + h + 60], 30, fill=150)
    px, py, pw, ph = PHONE
    sd.rounded_rectangle([px - 16, py - 16 + 24, px + pw + 16, py + ph + 40], 60, fill=170)
    screens = Image.new("L", im.size, 0)   # the shadow sits under the devices, never over their screens
    ImageDraw.Draw(screens).rectangle([x, y, x + w - 1, y + h - 1], fill=255)
    ImageDraw.Draw(screens).rounded_rectangle([px, py, px + pw - 1, py + ph - 1], 46, fill=255)
    shadow = Image.composite(Image.new("L", im.size, 0), shadow.filter(ImageFilter.GaussianBlur(26)), screens)
    shade = Image.new("RGBA", im.size, (0, 0, 0, 0)); shade.putalpha(shadow)
    # laptop: lid (bezel) around the screen, then the base
    lid = Image.new("RGBA", im.size, (0, 0, 0, 0)); ld = ImageDraw.Draw(lid)
    ld.rounded_rectangle([x - 20, y - 20, x + w + 20, y + h + 26], 22, fill=(16, 20, 28, 255), outline=(70, 90, 120, 255), width=2)
    ld.rectangle([x, y, x + w - 1, y + h - 1], fill=(0, 0, 0, 0))
    ld.ellipse([x + w / 2 - 4, y - 13, x + w / 2 + 4, y - 5], fill=(40, 50, 64, 255))
    ld.polygon([(x - 90, y + h + 26), (x + w + 90, y + h + 26), (x + w + 60, y + h + 52), (x - 60, y + h + 52)], fill=(52, 62, 80, 255))
    ld.rounded_rectangle([x + w / 2 - 90, y + h + 26, x + w / 2 + 90, y + h + 34], 4, fill=(30, 38, 52, 255))
    # phone: bezel with rounded screen corners and a camera island
    ph_layer = Image.new("RGBA", im.size, (0, 0, 0, 0)); pd = ImageDraw.Draw(ph_layer)
    pd.rounded_rectangle([px - 13, py - 13, px + pw + 13, py + ph + 13], 58, fill=(14, 18, 26, 255), outline=(70, 90, 120, 255), width=2)
    hole = Image.new("L", im.size, 0)
    ImageDraw.Draw(hole).rounded_rectangle([px, py, px + pw - 1, py + ph - 1], 46, fill=255)
    ph_layer.putalpha(Image.composite(Image.new("L", im.size, 0), ph_layer.getchannel("A"), hole))
    im.alpha_composite(shade); im.alpha_composite(lid); im.alpha_composite(ph_layer)
    path = WORK / "devices.png"
    im.save(path)
    mask = Image.new("L", (pw, ph), 0)   # rounds the phone recording's corners to the screen's
    ImageDraw.Draw(mask).rounded_rectangle([0, 0, pw - 1, ph - 1], 46, fill=255)
    mask.save(WORK / "phone_mask.png")
    chrome(pw, ph).save(WORK / "phone_chrome.png")   # status bar, Dynamic Island and home indicator over the screen
    return path


def mob_scene():
    lp, lchain, total = timed_parts("mob", "mobd", 1)
    pp, pchain, _ = timed_parts("mob", "mobp", 2)
    x, y, w, h = LAP
    px, py, pw, ph = PHONE
    frames = device_frames()
    st, sb = safe_insets(pw)
    filters = ";".join([f"[0:v]trim=end={total:.3f},setpts=PTS-STARTPTS,fps={FPS}[bg]", *lp, *pp,
                        f"{lchain},crop={VIEW_W}:{VIEW_H}:0:0,scale={w}:{h}:flags=lanczos,setsar=1[lap]",
                        f"{pchain},scale={pw}:-2:flags=lanczos,setsar=1,crop={pw}:{ph - st - sb}:0:0,pad={pw}:{ph}:0:{st}:white,format=rgba[ph1]",
                        f"[7:v]format=rgba[pc]", f"[ph1][pc]overlay=0:0,format=rgba[ph0]", f"[6:v]format=gray[pm]", f"[ph0][pm]alphamerge[pho]",
                        f"[bg][lap]overlay={x}:{y}[a1]", f"[a1][pho]overlay={px}:{py}[a2]",
                        f"[3:v]format=rgba[dev]", f"[a2][dev]overlay=0:0[a3]",
                        f"[4:v]format=rgba[lab]", f"[a3][lab]overlay=W-w-34:30[b2]",
                        f"[5:v]format=rgba,fade=t=in:st=0.5:d=0.45:alpha=1,fade=t=out:st=5.4:d=0.5:alpha=1[ch]",
                        f"[b2][ch]overlay=x='{SLIDE}':y=72:eval=frame:shortest=1,format=yuv420p[v]"])
    out = WORK / "mob.mp4"
    run(["-i", str(MOTION / "mob.mp4"), "-i", str(RAW / "mobd.webm"), "-i", str(RAW / "mobp.webm"), "-loop", "1", "-t", f"{total:.3f}", "-i", str(frames),
         "-loop", "1", "-t", f"{total:.3f}", "-i", str(MOTION / "label_live.png"), "-loop", "1", "-t", f"{total:.3f}", "-i", str(MOTION / "chapter_mob.png"),
         "-loop", "1", "-t", f"{total:.3f}", "-i", str(WORK / "phone_mask.png"),
         "-loop", "1", "-t", f"{total:.3f}", "-i", str(WORK / "phone_chrome.png"),
         "-filter_complex", filters, "-map", "[v]", "-t", f"{total:.3f}", "-r", str(FPS), "-c:v", "libx264", "-preset", "medium", "-crf", "16", "-pix_fmt", "yuv420p", str(out)])
    print(f"mob: laptop + phone, final {total:.1f}s")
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


def shimmer(seconds=2.6):
    t = np.arange(int(seconds * SR)) / SR
    return sum(np.sin(2 * np.pi * f * t) * np.exp(-t / 0.9) for f in (1046.5, 1318.5, 1568.0, 2093.0)) / 4 * np.minimum(1, t / 0.05)


def sound_bed(total, starts):
    bed = np.zeros(int(total * SR) + SR)
    lead = lambda scene: timing[scene]["lead"] if scene in timing else LIVE_LEAD
    at = lambda scene, k: starts[ORDER.index(scene)] + lead(scene) + cues[scene][k]
    # opening: a deep hit as the logo appears, a shimmer as the star crosses it (no whooshes between scenes)
    add(bed, 0.55, boom(2.8), 0.26)
    add(bed, 0.65, shimmer(), 0.05)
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
    add(bed, at("s9", 5) - 0.05, boom(2.8), 0.22)
    bed *= np.clip((total - np.arange(len(bed)) / SR) / 3.0, 0, 1) * np.clip(np.arange(len(bed)) / SR / 0.3, 0, 1)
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


READABLE = [("Two forty seven, A.M.", "2:47 a.m."), ("two forty seven, A.M.", "2:47 a.m."), ("app dot js", "app.js"),
            ("line forty nine", "line 49"), ("one hundred incidents", "100 incidents"), ("four hours", "4 hours"),
            ("thirty percent", "30%"), ("about seven thousand two hundred dollars", "about $7,200"), ("around seventy.", "around $70."),
            ("about seventy dollars", "about $70"), ("ten percent", "10%"), ("Fifty simultaneous", "50 simultaneous"),
            ("Eighty seconds", "80 seconds"), ("eighty seconds", "80 seconds"), ("fourteen", "14"), ("L L M S dot text", "llms.txt")]


def readable(text):
    for spoken, written in READABLE:
        text = text.replace(spoken, written)
    return text


def build_captions(starts, total):
    from PIL import ImageFont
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
                d.rounded_rectangle([960 - w / 2 - 31, 9, 960 + w / 2 + 31, CAP_H - 9], 18, fill=PANEL + (255,), outline=(255, 255, 255, 30), width=2)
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


def chapters_file(starts, total):
    meta = WORK / "chapters.txt"
    rows = [";FFMETADATA1", "title=Behave Kyndryl: agentic incident resolution on Microsoft Azure (Team HacKyn)"]
    bounds = starts[1:] + [total]
    for scene, a, b in zip(ORDER, starts, bounds):
        rows += ["[CHAPTER]", "TIMEBASE=1/1000", f"START={int(a * 1000)}", f"END={int(b * 1000)}", f"title={CHAPTER_NAMES[scene]}"]
    meta.write_text("\n".join(rows) + "\n")
    return meta


# -- build ----------------------------------------------------------------------------------------------------
segments = {}
for scene in ORDER:
    if scene == "mob":
        segments[scene] = mob_scene()
    elif scene in TIMED:
        segments[scene] = timed_scene(scene)
    elif scene in timing:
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
captions = build_captions(starts, total)
chapters = chapters_file(starts, total)

# join the scenes in groups (keeps each ffmpeg graph small), then add voice, bed and captions in one pass
inputs, graph = [], []
for scene in ORDER:
    inputs += ["-i", str(segments[scene][0])]
for scene in ORDER:
    inputs += ["-i", str(AUDIO / f"{scene}.wav")]
inputs += ["-i", str(bed), "-i", str(captions), "-i", str(chapters)]
prev = "[0:v]"
for i in range(1, len(ORDER)):
    out = f"[x{i}]" if i < len(ORDER) - 1 else "[vx]"
    graph.append(f"{prev}[{i}:v]xfade=transition={INTO.get(ORDER[i], 'smoothleft')}:duration={XF}:offset={starts[i]:.3f}{out}")
    prev = out
n = len(ORDER)
graph.append(f"[{2 * n + 1}:v]format=rgba,fps={FPS}[cap];[vx][cap]overlay=0:H-h-6:eof_action=pass,format=yuv420p[v]")
for i, scene in enumerate(ORDER):
    ms = int((starts[i] + segments[scene][1]) * 1000)
    graph.append(f"[{n + i}:a]aresample={SR},aformat=channel_layouts=stereo,adelay=delays={ms}:all=1[a{i}]")
graph.append("".join(f"[a{i}]" for i in range(n)) + f"[{2 * n}:a]amix=inputs={n + 1}:normalize=0:duration=longest,"
             f"atrim=0:{total:.3f},alimiter=limit=0.95[a]")
master = WORK / "master.mp4"
run([*inputs, "-filter_complex", ";".join(graph), "-map", "[v]", "-map", "[a]", "-map_metadata", str(2 * n + 2), "-map_chapters", str(2 * n + 2),
     "-t", f"{total:.3f}", "-r", str(FPS), "-c:v", "libx264", "-preset", "slow", "-crf", "16", "-pix_fmt", "yuv420p", "-c:a", "aac", "-b:a", "192k",
     "-ar", str(SR), "-movflags", "+faststart", str(master)])
# the delivery file: two-pass, sized for the submission (about 95 MB at most)
budget = int(min(3200, (95 * 8 * 1024) / total - 160))   # video kbit/s, leaving 160 kbit/s for audio
for p in (1, 2):
    run(["-i", str(master), "-map", "0", "-c:v", "libx264", "-preset", "slow", "-b:v", f"{budget}k", "-pass", str(p), "-passlogfile", str(WORK / "pass"),
         "-pix_fmt", "yuv420p", *(["-an", "-f", "null", "/dev/null"] if p == 1 else ["-c:a", "aac", "-b:a", "160k", "-movflags", "+faststart", str(OUTPUT)])])
print("scene starts:", {s: round(t, 1) for s, t in zip(ORDER, starts)})
print(f"VIDEO {OUTPUT} {length(OUTPUT):.1f}s, {OUTPUT.stat().st_size / 1e6:.1f} MB, video {budget} kbit/s")
