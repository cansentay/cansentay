"""Palette, fonts and the SVG wrapper shared by build.py and oss.py."""

import base64
import math
import re
from functools import cache
from html import escape, unescape
from pathlib import Path

HERE = Path(__file__).resolve().parent
ROOT = HERE.parent
ASSETS = ROOT / "assets"
FONTS = HERE / "fonts"

THEMES = {
    "light": {
        "paper": "#F7F6F2", "edge": "#E6E2DA", "ink": "#1B1A17", "soft": "#2F2D29", "gray": "#6F6C65",
        "faint": "#CBC7BE", "hair": "#E3DFD7", "accent": "#1F5F7A",
        "button": "#33302C", "button_text": "#F7F6F2", "outline": "#FFFFFF", "outline_edge": "#D8D4CC",
    },
    "dark": {
        "paper": "#141311", "edge": "#272522", "ink": "#F2EFE8", "soft": "#E2DED4", "gray": "#9D998F",
        "faint": "#4A4741", "hair": "#2A2825", "accent": "#8CC4D9",
        "button": "#F2EFE8", "button_text": "#141311", "outline": "#1C1B19", "outline_edge": "#36332E",
    },
}

# The closing panel is dark in both themes.
NIGHT = {"paper": "#11100E", "edge": "#24221F", "ink": "#F2EFE8", "gray": "#8E8A81", "chip": "#2F2C27", "hair": "#2A2825"}

FACES = {
    "display": ("serif-display", "Georgia, serif"),
    "text": ("serif-text", "Georgia, serif"),
    "italic": ("serif-italic", "Georgia, serif"),
    "sans": ("sans-regular", "-apple-system, 'Segoe UI', Helvetica, Arial, sans-serif"),
    "sansm": ("sans-medium", "-apple-system, 'Segoe UI', Helvetica, Arial, sans-serif"),
}

BASE_CSS = """
.fade{opacity:0;animation:fade 1.1s ease forwards}
@keyframes fade{to{opacity:1}}
.rise{opacity:0;animation:rise 1.8s cubic-bezier(.2,.7,.2,1) forwards}
@keyframes rise{from{opacity:0;transform:translateY(28px)}to{opacity:1;transform:none}}
@media (prefers-reduced-motion:reduce){*{animation:none!important}.fade,.rise{opacity:1}}
"""


def _font_bytes(filename: str, chars: str) -> bytes:
    """The font cut down to `chars` when fontTools is around, otherwise the whole stored subset."""
    data = (FONTS / f"{filename}.woff2").read_bytes()
    try:
        import io

        from fontTools import subset
        from fontTools.ttLib import TTFont
    except ImportError:
        return data
    font = TTFont(io.BytesIO(data), recalcTimestamp=False)
    options = subset.Options()
    options.flavor = "woff2"
    options.layout_features = ["kern", "liga", "calt", "ccmp", "locl", "mark", "mkmk"]
    sub = subset.Subsetter(options)
    sub.populate(text=chars + " ")
    sub.subset(font)
    out = io.BytesIO()
    font.flavor = "woff2"
    font.save(out)
    return out.getvalue()


@cache
def font_css(face: str, chars: str = "") -> str:
    filename, fallback = FACES[face]
    data = base64.b64encode(_font_bytes(filename, chars) if chars else (FONTS / f"{filename}.woff2").read_bytes()).decode()
    return (f"@font-face{{font-family:'cs-{face}';src:url(data:font/woff2;base64,{data}) format('woff2')}}"
            f".{face}{{font-family:'cs-{face}',{fallback}}}")


def svg(width: float, height: float, body: str, label: str, faces=(), css: str = "") -> str:
    # Embed only the glyphs this image shows: the text between tags, entities decoded.
    chars = "".join(sorted(set(unescape("".join(re.findall(r">([^<]+)<", body))))))
    style = "".join(font_css(f, chars) for f in faces) + BASE_CSS + css
    return (f'<svg xmlns="http://www.w3.org/2000/svg" width="{width}" height="{height}" '
            f'viewBox="0 0 {width} {height}" role="img" aria-label="{escape(label)}">'
            f"<title>{escape(label)}</title><style>{style}</style>{body}</svg>\n")


RADIUS = 28


def shape(width: float, height: float, top: bool = False, bottom: bool = False) -> str:
    """Outline of one section. Sections stack into a single page, so only its outer corners are rounded."""
    rt, rb = (RADIUS if top else 0), (RADIUS if bottom else 0)
    d = f"M0 {rt}" + (f"A{rt} {rt} 0 0 1 {rt} 0" if rt else "") + f"H{width - rt}"
    d += (f"A{rt} {rt} 0 0 1 {width} {rt}" if rt else "") + f"V{height - rb}"
    d += (f"A{rb} {rb} 0 0 1 {width - rb} {height}" if rb else "") + f"H{rb}"
    d += (f"A{rb} {rb} 0 0 1 0 {height - rb}" if rb else "") + "Z"
    return d


def panel(width: float, height: float, fill: str, edge: str, top: bool = False, bottom: bool = False,
          left: bool = True, right: bool = True, under: str | None = None) -> str:
    """Section background plus the page's outer edge. `under` shows through rounded bottom corners."""
    rt, rb = (RADIUS if top else 0), (RADIUS if bottom else 0)
    out = [f'<rect width="{width}" height="{height}" fill="{under}"/>'] if under else []
    out.append(f'<path d="{shape(width, height, top, bottom)}" fill="{fill}"/>')
    lines = []
    if left:
        lines.append(f"M.5 {rt or 0}V{height - rb}")
    if right:
        lines.append(f"M{width - .5} {rt or 0}V{height - rb}")
    if top:
        lines.append(f"M.5 {rt}A{rt - .5} {rt - .5} 0 0 1 {rt} .5H{width - rt}A{rt - .5} {rt - .5} 0 0 1 {width - .5} {rt}")
    if bottom:
        lines.append(f"M.5 {height - rb}A{rb - .5} {rb - .5} 0 0 0 {rb} {height - .5}H{width - rb}"
                     f"A{rb - .5} {rb - .5} 0 0 0 {width - .5} {height - rb}")
    if lines:
        out.append(f'<path d="{"".join(lines)}" fill="none" stroke="{edge}"/>')
    return "".join(out)


def frame_clip(width: float, height: float, top: bool = False, bottom: bool = False) -> str:
    return f'<clipPath id="frame"><path d="{shape(width, height, top, bottom)}"/></clipPath>'


def reveal_css(faint: str, ink: str) -> str:
    """Words start faint and settle into ink one after another."""
    return f".w{{fill:{faint};animation:ink .7s ease forwards}}@keyframes ink{{to{{fill:{ink}}}}}"


def reveal_loop_css(faint: str, ink: str, cycle: int = 16) -> str:
    """Like reveal_css, but the words fade back and reveal again every `cycle` seconds."""
    return (f".w{{fill:{faint};animation:inkloop {cycle}s steps(12) infinite}}"
            f"@keyframes inkloop{{0%{{fill:{faint}}}6%{{fill:{ink}}}84%{{fill:{ink}}}94%{{fill:{faint}}}100%{{fill:{faint}}}}}")


# Every animation in an SVG <img> repaints the whole image, so all continuous motion runs in steps at FPS and on
# the same clock: smooth to the eye at these slow speeds, and an image repaints at most FPS times a second.
FPS = 15


def drift_css(name: str, rx: float, ry: float, seconds: float, turn: int = 1) -> str:
    """Float a group around a small ellipse: 10 keyframes, each stepped at FPS (seconds * FPS / 10 must be whole)."""
    frames = "".join(f"{k * 10}%{{transform:translate({turn * rx * math.sin(math.pi * k / 5):.1f}px,"
                     f"{-ry * math.cos(math.pi * k / 5):.1f}px)}}" for k in range(11))
    return f".{name}{{animation:{name} {seconds}s steps({round(seconds * FPS / 10)}) infinite}}@keyframes {name}{{{frames}}}"


def spin_css(period: float, seconds: float) -> str:
    """Slide a surface texture left by one period per turn; the texture repeats, so the loop has no seam."""
    return (f".spin{{animation:spin {seconds}s steps({round(seconds * FPS)}) infinite}}"
            f"@keyframes spin{{to{{transform:translateX(-{period}px)}}}}")


AMBIENT_CSS = drift_css("driftA", 30, 16, 16) + drift_css("driftB", 26, 18, 18, turn=-1)


def dot_paths(points, color: str, opacity: float) -> str:
    """Draw many dots cheaply: one path per radius, each dot a zero-length round-capped segment."""
    buckets: dict[float, list[str]] = {}
    for x, y, r in points:
        buckets.setdefault(r, []).append(f"M{x:.0f} {y:.0f}h0")
    return "".join(f'<path d="{"".join(segs)}" stroke="{color}" stroke-opacity="{opacity}" stroke-width="{2 * r}" '
                   f'stroke-linecap="round" fill="none"/>' for r, segs in sorted(buckets.items()))


def cloud(rng, blobs, count: int, radii=(0.5, 0.65, 0.8)):
    """Dots scattered around gaussian blobs given as (cx, cy, sx, sy, weight)."""
    total = sum(b[4] for b in blobs)
    points = []
    for _ in range(count):
        pick = rng.random() * total
        for cx, cy, sx, sy, weight in blobs:
            pick -= weight
            if pick <= 0:
                break
        points.append((rng.gauss(cx, sx), rng.gauss(cy, sy), rng.choice(radii)))
    return points


def reveal(words: str, start: float, step: float = 0.09) -> tuple[str, float]:
    """Wrap each word in a tspan with a staggered delay. Returns the spans and the next delay."""
    out = []
    parts = words.split(" ")
    for i, word in enumerate(parts):
        space = " " if i < len(parts) - 1 else ""
        out.append(f'<tspan class="w" style="animation-delay:{start:.2f}s">{escape(word)}{space}</tspan>')
        start += step
    return "".join(out), start


def veil(grad_id: str, color: str, stops, width: float, height: float, *, radial=None, linear=None) -> tuple[str, str]:
    """A gradient sheet in the background color laid over dots to fade them. Much cheaper than a mask.

    stops are (offset, opacity) pairs. radial=(cx, cy, rx, ry) or linear=(x1, y1, x2, y2), in user space.
    Returns (defs, element)."""
    s = "".join(f'<stop offset="{o}" stop-color="{color}" stop-opacity="{a}"/>' for o, a in stops)
    if radial:
        cx, cy, rx, ry = radial
        grad = (f'<radialGradient id="{grad_id}" gradientUnits="userSpaceOnUse" cx="0" cy="0" r="1" '
                f'gradientTransform="translate({cx} {cy}) scale({rx} {ry})">{s}</radialGradient>')
    else:
        x1, y1, x2, y2 = linear
        grad = f'<linearGradient id="{grad_id}" gradientUnits="userSpaceOnUse" x1="{x1}" y1="{y1}" x2="{x2}" y2="{y2}">{s}</linearGradient>'
    return grad, f'<rect width="{width}" height="{height}" fill="url(#{grad_id})"/>'
