"""The Behave Kyndryl logo reveal on deep-sea water: a light sweep across the wordmark, with one star riding it.

    .venv/bin/python scripts/video/logo_sea.py <ffmpeg> <output.mp4>

The star travels diagonally with the sweep, from the lower left of "Behave" to the upper right of "Kyndryl",
leaving a short fading trail; the underline draws out from the centre once it passes.
"""
import math
import random
import subprocess
import sys

from PIL import Image, ImageChops, ImageDraw, ImageFilter, ImageFont

FF, OUT = sys.argv[1], sys.argv[2]
W, H, FPS, SECONDS = 1920, 1080, 30, 5
SF = "/System/Library/Fonts/SFNS.ttf"
WHITE, RED, BLUE, CYAN = (255, 255, 255), (255, 70, 45), (30, 150, 255), (125, 200, 255)
random.seed(11)


def clamp(x, a=0.0, b=1.0):
    return max(a, min(b, x))


def ease(x):
    x = clamp(x)
    return 1 - (1 - x) ** 3


def smooth(x):
    x = clamp(x)
    return x * x * (3 - 2 * x)


def font(size, weight):
    f = ImageFont.truetype(SF, size)
    f.set_variation_by_name(weight)
    return f


# -- background: blue at the top, black at the bottom, slow twinkling particles ------------------------------------
bg = Image.new("RGB", (1, H))
stops = [(0.0, (6, 62, 138)), (0.5, (2, 22, 52)), (1.0, (0, 0, 0))]
for y in range(H):
    p = y / (H - 1)
    (p0, c0), (p1, c1) = (stops[0], stops[1]) if p <= 0.5 else (stops[1], stops[2])
    k = (p - p0) / (p1 - p0)
    bg.putpixel((0, y), tuple(int(a + (b - a) * k) for a, b in zip(c0, c1)))
bg = bg.resize((W, H)).convert("RGBA")


def strip(p0, p1, p2, colour, strength, seed, thick=16):
    """A dispersed strip of cloud: many soft puffs scattered along one gentle curve, thinning out at both ends,
    broken up by fine noise so it looks like drifting gas rather than a line."""
    rnd = random.Random(seed)
    lay = Image.new("L", (W, H), 0)
    ld = ImageDraw.Draw(lay)
    for _ in range(420):
        u = rnd.random()
        x = (1 - u) ** 2 * p0[0] + 2 * (1 - u) * u * p1[0] + u * u * p2[0]
        y = (1 - u) ** 2 * p0[1] + 2 * (1 - u) * u * p1[1] + u * u * p2[1]
        taper = math.sin(math.pi * u) ** 1.2
        x, y = x + rnd.gauss(0, 10), y + rnd.gauss(0, thick * 0.45 * (0.4 + taper))
        r = rnd.uniform(4, 13) * (0.5 + taper)
        ld.ellipse([x - r * 2.4, y - r, x + r * 2.4, y + r], fill=int(rnd.randint(25, 60) * taper))
    lay = lay.filter(ImageFilter.GaussianBlur(7))
    noise = Image.effect_noise((W // 20, H // 20), 80).resize((W, H), Image.BICUBIC).filter(ImageFilter.GaussianBlur(12))
    lay = ImageChops.multiply(lay, noise.point(lambda v: clamp((v - 60) / 110) * 255))
    lay = ImageChops.add(lay, lay.filter(ImageFilter.GaussianBlur(22)))
    lay = lay.point(lambda v: int(min(255, v * strength)))
    out = Image.new("RGBA", (W, H), colour + (0,))
    out.putalpha(lay)
    return out


# two dispersed strips across the top: pink on the left, green on the right
NEBULAE = []  # removed: the plain water looked better
_OLD_NEBULAE = [strip((40, 170), (420, 40), (860, 100), (255, 110, 205), 1.05, 3),
           strip((1060, 90), (1500, 30), (1890, 160), (80, 230, 165), 0.95, 8)]
PARTS = [(random.uniform(0, W), random.uniform(0, H), random.uniform(0.25, 1.0), random.uniform(0, 6.28)) for _ in range(150)]
_dots = {}


def dot(r, a):
    if (r, a) not in _dots:
        n = r * 8
        im = Image.new("RGBA", (n, n), (0, 0, 0, 0))
        ImageDraw.Draw(im).ellipse([n / 2 - r, n / 2 - r, n / 2 + r, n / 2 + r], fill=(205, 232, 255, a))
        halo = im.filter(ImageFilter.GaussianBlur(r * 1.4))
        halo.alpha_composite(im.filter(ImageFilter.GaussianBlur(0.6)))
        _dots[(r, a)] = halo
    return _dots[(r, a)]


# -- the wordmark ------------------------------------------------------------------------------------------------
F = font(170, "Heavy")
asc, desc = F.getmetrics()
WORD = Image.new("RGBA", (int(F.getlength("Behave Kyndryl")) + 16, asc + desc + 16), (0, 0, 0, 0))
d = ImageDraw.Draw(WORD)
d.text((8, 8), "Behave ", font=F, fill=WHITE)
d.text((8 + F.getlength("Behave "), 8), "Kyndryl", font=F, fill=RED)
bbox = WORD.getchannel("A").getbbox()            # the ink box, used to place the star on the letters
LX, LY = W // 2 - WORD.width // 2, H // 2 - WORD.height // 2 - 30
INK_L, INK_T, INK_R, INK_B = LX + bbox[0], LY + bbox[1], LX + bbox[2], LY + bbox[3]

SWEEP_START, SWEEP_DUR = 1.0, 1.7


def sweep_x(p):
    return -260 + (WORD.width + 520) * p


def swept(p):
    """The wordmark with a slanted band of light passing across it (only on the letters)."""
    band = Image.new("L", WORD.size, 0)
    x = sweep_x(p)
    ImageDraw.Draw(band).polygon([(x, 0), (x + 110, 0), (x + 40, WORD.height), (x - 70, WORD.height)], fill=215)
    band = band.filter(ImageFilter.GaussianBlur(16))
    light = Image.new("RGBA", WORD.size, (255, 255, 255, 0))
    light.putalpha(ImageChops.multiply(WORD.getchannel("A"), band))
    out = WORD.copy()
    out.alpha_composite(light)
    return out


# -- the star -------------------------------------------------------------------------------------------------------
def star_sprite(size, alpha, angle):
    """A four-pointed star: bright core, soft halo, long thin rays."""
    n = size * 2
    im = Image.new("RGBA", (n, n), (0, 0, 0, 0))
    c = n / 2
    halo = Image.new("RGBA", (n, n), (0, 0, 0, 0))
    ImageDraw.Draw(halo).ellipse([c - size * 0.22, c - size * 0.22, c + size * 0.22, c + size * 0.22], fill=CYAN + (int(150 * alpha),))
    im.alpha_composite(halo.filter(ImageFilter.GaussianBlur(size * 0.12)))
    rays = Image.new("RGBA", (n, n), (0, 0, 0, 0))
    rd = ImageDraw.Draw(rays)
    for k, (length, width) in enumerate([(size * 0.95, 3), (size * 0.62, 3), (size * 0.95, 3), (size * 0.62, 3)]):
        a = angle + k * math.pi / 2
        tip = (c + length * math.cos(a), c + length * math.sin(a))
        side = (math.cos(a + math.pi / 2) * width, math.sin(a + math.pi / 2) * width)
        rd.polygon([(c + side[0], c + side[1]), tip, (c - side[0], c - side[1])], fill=(235, 246, 255, int(235 * alpha)))
    im.alpha_composite(rays.filter(ImageFilter.GaussianBlur(1.2)))
    core = Image.new("RGBA", (n, n), (0, 0, 0, 0))
    ImageDraw.Draw(core).ellipse([c - 7, c - 7, c + 7, c + 7], fill=(255, 255, 255, int(255 * alpha)))
    im.alpha_composite(core.filter(ImageFilter.GaussianBlur(2)))
    im.alpha_composite(core.filter(ImageFilter.GaussianBlur(0.5)))
    return im


def star_pos(p):
    """Rides the sweep: x follows the band's centre, y climbs from the bottom of the letters to the top."""
    x = LX + sweep_x(p) + 20
    q = clamp((x - INK_L) / (INK_R - INK_L))
    y = INK_B + 10 - (INK_B - INK_T + 30) * q
    return x, y


proc = subprocess.Popen([FF, "-hide_banner", "-loglevel", "error", "-y", "-f", "rawvideo", "-pix_fmt", "rgb24", "-s", f"{W}x{H}",
                         "-r", str(FPS), "-i", "-", "-c:v", "libx264", "-preset", "slow", "-crf", "16", "-pix_fmt", "yuv420p",
                         "-movflags", "+faststart", OUT], stdin=subprocess.PIPE)
trail = []
for n in range(FPS * SECONDS):
    t = n / FPS
    frame = bg.copy()
    for i, cloud in enumerate(NEBULAE):   # drift a few pixels over the clip, almost imperceptibly
        frame.alpha_composite(cloud, (int((-1) ** i * 6 * t / SECONDS), int(3 * t / SECONDS)))
    for x0, y0, z, ph in PARTS:
        y = (y0 - t * 16 * z) % (H + 40) - 20
        x = x0 + 9 * math.sin(t * 0.7 + ph)
        tw = 0.5 + 0.5 * math.sin(t * (1.6 + z * 1.8) + ph)
        im = dot(1 + int(2.2 * z), max(8, int((60 + 190 * z) * (0.35 + 0.65 * tw ** 2)) // 8 * 8))
        frame.alpha_composite(im, (int(x - im.width / 2), int(y - im.height / 2)))
    # the wordmark rises in, then the sweep passes
    a = ease((t - 0.3) / 0.9)
    sp = (t - SWEEP_START) / SWEEP_DUR
    word = swept(clamp(sp)) if 0 <= sp <= 1 else WORD
    if a > 0:
        if a < 1:
            word = word.copy()
            word.putalpha(word.getchannel("A").point(lambda v: int(v * a)))
        frame.alpha_composite(word, (LX, int(LY + 22 * (1 - a))))
    # the star, with a short trail of fading sparks
    if 0 <= sp <= 1:
        sx, sy = star_pos(sp)
        trail.append((sx, sy))
        trail = trail[-9:]
        for i, (tx, ty) in enumerate(trail[:-1]):
            k = (i + 1) / len(trail)
            frame.alpha_composite(dot(2 + int(2 * k), int(200 * k) // 8 * 8), (int(tx - (2 + int(2 * k)) * 4), int(ty - (2 + int(2 * k)) * 4)))
        vis = smooth(sp / 0.12) * (1 - smooth((sp - 0.86) / 0.14))
        st = star_sprite(92, vis, t * 1.6)
        frame.alpha_composite(st, (int(sx - st.width / 2), int(sy - st.height / 2)))
    elif sp > 1 and trail:
        trail = trail[1:]   # the last sparks fade out after the star has gone
        for i, (tx, ty) in enumerate(trail):
            k = (i + 1) / 9
            frame.alpha_composite(dot(2, int(160 * k) // 8 * 8), (int(tx - 8), int(ty - 8)))
    # underline draws out from the centre after the star passes the middle
    u = ease((t - (SWEEP_START + SWEEP_DUR * 0.55)) / 0.8)
    uw = int(760 * u)
    if uw > 2:
        ImageDraw.Draw(frame).rounded_rectangle([W / 2 - uw / 2, INK_B + 34, W / 2 + uw / 2, INK_B + 40], 3, fill=BLUE + (255,))
    out = frame.convert("RGB")
    if t < 0.4:
        out = Image.blend(Image.new("RGB", (W, H)), out, t / 0.4)
    proc.stdin.write(out.tobytes())
proc.stdin.close()
proc.wait()
print("logo animation written:", OUT)
