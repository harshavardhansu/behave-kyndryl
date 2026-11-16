"""A 10-second deep-sea intro: sinking from lit blue water into black, then the title.

    .venv/bin/python scripts/video/intro_sea.py <ffmpeg> <output.mp4>

Look: vertical blue-to-black gradient, soft light shafts from the surface, slow rising particles, white type.
"""
import math
import random
import subprocess
import sys

from PIL import Image, ImageDraw, ImageFilter, ImageFont

FF, OUT = sys.argv[1], sys.argv[2]
W, H, FPS, SECONDS = 1920, 1080, 30, 10
N = FPS * SECONDS
SF = "/System/Library/Fonts/SFNS.ttf"
BLUE, PALE, WHITE, RED, MUTED = (90, 175, 255), (150, 205, 255), (255, 255, 255), (255, 70, 45), (160, 190, 225)
random.seed(7)


def clamp(x, a=0.0, b=1.0):
    return max(a, min(b, x))


def ease(x):
    x = clamp(x)
    return 1 - (1 - x) ** 3


def font(size, weight):
    f = ImageFont.truetype(SF, size)
    f.set_variation_by_name(weight)
    return f


# -- the water column: taller than the frame, the camera sinks through it ------------------------------------------
COL = int(H * 1.9)
stops = [(0.0, (14, 96, 190)), (0.22, (6, 62, 138)), (0.48, (2, 26, 62)), (0.7, (0, 8, 22)), (1.0, (0, 0, 0))]
column = Image.new("RGB", (1, COL))
for y in range(COL):
    p = y / (COL - 1)
    for (p0, c0), (p1, c1) in zip(stops, stops[1:]):
        if p0 <= p <= p1:
            k = (p - p0) / (p1 - p0)
            column.putpixel((0, y), tuple(int(a + (b - a) * k) for a, b in zip(c0, c1)))
            break
column = column.resize((W, COL)).convert("RGBA")

# light shafts from the surface, blurred, attached to the column so they fall away as we sink
shafts = Image.new("RGBA", (W, COL), (0, 0, 0, 0))
d = ImageDraw.Draw(shafts)
for cx, spread, alpha in [(560, 120, 46), (820, 90, 38), (1080, 150, 52), (1340, 80, 34), (1500, 110, 30)]:
    d.polygon([(cx - 26, 0), (cx + 26, 0), (cx + spread + 260, int(COL * 0.55)), (cx - spread + 140, int(COL * 0.55))], fill=(150, 210, 255, alpha))
shafts = shafts.filter(ImageFilter.GaussianBlur(38))
# dissolve the shafts with depth so they never end in an edge: full at the surface, gone by 45% of the column
fall = Image.new("L", (1, COL))
for y in range(COL):
    fall.putpixel((0, y), int(255 * clamp(1 - y / (COL * 0.45)) ** 1.6))
shafts.putalpha(Image.composite(shafts.getchannel("A"), Image.new("L", (W, COL), 0), fall.resize((W, COL))))

# particles: depth gives size, brightness and speed
parts = [dict(x=random.uniform(0, W), y=random.uniform(0, H), z=random.uniform(0.25, 1.0), ph=random.uniform(0, 6.28)) for _ in range(150)]
dots = {}


def dot(r, a):
    key = (r, a)
    if key not in dots:
        s = r * 6
        im = Image.new("RGBA", (s, s), (0, 0, 0, 0))
        ImageDraw.Draw(im).ellipse([s / 2 - r, s / 2 - r, s / 2 + r, s / 2 + r], fill=(185, 225, 255, a))
        dots[key] = im.filter(ImageFilter.GaussianBlur(r * 0.8))
    return dots[key]


def sprite(parts, size, weight, track=0):
    """One line of text from (string, colour) parts, with optional letter spacing."""
    f = font(size, weight)
    chars = [(c, col) for s, col in parts for c in s]
    width = sum(f.getlength(c) for c, _ in chars) + track * (len(chars) - 1)
    asc, desc = f.getmetrics()
    im = Image.new("RGBA", (int(width) + 8, asc + desc + 8), (0, 0, 0, 0))
    dr, x = ImageDraw.Draw(im), 4
    for c, col in chars:
        dr.text((x, 4), c, font=f, fill=col)
        x += f.getlength(c) + track
    return im


TITLE = sprite([("Behave ", WHITE), ("Kyndryl", RED)], 150, "Heavy")
TAG = sprite([("Agentic incident resolution on Microsoft Azure", WHITE)], 46, "Medium")
KICK = sprite([("TEAM  ", MUTED), ("Hac", WHITE), ("Kyn", RED)], 30, "Bold", track=6)
LINE_W = 520


def put(frame, im, x, y, alpha):
    if alpha <= 0:
        return
    if alpha < 1:
        im = im.copy()
        im.putalpha(im.getchannel("A").point(lambda v: int(v * alpha)))
    frame.alpha_composite(im, (int(x), int(y)))


proc = subprocess.Popen([FF, "-hide_banner", "-loglevel", "error", "-y", "-f", "rawvideo", "-pix_fmt", "rgb24", "-s", f"{W}x{H}",
                         "-r", str(FPS), "-i", "-", "-c:v", "libx264", "-preset", "slow", "-crf", "16", "-pix_fmt", "yuv420p",
                         "-movflags", "+faststart", OUT], stdin=subprocess.PIPE)
for n in range(N):
    t = n / FPS
    depth = (COL - H) * (0.5 - 0.5 * math.cos(math.pi * clamp(t / 7.0)))   # sink smoothly, settle at the bottom by 7 s
    frame = column.crop((0, int(depth), W, int(depth) + H)).copy()
    sway = Image.new("RGBA", (W, H), (0, 0, 0, 0))
    sway.alpha_composite(shafts.crop((0, int(depth), W, int(depth) + H)))
    pulse = 0.75 + 0.25 * math.sin(t * 1.3)
    sway.putalpha(sway.getchannel("A").point(lambda v: int(v * pulse)))
    frame.alpha_composite(sway, (int(14 * math.sin(t * 0.6)), 0))
    for p in parts:   # rise slowly, parallax against the descent
        y = (p["y"] - t * 22 * p["z"] + depth * 0.35 * p["z"]) % (H + 40) - 20
        x = p["x"] + 10 * math.sin(t * 0.8 + p["ph"])
        a = int(70 + 170 * p["z"] * (0.6 + 0.4 * math.sin(t * 2 + p["ph"])))
        r = 1 + int(2.6 * p["z"])
        im = dot(r, min(255, a))
        frame.alpha_composite(im, (int(x - im.width / 2), int(y - im.height / 2)))
    # title sequence: one element at a time, fades and short slide-ups
    cy = H / 2 - 60
    a1 = ease((t - 3.0) / 0.9)
    put(frame, TITLE, W / 2 - TITLE.width / 2, cy - TITLE.height / 2 + 26 * (1 - a1), a1)
    a2 = ease((t - 4.3) / 0.6)
    lw = int(LINE_W * a2)
    if lw > 0:
        ImageDraw.Draw(frame).rectangle([W / 2 - lw / 2, cy + 98, W / 2 + lw / 2, cy + 101], fill=BLUE + (int(255 * a2),))
    a3 = ease((t - 4.8) / 0.7)
    put(frame, TAG, W / 2 - TAG.width / 2, cy + 130 + 18 * (1 - a3), a3)
    a4 = ease((t - 5.9) / 0.6)
    put(frame, KICK, W / 2 - KICK.width / 2, cy + 230 + 14 * (1 - a4), a4)
    fade = clamp((t - 9.0) / 1.0)            # last second to black
    out = frame.convert("RGB")
    if fade > 0:
        out = Image.blend(out, Image.new("RGB", (W, H)), fade)
    if t < 0.6:                                # first moments from black
        out = Image.blend(Image.new("RGB", (W, H)), out, t / 0.6)
    proc.stdin.write(out.tobytes())
proc.stdin.close()
proc.wait()
print("intro written:", OUT)
