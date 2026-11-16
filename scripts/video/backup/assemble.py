"""Assemble one backup video: title card + the real screen recording + Azure voice-over + captions + closing card.

    python scripts/video/backup/assemble.py <flow> <work-dir> <output.mp4>

<work-dir>/<flow>/ holds <flow>.webm and marks.json (record.mjs) and audio/<step>.wav plus audio/spans.json (voice.py).
Every narrated step of the recording is lined up with its voice segment: waits logged by the recorder are sped up
(and labelled), and when the voice runs longer than the screen action, the last frame is held. Nothing is cut.
"""
import json
import subprocess
import sys
from pathlib import Path

from PIL import Image, ImageDraw, ImageFont

FLOW, WORK, OUTPUT = sys.argv[1], Path(sys.argv[2]), Path(sys.argv[3])
HERE = Path(__file__).parent
ROOT = HERE.parent.parent.parent
FF = (ROOT / "video-output/work-v2/ffmpeg_path.txt").read_text().strip()
FONTS = HERE.parent / "fonts"
D = WORK / FLOW
TMP = D / "build"
TMP.mkdir(exist_ok=True)
marks = json.loads((D / "marks.json").read_text())
script = json.loads((HERE / "narration.json").read_text())[FLOW]
spans = json.loads((D / "audio/spans.json").read_text())
W, H, FPS, SR = 1920, 1080, 30, 24000
SHOWN_WAIT = 2.5          # seconds a long wait is shown for, sped up
TEAL, ORANGE, INK = (41, 112, 122), (255, 70, 45), (22, 22, 22)


def run(*args):
    subprocess.run([FF, "-hide_banner", "-loglevel", "error", "-y", *map(str, args)], check=True)


def duration(path) -> float:
    out = subprocess.run([FF, "-hide_banner", "-i", str(path)], capture_output=True, text=True).stderr
    h, m, s = out.split("Duration: ")[1].split(",")[0].split(":")
    return int(h) * 3600 + int(m) * 60 + float(s)


def font(size, bold=False):
    return ImageFont.truetype(str(FONTS / ("Inter-SemiBold.ttf" if bold else "Inter-Regular.ttf")), size)


def card(path, kicker, title, lines):
    """A plain title or closing card in the deck's colours."""
    im = Image.new("RGB", (W, H), (242, 241, 238))
    d = ImageDraw.Draw(im)
    d.rectangle([0, 0, 24, H], fill=TEAL)
    d.text((150, 300), "Behave", font=font(54, True), fill=TEAL)
    d.text((150 + d.textlength("Behave ", font=font(54, True)), 300), "Kyndryl", font=font(54, True), fill=ORANGE)
    d.text((150, 410), kicker.upper(), font=font(30, True), fill=(87, 83, 79))
    y = 470
    for chunk in wrap(title, font(72, True), 1600, d):
        d.text((150, y), chunk, font=font(72, True), fill=INK)
        y += 92
    y += 30
    for line in lines:
        d.text((150, y), line, font=font(36), fill=(60, 60, 60))
        y += 56
    d.text((150, 200), "Team HacKyn · Agentic AI Kyndryl U.S. Hackathon", font=font(28), fill=(110, 110, 110))
    im.save(path)


def wrap(text, f, width, d):
    words, lines, line = text.split(), [], ""
    for w in words:
        if d.textlength((line + " " + w).strip(), font=f) > width:
            lines.append(line)
            line = w
        else:
            line = (line + " " + w).strip()
    return lines + [line]


def still(png, seconds, out):
    run("-loop", 1, "-t", f"{seconds:.3f}", "-i", png, "-vf", f"fps={FPS},format=yuv420p", "-c:v", "libx264", "-preset", "veryfast", "-crf", "18", out)


# -- 1. the recording, cut into its narrated steps; long waits sped up --------------------------------------
# A flow may be recorded in two parts (a mission resumed after the recorder stopped): part 1 up to its "cut",
# then part 2. Each step id is used once, at its first occurrence.
parts = [(D / f"{FLOW}.webm", marks)]
for n in range(2, 12):
    if (D / f"marks-{n}.json").exists():
        parts.append((D / f"{FLOW}-{n}.webm", json.loads((D / f"marks-{n}.json").read_text())))
bounds, seen = [], set()   # (step id, raw file, start, end, waits)
for raw_file, m in parts:
    end = m.get("cut", m["length"])
    every = [s for s in m["steps"] if s["t"] < end]   # a step ends where the next recorded step begins
    nxt = {id(s): (every[i + 1]["t"] if i + 1 < len(every) else end) for i, s in enumerate(every)}
    kept = [s for s in every if s["id"] in script["steps"]]
    kept = [s for s in kept if not (s["id"] in seen or seen.add(s["id"]))]
    for i, s in enumerate(kept):
        waits_here = [(a, b) for a, b in m["waits"] + m.get("extra_waits", []) if b - a > SHOWN_WAIT + 0.5]
        start, stop = s["t"], nxt[id(s)]
        if s["id"] in ("intro", "resume"):   # begin once the workspace has loaded: no health page, no loading screen
            first = [b for a, b in m["waits"] if start <= a < stop]
            if first:
                start = max(start, first[0] - 0.4)
        bounds.append((s["id"], raw_file, start, stop, waits_here))

# a report that was not reached in the recording is shown from its PDF at the end
if "report" in script["steps"] and (D / "report.pdf").exists() and not any(b[0] == "report" for b in bounds):
    bounds.append(("report", None, 0.0, 0.0, []))
clips, timeline = [], []   # timeline: (step id, start in final video, voice length)
cursor = 0.0
title_png, close_png = TMP / "title.png", TMP / "close.png"
card(title_png, script["kicker"], script["title"], script.get("lines", []))
card(close_png, "Outcome", script["closing_title"], script.get("closing_lines", []))


def piece(raw, a, b, speed, out, label=None):
    vf = f"trim={a:.3f}:{b:.3f},setpts=(PTS-STARTPTS)/{speed:.4f},fps={FPS},scale={W}:{H}:flags=lanczos"
    if label:
        vf += (f",drawbox=x=40:y=40:w=470:h=64:color=black@0.62:t=fill,"
               f"drawtext=fontfile={FONTS / 'Inter-SemiBold.ttf'}:text='{label}':x=64:y=58:fontsize=30:fontcolor=white")
    run("-i", raw, "-vf", vf + ",format=yuv420p", "-an", "-c:v", "libx264", "-preset", "veryfast", "-crf", "18", out)


n = 0
for sid, raw, a, b, waits in [("title", None, None, None, [])] + bounds + [("closing", None, None, None, [])]:
    voice = spans[sid]["length"] if sid in spans else 0.0
    if sid in ("title", "closing"):
        length = max(voice + 1.2, 4.0)
        out = TMP / f"{n:02d}_{sid}.mp4"
        still(title_png if sid == "title" else close_png, length, out)
        clips.append(out); timeline.append((sid, cursor, voice)); cursor += length; n += 1
        continue
    if sid == "report" and (D / "report.pdf").exists():
        import pypdfium2
        pdf = pypdfium2.PdfDocument(str(D / "report.pdf"))
        pages = script.get("report_pages", [0, 1])
        length = max(voice + 1.0, 7.0)
        for k, number in enumerate(pages):
            img = pdf[number].render(scale=2.2).to_pil().convert("RGB")
            img = img.resize((int(img.width * 1000 / img.height), 1000), Image.LANCZOS)
            frame = Image.new("RGB", (W, H), (232, 230, 226))
            frame.paste(img, ((W - img.width) // 2, 40))
            png = TMP / f"{n:02d}_report_{k}.png"
            frame.save(png)
            out = TMP / f"{n:02d}_report_{k}.mp4"
            still(png, length / len(pages), out)
            clips.append(out); n += 1
        timeline.append((sid, cursor, voice)); cursor += length
        continue
    # split [a, b] into normal and sped-up pieces
    parts, t = [], a
    for wa, wb in waits:
        if wb <= a or wa >= b:
            continue
        wa, wb = max(wa, a), min(wb, b)
        if wb - wa <= SHOWN_WAIT + 0.5:
            continue
        if wa > t:
            parts.append((t, wa, 1.0))
        parts.append((wa, wb, (wb - wa) / SHOWN_WAIT))
        t = wb
    if b > t:
        parts.append((t, b, 1.0))
    start, shown = cursor, 0.0
    for pa, pb, speed in parts:
        if pb - pa < 0.05:
            continue
        out = TMP / f"{n:02d}_{sid}.mp4"
        piece(raw, pa, pb, speed, out)
        d = duration(out)
        clips.append(out); shown += d; n += 1
    if voice + 0.6 > shown:   # hold the last frame while the voice finishes
        hold = voice + 0.6 - shown
        last = TMP / f"{n:02d}_{sid}_hold.png"
        run("-sseof", "-0.1", "-i", clips[-1], "-frames:v", 1, "-update", 1, last)
        out = TMP / f"{n:02d}_{sid}_hold.mp4"
        still(last, hold, out)
        clips.append(out); shown += hold; n += 1
    timeline.append((sid, start, voice))
    cursor += shown

# -- 2. join the pictures ----------------------------------------------------------------------------------
lst = TMP / "list.txt"
lst.write_text("".join(f"file '{c.name}'\n" for c in clips))
video = TMP / "video.mp4"
run("-f", "concat", "-safe", 0, "-i", lst, "-c", "copy", video)
length = duration(video)

# -- 3. the voice, each segment at its step's start ----------------------------------------------------------
inputs, filters = [], []
for i, (sid, start, voice) in enumerate([t for t in timeline if t[0] in spans]):
    inputs += ["-i", D / "audio" / f"{sid}.wav"]
    ms = int((start + (0.6 if sid != "title" else 0.5)) * 1000)
    filters.append(f"[{i}:a]adelay={ms}|{ms}[a{i}]")
count = len(filters)
mix = ";".join(filters) + ";" + "".join(f"[a{i}]" for i in range(count)) + f"amix=inputs={count}:normalize=0,apad,atrim=0:{length:.3f}[out]"
audio = TMP / "voice.wav"
run(*inputs, "-filter_complex", mix, "-map", "[out]", "-ar", 48000, audio)

# -- 4. captions: each spoken sentence while it is spoken ----------------------------------------------------
def ts(x):
    h, m, s = int(x // 3600), int(x % 3600 // 60), x % 60
    return f"{h}:{m:02d}:{s:05.2f}"


ass = [
    "[Script Info]", "ScriptType: v4.00+", f"PlayResX: {W}", f"PlayResY: {H}", "",
    "[V4+ Styles]",
    "Format: Name, Fontname, Fontsize, PrimaryColour, OutlineColour, BackColour, Bold, BorderStyle, Outline, Shadow, Alignment, MarginL, MarginR, MarginV",
    "Style: Cap,Inter,42,&H00FFFFFF,&H00202020,&H80000000,0,1,2.6,1.2,2,220,220,52", "",
    "[Events]", "Format: Layer, Start, End, Style, Text",
]
for sid, start, voice in timeline:
    if sid not in spans:
        continue
    offset = start + (0.6 if sid != "title" else 0.5)
    for a, b, text in spans[sid]["spans"]:
        ass.append(f"Dialogue: 0,{ts(offset + a)},{ts(offset + b + 0.15)},Cap,{text}")
(TMP / "captions.ass").write_text("\n".join(ass) + "\n")

# -- 5. final file -------------------------------------------------------------------------------------------
OUTPUT.parent.mkdir(parents=True, exist_ok=True)
run("-i", video, "-i", audio, "-vf", f"subtitles={TMP / 'captions.ass'}:fontsdir={FONTS}",
    "-c:v", "libx264", "-preset", "medium", "-crf", "20", "-pix_fmt", "yuv420p", "-c:a", "aac", "-b:a", "160k",
    "-movflags", "+faststart", "-shortest", OUTPUT)
print(f"{OUTPUT.name}: {duration(OUTPUT):.1f} s")
