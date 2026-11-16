"""Insert the incident-report scene (preview, then PDF download) into the finished sea-theme video.

    VIDEO_THEME=sea .venv/bin/python scripts/video/insert_report.py <work-dir> <recording.webm> <voice-dir> <in.mp4> <in.srt> <out.mp4> <out.srt>

The scene goes between "Organizational memory" and "Where it pays off": a hard cut in from the live block and the same
circle transition out into the next scene. Everything after it moves later by the scene's length; the voiceover is rebuilt
from the per-scene clips (voice only, as in the rest of the video) and the captions are shifted to match.
"""
import json
import re
import subprocess
import sys
from pathlib import Path

from PIL import Image, ImageDraw, ImageFont

V, REC, VOICE, IN, IN_SRT, OUT, OUT_SRT = (Path(a) for a in sys.argv[1:8])
FF = (V / "ffmpeg_path.txt").read_text().strip()
WORK = V / "report"
WORK.mkdir(exist_ok=True)
W, H, FPS, XF = 1920, 1080, 30, 0.6
SF = "/System/Library/Fonts/SFNS.ttf"
PANEL, EDGE, WHITE = (2, 12, 30), (30, 150, 255, 110), (255, 255, 255)
KICK, ACCENT = (125, 200, 255), (30, 150, 255)

timeline = json.loads((V / "rebuild" / "timeline.json").read_text())
CUT = timeline["starts"]["s8x"]               # where the live block starts turning into "Where it pays off"
RESUME = CUT + XF                             # first frame of that scene after the old transition
SEGMENTS = [(1.2, 3.557), (5.834, 14.24)]     # War Room -> report opens (the loading wait is cut) -> scroll -> download
SCENE = sum(b - a for a, b in SEGMENTS)
SHIFT = SCENE - 2 * XF                        # our scene, minus the transition we overlap at its end and the one we drop
VOICE_AT = 0.6                                # narration starts this far into the scene
LINE = "Each incident ends with a shareable report: preview it, then download the PDF."


def run(args):
    r = subprocess.run([FF, "-hide_banner", "-loglevel", "error", "-y", *args], capture_output=True, text=True)
    if r.returncode:
        raise SystemExit(r.stderr[-3000:])


def font(size, weight):
    f = ImageFont.truetype(SF, size)
    f.set_variation_by_name(weight)
    return f


# -- overlays in the sea style: chapter card, caption pill --------------------------------------------------------
def chapter_card():
    num, kick, title = "06", "REPORT", "Preview the incident report, then download the PDF"
    f1, f2 = font(22, "Bold"), font(40, "Bold")
    w = int(max(sum(f1.getlength(c) + 5 for c in f"{num}   {kick}"), f2.getlength(title))) + 88
    im = Image.new("RGBA", (w + 20, 170), (0, 0, 0, 0))
    d = ImageDraw.Draw(im)
    d.rounded_rectangle([-20, 0, w + 19, 169], 16, fill=PANEL + (255,), outline=EDGE, width=2)
    d.rectangle([0, 0, 7, 169], fill=ACCENT + (255,))
    x = 44
    for c in f"{num}   {kick}":
        d.text((x, 42), c, font=f1, fill=KICK + (255,))
        x += f1.getlength(c) + 5
    d.text((44, 80), title, font=f2, fill=WHITE + (255,))
    path = WORK / "chapter.png"
    im.save(path)
    return path


def caption():
    f = font(36, "Medium")
    w = f.getlength(LINE)
    im = Image.new("RGBA", (W, 92), (0, 0, 0, 0))
    d = ImageDraw.Draw(im)
    d.rounded_rectangle([960 - w / 2 - 31, 9, 960 + w / 2 + 31, 83], 18, fill=PANEL + (255,), outline=(255, 255, 255, 30), width=2)
    d.text((960, 46), LINE, font=f, fill=WHITE + (255,), anchor="mm")
    path = WORK / "caption.png"
    im.save(path)
    return path


voice_len = float(re.search(r"Duration: (\d+):(\d+):([\d.]+)", subprocess.run([FF, "-hide_banner", "-i", str(VOICE / "s7r.wav")],
                                                                              capture_output=True, text=True).stderr).group(3))

# -- 1. the report scene, full frame, with label, chapter card and caption -----------------------------------------
label = V / "rebuild" / "label_live.png"
label_w = Image.open(label).width
g = [f"[0:v]trim=start={a}:end={b},setpts=PTS-STARTPTS,fps={FPS}[p{i}]" for i, (a, b) in enumerate(SEGMENTS)]
g.append("".join(f"[p{i}]" for i in range(len(SEGMENTS))) + f"concat=n={len(SEGMENTS)}:v=1:a=0,scale={W}:{H}:flags=lanczos,format=rgba[base]")
g.append(f"[base][1:v]overlay={W - 28 - label_w}:24[l1]")
g.append(f"[2:v]format=rgba,fade=t=in:st=0.15:d=0.3:alpha=1,fade=t=out:st=1.85:d=0.3:alpha=1[card]")   # gone before the report opens
g.append(f"[l1][card]overlay=0:88:enable='between(t,0,2.2)'[l2]")
g.append(f"[l2][3:v]overlay=0:{H - 92 - 6}:enable='between(t,{VOICE_AT:.2f},{VOICE_AT + voice_len + 0.4:.2f})',format=yuv420p[v]")
scene = WORK / "report_scene.mp4"
run(["-i", str(REC), "-loop", "1", "-framerate", str(FPS), "-t", f"{SCENE:.3f}", "-i", str(label),
     "-loop", "1", "-framerate", str(FPS), "-t", f"{SCENE:.3f}", "-i", str(chapter_card()),
     "-loop", "1", "-framerate", str(FPS), "-t", f"{SCENE:.3f}", "-i", str(caption()),
     "-filter_complex", ";".join(g), "-map", "[v]", "-t", f"{SCENE:.3f}", "-r", str(FPS),
     "-c:v", "libx264", "-preset", "medium", "-crf", "12", "-pix_fmt", "yuv420p", str(scene)])

# -- 2. splice: before | report scene (hard cut) | circle transition | the rest -----------------------------------
total_in = timeline["total"]
total = total_in + SHIFT
g = [f"[0:v]trim=end={CUT:.3f},setpts=PTS-STARTPTS,fps={FPS},settb=1/{FPS}[a]",
     f"[1:v]fps={FPS},settb=1/{FPS}[r]",
     f"[0:v]trim=start={RESUME:.3f},setpts=PTS-STARTPTS,fps={FPS},settb=1/{FPS}[b]",
     f"[a][r]concat=n=2:v=1:a=0,settb=1/{FPS}[ar]",
     f"[ar][b]xfade=transition=circleclose:duration={XF}:offset={CUT + SCENE - XF:.3f},format=yuv420p[v]"]
video_only = WORK / "video_only.mp4"
run(["-i", str(IN), "-i", str(scene), "-filter_complex", ";".join(g), "-map", "[v]", "-an", "-r", str(FPS),
     "-c:v", "libx264", "-preset", "slow", "-crf", "12", "-x264-params", "aq-mode=3:aq-strength=1.0:deblock=-1,-1",
     "-profile:v", "high", "-level", "4.2", "-pix_fmt", "yuv420p", str(video_only)])

# -- 3. the voiceover, every clip placed at its measured spot, moved later after the cut ---------------------------
places = json.loads((V / "voice_places.json").read_text())
places = {s: (t + SHIFT if t >= CUT else t) for s, t in places.items()}
places["s7r"] = CUT + VOICE_AT
inputs, g = [], []
for i, (s, t) in enumerate(places.items()):
    inputs += ["-i", str(VOICE / f"{s}.wav")]
    g.append(f"[{i}:a]aresample=48000,aformat=channel_layouts=stereo,adelay=delays={int(round(t * 1000))}:all=1[a{i}]")
g.append("".join(f"[a{i}]" for i in range(len(places))) + f"amix=inputs={len(places)}:normalize=0:duration=longest,apad,atrim=0:{total:.3f},alimiter=limit=0.95[a]")
voice = WORK / "voice.wav"
run([*inputs, "-filter_complex", ";".join(g), "-map", "[a]", str(voice)])

# -- 4. captions and chapters ----------------------------------------------------------------------------------------
def to_s(s):
    h, m, rest = s.split(":")
    return int(h) * 3600 + int(m) * 60 + float(rest.replace(",", "."))


def ts(x):
    ms = int(round(x * 1000))
    return f"{ms // 3600000:02d}:{ms // 60000 % 60:02d}:{ms // 1000 % 60:02d},{ms % 1000:03d}"


cues = []
for blk in IN_SRT.read_text().strip().split("\n\n"):
    lines = blk.split("\n")
    a, b = (to_s(x) for x in lines[1].split(" --> "))
    if a >= CUT:
        a, b = a + SHIFT, b + SHIFT
    cues.append((a, b, "\n".join(lines[2:])))
cues.append((CUT + VOICE_AT, CUT + VOICE_AT + voice_len + 0.4, LINE))
cues.sort()
OUT_SRT.write_text("\n\n".join(f"{i}\n{ts(a)} --> {ts(b)}\n{t}" for i, (a, b, t) in enumerate(cues, 1)) + "\n")

starts = timeline["starts"]
marks = [("Opening", starts["s1"]), ("Built on Microsoft Azure", starts["s2"]), ("Technical architecture", starts["s2t"]),
         ("Six pillars", starts["s2b"]), ("Live: intake", starts["s3"]), ("Live: investigation", starts["s4"]),
         ("Live: fix and approval", starts["s5"]), ("Live: verified result", starts["s6"]), ("Live: organizational memory", starts["s7"]),
         ("Live: incident report", CUT), ("Where it pays off", starts["s8x"] + SHIFT), ("Business value", starts["s8"] + SHIFT),
         ("Close", starts["s9"] + SHIFT)]
rows = [";FFMETADATA1", "title=Behave Kyndryl: agentic incident resolution on Microsoft Azure"]
for (name, a), (_, b) in zip(marks, marks[1:] + [("", total)]):
    rows += ["[CHAPTER]", "TIMEBASE=1/1000", f"START={int(a * 1000)}", f"END={int(b * 1000)}", f"title={name}"]
chapters = WORK / "chapters.txt"
chapters.write_text("\n".join(rows) + "\n")

# -- 5. mux --------------------------------------------------------------------------------------------------------------
run(["-i", str(video_only), "-i", str(voice), "-i", str(chapters), "-map", "0:v", "-map", "1:a", "-map_metadata", "2", "-map_chapters", "2",
     "-c:v", "copy", "-c:a", "aac", "-b:a", "192k", "-t", f"{total:.3f}", "-movflags", "+faststart", str(OUT)])
json.dump({"cut": CUT, "scene": SCENE, "shift": SHIFT, "total": total, "places": places}, open(WORK / "insert.json", "w"), indent=1)
print(f"report scene {SCENE:.2f}s at {CUT:.2f}s; later content moved {SHIFT:+.2f}s; total {total:.2f}s -> {OUT}")
