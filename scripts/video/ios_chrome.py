"""iPhone screen chrome for the phone mockups: a status bar around the Dynamic Island and a home indicator.

The site is drawn inside the safe area, between the two, the way Safari shows a page on an iPhone.
Proportions follow a 393 x 852 pt iPhone 15 screen: status bar 54 pt, island 126 x 37 pt at 11 pt from the
top, home-indicator area 34 pt.
"""
from functools import lru_cache

from PIL import Image, ImageDraw, ImageFont

SF = "/System/Library/Fonts/SFNS.ttf"
PT_W = 393.0


def safe_insets(w):
    """(top, bottom) safe-area insets in pixels for a screen w pixels wide."""
    k = w / PT_W
    return round(54 * k), round(34 * k)


@lru_cache(None)
def chrome(w, h, bg=(255, 255, 255), fg=(0, 0, 0)):
    """An RGBA overlay the size of the screen: opaque status bar and home-indicator strips, a clear safe area."""
    s = 4                                    # supersample, then scale down for clean edges
    k = w / PT_W * s
    W, H = w * s, h * s
    top, bot = (round(v * s) for v in safe_insets(w))
    im = Image.new("RGBA", (W, H), (0, 0, 0, 0))
    d = ImageDraw.Draw(im)
    d.rectangle([0, 0, W, top], fill=bg + (255,))
    d.rectangle([0, H - bot, W, H], fill=bg + (255,))
    ink = fg + (255,)
    # Dynamic Island
    iw, ih, iy = 126 * k, 37 * k, 11 * k
    d.rounded_rectangle([W / 2 - iw / 2, iy, W / 2 + iw / 2, iy + ih], ih / 2, fill=(0, 0, 0, 255))
    cy = iy + ih / 2                         # status items sit on the island's centre line
    # time, left
    f = ImageFont.truetype(SF, round(17 * k))
    try:
        f.set_variation_by_name("Semibold")
    except Exception:
        pass
    tb = d.textbbox((0, 0), "9:41", font=f)
    d.text((66 * k - (tb[2] - tb[0]) / 2 - tb[0], cy - (tb[3] - tb[1]) / 2 - tb[1]), "9:41", font=f, fill=ink)
    # signal bars, Wi-Fi, battery, right
    x = 286 * k
    for i, bh in enumerate((4.2, 6.4, 8.6, 10.8)):
        bx = x + i * 4.6 * k
        d.rounded_rectangle([bx, cy + 5.4 * k - bh * k, bx + 3.1 * k, cy + 5.4 * k], 0.9 * k, fill=ink)
    wx, wy = 316 * k, cy + 5.2 * k           # Wi-Fi: three arcs and a dot, from one point
    for r in (11.0, 7.4, 3.8):
        rr = r * k
        d.arc([wx - rr, wy - rr, wx + rr, wy + rr], 225, 315, fill=ink, width=round(2.1 * k))
    d.ellipse([wx - 1.5 * k, wy - 2.4 * k, wx + 1.5 * k, wy + 0.6 * k], fill=ink)
    bx0, by0, bw, bh = 333 * k, cy - 6.2 * k, 25 * k, 12.4 * k
    d.rounded_rectangle([bx0, by0, bx0 + bw, by0 + bh], 3.6 * k, outline=fg + (110,), width=round(1.1 * k))
    d.rounded_rectangle([bx0 + 2 * k, by0 + 2 * k, bx0 + 2 * k + (bw - 4 * k) * 0.8, by0 + bh - 2 * k], 2 * k, fill=ink)
    d.rounded_rectangle([bx0 + bw + 1.3 * k, cy - 2.1 * k, bx0 + bw + 2.9 * k, cy + 2.1 * k], 1 * k, fill=fg + (110,))
    # home indicator
    hw, hh = 134 * k, 5 * k
    d.rounded_rectangle([W / 2 - hw / 2, H - 8 * k - hh, W / 2 + hw / 2, H - 8 * k], hh / 2, fill=ink)
    return im.resize((w, h), Image.LANCZOS)


def in_safe_area(shot, w, h, bg=(255, 255, 255)):
    """A full phone screen: the site (shot, already w wide) inside the safe area, with the iOS chrome around it."""
    top, bot = safe_insets(w)
    screen = Image.new("RGBA", (w, h), bg + (255,))
    screen.alpha_composite(shot.convert("RGBA").crop((0, 0, w, h - top - bot)), (0, top))
    screen.alpha_composite(chrome(w, h, bg))
    return screen


if __name__ == "__main__":                  # quick look: python3 ios_chrome.py out.png
    import sys
    chrome(372, 805).save(sys.argv[1] if len(sys.argv) > 1 else "chrome.png")
