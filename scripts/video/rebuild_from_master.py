"""Re-theme a finished demo video without re-recording it.

    python scripts/video/rebuild_from_master.py <work-dir> <master.mp4> <master.srt> <output.mp4>

The animated scenes are re-rendered (motion.py, any VIDEO_THEME) into <work-dir>/motion. The live product footage and
the complete soundtrack (narration, sound bed) are taken from the finished master video, on exactly the same timeline:
scene starts are read back from the master's caption file (first caption of each scene minus its lead-in).

The master's live footage still carries its old overlays (chapter cards, "LIVE PRODUCT" label, caption pills). Each is
covered by an opaque replacement in the new style, at the same place and for longer than the original was visible, so
nothing of the old style shows through.
"""
import json
import re
import subprocess
import sys
from pathlib import Path

from PIL import Image, ImageDraw, ImageFont

V, MASTER, SRT, OUTPUT = Path(sys.argv[1]), Path(sys.argv[2]), Path(sys.argv[3]), Path(sys.argv[4])
FF = (V / "ffmpeg_path.txt").read_text().strip()
MOTION, WORK = V / "motion", V / "rebuild"
WORK.mkdir(exist_ok=True)
W, H, FPS, XF = 1920, 1080, 30, 0.6
SF = "/System/Library/Fonts/SFNS.ttf"

# the new style (matches motion.py's dark theme, or its sea theme with VIDEO_THEME=sea)
import os
if os.environ.get("VIDEO_THEME") == "sea":
    PANEL, EDGE, WHITE, MUTED = (2, 12, 30), (30, 150, 255, 110), (255, 255, 255), (160, 190, 225)
    TEAL, RED = (125, 200, 255), (30, 150, 255)          # kicker text and the accent bar / dot, both sea blue
else:
    PANEL, EDGE, WHITE, MUTED = (12, 24, 27), (255, 255, 255, 46), (240, 243, 242), (148, 166, 165)
    TEAL, RED = (64, 168, 160), (255, 70, 45)

ORDER = ["s1", "s2", "s2t", "s2b", "LIVE", "s8x", "s8", "s9"]
TRANSITIONS = {"s2": "fadeblack", "s2t": "circleopen", "s2b": "fade", "LIVE": "circleopen", "s8x": "circleclose", "s8": "smoothleft", "s9": "smoothleft"}
FIRST_CAPTION = {"s1": "80 seconds.", "s2": "Behave Kyndryl is built", "s2t": "For the engineers", "s2b": "Underneath, six pillars.",
                 "s3": "Let's see it work.", "s4": "Now the agents.", "s5": "The remediation agent", "s6": "Here is the Tool Gateway",
                 "s7": "Every finished mission", "s8x": "Picture 2:47 a.m.", "s8": "So what does this change?", "s9": "Any language."}
LEAD = {"s1": 0.6, "s2t": 1.0}
CHAPTERS = {"s3": ("01", "INTAKE", "Any project, any language, inspected safely"),
            "s4": ("02", "INVESTIGATE", "The Orchestrator forms the team, agents find the cause"),
            "s5": ("03", "FIX", "An exact code change, approved by a second person"),
            "s6": ("04", "VERIFY", "Through the Tool Gateway, measured on the running service"),
            "s7": ("05", "LEARN", "Organizational memory in Azure AI Search")}
LABELS = {"live": "LIVE PRODUCT  ·  real data", "fast": "LIVE PRODUCT  ·  waiting sped up"}
LABEL_OF = {"s3": "live", "s4": "fast", "s5": "fast", "s6": "live", "s7": "live"}
CHAPTER_NAMES = ["Opening", "Built on Microsoft Azure", "Technical architecture", "Six pillars", "Live: intake", "Live: investigation",
                 "Live: fix and approval", "Live: verified result", "Live: organizational memory", "Where it pays off", "Business value", "Close"]


def run(args):
    result = subprocess.run([FF, "-hide_banner", "-loglevel", "error", "-y", *args], capture_output=True, text=True)
    if result.returncode:
        raise SystemExit(result.stderr[-3000:])


def frames(path):
    """Exact frame count of a constant-rate 30 fps video."""
    info = subprocess.run([FF, "-hide_banner", "-i", str(path), "-map", "0:v", "-c", "copy", "-f", "null", "-"], capture_output=True, text=True).stderr
    return int(re.findall(r"frame=\s*(\d+)", info)[-1])


def font(size, weight):
    f = ImageFont.truetype(SF, size)
    f.set_variation_by_name(weight)
    return f


def width(text, size, weight, track=0):
    """Pixel width of a sprite drawn by motion.text() (glyph widths, tracking, 4 px padding each side)."""
    f = font(size, weight)
    w = sum(f.getlength(c) for c in text) + track * (len(text) - 1) if track else f.getlength(text)
    return int(w) + 8


# -- timeline, read back from the master's captions -----------------------------------------------------------
def parse_srt(path):
    caps = []
    for block in path.read_text().strip().split("\n\n"):
        lines = block.split("\n")
        a, b = lines[1].split(" --> ")
        to_s = lambda s: (lambda h, m, rest: int(h) * 3600 + int(m) * 60 + float(rest.replace(",", ".")))(*s.split(":"))
        caps.append([to_s(a), to_s(b), " ".join(lines[2:])])
    return caps


caps = parse_srt(SRT)
S = {s: round(next(a for a, b, t in caps if t.startswith(pre)) - LEAD.get(s, 0.5), 2) for s, pre in FIRST_CAPTION.items()}
lengths = {s: frames(MOTION / f"{s}.mp4") / FPS for s in ["s1", "s2", "s2t", "s2b", "s8x", "s8", "s9"]}
total = S["s9"] + round(lengths["s9"], 2)
print("scene starts:", S)
print("total:", round(total, 2), "| master:", round(frames(MASTER) / FPS, 2))


# -- covers for the master's old overlays ---------------------------------------------------------------------
def chapter_cover(scene):
    num, kick, title = CHAPTERS[scene]
    w_old = max(width(num + "   " + kick, 24, "Bold", 5), width(title, 40, "Bold")) + 80   # the old card body
    cw, ch = w_old + 56, 170                                                                 # body + its shadow, from x = 0
    im = Image.new("RGBA", (cw, ch), (0, 0, 0, 0))
    d = ImageDraw.Draw(im)
    d.rounded_rectangle([-20, 0, cw - 1, ch - 1], 16, fill=PANEL + (255,), outline=EDGE, width=2)
    d.rectangle([0, 0, 7, ch - 1], fill=RED + (255,))
    x, f1, f2 = 44, font(22, "Bold"), font(40, "Bold")
    for c in f"{num}   {kick}":
        d.text((x, 42), c, font=f1, fill=TEAL + (255,))
        x += f1.getlength(c) + 5
    d.text((44, 80), title, font=f2, fill=WHITE + (255,))
    path = WORK / f"cover_{scene}.png"
    im.save(path)
    return path


def label_cover(kind):
    w_old = max(width(t, 24, "Semibold", 1) for t in LABELS.values()) + 64
    cw, ch = w_old + 12, 66
    im = Image.new("RGBA", (cw, ch), (0, 0, 0, 0))
    d = ImageDraw.Draw(im)
    d.rounded_rectangle([0, 0, cw - 1, ch - 1], ch // 2, fill=PANEL + (255,), outline=EDGE, width=2)
    f = font(24, "Semibold")
    text = LABELS[kind]
    tw = sum(f.getlength(c) for c in text) + len(text) - 1
    x = (cw - tw - 26) / 2
    d.ellipse([x, ch / 2 - 7, x + 14, ch / 2 + 7], fill=RED + (255,))
    x += 26
    for c in text:
        d.text((x, ch / 2), c, font=f, fill=WHITE + (255,), anchor="lm")
        x += f.getlength(c) + 1
    path = WORK / f"label_{kind}.png"
    im.save(path)
    return path, cw


# -- captions: opaque pills, slightly larger than the master's, same timing ------------------------------------
CAP_FPS, CAP_H = 10, 92


def caption_track():
    timed = [list(c) for c in caps]
    f = font(36, "Medium")
    cache = {}

    def strip(text):
        if text not in cache:
            im = Image.new("RGBA", (W, CAP_H), (0, 0, 0, 0))
            if text:
                w = f.getlength(text)
                d = ImageDraw.Draw(im)
                d.rounded_rectangle([960 - w / 2 - 31, 9, 960 + w / 2 + 31, CAP_H - 9], 18, fill=PANEL + (255,), outline=(255, 255, 255, 30), width=2)
                d.text((960, CAP_H / 2), text, font=f, fill=WHITE + (255,), anchor="mm")
            cache[text] = im.tobytes()
        return cache[text]

    out = WORK / "captions.mov"
    proc = subprocess.Popen([FF, "-hide_banner", "-loglevel", "error", "-y", "-f", "rawvideo", "-pix_fmt", "rgba", "-s", f"{W}x{CAP_H}",
                             "-r", str(CAP_FPS), "-i", "-", "-c:v", "qtrle", str(out)], stdin=subprocess.PIPE)
    for n in range(int(total * CAP_FPS) + 1):
        t = n / CAP_FPS
        text = next((c[2] for c in timed if c[0] <= t < c[1]), "")
        proc.stdin.write(strip(text))
    proc.stdin.close()
    proc.wait()
    # The live block opens on a held frame that already shows its first caption; this pill covers it inside the block.
    first = next(c[2] for c in timed if c[2].startswith(FIRST_CAPTION["s3"]))
    Image.frombytes("RGBA", (W, CAP_H), strip(first)).save(WORK / "caption_live_head.png")
    return out


def chapters_file():
    meta = WORK / "chapters.txt"
    starts = [S[s] for s in ["s1", "s2", "s2t", "s2b", "s3", "s4", "s5", "s6", "s7", "s8x", "s8", "s9"]]
    rows = [";FFMETADATA1", "title=Behave Kyndryl: agentic incident resolution on Microsoft Azure"]
    for name, a, b in zip(CHAPTER_NAMES, starts, starts[1:] + [total]):
        rows += ["[CHAPTER]", "TIMEBASE=1/1000", f"START={int(a * 1000)}", f"END={int(b * 1000)}", f"title={name}"]
    meta.write_text("\n".join(rows) + "\n")
    return meta


# -- build -----------------------------------------------------------------------------------------------------
captions = caption_track()
chapters = chapters_file()
labels = {k: label_cover(k) for k in LABELS}
covers = {s: chapter_cover(s) for s in CHAPTERS}

live_start, live_end = S["s3"], S["s8x"] + XF            # the live block occupies [S3, S8x + 0.6] in both videos
keep_a, keep_b = live_start + 0.7, S["s8x"] - 0.1        # frames clear of the master's transitions into and out of it
live_len = live_end - live_start + 0.1

# Pass 1: the live block from the master, with its old overlays covered (video only).
inputs = ["-ss", f"{keep_a:.3f}", "-i", str(MASTER)]                                    # 0: master video from the first clean frame
for k in ("live", "fast"):
    inputs += ["-loop", "1", "-framerate", str(FPS), "-t", f"{live_len:.3f}", "-i", str(labels[k][0])]   # 1, 2
for s in CHAPTERS:
    inputs += ["-loop", "1", "-framerate", str(FPS), "-t", f"{live_len:.3f}", "-i", str(covers[s])]      # 3..7
inputs += ["-loop", "1", "-framerate", str(FPS), "-t", "1", "-i", str(WORK / "caption_live_head.png")]   # 8

g = [f"[0:v]trim=end={keep_b - keep_a:.3f},setpts=PTS-STARTPTS,"
     f"tpad=start_mode=clone:start_duration=0.7:stop_mode=clone:stop_duration=0.8,fps={FPS},format=rgba[lb0]"]
R = {s: S[s] - live_start for s in CHAPTERS}
fast_from, fast_to = R["s4"] + 0.3, R["s6"] + 0.3
label_x = W - 28 - labels["live"][1]
g.append("[1:v]format=rgba[lab_live];[2:v]format=rgba[lab_fast]")
g.append(f"[lb0][lab_live]overlay={label_x}:24:enable='not(between(t,{fast_from:.3f},{fast_to:.3f}))'[lb1]")
g.append(f"[lb1][lab_fast]overlay={label_x}:24:enable='between(t,{fast_from:.3f},{fast_to:.3f})'[lb2]")
prev = "lb2"
for i, s in enumerate(CHAPTERS):
    r = R[s]
    fade_in = "" if s == "s3" else f"fade=t=in:st={r + 0.1:.3f}:d=0.3:alpha=1,"
    g.append(f"[{3 + i}:v]format=rgba,{fade_in}fade=t=out:st={r + 6.0:.3f}:d=0.3:alpha=1[cv{i}]")
    g.append(f"[{prev}][cv{i}]overlay=0:88:enable='between(t,{max(0, r - 0.05):.3f},{r + 6.4:.3f})'[lbc{i}]")
    prev = f"lbc{i}"
g.append(f"[8:v]format=rgba[headcap];[{prev}][headcap]overlay=0:{H - CAP_H - 6}:eof_action=pass:enable='between(t,0,0.8)',format=yuv420p[live]")
live_file = WORK / "live_block.mp4"
run([*inputs, "-filter_complex", ";".join(g), "-map", "[live]", "-an", "-t", f"{live_len:.3f}", "-r", str(FPS),
     "-c:v", "libx264", "-preset", "medium", "-crf", "10", "-pix_fmt", "yuv420p", str(live_file)])
print("live block:", frames(live_file), "frames")

# Pass 2: new scenes + live block, transitions, captions; the master's soundtrack copied unchanged.
inputs = []
for s in ["s1", "s2", "s2t", "s2b"]:
    inputs += ["-i", str(MOTION / f"{s}.mp4")]                                         # 0..3
inputs += ["-i", str(live_file)]                                                        # 4
for s in ["s8x", "s8", "s9"]:
    inputs += ["-i", str(MOTION / f"{s}.mp4")]                                         # 5..7
inputs += ["-i", str(captions), "-i", str(MASTER), "-i", str(chapters)]                # 8, 9 (audio), 10
streams = {"s1": "0:v", "s2": "1:v", "s2t": "2:v", "s2b": "3:v", "LIVE": "4:v", "s8x": "5:v", "s8": "6:v", "s9": "7:v"}
g = [f"[{src}]fps={FPS},settb=1/{FPS},format=yuv420p[{s}]" for s, src in streams.items()]
offset = {"s2": S["s2"], "s2t": S["s2t"], "s2b": S["s2b"], "LIVE": S["s3"], "s8x": S["s8x"], "s8": S["s8"], "s9": S["s9"]}
prev = "s1"
for s in ORDER[1:]:
    out = "vx" if s == "s9" else f"x_{s}"
    g.append(f"[{prev}][{s}]xfade=transition={TRANSITIONS[s]}:duration={XF}:offset={offset[s]:.3f}[{out}]")
    prev = out
g.append(f"[8:v]format=rgba,fps={FPS}[cap];[vx][cap]overlay=0:H-h-6:eof_action=pass,format=yuv420p[v]")
run([*inputs, "-filter_complex", ";".join(g), "-map", "[v]", "-map", "9:a", "-map_metadata", "10", "-map_chapters", "10",
     "-t", f"{total:.3f}", "-r", str(FPS), "-c:v", "libx264", "-preset", "slow", "-crf", "12", "-x264-params", "aq-mode=3:aq-strength=1.0:deblock=-1,-1",
     "-profile:v", "high", "-level", "4.2", "-pix_fmt", "yuv420p",
     "-c:a", "copy", "-movflags", "+faststart", str(OUTPUT)])
print(f"VIDEO {OUTPUT} {frames(OUTPUT) / FPS:.2f}s")
json.dump({"starts": S, "total": total}, open(WORK / "timeline.json", "w"), indent=1)
