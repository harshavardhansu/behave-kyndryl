"""Restrained title, diagram and data scenes for the demo video (product-launch style).

    python scripts/video/minimal.py <work-dir> [scene ...]
    python scripts/video/minimal.py <work-dir> stills

Design rules: near-black background, white text, one grey for secondary text, ONE accent colour (Kyndryl red) for
highlights and key words. Inter in two weights (600 headings, 400 body). Large left-aligned headings, one line of text
at a time, 96 px margins. Motion is limited to 250 ms fades and short slide-ups (ease-out). Diagrams are outlined boxes
and thin arrows in grey and the accent; no icons. Timing comes from audio/durations.json and audio/cues.json.
"""
import json
import subprocess
import sys
from functools import lru_cache
from multiprocessing import Pool
from pathlib import Path

from PIL import Image, ImageDraw, ImageFont

V = Path(sys.argv[1])
ONLY = sys.argv[2:]
FF = (V / "ffmpeg_path.txt").read_text().strip()
OUT = V / "motion"
OUT.mkdir(exist_ok=True)
DUR = json.loads((V / "audio" / "durations.json").read_text())
CUES = json.loads((V / "audio" / "cues.json").read_text())
FONTS = Path(__file__).with_name("fonts")
W, H, FPS, M = 1920, 1080, 30, 96
LEAD = {"s1": 0.6, "s2t": 1.0}
TAIL = {"s1": 1.8, "s2": 1.4, "s2t": 1.2, "s2b": 1.2, "s8x": 1.8, "s8": 1.4, "s9": 2.2}

BG, TEXT, GREY, ACCENT = (10, 10, 10), (250, 250, 250), (107, 107, 107), (255, 70, 45)
LINE, LINE_DIM = (64, 64, 64), (40, 40, 40)
IN, OUT_T, RISE = 0.25, 0.2, 16          # 250 ms in, 200 ms out, 16 px slide-up


def ease(x):
    x = min(1.0, max(0.0, x))
    return 1 - (1 - x) ** 3


@lru_cache(None)
def font(size, weight=400):
    return ImageFont.truetype(str(FONTS / ("Inter-SemiBold.ttf" if weight == 600 else "Inter-Regular.ttf")), size)


@lru_cache(None)
def line(parts, size, weight=600):
    """One line of text; parts = ((text, colour, weight?), ...). Returns an RGBA sprite (left-aligned, baseline-safe)."""
    parts = tuple(p if len(p) == 3 else (p[0], p[1], weight) for p in parts)
    asc, desc = font(size, 600).getmetrics()
    width = sum(font(size, w).getlength(t) for t, c, w in parts)
    im = Image.new("RGBA", (int(width) + 4, asc + desc + 4), (0, 0, 0, 0))
    d = ImageDraw.Draw(im)
    x = 0
    for t, c, w in parts:
        d.text((x, 2), t, font=font(size, w), fill=c + (255,))
        x += font(size, w).getlength(t)
    return im


_FADED = {}


def put(frame, im, x, y, o=1.0):
    if o <= 0.01:
        return
    if o < 0.99:
        key = (id(im), round(o * 40))
        hit = _FADED.get(key)
        if hit is None or hit[0] is not im:
            c = im.copy()
            c.putalpha(im.getchannel("A").point(lambda v: int(v * round(o * 40) / 40)))
            hit = _FADED[key] = (im, c)
        im = hit[1]
    frame.alpha_composite(im, (int(x), int(y)))


def show(t, start, stop=None):
    """Opacity and slide offset of an element shown from `start` (until `stop`)."""
    if t < start:
        return 0.0, RISE
    p = ease((t - start) / IN)
    o = p
    if stop is not None and t >= stop:
        o *= max(0.0, 1 - (t - stop) / OUT_T)
    return o, RISE * (1 - p)


def fitted(parts, size):
    """The line at `size`, or smaller until it fits between the margins."""
    while True:
        im = line(parts, size)
        if im.width <= W - 2 * M or size <= 40:
            return im
        size -= 4


def sequence(frame, t, items, y=None, size=88, end=None):
    """One line at a time: each (start, parts) replaces the previous one; the last one leaves at `end`."""
    for i, (start, parts) in enumerate(items):
        stop = items[i + 1][0] - OUT_T if i + 1 < len(items) else end
        o, dy = show(t, start, stop)
        if o > 0:
            im = fitted(parts, size)
            put(frame, im, M, (y if y is not None else H / 2 - im.height / 2 - 30) + dy, o)


def wordmark(size):
    return line((("Behave ", TEXT), ("Kyndryl", ACCENT)), size)


# -- outlined diagram primitives --------------------------------------------------------------------------------
def box(d, x0, y0, x1, y1, title, sub="", state="on", title_size=23):
    """state: 'hidden' | 'on' (grey outline) | 'active' (accent outline)."""
    outline = ACCENT if state == "active" else LINE
    d.rounded_rectangle([x0, y0, x1, y1], 6, outline=outline, width=2 if state == "active" else 1, fill=BG)
    tf, sf = font(title_size, 400), font(title_size - 3, 400)
    cy = (y0 + y1) / 2
    if sub:
        d.text((x0 + 16, cy - 2), title, font=tf, fill=TEXT, anchor="ls")
        d.text((x0 + 16, cy + 6), sub, font=sf, fill=GREY, anchor="lt")
    else:
        d.text((x0 + 16, cy), title, font=tf, fill=TEXT, anchor="lm")


def group(d, x0, y0, x1, y1, label):
    for x in range(int(x0), int(x1), 12):
        d.line([(x, y0), (min(x + 6, x1), y0)], fill=LINE, width=1)
        d.line([(x, y1), (min(x + 6, x1), y1)], fill=LINE, width=1)
    for y in range(int(y0), int(y1), 12):
        d.line([(x0, y), (x0, min(y + 6, y1))], fill=LINE, width=1)
        d.line([(x1, y), (x1, min(y + 6, y1))], fill=LINE, width=1)
    f = font(16, 400)
    w = f.getlength(label)
    d.rectangle([x0 + 12, y0 - 10, x0 + 24 + w, y0 + 10], fill=BG)
    d.text((x0 + 18, y0), label, font=f, fill=GREY, anchor="lm")


def arrow(d, pts, active=False):
    colour = ACCENT if active else (90, 90, 90)
    d.line(pts, fill=colour, width=2 if active else 1)
    (xa, ya), (xb, yb) = pts[-2], pts[-1]
    import math
    a = math.atan2(yb - ya, xb - xa)
    tip = [(xb, yb), (xb - 9 * math.cos(a) + 4.5 * math.sin(a), yb - 9 * math.sin(a) - 4.5 * math.cos(a)),
           (xb - 9 * math.cos(a) - 4.5 * math.sin(a), yb - 9 * math.sin(a) + 4.5 * math.cos(a))]
    d.polygon(tip, fill=colour)


def diagram_layer(boxes, groups, arrows, visible, active, active_arrows):
    """Draws a diagram on a transparent layer: only `visible` boxes; `active` ones in the accent."""
    im = Image.new("RGBA", (W, H), (0, 0, 0, 0))
    d = ImageDraw.Draw(im)
    for key, (rect, label) in groups.items():
        if key in visible:
            group(d, *rect, label)
    for key, pts in arrows.items():
        a, b = key.split(">")
        if a in visible and b in visible:
            arrow(d, pts, key in active_arrows)
    for key, (rect, title, sub) in boxes.items():
        if key in visible:
            box(d, *rect, title, sub, "active" if key in active else "on")
    return im


@lru_cache(None)
def diagram_cached(name, visible, active, active_arrows):
    spec = DIAGRAMS[name]
    return diagram_layer(spec["boxes"], spec["groups"], spec["arrows"], set(visible), set(active), set(active_arrows))


# =============================================================================================================
# Scenes
# =============================================================================================================
def s1(t, c, frame):
    sequence(frame, t, [
        (c[0], (("80", ACCENT), (" seconds.", TEXT))),
        (c[1], (("From incident report to ", TEXT), ("measured recovery.", ACCENT))),
        (c[2], (("Agents investigate. People approve. The fix is verified.", TEXT),)),
    ], end=c[3] - OUT_T)
    o, dy = show(t, c[3])
    put(frame, wordmark(120), M, H / 2 - 80 + dy, o)


S2 = {
    "boxes": {
        "people": ((96, 300, 436, 372), "People", "Report and approve"),
        "entra": ((96, 436, 436, 508), "Microsoft Entra ID", "Sign-in and roles"),
        "mi": ((96, 572, 436, 644), "Managed identity", "No keys in the code"),
        "web": ((556, 316, 1076, 380), "Web app", ""),
        "api": ((556, 400, 1076, 464), "API", ""),
        "engine": ((556, 484, 1076, 548), "Mission engine and human gates", ""),
        "gateway": ((556, 568, 1076, 632), "Tool Gateway", ""),
        "foundry": ((1196, 300, 1824, 372), "Azure AI Foundry", "14 agents · GPT-4.1 mini"),
        "search": ((1196, 436, 1824, 508), "Azure AI Search", "Organizational memory"),
        "speech": ((1196, 572, 1824, 644), "Azure AI Speech", "The voice you are hearing"),
        "kv": ((556, 812, 1036, 884), "Azure Key Vault", "Secrets"),
        "insights": ((1196, 812, 1824, 884), "Application Insights", "Every agent and tool call traced"),
    },
    "groups": {"aca": ((536, 272, 1096, 664), "Azure Container Apps")},
    "arrows": {
        "people>web": [(436, 336), (496, 336), (496, 348), (556, 348)],
        "entra>web": [(436, 472), (506, 472), (506, 358), (556, 358)],
        "mi>engine": [(436, 608), (516, 608), (516, 516), (556, 516)],
        "engine>foundry": [(1076, 516), (1136, 516), (1136, 336), (1196, 336)],
        "engine>search": [(1076, 524), (1146, 524), (1146, 472), (1196, 472)],
        "aca>kv": [(796, 664), (796, 812)],
        "aca>insights": [(1000, 664), (1000, 740), (1510, 740), (1510, 812)],
    },
}

S2T = {
    "boxes": {
        "people": ((96, 236, 396, 300), "People", "Browser"),
        "signin": ((96, 352, 396, 416), "Sign-in", "Entra ID · Easy Auth"),
        "fed": ((96, 452, 396, 516), "Federated credential", "Entra ID · GitHub OIDC"),
        "actions": ((112, 640, 380, 704), "GitHub Actions", "Test · build · deploy"),
        "repos": ((112, 736, 380, 800), "Repositories", "Read-only snapshot"),
        "prs": ((112, 832, 380, 896), "Pull requests", "New branch only"),
        "ingress": ((496, 236, 1196, 292), "HTTPS ingress + Easy Auth", ""),
        "web": ((496, 312, 836, 368), "Web app", ""),
        "api": ((856, 312, 1196, 368), "API · /api/v1", ""),
        "engine": ((496, 388, 1196, 444), "Mission engine and human gates", ""),
        "tools": ((496, 464, 1196, 520), "Investigation tools · 13, read-only", ""),
        "gateway": ((496, 540, 836, 596), "Tool Gateway", ""),
        "sandbox": ((856, 540, 1196, 596), "Payment API sandbox", ""),
        "telemetry": ((496, 616, 1196, 672), "OpenTelemetry exporter", ""),
        "store": ((496, 692, 1196, 748), "Store · SQLite on Azure Files", ""),
        "foundry": ((1336, 236, 1824, 300), "Agent Service · 14 agents", "Azure AI Foundry"),
        "model": ((1336, 336, 1824, 400), "Model deployment", "GPT-4.1 mini"),
        "search": ((1336, 452, 1824, 516), "Azure AI Search", "Knowledge index"),
        "mi": ((1336, 552, 1824, 616), "Managed identity", "No stored keys"),
        "kv": ((1336, 652, 1824, 716), "Key Vault", "Secret references"),
        "acr": ((1336, 752, 1824, 816), "Container Registry", "Images"),
        "insights": ((1336, 852, 1824, 916), "Application Insights", "Traces and logs"),
    },
    "groups": {"app": ((476, 212, 1216, 772), "Azure Container Apps · one container"),
               "github": ((96, 616, 396, 920), "GitHub")},
    "arrows": {
        "people>ingress": [(396, 268), (496, 268)],
        "signin>ingress": [(396, 384), (446, 384), (446, 280), (496, 280)],
        "engine>foundry": [(1196, 416), (1266, 416), (1266, 268), (1336, 268)],
        "foundry>model": [(1580, 300), (1580, 336)],
        "tools>repos": [(496, 492), (446, 492), (446, 768), (380, 768)],
        "gateway>prs": [(496, 568), (456, 568), (456, 864), (380, 864)],
        "gateway>sandbox": [(836, 568), (856, 568)],
        "engine>search": [(1196, 432), (1286, 432), (1286, 484), (1336, 484)],
        "mi>engine": [(1336, 584), (1256, 584), (1256, 440), (1196, 440)],
        "telemetry>insights": [(1196, 644), (1276, 644), (1276, 884), (1336, 884)],
        "kv>store": [(1336, 684), (1236, 684), (1236, 720), (1196, 720)],
        "actions>acr": [(380, 672), (426, 672), (426, 792), (1336, 792)],
        "fed>actions": [(246, 516), (246, 640)],
    },
}
DIAGRAMS = {"s2": S2, "s2t": S2T}


def s2(t, c, frame):
    o, dy = show(t, c[0])
    put(frame, line((("Built entirely on Microsoft Azure.", TEXT),), 56), M, M + dy, o)
    order = [(c[0] + 0.3, ["people"]), (c[1], ["foundry"]), (c[2], ["search"]), (c[3], ["aca", "web", "api", "engine", "gateway"]),
             (c[4], ["entra", "mi"]), (c[5], ["kv"]), (c[6], ["insights"]), (c[7], ["speech"])]
    visible, active, fresh = [], [], []
    for i, (start, keys) in enumerate(order):
        if t >= start:
            visible += keys
            nxt = order[i + 1][0] if i + 1 < len(order) else 1e9
            if t < nxt:
                active, fresh, since = keys, keys, start
    active_arrows = [k for k in S2["arrows"] if any(k.startswith(a + ">") or k.endswith(">" + a) for a in active)]
    base = diagram_cached("s2", tuple(sorted(set(visible) - set(fresh))), (), ())
    put(frame, base, 0, 0)
    if fresh:   # the newest element(s) fade and rise in, drawn in the accent while narrated
        layer = diagram_cached("s2", tuple(sorted(set(visible))), tuple(sorted(active)), tuple(sorted(active_arrows)))
        o, dy = show(t, since)
        put(frame, layer, 0, dy * 0.5, o)


def s2t(t, c, frame):
    o, dy = show(t, c[0] - 0.4)
    put(frame, line((("Reference architecture, as deployed.", TEXT),), 56), M, M - 24 + dy, o)
    focus = [
        (c[0], [], []),
        (c[1], ["people", "signin", "ingress", "web", "api"], ["people>ingress", "signin>ingress"]),
        (c[2], ["engine", "tools", "foundry", "model", "mi", "repos"], ["engine>foundry", "foundry>model", "mi>engine", "tools>repos"]),
        (c[3], ["gateway", "prs", "sandbox"], ["gateway>prs", "gateway>sandbox"]),
        (c[4], ["search", "insights", "telemetry", "actions", "acr", "fed"], ["engine>search", "telemetry>insights", "actions>acr", "fed>actions"]),
    ]
    everything = tuple(sorted(list(S2T["boxes"]) + list(S2T["groups"])))
    o, dy = show(t, c[0] - 0.2)
    put(frame, diagram_cached("s2t", everything, (), ()), 0, dy, o)
    for i, (start, boxes, arrows) in enumerate(focus):
        if boxes and t >= start:
            stop = focus[i + 1][0] if i + 1 < len(focus) else None
            o2, _ = show(t, start, stop)
            put(frame, diagram_cached("s2t", everything, tuple(sorted(boxes)), tuple(sorted(arrows))), 0, 0, o2)


PILLARS = ["Secure.", "Reliable.", "Efficient.", "Cost optimized.", "Operational excellence.", "Sustainable."]


def s2b(t, c, frame):
    items = [(c[0], (("Six pillars.", TEXT),))] + [(c[i + 1], ((f"{i + 1:02d}  ", GREY), (name, TEXT))) for i, name in enumerate(PILLARS)]
    sequence(frame, t, items, size=96)
    d = ImageDraw.Draw(frame)   # progress: six short rules, the current one in the accent
    for i in range(6):
        x = M + i * 72
        on = t >= c[i + 1]
        current = on and (i == 5 or t < c[i + 2])
        d.line([(x, 760), (x + 56, 760)], fill=ACCENT if current else (TEXT if on else LINE_DIM), width=2)


def s8x(t, c, frame):
    sequence(frame, t, [
        (c[0], (("2:47 a.m.", ACCENT),)),
        (c[1], (("A release breaks production.", TEXT),)),
        (c[2], (("With Behave Kyndryl, the agents are ", TEXT), ("already working.", ACCENT))),
        (c[3], (("Evidence gathered. Cause ranked. Fix ready to approve.", TEXT),)),
    ], size=80)


def s8(t, c, frame):
    sequence(frame, t, [
        (c[0], (("What does this change?", TEXT),)),
        (c[1], (("80 seconds", ACCENT), (" from report to measured recovery.", TEXT))),
        (c[2], (("100 incidents a month × 4 h × 30% × $60 an hour", TEXT),)),
        (c[3], (("≈ $7,200", ACCENT), (" saved every month.", TEXT))),
        (c[4], (("Against ", TEXT), ("≈ $70", ACCENT), (" a month to run.", TEXT))),
        (c[5], (("Every resolved incident makes the next one faster.", TEXT),)),
    ], size=76)
    # the estimate is labelled as one, in small grey type, while the assumptions and the estimate are on screen
    o, dy = show(t, c[2], c[4] - OUT_T)
    put(frame, line((("Stated assumptions, not a measurement", GREY, 400),), 28), M, H / 2 + 60 + dy, o)


def s9(t, c, frame):
    sequence(frame, t, [
        (c[0], (("Any language.", TEXT),)),
        (c[1], (("Any GitHub repository.", TEXT),)),
        (c[2], (("Connected by configuration.", TEXT),)),
        (c[3], (("Governed by people.", TEXT),)),
        (c[4], (("Powered by ", TEXT), ("Azure.", ACCENT))),
    ], size=96, end=c[5] - OUT_T)
    if t >= c[5]:
        o, dy = show(t, c[5])
        put(frame, wordmark(120), M, H / 2 - 120 + dy, o)
        x = M
        for i, word in enumerate(["Investigate.", "Fix.", "Verify.", "Deliver."]):
            o2, dy2 = show(t, c[6 + i])
            im = line(((word, TEXT if i < 3 else ACCENT, 400),), 44)
            put(frame, im, x, H / 2 + 40 + dy2, o2)
            x += im.width + 28
        o3, _ = show(t, c[9] + 0.6)
        put(frame, line((("Team ", GREY, 400), ("Hac", TEXT, 600), ("Kyn", ACCENT, 600)), 28), M, H - M - 40, o3)


SCENES = {"s1": s1, "s2": s2, "s2t": s2t, "s2b": s2b, "s8x": s8x, "s8": s8, "s9": s9}


def timing(scene):
    lead = LEAD.get(scene, 0.5)
    return lead, DUR[scene] + lead + TAIL.get(scene, 1.0)


def frame_at(scene, t):
    lead, total = timing(scene)
    cues = [lead + x for x in CUES[scene]]
    frame = Image.new("RGBA", (W, H), BG + (255,))
    SCENES[scene](t, cues, frame)
    return frame


def render(scene):
    lead, total = timing(scene)
    n = int(round(total * FPS))
    out = OUT / f"{scene}.mp4"
    proc = subprocess.Popen([FF, "-hide_banner", "-loglevel", "error", "-y", "-f", "rawvideo", "-pix_fmt", "rgb24", "-s", f"{W}x{H}", "-r", str(FPS),
                             "-i", "-", "-c:v", "libx264", "-preset", "medium", "-crf", "16", "-pix_fmt", "yuv420p", "-tune", "stillimage", str(out)],
                            stdin=subprocess.PIPE)
    for i in range(n):
        proc.stdin.write(frame_at(scene, i / FPS).convert("RGB").tobytes())
    proc.stdin.close()
    proc.wait()
    return scene, n


if __name__ == "__main__":
    if "stills" in ONLY:
        picks = {"s1": [1.2, 4.0, 9.0, 16.5], "s2": [2.0, 14.0, 30.0], "s2t": [2.5, 8.5, 15.0, 22.0], "s2b": [1.5, 12.0, 34.0],
                 "s8x": [2.0, 13.0], "s8": [4.0, 11.0, 18.0], "s9": [2.0, 18.0, 26.0]}
        for s in [x for x in ONLY if x in SCENES] or SCENES:
            for k, t in enumerate(picks[s]):
                frame_at(s, t).convert("RGB").save(OUT / f"still_{s}_{k}.png")
        print("stills written")
        sys.exit()
    scenes = [s for s in SCENES if not ONLY or s in ONLY]
    with Pool(len(scenes)) as pool:
        print("rendered", pool.map(render, scenes))
