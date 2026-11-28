"""Make the small WOFF2 font subsets embedded in the profile images.

Needs fontTools with brotli (pip install "fonttools[woff]") and the variable fonts from
google/fonts: ofl/newsreader and ofl/inter. Both are under the SIL Open Font License 1.1.

Usage: python3 scripts/make_fonts.py <dir with the .ttf files>
"""

import sys
from pathlib import Path

from fontTools import subset
from fontTools.ttLib import TTFont
from fontTools.varLib import instancer

OUT = Path(__file__).resolve().parent / "fonts"

# Latin-1, Latin Extended-A (Turkish), common punctuation and a few arrows.
UNICODES = [*range(0x20, 0x7F), *range(0xA0, 0x180), 0x2013, 0x2014, 0x2018, 0x2019, 0x201C, 0x201D,
            0x2022, 0x2026, 0x2190, 0x2192, 0x2197]

FACES = {
    "serif-display": ("Newsreader[opsz,wght].ttf", {"opsz": 72, "wght": 500}),
    "serif-text": ("Newsreader[opsz,wght].ttf", {"opsz": 36, "wght": 450}),
    "serif-italic": ("Newsreader-Italic[opsz,wght].ttf", {"opsz": 36, "wght": 400}),
    "sans-regular": ("Inter[opsz,wght].ttf", {"opsz": 14, "wght": 400}),
    "sans-medium": ("Inter[opsz,wght].ttf", {"opsz": 14, "wght": 520}),
}


def main(src: Path) -> None:
    OUT.mkdir(exist_ok=True)
    for name, (filename, axes) in FACES.items():
        path = next(p for p in src.iterdir() if p.name.endswith(filename))
        font = instancer.instantiateVariableFont(TTFont(path), axes)
        options = subset.Options()
        options.flavor = "woff2"
        options.layout_features = ["kern", "liga", "calt", "ccmp", "locl", "mark", "mkmk"]
        options.name_IDs = ["*"]
        sub = subset.Subsetter(options)
        sub.populate(unicodes=UNICODES)
        sub.subset(font)
        font.flavor = "woff2"
        font.save(OUT / f"{name}.woff2")
        print(name, (OUT / f"{name}.woff2").stat().st_size, "bytes")


if __name__ == "__main__":
    main(Path(sys.argv[1]))
