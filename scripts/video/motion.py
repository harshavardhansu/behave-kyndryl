"""Animated (motion-graphics) scenes for the demo video, rendered frame by frame with Pillow and encoded with ffmpeg.

    python scripts/video/motion.py <video-work-dir> [scene ...]

Reads audio/durations.json and audio/cues.json (written by make_audio.py) so every element appears exactly when the
voice reaches it. Writes motion/<scene>.mp4 (video only), motion/timing.json, and the overlays used on the live scenes.
"""
import json
import math
import random
import subprocess
import sys
from functools import lru_cache
from multiprocessing import Pool
from pathlib import Path

from PIL import Image, ImageChops, ImageDraw, ImageFilter, ImageFont

V = Path(sys.argv[1])
ONLY = sys.argv[2:]
FF = (V / "ffmpeg_path.txt").read_text().strip()
AUDIO, OUT = V / "audio", V / "motion"
OUT.mkdir(exist_ok=True)
DUR = json.loads((AUDIO / "durations.json").read_text())
CUES = json.loads((AUDIO / "cues.json").read_text())
LOG = (V / "assets" / "blog-error.log").read_text().splitlines()
W, H, FPS = 1920, 1080, 30
LEAD = {"s1": 0.6, "s2t": 1.0}
TAIL = {"s1": 2.4, "s2": 1.4, "s2t": 1.6, "s2b": 1.2, "s8x": 2.6, "s8": 1.4, "s9": 3.2}

# -- palette ------------------------------------------------------------------------------------------------
BG = (6, 8, 20)
WHITE, MUTED, DIM = (244, 246, 252), (150, 162, 192), (88, 98, 128)
VIOLET, CYAN, ROSE, ORANGE = (124, 92, 255), (34, 211, 238), (244, 63, 94), (255, 70, 45)
AZURE, AZURE_L, GREEN, AMBER = (0, 120, 212), (80, 170, 255), (52, 211, 153), (251, 191, 36)
SF, MONO = "/System/Library/Fonts/SFNS.ttf", "/System/Library/Fonts/SFNSMono.ttf"


def clamp(x, a=0.0, b=1.0):
    return a if x < a else b if x > b else x


def ease(x):  # ease-out cubic
    x = clamp(x)
    return 1 - (1 - x) ** 3


def smooth(x):
    x = clamp(x)
    return x * x * (3 - 2 * x)


def prog(t, start, dur):
    return clamp((t - start) / dur)


def mix(c1, c2, p):
    return tuple(int(a + (b - a) * p) for a, b in zip(c1, c2))


@lru_cache(None)
def font(size, weight="Bold", mono=False):
    f = ImageFont.truetype(MONO if mono else SF, size)
    f.set_variation_by_name(weight)
    return f


# -- cached sprites ---------------------------------------------------------------------------------------
def _with_glow(im, glow, radius, strength=1.6):
    pad = radius * 2
    out = Image.new("RGBA", (im.width + pad * 2, im.height + pad * 2), glow + (0,))
    alpha = Image.new("L", out.size, 0)
    alpha.paste(im.getchannel("A"), (pad, pad))
    alpha = alpha.filter(ImageFilter.GaussianBlur(radius)).point(lambda v: min(255, int(v * strength)))
    out.putalpha(alpha)
    out.alpha_composite(im, (pad, pad))
    out.info["pad"] = im.info.get("pad", 0) + pad
    return out


@lru_cache(None)
def text(parts, size, weight="Bold", mono=False, track=0, glow=None, radius=18):
    """parts: a string (white) or a tuple of (text, colour) pairs drawn on one line."""
    if isinstance(parts, str):
        parts = ((parts, WHITE),)
    f = font(size, weight, mono)
    chars = [(c, col) for txt, col in parts for c in txt]
    width = sum(f.getlength(c) for c, _ in chars) + track * max(0, len(chars) - 1) if track else sum(f.getlength(t) for t, _ in parts)
    asc, desc = f.getmetrics()
    im = Image.new("RGBA", (int(width) + 8, asc + desc + 8), (0, 0, 0, 0))
    d = ImageDraw.Draw(im)
    x = 4
    if track:
        for c, col in chars:
            d.text((x, 4), c, font=f, fill=col)
            x += f.getlength(c) + track
    else:
        for txt, col in parts:
            d.text((x, 4), txt, font=f, fill=col)
            x += f.getlength(txt)
    im.info["pad"] = 4
    return _with_glow(im, glow, radius, 0.7) if glow else im


@lru_cache(None)
def gradient(w, h, stops, vertical=False):
    """Linear gradient through the given colour stops (RGB or RGBA)."""
    stops = [s if len(s) == 4 else s + (255,) for s in stops]
    n = h if vertical else w
    strip = Image.new("RGBA", (1, n) if vertical else (n, 1))
    for i in range(n):
        p = i / max(1, n - 1) * (len(stops) - 1)
        k = min(int(p), len(stops) - 2)
        strip.putpixel((0, i) if vertical else (i, 0), mix(stops[k], stops[k + 1], p - k))
    return strip.resize((w, h))


@lru_cache(None)
def panel(w, h, r=22, fill=(255, 255, 255, 13), border=(255, 255, 255, 38), bw=2, glow=None, accent=None, grad_border=False):
    im = Image.new("RGBA", (w, h), (0, 0, 0, 0))
    d = ImageDraw.Draw(im)
    d.rounded_rectangle([0, 0, w - 1, h - 1], r, fill=fill)
    top = gradient(w, max(2, h // 3), ((255, 255, 255, 16), (255, 255, 255, 0)), vertical=True)  # glass highlight
    mask = Image.new("L", (w, h), 0)
    ImageDraw.Draw(mask).rounded_rectangle([0, 0, w - 1, h - 1], r, fill=255)
    hl = Image.new("RGBA", (w, h), (0, 0, 0, 0))
    hl.paste(top, (0, 0))
    hl.putalpha(ImageChops.multiply(hl.getchannel("A"), mask))
    im.alpha_composite(hl)
    if grad_border:
        ring = Image.new("L", (w, h), 0)
        ImageDraw.Draw(ring).rounded_rectangle([0, 0, w - 1, h - 1], r, outline=255, width=bw + 1)
        g = gradient(w, h, (VIOLET, CYAN, VIOLET)).copy()
        g.putalpha(ring)
        im.alpha_composite(g)
    else:
        d.rounded_rectangle([0, 0, w - 1, h - 1], r, outline=border, width=bw)
    if accent:
        bar = gradient(6, h - 2 * r, (accent, mix(accent, WHITE, 0.35)), vertical=True)
        im.alpha_composite(bar, (0, r))
    im.info["pad"] = 0
    return _with_glow(im, glow, 22, 1.2) if glow else im


@lru_cache(None)
def dot(r, colour, glow=True):
    pad = r * 4
    im = Image.new("RGBA", (pad * 2, pad * 2), colour + (0,))
    d = ImageDraw.Draw(im)
    if glow:
        halo = Image.new("L", im.size, 0)
        ImageDraw.Draw(halo).ellipse([pad - r * 2, pad - r * 2, pad + r * 2, pad + r * 2], fill=150)
        halo = halo.filter(ImageFilter.GaussianBlur(r * 1.2))
        im.putalpha(halo)
    d.ellipse([pad - r, pad - r, pad + r, pad + r], fill=colour + (255,))
    im.info["pad"] = 0
    return im


@lru_cache(None)
def blob(r, colour, alpha=150):
    s = max(8, r // 6)
    small = Image.new("L", (s * 4, s * 4), 0)
    ImageDraw.Draw(small).ellipse([s, s, 3 * s, 3 * s], fill=alpha)
    small = small.filter(ImageFilter.GaussianBlur(s * 0.45))
    a = small.resize((r * 4, r * 4), Image.BICUBIC)
    im = Image.new("RGBA", a.size, colour + (0,))
    im.putalpha(a)
    im.info["pad"] = 0
    return im


_FADE = {}


def faded(im, o):
    if im.info.get("volatile"):  # made for this frame only: never cached
        c = im.copy()
        c.putalpha(im.getchannel("A").point(lambda v: int(v * o)))
        return c
    key = (id(im), o)
    hit = _FADE.get(key)
    if hit is None or hit[0] is not im:
        if len(_FADE) > 3000:
            _FADE.clear()
        c = im.copy()
        c.putalpha(im.getchannel("A").point(lambda v: int(v * o)))
        hit = _FADE[key] = (im, c)  # keeps im alive, so its id cannot be reused
    return hit[1]


def put(frame, im, x, y, o=1.0, anchor="lt"):
    """Composite a sprite. anchor 'lt' = content top-left, 'mm' = centre, 'mt' = top-centre (glow padding excluded)."""
    if o <= 0.004:
        return
    pad = im.info.get("pad", 0)
    if anchor == "mm":
        x, y = x - im.width / 2, y - im.height / 2
    elif anchor == "mt":
        x, y = x - im.width / 2, y - pad
    elif anchor == "rt":
        x, y = x - im.width + pad, y - pad
    else:
        x, y = x - pad, y - pad
    if o < 0.996:
        im = faded(im, round(o * 48) / 48)
    x, y = int(round(x)), int(round(y))
    sx, sy = max(0, -x), max(0, -y)
    ex, ey = min(im.width, W - x), min(im.height, H - y)
    if ex > sx and ey > sy:
        frame.alpha_composite(im, (x + sx, y + sy), (sx, sy, ex, ey))


# -- backgrounds ------------------------------------------------------------------------------------------
@lru_cache(None)
def background(kind):
    bw, bh = W + 240, H + 140
    base = gradient(bw, bh, (mix(BG, (14, 16, 40), 0.6), BG, (4, 6, 14)), vertical=True).copy()
    spots = {
        "default": [(0.18, 0.12, 620, VIOLET, 120), (0.86, 0.9, 680, CYAN, 70), (0.6, 0.35, 420, (60, 40, 160), 70)],
        "azure": [(0.2, 0.2, 640, AZURE, 120), (0.85, 0.85, 640, CYAN, 70), (0.75, 0.15, 420, VIOLET, 70)],
        "alert": [(0.5, 0.55, 760, (150, 14, 34), 120), (0.1, 0.9, 420, (90, 10, 20), 90)],
        "gold": [(0.2, 0.15, 620, (30, 140, 110), 90), (0.85, 0.85, 640, (170, 110, 20), 80), (0.6, 0.3, 380, VIOLET, 60)],
    }[kind]
    for fx, fy, r, colour, alpha in spots:
        b = blob(r, colour, alpha)
        base.alpha_composite(b, (int(fx * bw - b.width / 2), int(fy * bh - b.height / 2)))
    grid = Image.new("RGBA", (bw, bh), (0, 0, 0, 0))
    g = ImageDraw.Draw(grid)
    for x in range(0, bw, 80):
        g.line([(x, 0), (x, bh)], fill=(255, 255, 255, 7))
    for y in range(0, bh, 80):
        g.line([(0, y), (bw, y)], fill=(255, 255, 255, 7))
    vignette = Image.new("L", (bw // 8, bh // 8), 0)
    ImageDraw.Draw(vignette).ellipse([-bw // 32, -bh // 40, bw // 8 + bw // 32, bh // 8 + bh // 40], fill=255)
    vignette = vignette.filter(ImageFilter.GaussianBlur(14)).resize((bw, bh), Image.BICUBIC)
    grid.putalpha(ImageChops.multiply(grid.getchannel("A"), vignette))
    base.alpha_composite(grid)
    dark = Image.new("RGBA", (bw, bh), (0, 0, 0, 0))
    dark.putalpha(ImageChops.invert(vignette).point(lambda v: int(v * 0.55)))
    base.alpha_composite(dark)
    return base


def bg_frame(kind, t):
    b = background(kind)
    x = 120 + 90 * math.sin(t * 0.11)
    y = 70 + 50 * math.cos(t * 0.09)
    return b.crop((int(x), int(y), int(x) + W, int(y) + H))


def blend_bg(k1, k2, p, t):
    a = bg_frame(k1, t)
    if p <= 0:
        return a
    b = bg_frame(k2, t)
    return b if p >= 1 else Image.blend(a, b, p)


# -- icons ------------------------------------------------------------------------------------------------
@lru_cache(None)
def icon(kind, colour, size=60):
    s = 4  # supersample
    n = size * s
    im = Image.new("RGBA", (n, n), (0, 0, 0, 0))
    mask = Image.new("L", (n, n), 0)
    ImageDraw.Draw(mask).rounded_rectangle([0, 0, n - 1, n - 1], n // 4, fill=255)
    g = gradient(n, n, (mix(colour, WHITE, 0.25), colour, mix(colour, BG, 0.35)), vertical=True).copy()
    g.putalpha(mask)
    im.alpha_composite(g)
    d = ImageDraw.Draw(im)
    w = int(n * 0.07)
    c = n / 2
    k = n / 100  # glyph units: 0..100
    P = lambda *pts: [(x * k, y * k) for x, y in pts]
    white = (255, 255, 255, 255)
    if kind == "people":
        d.ellipse([30 * k, 22 * k, 50 * k, 42 * k], outline=white, width=w)
        d.arc([20 * k, 48 * k, 60 * k, 88 * k], 200, 340, fill=white, width=w)
        d.ellipse([56 * k, 28 * k, 72 * k, 44 * k], outline=white, width=w)
        d.arc([50 * k, 52 * k, 82 * k, 84 * k], 210, 330, fill=white, width=w)
    elif kind == "shield":
        d.line(P((50, 18), (78, 28), (76, 56), (50, 82), (24, 56), (22, 28), (50, 18)), fill=white, width=w, joint="curve")
        d.line(P((38, 50), (47, 59), (63, 41)), fill=white, width=w, joint="curve")
    elif kind == "identity":
        d.rounded_rectangle([18 * k, 26 * k, 82 * k, 74 * k], 8 * k, outline=white, width=w)
        d.ellipse([28 * k, 38 * k, 44 * k, 54 * k], outline=white, width=w)
        d.line(P((52, 42), (72, 42)), fill=white, width=w)
        d.line(P((52, 56), (66, 56)), fill=white, width=w)
    elif kind == "key":
        d.ellipse([18 * k, 34 * k, 46 * k, 62 * k], outline=white, width=w)
        d.line(P((46, 48), (82, 48)), fill=white, width=w)
        d.line(P((72, 48), (72, 60)), fill=white, width=w)
        d.line(P((62, 48), (62, 58)), fill=white, width=w)
    elif kind == "files":
        d.line(P((18, 30), (40, 30), (46, 38), (82, 38), (82, 74), (18, 74), (18, 30)), fill=white, width=w, joint="curve")
    elif kind == "containers":
        for y in (22, 44, 66):
            d.rounded_rectangle([24 * k, y * k, 76 * k, (y + 14) * k], 3 * k, outline=white, width=w)
    elif kind == "foundry":
        pts = [(50 + 30 * math.cos(math.radians(a)), 50 + 30 * math.sin(math.radians(a))) for a in range(-90, 271, 60)]
        d.line(P(*pts), fill=white, width=w, joint="curve")
        d.ellipse([42 * k, 42 * k, 58 * k, 58 * k], fill=white)
    elif kind == "search":
        d.ellipse([22 * k, 22 * k, 60 * k, 60 * k], outline=white, width=w)
        d.line(P((56, 56), (78, 78)), fill=white, width=int(w * 1.3))
    elif kind == "speech":
        for i, hgt in enumerate((14, 30, 46, 30, 14)):
            x = 26 + i * 12
            d.line(P((x, 50 - hgt / 2), (x, 50 + hgt / 2)), fill=white, width=w)
    elif kind == "insights":
        d.line(P((18, 74), (82, 74)), fill=white, width=w)
        d.line(P((22, 64), (40, 46), (54, 56), (78, 28)), fill=white, width=w, joint="curve")
    elif kind == "registry":
        for i, y in enumerate((24, 40, 56)):
            d.rounded_rectangle([(24 + i * 4) * k, y * k, (70 + i * 4) * k, (y + 18) * k], 3 * k, outline=white, width=w)
    elif kind == "github":
        d.ellipse([28 * k, 18 * k, 42 * k, 32 * k], outline=white, width=w)
        d.ellipse([28 * k, 68 * k, 42 * k, 82 * k], outline=white, width=w)
        d.ellipse([60 * k, 34 * k, 74 * k, 48 * k], outline=white, width=w)
        d.line(P((35, 32), (35, 68)), fill=white, width=w)
        d.line(P((67, 48), (67, 54), (40, 66)), fill=white, width=w, joint="curve")
    elif kind == "actions":
        d.ellipse([18 * k, 18 * k, 82 * k, 82 * k], outline=white, width=w)
        d.polygon(P((42, 34), (68, 50), (42, 66)), fill=white)
    elif kind == "lock":
        d.rounded_rectangle([26 * k, 46 * k, 74 * k, 80 * k], 6 * k, outline=white, width=w)
        d.arc([34 * k, 22 * k, 66 * k, 58 * k], 180, 360, fill=white, width=w)
        d.line(P((34, 40), (34, 47)), fill=white, width=w)
        d.line(P((66, 40), (66, 47)), fill=white, width=w)
    elif kind == "pulse":
        d.line(P((14, 52), (34, 52), (42, 30), (52, 74), (60, 44), (66, 52), (86, 52)), fill=white, width=w, joint="curve")
    elif kind == "bolt":
        d.polygon(P((56, 14), (28, 56), (48, 56), (42, 86), (72, 42), (52, 42)), fill=white)
    elif kind == "coin":
        d.ellipse([20 * k, 20 * k, 80 * k, 80 * k], outline=white, width=w)
        f = ImageFont.truetype(SF, int(46 * k))
        f.set_variation_by_name("Bold")
        d.text((c, c + 2 * k), "$", font=f, fill=white, anchor="mm")
    elif kind == "gear":
        for a in range(0, 360, 45):
            x, y = 50 + 30 * math.cos(math.radians(a)), 50 + 30 * math.sin(math.radians(a))
            d.ellipse([(x - 7) * k, (y - 7) * k, (x + 7) * k, (y + 7) * k], fill=white)
        d.ellipse([24 * k, 24 * k, 76 * k, 76 * k], fill=white)
        d.ellipse([38 * k, 38 * k, 62 * k, 62 * k], fill=mix(colour, BG, 0.1) + (255,))
    elif kind == "leaf":
        d.chord([22 * k, 18 * k, 92 * k, 88 * k], 90, 270, fill=white)
        d.chord([8 * k, 12 * k, 78 * k, 82 * k], 270, 90, fill=white)
        d.line(P((28, 78), (66, 30)), fill=mix(colour, BG, 0.1) + (255,), width=w)
    im = im.resize((size, size), Image.LANCZOS)
    im.info["pad"] = 0
    return im


@lru_cache(None)
def tile(w, h, title, sub, kind, colour, active=False, title_size=28):
    im = panel(w, h, 20, fill=(255, 255, 255, 16 if active else 11), border=mix(colour, WHITE, 0.2) + (200,) if active else (255, 255, 255, 40),
               bw=2, accent=colour).copy()
    ic = icon(kind, colour, 58)
    im.alpha_composite(ic, (26, (h - 58) // 2 if h < 150 else 24))
    tx = 26 + 58 + 20
    ty = (h - 58) // 2 - 4 if h < 150 else 22
    t1 = text(title, title_size, "Semibold")
    im.alpha_composite(t1, (tx - 4, ty - 4))
    if sub:
        t2 = text(((sub, MUTED),), 21 if title_size >= 28 else 19, "Regular")
        im.alpha_composite(t2, (tx - 4, ty + title_size + 6))
    im.info["pad"] = 0
    if active:
        return _with_glow(im, colour, 26, 1.0)
    return im


def chip(label, colour, size=22, fill_alpha=40, pad_x=18, pad_y=9, weight="Medium"):
    return _chip(label, colour, size, fill_alpha, pad_x, pad_y, weight)


@lru_cache(None)
def _chip(label, colour, size, fill_alpha, pad_x, pad_y, weight):
    t = text(((label, mix(colour, WHITE, 0.55)),), size, weight)
    w, h = t.width - 8 + pad_x * 2, t.height - 8 + pad_y * 2
    im = Image.new("RGBA", (w, h), (0, 0, 0, 0))
    ImageDraw.Draw(im).rounded_rectangle([0, 0, w - 1, h - 1], h // 2, fill=colour + (fill_alpha,), outline=colour + (150,), width=2)
    im.alpha_composite(t, (pad_x - 4, pad_y - 4))
    im.info["pad"] = 0
    return im


def kicker(frame, t, label, colour, title, start=0.0, x=80, y=58, size=56):
    p = ease(prog(t, start, 0.7))
    put(frame, text(((label, colour),), 22, "Semibold", track=7), x, y + 10 * (1 - p), p)
    p2 = ease(prog(t, start + 0.15, 0.8))
    put(frame, text(title, size, "Bold"), x, y + 34 + 16 * (1 - p2), p2)


# -- path helpers ------------------------------------------------------------------------------------------
class Ink:
    """Translucent drawing onto an opaque frame. (Pillow's ImageDraw writes RGBA values without blending on an RGBA
    image, so faint lines came out at full strength.) Each shape is drawn on a small layer and composited."""

    def __init__(self, frame):
        self.frame = frame

    def _do(self, method, xy, *args, **kwargs):
        flat = [v for p in xy for v in p] if isinstance(xy[0], (tuple, list)) else list(xy)
        xs, ys = flat[0::2], flat[1::2]
        pad = int(kwargs.get("width", 1)) + 3
        x0, y0 = max(0, int(min(xs)) - pad), max(0, int(min(ys)) - pad)
        x1, y1 = min(W, int(max(xs)) + pad + 1), min(H, int(max(ys)) + pad + 1)
        if x1 <= x0 or y1 <= y0:
            return
        layer = Image.new("RGBA", (x1 - x0, y1 - y0), (0, 0, 0, 0))
        shifted = [(flat[i] - x0, flat[i + 1] - y0) for i in range(0, len(flat), 2)]
        if method in ("ellipse", "arc", "rounded_rectangle", "rectangle"):
            shifted = [shifted[0][0], shifted[0][1], shifted[1][0], shifted[1][1]]
        getattr(ImageDraw.Draw(layer), method)(shifted, *args, **kwargs)
        self.frame.alpha_composite(layer, (x0, y0))

    def line(self, xy, *a, **k): self._do("line", xy, *a, **k)
    def ellipse(self, xy, *a, **k): self._do("ellipse", xy, *a, **k)
    def arc(self, xy, *a, **k): self._do("arc", xy, *a, **k)
    def polygon(self, xy, *a, **k): self._do("polygon", xy, *a, **k)
    def rounded_rectangle(self, xy, *a, **k): self._do("rounded_rectangle", xy, *a, **k)


def path_length(path):
    return sum(math.dist(a, b) for a, b in zip(path, path[1:]))


def point_on(path, s):
    for a, b in zip(path, path[1:]):
        seg = math.dist(a, b)
        if s <= seg:
            f = s / seg if seg else 0
            return a[0] + (b[0] - a[0]) * f, a[1] + (b[1] - a[1]) * f
        s -= seg
    return path[-1]


def draw_path(d, path, p, colour, width=3):
    total = path_length(path) * p
    pts = [path[0]]
    for a, b in zip(path, path[1:]):
        seg = math.dist(a, b)
        if total >= seg:
            pts.append(b)
            total -= seg
        else:
            f = total / seg if seg else 0
            pts.append((a[0] + (b[0] - a[0]) * f, a[1] + (b[1] - a[1]) * f))
            break
    if len(pts) > 1:
        d.line(pts, fill=colour, width=width, joint="curve")


# -- shared: the logo reveal --------------------------------------------------------------------------------
@lru_cache(None)
def logo_img(track, size=150):
    return text((("Behave ", WHITE), ("Kyndryl", ORANGE)), size, "Heavy", track=track)


def sweep(im, p):
    a = im.getchannel("A")
    band = Image.new("L", im.size, 0)
    x = -260 + (im.width + 520) * p
    ImageDraw.Draw(band).polygon([(x, 0), (x + 110, 0), (x + 40, im.height), (x - 70, im.height)], fill=210)
    band = band.filter(ImageFilter.GaussianBlur(16))
    light = Image.new("RGBA", im.size, (255, 255, 255, 0))
    light.putalpha(ImageChops.multiply(a, band))
    out = im.copy()
    out.alpha_composite(light)
    out.info.update(pad=im.info.get("pad", 0), volatile=True)
    return out


def logo(frame, t, start, cy, tagline=None, size=150):
    if t < start:
        return
    p = ease(prog(t, start, 1.0))
    put(frame, blob(380, VIOLET, 110), W / 2, cy, 0.85 * p, "mm")
    put(frame, blob(260, ORANGE, 60), W / 2 + 260, cy + 10, 0.7 * p, "mm")
    im = logo_img(int(round(28 * (1 - p))), size)
    if 0.35 < (t - start) < 1.9:
        im = sweep(im, prog(t, start + 0.35, 1.5))
    put(frame, im, W / 2, cy + 18 * (1 - p), p, "mm")
    # gradient underline drawing out from the centre
    q = ease(prog(t, start + 0.45, 0.9))
    bar = gradient(760, 6, (VIOLET, CYAN, ORANGE))
    cw = int(760 * q)
    if cw > 2:
        part = bar.crop((380 - cw // 2, 0, 380 + cw // 2, 6))
        part.info.update(pad=0, volatile=True)
        put(frame, part, W / 2, cy + size * 0.62, 1.0, "mm")
    if tagline:
        p3 = ease(prog(t, start + 0.9, 0.8))
        put(frame, text(((tagline, MUTED),), 38, "Medium"), W / 2, cy + size * 0.62 + 50 + 14 * (1 - p3), p3, "mt")


# =========================================================================================================
# s1: the opening
# =========================================================================================================
@lru_cache(None)
def log_sheet():
    lines = [ln for ln in LOG if ln.strip()] * 8
    f = font(22, "Regular", True)
    im = Image.new("RGBA", (1500, 34 * len(lines)), (0, 0, 0, 0))
    d = ImageDraw.Draw(im)
    for i, ln in enumerate(lines):
        colour = ROSE if ("ERROR" in ln or "FATAL" in ln or "Error" in ln) else (120, 130, 160)
        d.text((0, i * 34), ln[:118], font=f, fill=colour + (255,))
    im.info["pad"] = 0
    return im


def s1(t, c):
    """Positive opening: a stopwatch to the measured recovery, the agent 'solar system', then the logo."""
    c0, c1, c2, c3 = c
    frame = bg_frame("default", t).convert("RGBA")
    cx, cy = W / 2, 470
    # -- the stopwatch: report -> measured recovery (80.2 s, recorded run) --
    out = smooth(prog(t, c2 - 0.3, 0.6))
    if out < 1:
        a = 1 - out
        sc = 1 - 0.25 * out
        run = ease(prog(t, 0.35, c0 + 1.5 - 0.35)) if t < c0 + 1.5 else 1.0
        value = RECOVERY_SECONDS * run
        done = t >= c0 + 1.5
        ring_col = GREEN if done else CYAN
        d = Ink(frame)
        r = 300 * sc
        d.ellipse([cx - r, cy - r, cx + r, cy + r], outline=(255, 255, 255, int(26 * a)), width=8)
        if run > 0:
            d.arc([cx - r, cy - r, cx + r, cy + r], -90, -90 + 360 * run, fill=ring_col + (int(255 * a),), width=8)
            ang = math.radians(-90 + 360 * run)
            put(frame, dot(9, ring_col), cx + r * math.cos(ang), cy + r * math.sin(ang), a, "mm")
        if done:  # a pulse when the clock stops
            k = prog(t, c0 + 1.5, 0.9)
            if k < 1:
                rr = r + 160 * ease(k)
                d.ellipse([cx - rr, cy - rr, cx + rr, cy + rr], outline=GREEN + (int(160 * (1 - k) * a),), width=4)
        mm, ss = divmod(value, 60)
        stamp = f"{int(mm):02d}:{ss:04.1f}"
        put(frame, text(stamp, int(170 * sc), "Bold", True), cx, cy, a * smooth(prog(t, 0.1, 0.4)), "mm")
        label = (("MEASURED RECOVERY", GREEN),) if done else (("INCIDENT REPORTED", CYAN),)
        put(frame, text(label, 26, "Semibold", track=7), cx, cy - 140 * sc, a * smooth(prog(t, 0.15, 0.4)), "mm")
        q = ease(prog(t, c1, 0.6))
        put(frame, chip("report  →  measured recovery   ·   recorded sandbox run", GREEN, 26, 34, 22, 10, "Medium"), cx, cy + r + 44 + 12 * (1 - q), a * q, "mt")
    # -- the agents: a small solar system around the Orchestrator --
    if c2 - 0.2 <= t < c3 + 0.6:
        net = smooth(prog(t, c2 - 0.1, 0.7)) * (1 - smooth(prog(t, c3 - 0.2, 0.6)))
        shrink = 1 - 0.8 * smooth(prog(t, c3 - 0.2, 0.6))
        if net > 0.01:
            ocx, ocy = W / 2, 500
            d = Ink(frame)
            for rx, ry in ORBITS:
                d.ellipse([ocx - rx * shrink, ocy - ry * shrink, ocx + rx * shrink, ocy + ry * shrink], outline=(160, 150, 255, int(46 * net)), width=2)
            k = 0
            nodes = []
            for o, ((rx, ry), count, speed) in enumerate(zip(ORBITS, ORBIT_COUNTS, ORBIT_SPEEDS)):
                for j in range(count):
                    ang = j * 2 * math.pi / count + o * 0.6 + t * speed
                    nx, ny = ocx + rx * shrink * math.cos(ang), ocy + ry * shrink * math.sin(ang)
                    nodes.append((nx, ny, ROLES[1 + k], c2 + 0.1 + k * 0.08, math.sin(ang)))
                    k += 1
            for nx, ny, name, start, depth in nodes:   # links to the Orchestrator, pulses moving out
                p = ease(prog(t, start, 0.5))
                if p > 0:
                    d.line([(ocx, ocy), (nx, ny)], fill=VIOLET + (int(55 * net * p),), width=2)
                    f = ((t - start) * 0.6) % 1
                    put(frame, dot(3, CYAN), ocx + (nx - ocx) * f, ocy + (ny - ocy) * f, net * p, "mm")
            put(frame, blob(170, VIOLET, 170), ocx, ocy, net, "mm")
            put(frame, dot(28, VIOLET), ocx, ocy, net, "mm")
            put(frame, text("Orchestrator", 32, "Semibold"), ocx, ocy + 42, net, "mt")
            for nx, ny, name, start, depth in sorted(nodes, key=lambda n: n[4]):
                p = ease(prog(t, start, 0.5))
                if p > 0:
                    size = 10 if depth > 0 else 8
                    put(frame, dot(size, CYAN), nx, ny, net * p, "mm")
                    put(frame, text(((name, (214, 222, 240)),), 22, "Medium"), nx, ny + 18, net * p * (0.75 + 0.25 * depth), "mt")
            for i, label in enumerate(("AI agents investigate", "People approve every step", "The fix is verified")):
                q = ease(prog(t, c2 + 0.3 + i * 1.6, 0.5))
                ch = chip(label, (VIOLET, AMBER, GREEN)[i], 26, 60, 22, 10, "Semibold")
                put(frame, ch, W / 2 + (i - 1) * 420, 935 + 12 * (1 - q), net * q, "mt")
    logo(frame, t, c3 - 0.05, 450, "Agentic incident resolution, built on Microsoft Azure")
    team(frame, t, c3 + 1.3, 680)
    return frame


def team(frame, t, start, y, size=34):
    """Team HacKyn: 'Hac' in white, 'Kyn' in the Kyndryl red."""
    p = ease(prog(t, start, 0.6))
    put(frame, text((("TEAM  ", MUTED), ("Hac", WHITE), ("Kyn", ORANGE)), size, "Bold", track=3), W / 2, y + 12 * (1 - p), p, "mt")


RECOVERY_SECONDS = 80.2   # INC-7E3546E3: detected 14:57:17.2, measured recovery 14:58:37.4
ORBITS = [(260, 150), (470, 255), (690, 355)]
ORBIT_COUNTS = [3, 4, 6]
ORBIT_SPEEDS = [0.42, 0.27, 0.17]


ROLES = ["Orchestrator", "Intake", "Log analysis", "Observability", "Repository", "Knowledge", "Root cause", "Remediation",
         "Test engineering", "Security", "Validation", "Change risk", "Release", "Summary"]


# =========================================================================================================
# s2: the Azure architecture
# =========================================================================================================
def s2_layout(c):
    c0, c1, c2, c3, c4, c5, c6, c7 = c
    T = {}  # name: (box, title, sub, icon, colour, appear, active_from, active_to)
    T["people"] = ((30, 330, 312, 470), "People", "Report · approve", "people", AMBER, c0 + 0.8, -1, -1)
    T["github"] = ((30, 560, 312, 680), "GitHub", "Repos · pull requests", "github", (160, 170, 200), c3 + 1.6, -1, -1)
    T["actions"] = ((30, 842, 312, 958), "GitHub Actions", "OIDC, no passwords", "actions", (160, 170, 200), c6 + 1.4, -1, -1)
    for k in ("people", "github", "actions"):
        T[k] = T[k] + (24,)
    T["entra"] = ((380, 230, 720, 350), "Microsoft Entra ID", "Sign-in · roles", "shield", AZURE_L, c4, c4, c5)
    T["mi"] = ((380, 380, 720, 500), "Managed identity", "No keys in the code", "identity", AZURE_L, c4 + 0.8, c4 + 0.8, c5)
    T["kv"] = ((380, 530, 720, 650), "Azure Key Vault", "Secrets · RBAC", "key", AMBER, c5, c5, c6)
    T["files"] = ((380, 680, 720, 800), "Azure Files", "Durable data volume", "files", (120, 140, 200), c3 + 1.1, -1, -1)
    T["aca"] = ((770, 230, 1250, 800), "Azure Container Apps", "Behave Kyndryl", "containers", VIOLET, c3, c3, c4)
    T["foundry"] = ((1300, 230, 1820, 470), "Azure AI Foundry", "Agent Service · GPT-4.1 mini", "foundry", VIOLET, c1, c1, c2)
    T["search"] = ((1300, 500, 1820, 620), "Azure AI Search", "Organizational memory", "search", CYAN, c2, c2, c3)
    T["speech"] = ((1300, 650, 1820, 800), "Azure AI Speech", "The voice you are hearing", "speech", CYAN, c7, c7, c7 + 3.5)
    T["insights"] = ((770, 842, 1820, 958), "Application Insights  +  Log Analytics", "OpenTelemetry traces of every agent and tool call", "insights", GREEN, c6, c6, c7)
    T["acr"] = ((380, 842, 720, 958), "Container Registry", "Signed images", "registry", (120, 140, 200), c6 + 0.9, -1, -1)
    L = [  # (path, appear, colour)
        ([(312, 400), (346, 400), (346, 290), (380, 290)], c4 + 0.2, AMBER),
        ([(720, 290), (770, 290)], c4 + 0.4, AZURE_L),
        ([(720, 440), (770, 440)], c4 + 1.0, AZURE_L),
        ([(720, 590), (770, 590)], c5 + 0.3, AMBER),
        ([(720, 740), (770, 740)], c3 + 1.3, (140, 160, 220)),
        ([(1250, 350), (1300, 350)], c3 + 0.6, VIOLET),
        ([(1250, 560), (1300, 560)], c3 + 0.8, CYAN),
        ([(312, 620), (330, 620), (330, 665), (770, 665)], c3 + 1.8, (160, 170, 200)),
        ([(1010, 800), (1010, 842)], c6 + 0.3, GREEN),
        ([(550, 842), (550, 821), (820, 821), (820, 800)], c6 + 1.1, (140, 160, 220)),
        ([(312, 900), (380, 900)], c6 + 1.6, (160, 170, 200)),
    ]
    return T, L


def s2(t, c):
    frame = bg_frame("azure", t).convert("RGBA")
    kicker(frame, t, "ARCHITECTURE", CYAN, "Built entirely on Microsoft Azure")
    T, L = s2_layout(c)
    # the Azure boundary
    pb = ease(prog(t, c[0], 0.9))
    if pb > 0:
        x0, y0, x1, y1 = 340, 180, 1860, 978
        put(frame, boundary(x1 - x0, y1 - y0), x0, y0, pb)
        # a light travelling once around the boundary
        per = 2 * ((x1 - x0) + (y1 - y0))
        s = per * prog(t, c[0], 1.6)
        if 0 < s < per:
            path = [(x0, y0), (x1, y0), (x1, y1), (x0, y1), (x0, y0)]
            px, py = point_on(path, s)
            put(frame, dot(6, AZURE_L), px, py, 1.0, "mm")
            put(frame, blob(60, AZURE_L, 160), px, py, 0.9, "mm")
        label = chip("Microsoft Azure", AZURE, 24, 230, 20, 10, "Semibold")
        put(frame, label, 372, 180 - label.height / 2 + 12 * (1 - pb), pb)
    # connections underneath the tiles
    d = Ink(frame)
    for path, appear, colour in L:
        p = ease(prog(t, appear, 0.6))
        if p > 0:
            draw_path(d, path, p, colour + (150,), 3)
    for path, appear, colour in L:
        if t > appear + 0.6:
            n = path_length(path)
            for k in range(2):
                s = ((t - appear) * 110 + k * n / 2) % n
                px, py = point_on(path, s)
                put(frame, dot(4, mix(colour, WHITE, 0.4)), px, py, 0.95, "mm")
    # tiles
    for name, spec in T.items():
        box, title, sub, kind, colour, appear, a0, a1 = spec[:8]
        p = ease(prog(t, appear, 0.55))
        if p <= 0:
            continue
        x0, y0, x1, y1 = box
        w, h = x1 - x0, y1 - y0
        dy = 22 * (1 - p)
        on = smooth(prog(t, a0, 0.3)) * (1 - smooth(prog(t, a1, 0.5))) if a0 >= 0 else 0
        if name == "aca":
            put(frame, aca_tile(False), x0, y0 + dy, p)
            if on > 0:
                put(frame, aca_tile(True), x0, y0 + dy, p * on)
            for i, (label, col) in enumerate(ACA_CHIPS):
                q = ease(prog(t, appear + 0.35 + i * 0.28, 0.45))
                put(frame, panel(420, 84, 16, fill=col + (34,), border=col + (140,), bw=2), x0 + 30, y0 + 122 + i * 110 + dy + 14 * (1 - q), q)
                put(frame, text(label, 27, "Semibold"), x0 + 56, y0 + 122 + i * 110 + 14 + dy + 14 * (1 - q), q)
                put(frame, text(((ACA_SUB[i], MUTED),), 19, "Regular"), x0 + 56, y0 + 122 + i * 110 + 48 + dy + 14 * (1 - q), q)
            continue
        size = spec[8] if len(spec) > 8 else 28
        put(frame, tile(w, h, title, sub, kind, colour, False, size), x0, y0 + dy, p)
        if on > 0:
            put(frame, tile(w, h, title, sub, kind, colour, True, size), x0, y0 + dy, p * on)
        if name == "foundry":
            for i in range(14):
                q = ease(prog(t, appear + 0.5 + i * 0.12, 0.3))
                col = VIOLET if i == 0 else CYAN
                put(frame, dot(9 if i == 0 else 7, col), x0 + 60 + (i % 7) * 66, y0 + 128 + (i // 7) * 46 + dy, q * p, "mm")
            q = ease(prog(t, appear + 2.3, 0.5))
            put(frame, text(((("14 agents  ·  function-tool loop"), (200, 210, 235)),), 21, "Medium"), x0 + 30, y0 + 190 + dy, q)
    # OIDC tag on the Actions -> Registry line
    q = ease(prog(t, c[6] + 1.8, 0.4))
    put(frame, chip("OIDC", GREEN, 17, 60, 10, 4, "Semibold"), 346, 860, q, "mt")
    return frame


ACA_CHIPS = [("React web app", VIOLET), ("FastAPI API", VIOLET), ("Mission engine", CYAN), ("Tool Gateway", ROSE)]
ACA_SUB = ["People work here, every role", "Strict models, CSRF, sessions", "Agents + human gates", "The only door for actions"]


@lru_cache(None)
def aca_tile(active):
    return tile(480, 570, "Azure Container Apps", "Behave Kyndryl  ·  one container", "containers", VIOLET, active, 30)


@lru_cache(None)
def boundary(w, h):
    lay = Image.new("RGBA", (w + 1, h + 1), (0, 0, 0, 0))
    d = ImageDraw.Draw(lay)
    d.rounded_rectangle([0, 0, w, h], 30, fill=AZURE + (22,))
    for x in range(30, w - 30, 26):
        d.line([(x, 0), (x + 13, 0)], fill=AZURE_L + (200,), width=3)
        d.line([(x, h), (x + 13, h)], fill=AZURE_L + (200,), width=3)
    for y in range(30, h - 30, 26):
        d.line([(0, y), (0, y + 13)], fill=AZURE_L + (200,), width=3)
        d.line([(w, y), (w, y + 13)], fill=AZURE_L + (200,), width=3)
    for bx, by, a0 in ((0, 0, 180), (w - 60, 0, 270), (w - 60, h - 60, 0), (0, h - 60, 90)):
        d.arc([bx, by, bx + 60, by + 60], a0, a0 + 90, fill=AZURE_L + (200,), width=3)
    lay.info["pad"] = 0
    return lay


# =========================================================================================================
# s2b: the six pillars
# =========================================================================================================
PILLARS = [
    ("Secure", "lock", ROSE, ["Human gates on every decision", "Separation of duties for changes", "Tool Gateway re-checks approvals"],
     ["Entra ID", "Managed identity", "Key Vault"]),
    ("Reliable", "pulse", GREEN, ["Health probes restart the app", "Every fix measured, not assumed", "Says so when AI is unavailable"],
     ["Container Apps", "Azure Files"]),
    ("Efficient", "bolt", AMBER, ["Only the agents an incident needs", "Least-privilege tools per agent", "Managed AI capacity, on demand"],
     ["AI Foundry", "GPT-4.1 mini"]),
    ("Cost optimized", "coin", CYAN, ["About $70 / month platform cost", "AI Search on the free tier", "Pay-per-use model calls"],
     ["Container Apps", "AI Search"]),
    ("Operational excellence", "gear", VIOLET, ["Traces for every agent and tool", "Full audit trail of approvals", "Releases via GitHub Actions"],
     ["App Insights", "Log Analytics"]),
    ("Sustainable", "leaf", (74, 222, 128), ["Managed, shared Azure capacity", "No servers of our own to run", "No idle agents doing work"],
     ["Container Apps", "AI Foundry"]),
]
CARD_W, CARD_H = 560, 345


@lru_cache(None)
def pillar_card(i, active):
    name, kind, colour, bullets, chips = PILLARS[i]
    im = panel(CARD_W, CARD_H, 26, fill=(255, 255, 255, 17 if active else 12), border=(255, 255, 255, 40), bw=2, grad_border=active).copy()
    im.alpha_composite(gradient(CARD_W - 52, 3, (colour + (255,), colour + (0,))), (26, 0))
    im.alpha_composite(text(((f"0{i + 1}", mix(colour, WHITE, 0.3)),), 24, "Bold", True), (30, 26))
    im.alpha_composite(icon(kind, colour, 66), (CARD_W - 66 - 30, 28))
    im.alpha_composite(text(name, 40 if len(name) < 16 else 34, "Bold"), (28, 70))
    for k, b in enumerate(bullets):
        y = 132 + k * 42
        ImageDraw.Draw(im).ellipse([34, y + 13, 44, y + 23], fill=colour + (255,))
        im.alpha_composite(text(((b, (214, 220, 236)),), 25, "Regular"), (54, y))
    x = 28
    for label in chips:
        ch = chip(label, AZURE_L, 19, 36, 14, 7, "Medium")
        im.alpha_composite(ch, (x, CARD_H - ch.height - 26))
        x += ch.width + 10
    im.info["pad"] = 0
    return _with_glow(im, colour, 30, 0.9) if active else im


@lru_cache(None)
def slot(i):
    im = Image.new("RGBA", (CARD_W, CARD_H), (0, 0, 0, 0))
    d = ImageDraw.Draw(im)
    for x in range(26, CARD_W - 26, 22):
        d.line([(x, 0), (x + 10, 0)], fill=(255, 255, 255, 50), width=2)
        d.line([(x, CARD_H - 1), (x + 10, CARD_H - 1)], fill=(255, 255, 255, 50), width=2)
    for y in range(26, CARD_H - 26, 22):
        d.line([(0, y), (0, y + 10)], fill=(255, 255, 255, 50), width=2)
        d.line([(CARD_W - 1, y), (CARD_W - 1, y + 10)], fill=(255, 255, 255, 50), width=2)
    im.alpha_composite(text(((f"0{i + 1}", DIM),), 24, "Bold", True), (30, 26))
    im.alpha_composite(text(((PILLARS[i][0], DIM),), 40 if len(PILLARS[i][0]) < 16 else 34, "Bold"), (28, 70))
    im.info["pad"] = 0
    return im


def s2b(t, c):
    frame = bg_frame("default", t).convert("RGBA")
    kicker(frame, t, "WELL-ARCHITECTED", VIOLET, "Six pillars. Real evidence for each.")
    end = c[-1] + 3.2
    for i in range(6):
        x = 80 + (i % 3) * (CARD_W + 40)
        y = 215 + (i // 3) * (CARD_H + 30)
        ps = ease(prog(t, c[0] + 0.2 + i * 0.1, 0.5))
        start = c[i + 1]
        stop = c[i + 2] if i + 2 < len(c) else end
        p = ease(prog(t, start, 0.55))
        put(frame, slot(i), x, y, ps * (1 - p))
        if p > 0:
            on = smooth(prog(t, start, 0.3)) * (1 - smooth(prog(t, stop, 0.5)))
            dy = 34 * (1 - p)
            put(frame, pillar_card(i, False), x, y + dy, p)
            if on > 0:
                put(frame, pillar_card(i, True), x, y + dy, on * p)
    return frame


# =========================================================================================================
# s8: business value
# =========================================================================================================
def s8(t, c):
    c0, c1, c2, c3, c4, c5 = c
    frame = bg_frame("gold", t).convert("RGBA")
    kicker(frame, t, "BUSINESS VALUE", GREEN, "What does this change?")
    # measured
    p = ease(prog(t, c1, 0.5))
    put(frame, chip("MEASURED  ·  our recorded sandbox run", GREEN, 22, 40, 18, 8, "Semibold"), 80, 222 + 10 * (1 - p), p)
    for i in range(3):
        q = ease(prog(t, c1 + 0.3 + i * 0.45, 0.55))
        if q <= 0:
            continue
        x, y = 80 + i * 600, 285 + 26 * (1 - q)
        put(frame, panel(560, 220, 24, border=GREEN + (110,), accent=GREEN), x, y, q)
        if i == 0:
            v = 80 * ease(prog(t, c1 + 0.5, 1.3))
            put(frame, text(f"{v:.0f} s", 84, "Bold"), x + 36, y + 26, q)
            put(frame, text((("from report to measured recovery", MUTED),), 25, "Regular"), x + 38, y + 146, q)
        elif i == 1:
            k = ease(prog(t, c1 + 1.6, 1.0))
            pct = round(10 * (1 - k))
            col = mix(ROSE, GREEN, k)
            put(frame, text(((f"10%", DIM if k > 0.05 else ROSE), ("  →  ", MUTED), (f"{pct}%", col)), 84, "Bold"), x + 36, y + 26, q)
            put(frame, text((("failed requests, before → after the fix", MUTED),), 25, "Regular"), x + 38, y + 146, q)
            fr = Ink(frame)
            fr.rounded_rectangle([x + 38, y + 190, x + 520, y + 198], 4, fill=(255, 255, 255, int(30 * q)))
            bw = int(482 * 0.1 * 4 * (1 - k))  # 10% drawn 4x so it is visible
            if bw > 2:
                fr.rounded_rectangle([x + 38, y + 190, x + 38 + bw, y + 198], 4, fill=col + (int(255 * q),))
        else:
            put(frame, text("2 people", 84, "Bold"), x + 36, y + 26, q)
            put(frame, text((("needed for every change that runs", MUTED),), 25, "Regular"), x + 38, y + 146, q)
    # estimate
    p = ease(prog(t, c2, 0.5))
    put(frame, chip("ESTIMATE  ·  stated assumptions", AMBER, 22, 40, 18, 8, "Semibold"), 80, 562 + 10 * (1 - p), p)
    terms = ["100 incidents / month", "4 h each", "30% of the work removed", "$60 / hour"]
    x = 80
    for i, term in enumerate(terms):
        q = ease(prog(t, c2 + 0.4 + i * 1.6, 0.5))
        ch = chip(term, AMBER, 30, 34, 26, 14, "Semibold")
        put(frame, ch, x, 624 + 16 * (1 - q), q)
        x += ch.width + 14
        if i < len(terms) - 1:
            put(frame, text((("×", MUTED),), 36, "Medium"), x, 630, q)
            x += 42
    q = ease(prog(t, c3, 0.5))
    if q > 0:
        v = int(7200 * ease(prog(t, c3 + 0.1, 1.4)) / 10) * 10
        put(frame, text(((f"≈ ${v:,}", AMBER),), 120, "Heavy", glow=AMBER, radius=22), 80, 720 + 20 * (1 - q), q)
        put(frame, text((("saved per month", (230, 220, 190)),), 38, "Medium"), 84, 868 + 10 * (1 - q), q)
    q = ease(prog(t, c4, 0.5))
    if q > 0:
        x0, y0 = 1060, 770
        put(frame, text((("vs  ≈ $70 / month platform cost", WHITE),), 40, "Semibold"), x0, y0 - 6, q)
        fr = Ink(frame)
        g = ease(prog(t, c4 + 0.3, 0.9))
        fr.rounded_rectangle([x0, y0 + 70, x0 + int(760 * g), y0 + 96], 13, fill=AMBER + (int(230 * q),))
        fr.rounded_rectangle([x0, y0 + 112, x0 + max(10, int(760 * 70 / 7200 * g)), y0 + 138], 13, fill=CYAN + (int(230 * q),))
        put(frame, text((("saving", MUTED),), 22, "Medium"), x0 + int(760 * g) + 14, y0 + 68, q * g)
        put(frame, text((("cost", MUTED),), 22, "Medium"), x0 + max(10, int(760 * 70 / 7200 * g)) + 14, y0 + 110, q * g)
    q = ease(prog(t, c5, 0.6))
    put(frame, chip("↻  Every resolved incident makes the next one faster: organizational memory in Azure AI Search", VIOLET, 26, 50, 24, 10, "Semibold"), 80, 935 + 10 * (1 - q), q)
    return frame


# =========================================================================================================
# s9: the close
# =========================================================================================================
LANG_X = [-430, -250, -90, 160]


def s9(t, c):
    frame = bg_frame("default", t).convert("RGBA")
    out_a = 1 - smooth(prog(t, c[3] - 0.35, 0.4))
    lines = [("Any language.", c[0]), ("Any GitHub repository.", c[1]), ("Connected by configuration.", c[2])]
    for i, (line, start) in enumerate(lines):
        p = ease(prog(t, start, 0.55))
        put(frame, text(line, 96, "Bold"), W / 2, 300 + i * 150 + 26 * (1 - p), p * out_a, "mt")
    p = ease(prog(t, c[2] + 1.4, 0.55))
    put(frame, text((("No change to the client's code.", CYAN),), 44, "Medium"), W / 2, 770 + 14 * (1 - p), p * out_a, "mt")
    langs = ["Python", "JavaScript", "Java", "and more: code is read as text"]
    chips = [chip(lang, VIOLET, 26, 40, 20, 9, "Medium") for lang in langs]
    x = W / 2 - (sum(ch.width for ch in chips) + 16 * (len(chips) - 1)) / 2
    for i, ch in enumerate(chips):
        q = ease(prog(t, c[0] + 0.5 + i * 0.12, 0.4))
        cx = x + ch.width / 2
        x += ch.width + 16
        put(frame, ch, cx, 235 - 14 * (1 - q), q * out_a * (1 - smooth(prog(t, c[1] + 0.2, 0.5))) , "mm")
    out_b = 1 - smooth(prog(t, c[5] - 0.3, 0.4))
    p = ease(prog(t, c[3], 0.5))
    put(frame, text("Governed by people.", 116, "Heavy"), W / 2, 360 + 24 * (1 - p), p * out_b, "mt")
    p = ease(prog(t, c[4], 0.5))
    put(frame, text((("Powered by Azure.", AZURE_L),), 116, "Heavy", glow=AZURE, radius=30), W / 2, 530 + 24 * (1 - p), p * out_b, "mt")
    logo(frame, t, c[5], 430)
    words = ["Investigate.", "Fix.", "Verify.", "Deliver."]
    cols = [CYAN, ROSE, GREEN, VIOLET]
    ws = [text(w, 58, "Bold") for w in words]
    gap = 54
    total = sum(w.width - 8 for w in ws) + gap * 3
    x = W / 2 - total / 2
    for i, w in enumerate(ws):
        start = c[6 + i]
        base = ease(prog(t, c[5] + 0.6, 0.6))
        on = ease(prog(t, start, 0.35))
        put(frame, text(((words[i], DIM),), 58, "Bold"), x, 610, base * (1 - on))
        if on > 0:
            put(frame, w, x, 610 - 6 * (1 - on), on)
            Ink(frame).rounded_rectangle([x + 4, 690, x + 4 + (w.width - 16) * on, 696], 3, fill=cols[i] + (255,))
        x += w.width - 8 + gap
    team(frame, t, c[9] + 0.5, 790, 40)
    p = ease(prog(t, c[9] + 0.8, 0.6))
    put(frame, text((("Recorded on the working system  ·  synthetic and authorized data only", MUTED),), 26, "Medium"), W / 2, 930, p, "mt")
    return frame


# =========================================================================================================
# s2t: the technical reference architecture (draw.io style)
# =========================================================================================================
INK, INK2, LINEC, PAPER = (31, 41, 55), (100, 112, 130), (148, 160, 178), (246, 248, 251)
TECH_BOX = {  # name: (box, title, sub, icon, colour)
    "user": ((40, 540, 320, 640), "Engineers & approvers", "Browser", "people", AMBER),
    "signin": ((50, 222, 310, 298), "Sign-in (Easy Auth)", "App registration", "shield", AZURE),
    "oidc": ((50, 318, 310, 394), "Federated credential", "GitHub OIDC", "identity", AZURE),
    "mi": ((385, 205, 640, 275), "Managed identity", "User-assigned", "identity", AZURE),
    "kv": ((385, 293, 640, 363), "Key Vault", "RBAC · secret refs", "key", AMBER),
    "acr": ((385, 381, 640, 451), "Container Registry", "Images", "registry", (110, 120, 150)),
    "files": ((385, 469, 640, 539), "Azure Files", "SQLite volume", "files", (110, 120, 150)),
    "ingress": ((712, 266, 1218, 324), "HTTPS ingress + Easy Auth", "", "shield", AZURE),
    "spa": ((712, 334, 1218, 392), "React web app", "", "containers", VIOLET),
    "api": ((712, 402, 1218, 460), "FastAPI  /api/v1", "", "containers", VIOLET),
    "engine": ((712, 470, 1218, 528), "Mission engine + human gates", "", "foundry", VIOLET),
    "gateway": ((712, 538, 1218, 596), "Tool Gateway", "", "lock", ROSE),
    "otel": ((712, 606, 1218, 664), "OpenTelemetry exporter", "", "insights", GREEN),
    "agents": ((1300, 222, 1860, 298), "Agent Service · 14 agents", "behave-<role>, function tools", "foundry", VIOLET),
    "model": ((1300, 318, 1860, 394), "Model deployment", "GPT-4.1 mini", "foundry", VIOLET),
    "search": ((1282, 452, 1878, 528), "Azure AI Search", "Knowledge index · approved records", "search", CYAN),
    "insights": ((1282, 548, 1878, 624), "Application Insights + Log Analytics", "Traces · logs", "insights", GREEN),
    "repos": ((385, 828, 690, 920), "Repositories", "Read: browse, scan", "github", (60, 66, 80)),
    "prs": ((712, 828, 1000, 920), "Pull requests", "Tool Gateway only", "github", (60, 66, 80)),
    "actions": ((1022, 828, 1240, 920), "GitHub Actions", "Build · deploy", "actions", (60, 66, 80)),
}
TECH_GROUPS = [  # box, label, colour, dashed
    ((30, 172, 330, 410), "Microsoft Entra ID", AZURE, True),
    ((365, 156, 1898, 700), "Azure resource group · West US 3", AZURE, True),
    ((690, 178, 1240, 684), "Container Apps environment · Container App", VIOLET, False),
    ((1282, 178, 1878, 412), "Azure AI Foundry project", VIOLET, False),
    ((365, 782, 1260, 948), "GitHub", (60, 66, 80), True),
]
TECH_EDGES = {  # name: (path, label)
    "https": ([(320, 590), (660, 590), (660, 295), (712, 295)], "HTTPS"),
    "login": ([(310, 260), (345, 260), (345, 180), (676, 180), (676, 280), (712, 280)], "sign-in"),
    "mi": ([(640, 240), (690, 240)], ""),
    "kv": ([(640, 328), (690, 328)], ""),
    "acr": ([(640, 416), (690, 416)], ""),
    "files": ([(640, 504), (690, 504)], ""),
    "agents": ([(1218, 499), (1258, 499), (1258, 260), (1300, 260)], ""),
    "model": ([(1580, 298), (1580, 318)], ""),
    "search": ([(1218, 512), (1270, 512), (1270, 490), (1282, 490)], ""),
    "otel": ([(1218, 635), (1265, 635), (1265, 586), (1282, 586)], ""),
    "pr": ([(856, 596), (856, 690), (856, 828)], "approved hash"),
    "read": ([(760, 684), (760, 760), (538, 760), (538, 828)], "read-only tools"),
    "deploy": ([(1131, 828), (1131, 684)], "deploy (OIDC)"),
}
TECH_FOCUS = [  # (elements, edges) highlighted while each sentence is spoken
    ([], []),
    (["user", "signin", "ingress", "spa", "api"], ["https", "login"]),
    (["engine", "agents", "model", "mi"], ["agents", "model", "mi"]),
    (["gateway", "prs"], ["pr"]),
    (["search", "insights", "actions", "oidc", "acr"], ["search", "otel", "deploy", "acr"]),
]


def _dashed_rect(d, box, colour, dash=10, gap=7, width=2):
    x0, y0, x1, y1 = box
    for x in range(x0, x1, dash + gap):
        d.line([(x, y0), (min(x + dash, x1), y0)], fill=colour, width=width)
        d.line([(x, y1), (min(x + dash, x1), y1)], fill=colour, width=width)
    for y in range(y0, y1, dash + gap):
        d.line([(x0, y), (x0, min(y + dash, y1))], fill=colour, width=width)
        d.line([(x1, y), (x1, min(y + dash, y1))], fill=colour, width=width)


def _arrow(d, path, colour, width=2):
    d.line(path, fill=colour, width=width, joint="curve")
    (x0, y0), (x1, y1) = path[-2], path[-1]
    ang = math.atan2(y1 - y0, x1 - x0)
    tip = [(x1, y1), (x1 - 11 * math.cos(ang) + 6 * math.sin(ang), y1 - 11 * math.sin(ang) - 6 * math.cos(ang)),
           (x1 - 11 * math.cos(ang) - 6 * math.sin(ang), y1 - 11 * math.sin(ang) + 6 * math.cos(ang))]
    d.polygon(tip, fill=colour)


def _edge_label(im, path, label):
    if not label:
        return
    best = max(zip(path, path[1:]), key=lambda ab: math.dist(*ab))
    mx, my = (best[0][0] + best[1][0]) / 2, (best[0][1] + best[1][1]) / 2
    t = text(((label, INK2),), 16, "Medium")
    w, h = t.width + 10, t.height + 2
    ImageDraw.Draw(im).rounded_rectangle([mx - w / 2, my - h / 2, mx + w / 2, my + h / 2], 6, fill=PAPER + (255,), outline=(210, 216, 226, 255))
    im.alpha_composite(t, (int(mx - t.width / 2), int(my - t.height / 2)))


def _tech_box(im, name, active=False):
    (x0, y0, x1, y1), title, sub, kind, colour = TECH_BOX[name]
    d = ImageDraw.Draw(im)
    if active:
        glow = Image.new("RGBA", im.size, (0, 0, 0, 0))
        ImageDraw.Draw(glow).rounded_rectangle([x0 - 4, y0 - 4, x1 + 4, y1 + 4], 10, fill=VIOLET + (110,))
        im.alpha_composite(glow.filter(ImageFilter.GaussianBlur(10)))
    d.rounded_rectangle([x0, y0, x1, y1], 8, fill=(255, 255, 255, 255), outline=VIOLET + (255,) if active else (196, 204, 216, 255), width=3 if active else 2)
    h = y1 - y0
    size = 38 if h > 64 else 32
    im.alpha_composite(icon(kind, colour, size), (x0 + 12, y0 + (h - size) // 2))
    tx = x0 + 12 + size + 12
    if sub:
        im.alpha_composite(text(((title, INK),), 20, "Semibold"), (tx - 4, y0 + h // 2 - 26))
        im.alpha_composite(text(((sub, INK2),), 16, "Regular"), (tx - 4, y0 + h // 2 + 1))
    else:
        im.alpha_composite(text(((title, INK),), 20, "Semibold"), (tx - 4, y0 + h // 2 - 15))


@lru_cache(None)
def tech_base():
    im = Image.new("RGBA", (W, H), PAPER + (255,))
    d = ImageDraw.Draw(im, "RGBA")
    for x in range(0, W, 24):            # draw.io-style dot grid
        for y in range(0, H, 24):
            d.point((x, y), fill=(214, 220, 230, 255))
    im.alpha_composite(text(((("TECHNICAL VIEW"), VIOLET),), 20, "Semibold", track=6), (36, 30))
    im.alpha_composite(text(((("Reference architecture, as deployed"), INK),), 40, "Bold"), (36, 58))
    for box, label, colour, dashed in TECH_GROUPS:
        if dashed:
            _dashed_rect(d, box, mix(PAPER, colour, 0.8))
        else:
            d.rounded_rectangle(box, 10, fill=mix(PAPER, colour, 0.07), outline=mix(PAPER, colour, 0.6), width=2)
        t = text(((label, mix(colour, INK, 0.35)),), 17, "Semibold")
        d.rectangle([box[0] + 14, box[1] - 11, box[0] + 14 + t.width, box[1] + 11], fill=PAPER + (255,))
        im.alpha_composite(t, (box[0] + 16, box[1] - t.height // 2))
    for name, (path, label) in TECH_EDGES.items():
        _arrow(d, path, LINEC + (255,))
    for name in TECH_BOX:
        _tech_box(im, name)
    for name, (path, label) in TECH_EDGES.items():
        _edge_label(im, path, label)
    # legend
    lx, ly = 1282, 782
    d.rounded_rectangle([lx, ly, 1878, 948], 10, fill=(255, 255, 255, 255), outline=(210, 216, 226, 255), width=2)
    im.alpha_composite(text((("Legend", INK),), 19, "Semibold"), (lx + 16, ly + 12))
    rows = [("—›", "Data flow (arrow = direction of the call)"), ("- - -", "Trust boundary"), ("🔒", "Actions only via Tool Gateway, after approval"),
            ("◇", "No stored keys: managed identity + OIDC")]
    for i, (sym, txt) in enumerate(rows):
        im.alpha_composite(text(((txt, INK2),), 17, "Regular"), (lx + 62, ly + 46 + i * 25))
        yy = ly + 58 + i * 25
        if i == 0:
            _arrow(d, [(lx + 18, yy), (lx + 50, yy)], LINEC + (255,))
        elif i == 1:
            for x in range(lx + 18, lx + 50, 9):
                d.line([(x, yy), (x + 5, yy)], fill=mix(PAPER, AZURE, 0.8), width=2)
        elif i == 2:
            im.alpha_composite(icon("lock", ROSE, 20), (lx + 24, yy - 10))
        else:
            im.alpha_composite(icon("identity", AZURE, 20), (lx + 24, yy - 10))
    im.info["pad"] = 0
    return im


@lru_cache(None)
def tech_focus(k):
    elements, edges = TECH_FOCUS[k]
    im = tech_base().copy()
    veil = Image.new("RGBA", (W, H), PAPER + (150,))
    im.alpha_composite(veil, (0, 0), (0, 0, W, H)) if elements else None
    d = ImageDraw.Draw(im)
    for name in edges:
        _arrow(d, TECH_EDGES[name][0], VIOLET + (255,), 3)
    for name in elements:
        _tech_box(im, name, True)
    for name in edges:
        _edge_label(im, *TECH_EDGES[name])
    im.alpha_composite(text(((("TECHNICAL VIEW"), VIOLET),), 20, "Semibold", track=6), (36, 30)) if elements else None
    im.alpha_composite(text(((("Reference architecture, as deployed"), INK),), 40, "Bold"), (36, 58)) if elements else None
    im.info["pad"] = 0
    return im


def s2t(t, c):
    reveal = ease(prog(t, c[0] - 0.2, 1.4))
    frame = Image.new("RGBA", (W, H), PAPER + (255,))
    base = tech_base()
    if reveal < 1:          # wipe in from the left
        cut = int(W * reveal)
        if cut > 0:
            frame.alpha_composite(base, (0, 0), (0, 0, cut, H))
        return frame
    k = 0
    for i in range(1, len(c)):
        if t >= c[i] - 0.15:
            k = i
    prev_k = max(0, k - 1)
    fade = smooth(prog(t, c[k] - 0.15, 0.4)) if k else 1
    frame = tech_focus(prev_k).copy() if fade < 1 and k else tech_focus(k).copy()
    if fade < 1 and k:
        frame = Image.blend(tech_focus(prev_k), tech_focus(k), fade)
    if k:   # data moving along the highlighted connections
        for name in TECH_FOCUS[k][1]:
            path = TECH_EDGES[name][0]
            n = path_length(path)
            for j in range(2):
                s = ((t - c[k]) * 150 + j * n / 2) % n
                px, py = point_on(path, s)
                put(frame, dot(5, VIOLET), px, py, 0.95 * fade, "mm")
    return frame


# =========================================================================================================
# s8x: where it pays off: the 2:47 a.m. incident, without and with
# =========================================================================================================
def s8x(t, c):
    c0, c1, c2, c3 = c
    frame = bg_frame("default", t).convert("RGBA")
    kicker(frame, t, "WHERE IT PAYS OFF", AMBER, "The 2:47 a.m. incident")
    lx0, ly0, lx1, ly1 = 80, 210, 935, 940
    rx0, rx1 = 985, 1840
    pl = ease(prog(t, c0 - 0.1, 0.6))
    dim = 1 - 0.35 * smooth(prog(t, c2, 0.6))
    put(frame, panel(lx1 - lx0, ly1 - ly0, 26, fill=(60, 10, 24, 120), border=ROSE + (110,), bw=2), lx0, ly0 + 20 * (1 - pl), pl * dim)
    if pl > 0:
        put(frame, text((("WITHOUT", ROSE),), 22, "Semibold", track=7), lx0 + 40, ly0 + 34, pl * dim)
        secs = 0 if t < c0 else int((t - c0) * 1.0)
        put(frame, text(f"02:47:{secs:02d}", 120, "Bold", True), lx0 + 40, ly0 + 74, pl * dim)
        put(frame, text(((" AM", MUTED),), 40, "Semibold"), lx0 + 40 + 590, ly0 + 128, pl * dim)
        sheet = log_sheet()
        y0 = int(60 * t) % (sheet.height - 300)
        crop = sheet.crop((0, y0, lx1 - lx0 - 80, y0 + 250))
        crop.info.update(pad=0, volatile=True)
        put(frame, crop, lx0 + 40, ly0 + 480, 0.45 * pl * dim * smooth(prog(t, c1, 0.6)))
        q = ease(prog(t, c1, 0.3))
        put(frame, text(((("PRODUCTION DOWN"), ROSE),), 64, "Heavy"), lx0 + 40, ly0 + 230 + 10 * (1 - q), q * dim)
        for i, item in enumerate(("Logs searched by hand", "One engineer, alone, at night", "What is learned is lost")):
            q = ease(prog(t, c1 + 0.8 + i * 0.9, 0.45))
            put(frame, text(((("×   " + item), (240, 200, 208)),), 30, "Medium"), lx0 + 40, ly0 + 330 + i * 46, q * dim)
    pr = ease(prog(t, c2 - 0.1, 0.6))
    if pr > 0:
        put(frame, panel(rx1 - rx0, ly1 - ly0, 26, fill=(255, 255, 255, 16), border=(255, 255, 255, 60), bw=2, grad_border=True),
            rx0 + 40 * (1 - pr), ly0, pr)
        x = rx0 + 40 + 40 * (1 - pr)
        put(frame, text(((("WITH BEHAVE KYNDRYL"), GREEN),), 22, "Semibold", track=7), x, ly0 + 34, pr)
        ready = t >= c3 + 4 * 1.3 + 0.4
        status = ("ready for approval", GREEN) if ready else ("agents working", CYAN)
        blink = 1.0 if ready or int(t * 2.4) % 2 == 0 else 0.4
        put(frame, chip("●  " + status[0], status[1], 24, 46, 18, 8, "Semibold"), rx1 - 40, ly0 + 26, pr * blink, "rt")
        put(frame, logo_img(0, 70), x, ly0 + 84, pr)
        steps = ["Evidence gathered by the agents", "Root cause ranked, with confidence", "Exact fix, checked against the code",
                 "Waiting for a person to approve"]
        for i, label in enumerate(steps):
            start = c3 + i * 1.3
            q = ease(prog(t, start - 0.4, 0.4))
            ok = ease(prog(t, start, 0.35))
            yy = ly0 + 240 + i * 108
            put(frame, panel(rx1 - rx0 - 80, 86, 18, fill=(255, 255, 255, 12), border=(255, 255, 255, 36), bw=2), x, yy, pr * q)
            d = Ink(frame)
            cxx, cyy = x + 46, yy + 43
            d.ellipse([cxx - 18, cyy - 18, cxx + 18, cyy + 18], outline=(255, 255, 255, int(90 * q)), width=3)
            if ok > 0:
                d.ellipse([cxx - 18, cyy - 18, cxx + 18, cyy + 18], fill=GREEN + (int(255 * ok),))
                d.line([(cxx - 8, cyy), (cxx - 2, cyy + 7), (cxx + 9, cyy - 7)], fill=(10, 30, 20, int(255 * ok)), width=4, joint="curve")
            put(frame, text(label, 30, "Semibold"), x + 86, yy + 24, pr * q)
    return frame


# =========================================================================================================
SCENES = {"s1": s1, "s2": s2, "s2t": s2t, "s2b": s2b, "s8x": s8x, "s8": s8, "s9": s9}


def timing(scene):
    lead = LEAD.get(scene, 0.5)
    return lead, DUR[scene] + lead + TAIL.get(scene, 1.0)


def render(scene):
    lead, total = timing(scene)
    cues = [lead + x for x in CUES[scene]]
    n = int(round(total * FPS))
    out = OUT / f"{scene}.mp4"
    proc = subprocess.Popen([FF, "-hide_banner", "-loglevel", "error", "-y", "-f", "rawvideo", "-pix_fmt", "rgb24", "-s", f"{W}x{H}", "-r", str(FPS),
                             "-i", "-", "-c:v", "libx264", "-preset", "medium", "-crf", "15", "-pix_fmt", "yuv420p", str(out)], stdin=subprocess.PIPE)
    fn = SCENES[scene]
    for i in range(n):
        t = i / FPS
        frame = fn(t, cues)
        fade_in, fade_out = prog(t, 0, 0.25), 1 - prog(t, total - 0.3, 0.3)
        if scene == "s1":
            fade_in = 1.0
        o = min(fade_in, fade_out)
        if o < 1:
            frame = Image.blend(Image.new("RGBA", (W, H), (0, 0, 0, 255)), frame, o)
        proc.stdin.write(frame.convert("RGB").tobytes())
    proc.stdin.close()
    proc.wait()
    return scene, total


def stills(scene, times):
    lead, total = timing(scene)
    cues = [lead + x for x in CUES[scene]]
    for k, t in enumerate(times):
        SCENES[scene](t, cues).convert("RGB").save(OUT / f"still_{scene}_{k}.jpg", quality=85)


# -- overlays for the live scenes -----------------------------------------------------------------------
CHAPTERS = {
    "s3": ("01", "INTAKE", "Any project, any language, inspected safely"),
    "s4": ("02", "INVESTIGATE", "The Orchestrator forms the team, agents find the cause"),
    "s5": ("03", "FIX", "An exact code change, approved by a second person"),
    "s6": ("04", "VERIFY", "Through the Tool Gateway, measured on the running service"),
    "s7": ("05", "LEARN", "Organizational memory in Azure AI Search"),
}


def overlays():
    for scene, (num, kick, title) in CHAPTERS.items():
        t1 = text(((num, CYAN), ("   " + kick, CYAN)), 24, "Bold", track=5)
        t2 = text(title, 40, "Bold")
        w = max(t1.width, t2.width) + 80
        h = 132
        im = Image.new("RGBA", (w + 60, h + 60), (0, 0, 0, 0))
        shadow = Image.new("L", im.size, 0)
        ImageDraw.Draw(shadow).rounded_rectangle([30, 36, 30 + w, 36 + h], 22, fill=150)
        shadow = shadow.filter(ImageFilter.GaussianBlur(14))
        sh = Image.new("RGBA", im.size, (0, 0, 0, 0))
        sh.putalpha(shadow)
        im.alpha_composite(sh)
        body = panel(w, h, 22, fill=(10, 12, 30, 228), border=(255, 255, 255, 46), bw=2).copy()
        body.alpha_composite(gradient(8, h - 40, (VIOLET, CYAN), vertical=True), (0, 20))
        body.alpha_composite(t1, (36, 22))
        body.alpha_composite(t2, (36, 58))
        im.alpha_composite(body, (30, 30))
        im.save(OUT / f"chapter_{scene}.png")
    for name, label in {"live": "LIVE PRODUCT  ·  real data", "fast": "LIVE PRODUCT  ·  waiting sped up"}.items():
        t = text(((label, WHITE),), 24, "Semibold", track=1)
        w, h = t.width + 64, 54
        im = Image.new("RGBA", (w, h), (0, 0, 0, 0))
        ImageDraw.Draw(im).rounded_rectangle([0, 0, w - 1, h - 1], h // 2, fill=(10, 12, 30, 215), outline=(255, 255, 255, 50), width=2)
        ImageDraw.Draw(im).ellipse([20, h // 2 - 7, 34, h // 2 + 7], fill=ROSE + (255,))
        im.alpha_composite(t, (44, (h - t.height) // 2))
        im.save(OUT / f"label_{name}.png")


if __name__ == "__main__":
    overlays()
    scenes = [s for s in SCENES if not ONLY or s in ONLY or "stills" in ONLY]
    if "stills" in ONLY:
        picks = {"s1": [1.2, 3.2, 5.0, 9.5, 12.5, 17.5], "s2": [6.0, 31.0], "s2t": [0.9, 2.5, 6.0, 10.0, 16.0, 23.0],
                 "s2b": [34.0], "s8x": [2.0, 6.0, 10.0, 19.5], "s8": [26.5], "s9": [12.0, 25.0]}
        targets = [s for s in ONLY if s in SCENES] or list(SCENES)
        for s in targets:
            stills(s, picks[s])
        print("stills written")
        sys.exit()
    with Pool(len(scenes)) as pool:
        results = pool.map(render, scenes)
    tf = OUT / "timing.json"
    data = json.loads(tf.read_text()) if tf.exists() else {}
    for scene in SCENES:
        lead, total = timing(scene)
        data[scene] = {"lead": lead, "total": round(total, 3)}
    tf.write_text(json.dumps(data, indent=1))
    print("rendered", results)
