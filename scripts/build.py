"""Render the profile page images and README.md for both themes.

Needs fontTools to measure text and subset fonts: pip install "fonttools[woff]"
Usage: python3 scripts/build.py
"""

import hashlib
import json
import math
import random
from html import escape

from fontTools.ttLib import TTFont

from common import (AMBIENT_CSS, ASSETS, FACES, FONTS, HERE, NIGHT, ROOT, THEMES, cloud, dot_paths, frame_clip, panel,
                    reveal, reveal_css, reveal_loop_css, spin_css, svg, veil)

ICONS = json.loads((HERE / "icons.json").read_text())["icons"]
W = 1200
EMOJI_FONT = "'Apple Color Emoji', 'Segoe UI Emoji', 'Noto Color Emoji', sans-serif"

# The planet sits under the hero and keeps going behind the row of links, so both use one geometry,
# measured in hero coordinates. Its surface turns one period every `turn` seconds.
HERO_H, STRIP_H = 700, 124
PLANET = {"cx": 600, "cy": 1270, "r": 740, "period": 520, "turn": 40}

_metrics: dict = {}


def text_width(text: str, face: str, size: float, tracking: float = 0) -> float:
    if face not in _metrics:
        font = TTFont(FONTS / f"{FACES[face][0]}.woff2")
        _metrics[face] = (font.getBestCmap(), font["hmtx"].metrics, font["head"].unitsPerEm)
    cmap, hmtx, upm = _metrics[face]
    units = sum(hmtx[cmap[ord(c)]][0] if ord(c) in cmap else upm / 2 for c in text)
    return units * size / upm + tracking * len(text)


def glyph(slug: str, x: float, y: float, size: float, fill: str, opacity: float = 1) -> str:
    return (f'<path transform="translate({x:.1f} {y:.1f}) scale({size / 24:.4f})" fill="{fill}" '
            f'fill-opacity="{opacity}" d="{ICONS[slug]["path"]}"/>')


def hairline(y: float, x1: float, x2: float, color: str) -> str:
    return f'<line x1="{x1}" y1="{y}" x2="{x2}" y2="{y}" stroke="{color}"/>'


def arrow(x: float, y: float, color: str) -> str:
    return (f'<path d="M{x} {y + 9}l9-9m-6.5 0H{x + 9}v6.5" fill="none" stroke="{color}" '
            f'stroke-width="1.7" stroke-linecap="round" stroke-linejoin="round"/>')


# ---------------------------------------------------------------- stipple

def land(x: float, y: float, period: float) -> float:
    """Smooth 'continents' that repeat every `period` px horizontally."""
    u = 2 * math.pi * x / period
    v = 0.5 + 0.28 * math.sin(u + 0.9 * math.sin(y / 37)) + 0.22 * math.sin(2 * u + y / 53 + 1.3)
    return min(1.0, max(0.0, (v - 0.47) / 0.24))


def tile(rng: random.Random, count: int, period: float, y0: float, y1: float, density, radii):
    """`count` dots on one period-wide strip of texture (x in [0, period)), kept with probability density(x, y)."""
    points, tries = [], 0
    while len(points) < count and tries < count * 80:
        tries += 1
        x, y = rng.uniform(0, period), rng.uniform(y0, y1)
        if rng.random() < density(x, y):
            points.append((x, y, rng.choice(radii)))
    return points


def repeat(points, period: float, window):
    """Lay a tile end to end, keeping only the dots that pass through the visible span of their row in a turn.

    window(y) is that span (lo, hi) or None. The surface slides left one period per turn, so a dot at x shows up
    at some point exactly when lo <= x < hi + period."""
    out = []
    for x, y, r in points:
        span = window(y)
        if not span:
            continue
        lo, hi = span
        x += math.floor((lo - x) / period) * period
        while x < hi + period:
            if x >= lo:
                out.append((x, y, r))
            x += period
    return out


def planet_surface(rng: random.Random, y0: float, y1: float, count: int, x_range=(0, W)):
    """Dots of the turning planet between hero rows y0..y1; `count` is per period of texture."""
    p = PLANET
    dots = tile(rng, count, p["period"], max(y0, p["cy"] - p["r"]), y1,
                lambda x, y: 0.1 + 0.78 * land(x, y, p["period"]), (0.6, 0.75, 0.75, 0.95))

    def window(y):
        half = math.sqrt(max(p["r"] ** 2 - (y - p["cy"]) ** 2, 0))
        lo, hi = max(x_range[0], p["cx"] - half) - 2, min(x_range[1], p["cx"] + half) + 2
        return (lo, hi) if lo < hi else None

    return repeat(dots, p["period"], window)


def planet_rim(rng: random.Random, y0: float, y1: float, count: int):
    p = PLANET
    points = []
    while len(points) < count:
        angle = rng.uniform(math.pi, 2 * math.pi)
        r = p["r"] - abs(rng.gauss(0, 6))
        x, y = p["cx"] + r * math.cos(angle), p["cy"] + r * math.sin(angle)
        if y0 <= y <= y1:
            points.append((x, y, rng.choice((0.6, 0.75))))
    return points


def planet_halo(rng: random.Random, y0: float, y1: float, count: int):
    """Loose dust just outside the horizon, thinning out with distance."""
    p = PLANET
    points = []
    while len(points) < count:
        angle = rng.uniform(math.pi, 2 * math.pi)
        r = p["r"] + rng.expovariate(1 / 22)
        x, y = p["cx"] + r * math.cos(angle), p["cy"] + r * math.sin(angle)
        if y0 <= y <= y1:
            points.append((x, y, rng.choice((0.55, 0.7, 0.85))))
    return points


def planet_light(theme: str, x_offset: float, height: float, y_offset: float = 0) -> tuple[str, str]:
    """Static light across the turning planet, laid over it as a veil in page coordinates. Ink dots read as
    shade on paper and cream dots read as light on ink, so the dimmed side flips between themes."""
    t = THEMES[theme]
    stops = [(0, 0.55), (0.55, 0.18), (1, 0)] if theme == "light" else [(0, 0), (0.55, 0.22), (1, 0.62)]
    return veil("light", t["paper"], stops, W, height + abs(y_offset), linear=(-x_offset, 0, W - x_offset, 0))


def shift(points, dx: float, dy: float):
    return [(x + dx, y + dy, r) for x, y, r in points]


def globe_surface(rng: random.Random, cx: float, cy: float, radius: float, period: float, count: int):
    """Dots for a small turning globe; `count` is per period of texture."""
    def density(x, y):
        u = 2 * math.pi * x / period
        v = 0.5 + 0.3 * math.sin(u + 1.1 * math.sin(y / 23)) + 0.2 * math.sin(2 * u + y / 31 + 0.7)
        return 0.14 + 0.8 * min(1.0, max(0.0, (v - 0.5) / 0.22))

    def window(y):
        half = math.sqrt(max(radius * radius - (y - cy) ** 2, 0))
        return (cx - half - 2, cx + half + 2) if half else None

    return repeat(tile(rng, count, period, cy - radius, cy + radius, density, (0.75, 0.9, 1.05)), period, window)


def ring(rng: random.Random, cx: float, cy: float, radius: float, count: int, inside: bool):
    points = []
    for _ in range(count):
        angle = rng.uniform(0, 2 * math.pi)
        r = radius - abs(rng.gauss(0, 3.5)) if inside else radius + 4 + rng.expovariate(1 / 16)
        points.append((cx + r * math.cos(angle), cy + r * math.sin(angle), rng.choice((0.6, 0.75, 0.9))))
    return points


def contours(height: int) -> str:
    """Fine flowing lines for the background."""
    paths = []
    for i in range(60):
        x0 = -420 + i * 32
        amp = 46 + 18 * math.sin(i * 0.6)
        phase = i * 0.21
        pts = [(x0 + amp * math.sin(y / 190 + phase) + y * 0.42, y) for y in range(-40, height + 60, 20)]
        paths.append("M" + "L".join(f"{x:.0f} {y}" for x, y in pts))
    return "".join(paths)


# ---------------------------------------------------------------- hero

PLANET_SPIN = spin_css(PLANET["period"], PLANET["turn"])


def hero(theme: str) -> str:
    t = THEMES[theme]
    h = HERO_H
    rng = random.Random(11)
    surface = planet_surface(rng, 0, h, 1400)
    rim = planet_rim(rng, 0, h, 750)
    halo = planet_halo(rng, 0, h, 380)
    nebula = cloud(rng, [(600, 255, 380, 150, 3), (260, 330, 150, 90, 1), (950, 200, 170, 90, 1)], 2300, (0.8, 1.0, 1.25))

    q1, d = reveal("“The world stands aside to let anyone pass", 0.9, 0.1)
    q2, d = reveal("who knows where he is going.”", d, 0.1)
    # Veils in the background color stand in for masks: one clears the middle for the text, one lets the
    # background sink away at the bottom, one lights the planet from the side.
    clear_def, clear = veil("clear", t["paper"], [(0, 0.88), (0.55, 0.6), (1, 0)], W, h, radial=(600, 300, 560, 250))
    sink_def, sink = veil("sink", t["paper"], [(0, 0), (0.8, 0), (1, 1)], W, h, linear=(0, 0, 0, h))
    light_def, light = planet_light(theme, 0, h)
    body = [
        f'<defs>{frame_clip(W, h, top=True)}<clipPath id="sphere"><circle cx="{PLANET["cx"]}" cy="{PLANET["cy"]}" r="{PLANET["r"]}"/></clipPath>'
        f'{clear_def}{sink_def}{light_def}</defs>',
        panel(W, h, t["paper"], t["edge"], top=True),
        f'<g clip-path="url(#frame)">'
        f'<path d="{contours(h)}" fill="none" stroke="{t["ink"]}" stroke-opacity=".1"/>'
        f'<g class="driftA">{dot_paths(nebula, t["ink"], 0.38)}</g>'
        f'{clear}{sink}'
        f'<g class="fade" style="animation-delay:.3s">{dot_paths(halo, t["ink"], 0.35)}'
        f'<g clip-path="url(#sphere)"><g class="spin">{dot_paths(surface, t["ink"], 0.85)}</g>'
        f'{dot_paths(rim, t["ink"], 0.7)}{light}</g></g>'
        f"</g>",
        f'<text x="600" y="276" text-anchor="middle" class="display fade" font-size="128" letter-spacing="-3.5" '
        f'fill="{t["ink"]}" style="animation-delay:.15s">Can &#350;entay</text>',
        f'<text x="600" y="348" text-anchor="middle" class="italic" font-size="34" xml:space="preserve">{q1}</text>',
        f'<text x="600" y="392" text-anchor="middle" class="italic" font-size="34" xml:space="preserve">{q2}</text>',
        f'<text x="600" y="448" text-anchor="middle" class="sans fade" font-size="19" letter-spacing=".6" '
        f'fill="{t["gray"]}" style="animation-delay:{d:.2f}s">&#8212; David Starr Jordan</text>',
    ]
    return svg(W, h, "".join(body), "Can Şentay. “The world stands aside to let anyone pass who knows where he is going.” — David Starr Jordan",
               faces=("display", "italic", "sans"), css=reveal_css(t["faint"], t["soft"]) + AMBIENT_CSS + PLANET_SPIN)


# ---------------------------------------------------------------- links

BUTTONS = [("https://www.linkedin.com/in/sentaycan/", "Get in touch", True),
           ("https://www.kaggle.com/canentay", "Kaggle", False),
           ("https://discord.com/users/1549389256764432416", "Discord", False)]
BUTTON_H, BUTTON_GAP = 54, 12


def button_body(label: str, filled: bool, theme: str, x: float, y: float, w: float) -> str:
    t = THEMES[theme]
    bg, fg = (t["button"], t["button_text"]) if filled else (t["outline"], t["ink"])
    edge = f'stroke="{t["outline_edge"]}"' if not filled else ""
    out = [f'<rect x="{x + .5:.1f}" y="{y + .5}" width="{w - 1}" height="{BUTTON_H - 1}" rx="11" fill="{bg}" {edge}/>',
           f'<text x="{x + 26:.1f}" y="{y + 34}" class="sansm" font-size="19" fill="{fg}">{escape(label)}</text>']
    if not filled:
        out.append(arrow(x + 26 + text_width(label, "sansm", 19) + 11, y + 22.5, fg))
    return "".join(out)


def link_strip(theme: str) -> list[tuple[float, str]]:
    """The row of links under the hero, cut into one image per link so each stays clickable.

    The cuts fall halfway between buttons and the pieces add up to the full page width. The planet keeps
    turning behind them, so its horizon runs out to both sides of the row."""
    t = THEMES[theme]
    widths = [round(52 + text_width(label, "sansm", 19) + (0 if filled else 22)) for _, label, filled in BUTTONS]
    x = (W - sum(widths) - BUTTON_GAP * (len(widths) - 1)) / 2
    starts, cuts = [], [0.0]
    for i, w in enumerate(widths):
        starts.append(x)
        x += w + BUTTON_GAP
        cuts.append(x - BUTTON_GAP / 2 if i < len(widths) - 1 else W)

    rng = random.Random(17)
    y0, y1 = HERO_H, HERO_H + STRIP_H
    surface = planet_surface(rng, y0, y1, 900)
    rim = planet_rim(rng, y0, y1, 200)
    halo = planet_halo(rng, y0, y1, 170)
    pieces = []
    for i, (_, label, filled) in enumerate(BUTTONS):
        x0, x1 = cuts[i], cuts[i + 1]
        pw = x1 - x0
        own = [p for p in surface if x0 - 2 <= p[0] <= x1 + PLANET["period"] + 2]
        near = lambda pts: shift([p for p in pts if x0 - 2 <= p[0] <= x1 + 2], -x0, -y0)
        light_def, light = planet_light(theme, x0, STRIP_H)
        sink_def, sink = veil("sink", t["paper"], [(0, 0), (0.25, 0), (1, 1)], pw, STRIP_H, linear=(0, 0, 0, STRIP_H))
        calm_def, calm = veil("calm", t["paper"], [(0, 0.95), (0.6, 0.7), (1, 0)], pw, STRIP_H,
                              radial=(600 - x0, STRIP_H / 2, 330, 64))
        body = [
            f'<defs><clipPath id="sphere"><circle cx="{PLANET["cx"] - x0}" cy="{PLANET["cy"] - y0}" r="{PLANET["r"]}"/></clipPath>'
            f'{light_def}{sink_def}{calm_def}</defs>',
            panel(pw, STRIP_H, t["paper"], t["edge"], left=i == 0, right=i == len(BUTTONS) - 1),
            f'<g class="fade" style="animation-delay:.3s">{dot_paths(near(halo), t["ink"], 0.35)}'
            f'<g clip-path="url(#sphere)"><g class="spin">{dot_paths(shift(own, -x0, -y0), t["ink"], 0.85)}</g>'
            f'{dot_paths(near(rim), t["ink"], 0.7)}{light}</g></g>',
            sink, calm,
            button_body(label, filled, theme, starts[i] - x0, (STRIP_H - BUTTON_H) / 2, widths[i]),
        ]
        pieces.append((pw, svg(round(pw, 2), STRIP_H, "".join(body), label, faces=("sansm",), css=PLANET_SPIN)))
    return pieces


# ---------------------------------------------------------------- about

ABOUT = [
    "DevSecOps engineer from Türkiye. Most days I keep Kubernetes",
    "platforms secure and pleasantly boring. I came up through data",
    "science, and lately I've been sending fixes to the open source",
    "tools I use every day.",
]


def about(theme: str) -> str:
    t = THEMES[theme]
    h = 480
    rng = random.Random(23)
    left = cloud(rng, [(150, 250, 120, 100, 2), (250, 400, 100, 50, 1)], 1300, (0.85, 1.05, 1.3))
    right = cloud(rng, [(1060, 210, 130, 95, 2), (930, 390, 110, 50, 1)], 1300, (0.85, 1.05, 1.3))
    l1, d = reveal("Quiet clusters, clean data,", 0.4, 0.13)
    l2, d = reveal("useful code.", d, 0.13)
    body = [panel(W, h, t["paper"], t["edge"]),
            f'<defs>{frame_clip(W, h)}</defs>',
            f'<g clip-path="url(#frame)"><g class="driftA">{dot_paths(left, t["ink"], 0.42)}</g>'
            f'<g class="driftB">{dot_paths(right, t["ink"], 0.42)}</g></g>',
            f'<text x="600" y="168" text-anchor="middle" class="text" font-size="68" letter-spacing="-1.5" xml:space="preserve">{l1}</text>',
            f'<text x="600" y="246" text-anchor="middle" class="text" font-size="68" letter-spacing="-1.5" xml:space="preserve">{l2}</text>']
    for i, line in enumerate(ABOUT):
        body.append(f'<text x="600" y="{330 + i * 36}" text-anchor="middle" class="sans fade" font-size="24" '
                    f'fill="{t["gray"]}" style="animation-delay:{d + 0.15 + i * 0.08:.2f}s">{escape(line)}</text>')
    return svg(W, h, "".join(body), "Quiet clusters, clean data, useful code. " + " ".join(ABOUT),
               faces=("text", "sans"), css=reveal_loop_css(t["faint"], t["ink"]) + AMBIENT_CSS)


# ---------------------------------------------------------------- toolbox

# An item is (simple-icons slug, label), or (emoji, label) for tools without a glyph.
STACK = [
    ("Languages", [("python", "Python"), ("go", "Go"), ("typescript", "TypeScript"), ("javascript", "JavaScript"), ("gnubash", "Bash"), ("🗄️", "SQL")]),
    ("Data & ML", [("pandas", "pandas"), ("numpy", "NumPy"), ("scikitlearn", "scikit-learn"), ("tensorflow", "TensorFlow"), ("keras", "Keras"), ("jupyter", "Jupyter"), ("huggingface", "Hugging Face"), ("kaggle", "Kaggle")]),
    ("Backend", [("nodedotjs", "Node.js"), ("express", "Express"), ("flask", "Flask"), ("postgresql", "PostgreSQL"), ("mysql", "MySQL"), ("apachekafka", "Kafka")]),
    ("Platform", [("kubernetes", "Kubernetes"), ("docker", "Docker"), ("helm", "Helm"), ("redhatopenshift", "OpenShift"), ("k3s", "K3s"), ("openstack", "OpenStack"), ("linux", "Linux")]),
    ("Networking", [("cilium", "Cilium"), ("istio", "Istio"), ("traefikproxy", "Traefik"), ("nginx", "NGINX"), ("haproxy", "HAProxy")]),
    ("Observability", [("prometheus", "Prometheus"), ("grafana", "Grafana"), ("opensearch", "OpenSearch"), ("elasticsearch", "Elastic"), ("fluentbit", "Fluent Bit"), ("uptimekuma", "Uptime Kuma")]),
    ("Security", [("falco", "Falco"), ("🛡️", "Wazuh"), ("sonarqubeserver", "SonarQube"), ("🔍", "SAST & DAST")]),
    ("Delivery", [("gitlab", "GitLab CI"), ("githubactions", "GitHub Actions"), ("jenkins", "Jenkins"), ("ansible", "Ansible")]),
]


def wrap_balanced(widths: list[float], avail: float, gap: float) -> list[list[int]]:
    """Break items into as few lines as fit, then even the lines out so none ends with an orphan."""
    count, x = 1, 0.0
    for w in widths:
        if x and x + w > avail:
            count, x = count + 1, 0.0
        x += w + gap
    target = (sum(widths) + gap * (len(widths) - 1)) / count
    lines, cur, x = [], [], 0.0
    for i, w in enumerate(widths):
        if cur and (x + w > avail or (x + w > target * 1.04 and count - len(lines) > 1)):
            lines.append(cur)
            cur, x = [], 0.0
        cur.append(i)
        x += w + gap
    return lines + [cur]


def toolbox(theme: str) -> str:
    t = THEMES[theme]
    size, icon, gap, item_gap, line_h = 22, 21, 11, 34, 52
    x_items, x_max = 300, W - 64
    body, y = [], 164
    for n, (label, items) in enumerate(STACK):
        widths = [icon + gap + text_width(name, "sans", size) for _, name in items]
        block = [f'<text x="64" y="{y + 50}" class="sans" font-size="20" fill="{t["gray"]}">{escape(label)}</text>']
        lines = wrap_balanced(widths, x_max - x_items, item_gap)
        for row, members in enumerate(lines):
            base, x = y + 50 + row * line_h, x_items
            for i in members:
                mark, name = items[i]
                if mark in ICONS:
                    sign = glyph(mark, x, base - 17, icon, t["ink"], 0.85)
                else:
                    sign = (f'<text x="{x + icon / 2}" y="{base}" text-anchor="middle" font-size="19" '
                            f'style="font-family:{EMOJI_FONT}" filter="url(#mono)">{mark}</text>')
                block.append(sign)
                block.append(f'<text x="{x + icon + gap:.1f}" y="{base}" class="sans" font-size="{size}" fill="{t["ink"]}">{escape(name)}</text>')
                x += widths[i] + item_gap
        y += 50 + (len(lines) - 1) * line_h + 32
        block.append(hairline(y, 64, W - 64, t["hair"]))
        body.append(f'<g class="fade" style="animation-delay:{0.1 + n * 0.08:.2f}s">{"".join(block)}</g>')
    h = int(y + 48)
    # In the light theme the page curves over the dark footer, as on datacurve.ai; in the dark theme the footer
    # simply continues the page.
    curve = theme == "light"
    corner = cloud(random.Random(31), [(1040, 70, 190, 48, 2), (1140, 145, 70, 40, 1)], 900, (0.85, 1.05, 1.3))
    label_def, label_veil = veil("label", t["paper"], [(0, 0.95), (0.6, 0.85), (1, 0)], W, h, radial=(1040, 106, 210, 46))
    head = [panel(W, h, t["paper"], t["edge"], bottom=curve, under=NIGHT["paper"] if curve else None),
            '<defs><filter id="mono"><feColorMatrix type="saturate" values="0"/></filter>'
            f'{frame_clip(W, h, bottom=curve)}{label_def}</defs>',
            f'<g clip-path="url(#frame)"><g class="driftB">{dot_paths(corner, t["ink"], 0.38)}</g>{label_veil}</g>',
            f'<text x="64" y="112" class="display" font-size="60" letter-spacing="-1.2" fill="{t["ink"]}">Toolbox</text>',
            f'<text x="{W - 64}" y="112" text-anchor="end" class="sans" font-size="20" fill="{t["gray"]}">things I reach for</text>',
            hairline(164, 64, W - 64, t["hair"])]
    return svg(W, h, "".join(head + body), "Toolbox: " + "; ".join(f"{l}: {', '.join(n for _, n in i)}" for l, i in STACK),
               faces=("display", "sans"), css=AMBIENT_CSS)


# ---------------------------------------------------------------- footer

STATEMENT = [["Building", "the", "kubernetes", "platforms"], ["that", "keep", "python", "code", "and"], ["pandas", "data", "moving."]]


def footer(theme: str) -> str:
    # Dark theme: the footer continues the page in its own colors. Light theme: a dark band under the curve.
    n = dict(NIGHT) if theme == "light" else {**NIGHT, "paper": THEMES["dark"]["paper"], "edge": THEMES["dark"]["edge"]}
    h = 440
    size, x0, chip_w, chip_h = 64, 64, 68, 46
    space = text_width(" ", "display", size)
    rng = random.Random(41)
    # Scattered past the edges, so the drift never opens an empty band along a side.
    stars = [(rng.uniform(-40, W + 40), rng.uniform(-40, h + 40), rng.choice((0.75, 0.95, 1.15))) for _ in range(270)]
    gx, gy, gr, period = 975, 205, 128, 300
    surface = globe_surface(rng, gx, gy, gr, period, 1600)
    rim = ring(rng, gx, gy, gr, 650, inside=True)
    glow = ring(rng, gx, gy, gr, 380, inside=False)
    sun_def, sun = veil("sun", n["paper"], [(0, 0), (0.6, 0.3), (1, 0.62)], W, h, radial=(gx - gr * 0.4, gy - gr * 0.45, gr * 1.9, gr * 1.9))
    body = [panel(W, h, n["paper"], n["edge"], bottom=True),
            f'<defs>{frame_clip(W, h, bottom=True)}<clipPath id="globe"><circle cx="{gx}" cy="{gy}" r="{gr + 1}"/></clipPath>{sun_def}</defs>',
            f'<g clip-path="url(#frame)"><g class="driftB">{dot_paths(stars, n["ink"], 0.35)}</g>'
            f'{dot_paths(glow, n["ink"], 0.32)}'
            f'<g class="fade" style="animation-delay:.4s"><g clip-path="url(#globe)"><g class="spin">{dot_paths(surface, n["ink"], 0.9)}</g>'
            f'{dot_paths(rim, n["ink"], 0.8)}{sun}</g></g></g>']
    delay = 0.3
    for row, tokens in enumerate(STATEMENT):
        base, x = 142 + row * 88, x0
        for token in tokens:
            if token in ICONS:
                body.append(f'<g>'
                            f'<rect x="{x:.1f}" y="{base - chip_h + 2}" width="{chip_w}" height="{chip_h}" rx="12" fill="{n["chip"]}"/>'
                            f'{glyph(token, x + (chip_w - 26) / 2, base - chip_h + 2 + (chip_h - 26) / 2, 26, n["ink"])}</g>')
                x += chip_w + space
            else:
                body.append(f'<text x="{x:.1f}" y="{base}" class="display w" font-size="{size}" letter-spacing="-1.5" '
                            f'style="animation-delay:{delay:.2f}s">{escape(token)}</text>')
                x += text_width(token, "display", size, -1.5) + space
            delay += 0.09
    body.append(f'<line x1="64" y1="360" x2="{W - 64}" y2="360" stroke="{n["hair"]}"/>')
    body.append(f'<text x="64" y="402" class="sans" font-size="19" fill="{n["gray"]}">&#169; 2026 Can &#350;entay</text>')
    css = reveal_loop_css("#3B3833", n["ink"], 18) + AMBIENT_CSS + spin_css(period, 24)
    return svg(W, h, "".join(body), "Building the platforms that keep code and data moving.", faces=("display", "sans"), css=css)


# ---------------------------------------------------------------- readme

# Built images get the content hash in their file name: GitHub's raw redirect drops query strings, so a new name
# is the only way to make a change show up at once instead of after the 5-minute raw cache. The open source card
# keeps a fixed name because the daily workflow rewrites it in place.
FILES: dict[str, str] = {"oss-dark": "oss-dark.svg", "oss-light": "oss-light.svg"}


def publish(name: str, content: str) -> None:
    digest = hashlib.sha1(content.encode()).hexdigest()[:8]
    FILES[name] = f"{name}.{digest}.svg"
    (ASSETS / FILES[name]).write_text(content)


def picture(name: str, alt: str, width: str = "100%") -> str:
    return (f'<picture><source media="(prefers-color-scheme: dark)" srcset="./assets/{FILES[name + "-dark"]}" />'
            f'<img align="top" alt="{escape(alt)}" src="./assets/{FILES[name + "-light"]}" width="{width}" /></picture>')


def readme(strip_widths: list[float]) -> str:
    """One HTML block with no blank lines, so the images stack into a single page without gaps."""
    shares = [round(w / W * 100, 3) for w in strip_widths[:-1]]
    shares.append(round(100 - sum(shares), 3))
    links = "".join(f'<a href="{url}">{picture(f"link-{i + 1}", label, f"{share}%")}</a>'
                    for i, ((url, label, _), share) in enumerate(zip(BUTTONS, shares)))
    search = "https://github.com/search?q=is%3Apr+author%3Acansentay+-user%3Acansentay&amp;type=pullrequests"
    lines = [
        picture("hero", "Can Şentay. “The world stands aside to let anyone pass who knows where he is going.” — David Starr Jordan"),
        links,
        picture("about", "Quiet clusters, clean data, useful code. " + " ".join(ABOUT)),
        f'<a href="{search}">{picture("oss", "In the open: recent pull requests to open source projects.")}</a>',
        picture("toolbox", "Toolbox: " + ", ".join(n for _, items in STACK for _, n in items) + "."),
        picture("footer", "Building the platforms that keep code and data moving."),
    ]
    return "\n".join(lines) + "\n"


def main() -> None:
    ASSETS.mkdir(exist_ok=True)
    for old in ASSETS.glob("*.svg"):
        if not old.name.startswith("oss-"):
            old.unlink()
    widths = []
    for theme in THEMES:
        publish(f"hero-{theme}", hero(theme))
        publish(f"about-{theme}", about(theme))
        publish(f"toolbox-{theme}", toolbox(theme))
        publish(f"footer-{theme}", footer(theme))
        pieces = link_strip(theme)
        for i, (_, image) in enumerate(pieces):
            publish(f"link-{i + 1}-{theme}", image)
        widths = [pw for pw, _ in pieces]
    (ROOT / "README.md").write_text(readme(widths))
    total = sum((ASSETS / f).stat().st_size for n, f in FILES.items() if n.endswith("-dark"))
    print(f"{len(FILES)} images, {total / 1024:.1f} KB for the dark page")


if __name__ == "__main__":
    main()
