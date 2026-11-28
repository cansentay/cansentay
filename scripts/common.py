"""Palette, fonts and the SVG wrapper shared by build.py and oss.py."""

import base64
from functools import cache
from html import escape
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


@cache
def font_css(face: str) -> str:
    filename, fallback = FACES[face]
    data = base64.b64encode((FONTS / f"{filename}.woff2").read_bytes()).decode()
    return (f"@font-face{{font-family:'cs-{face}';src:url(data:font/woff2;base64,{data}) format('woff2')}}"
            f".{face}{{font-family:'cs-{face}',{fallback}}}")


def svg(width: int, height: int, body: str, label: str, faces=(), css: str = "") -> str:
    style = "".join(font_css(f) for f in faces) + BASE_CSS + css
    return (f'<svg xmlns="http://www.w3.org/2000/svg" width="{width}" height="{height}" '
            f'viewBox="0 0 {width} {height}" role="img" aria-label="{escape(label)}">'
            f"<title>{escape(label)}</title><style>{style}</style>{body}</svg>\n")


def panel(width: int, height: int, fill: str, edge: str, rx: int = 28) -> str:
    return f'<rect x=".5" y=".5" width="{width - 1}" height="{height - 1}" rx="{rx}" fill="{fill}" stroke="{edge}"/>'


def reveal_css(faint: str, ink: str) -> str:
    """Words start faint and settle into ink one after another."""
    return f".w{{fill:{faint};animation:ink .7s ease forwards}}@keyframes ink{{to{{fill:{ink}}}}}"


def reveal(words: str, start: float, step: float = 0.09) -> tuple[str, float]:
    """Wrap each word in a tspan with a staggered delay. Returns the spans and the next delay."""
    out = []
    parts = words.split(" ")
    for i, word in enumerate(parts):
        space = " " if i < len(parts) - 1 else ""
        out.append(f'<tspan class="w" style="animation-delay:{start:.2f}s">{escape(word)}{space}</tspan>')
        start += step
    return "".join(out), start
