"""Render the profile images (hero, about, toolbox, footer, buttons) for both themes.

Needs fontTools to measure text: pip install "fonttools[woff]"
Usage: python3 scripts/build.py
"""

import json
import math
import random
from html import escape

from fontTools.ttLib import TTFont

from common import (AMBIENT_CSS, ASSETS, FACES, FONTS, HERE, NIGHT, ROOT, THEMES, cloud, dot_paths, frame_clip, panel,
                    reveal, reveal_css, reveal_loop_css, svg, twinkle)

ICONS = json.loads((HERE / "icons.json").read_text())["icons"]
W = 1200
EMOJI_FONT = "'Apple Color Emoji', 'Segoe UI Emoji', 'Noto Color Emoji', sans-serif"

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

def planet_surface(rng: random.Random, cx: float, cy: float, radius: float, bottom: float, period: float, count: int):
    """Dots for the turning surface: a texture that repeats every `period` px, so sliding it loops seamlessly."""
    top = cy - radius
    points, tries = [], 0
    while len(points) < count and tries < count * 40:
        tries += 1
        x, y = rng.uniform(cx - radius, cx + radius + period), rng.uniform(top, bottom)
        half = math.sqrt(max(radius * radius - (y - cy) ** 2, 0))
        if not (cx - half <= x <= cx + half + period):
            continue
        u = 2 * math.pi * x / period
        land = 0.5 + 0.28 * math.sin(u + 0.9 * math.sin(y / 37)) + 0.22 * math.sin(2 * u + y / 53 + 1.3)
        land = min(1.0, max(0.0, (land - 0.47) / 0.24))
        if rng.random() < 0.1 + 0.78 * land:
            points.append((x, y, rng.choice((0.55, 0.7, 0.7, 0.9))))
    return points


def planet_rim(rng: random.Random, cx: float, cy: float, radius: float, bottom: float, count: int):
    """A tight band of dots just inside the edge, so the horizon reads crisply."""
    points = []
    while len(points) < count:
        angle = rng.uniform(math.pi, 2 * math.pi)
        r = radius - abs(rng.gauss(0, 6))
        x, y = cx + r * math.cos(angle), cy + r * math.sin(angle)
        if y <= bottom:
            points.append((x, y, rng.choice((0.55, 0.7))))
    return points


def halo(rng: random.Random, cx: float, cy: float, radius: float, count: int):
    """Loose dust just above the horizon, thinning out with distance."""
    points = []
    while len(points) < count:
        angle = rng.uniform(math.pi * 1.18, math.pi * 1.82)
        r = radius + rng.expovariate(1 / 22)
        points.append((cx + r * math.cos(angle), cy + r * math.sin(angle), rng.choice((0.5, 0.65, 0.8))))
    return points


def globe_surface(rng: random.Random, cx: float, cy: float, radius: float, period: float, count: int):
    """Dots for a whole small sphere whose surface texture repeats every `period` px, for a turning globe."""
    points, tries = [], 0
    while len(points) < count and tries < count * 40:
        tries += 1
        x, y = rng.uniform(cx - radius, cx + radius + period), rng.uniform(cy - radius, cy + radius)
        half = math.sqrt(max(radius * radius - (y - cy) ** 2, 0))
        if not (cx - half <= x <= cx + half + period):
            continue
        u = 2 * math.pi * x / period
        land = 0.5 + 0.3 * math.sin(u + 1.1 * math.sin(y / 23)) + 0.2 * math.sin(2 * u + y / 31 + 0.7)
        land = min(1.0, max(0.0, (land - 0.5) / 0.22))
        if rng.random() < 0.14 + 0.8 * land:
            points.append((x, y, rng.choice((0.7, 0.85, 1.0))))
    return points


def globe_rim(rng: random.Random, cx: float, cy: float, radius: float, count: int):
    points = []
    for _ in range(count):
        angle = rng.uniform(0, 2 * math.pi)
        r = radius - abs(rng.gauss(0, 3.5))
        points.append((cx + r * math.cos(angle), cy + r * math.sin(angle), rng.choice((0.55, 0.7))))
    return points


def halo_ring(rng: random.Random, cx: float, cy: float, radius: float, count: int):
    points = []
    for _ in range(count):
        angle = rng.uniform(0, 2 * math.pi)
        r = radius + 4 + rng.expovariate(1 / 16)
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

def hero(theme: str) -> str:
    t = THEMES[theme]
    h = 700
    rng = random.Random(11)
    cx, cy, radius, period = 600, 1270, 740, 520
    surface = planet_surface(rng, cx, cy, radius, h, period, 6200)
    rim = planet_rim(rng, cx, cy, radius, h, 1300)
    dust = halo(rng, cx, cy, radius, 650)
    nebula = cloud(rng, [(600, 255, 380, 150, 3), (260, 330, 150, 90, 1), (950, 200, 170, 90, 1)], 5200, radii=(0.75, 0.95, 1.2))
    rising = [(rng.uniform(30, W - 30), rng.uniform(0, h), rng.choice((0.7, 0.9, 1.1))) for _ in range(380)]
    rising += [(x, y + h, r) for x, y, r in rising]

    q1, d = reveal("“The world stands aside to let anyone pass", 1.0, 0.1)
    q2, d = reveal("who knows where he is going.”", d, 0.1)
    css = reveal_css(t["faint"], t["soft"]) + AMBIENT_CSS + (
        f".spin{{animation:spin 70s linear infinite}}@keyframes spin{{to{{transform:translateX(-{period}px)}}}}"
        f".up{{animation:up 90s linear infinite}}@keyframes up{{to{{transform:translateY(-{h}px)}}}}"
        ".sway{animation:sway 16s ease-in-out infinite alternate;transform-origin:600px 350px}"
        "@keyframes sway{from{transform:skewX(-5deg) translateX(-36px)}to{transform:skewX(5deg) translateX(36px)}}")
    # Ink dots read as shadow on paper, cream dots read as light on ink, so the lit side flips.
    lit, dark_side = ("#5E5E5E", "#FFFFFF") if theme == "light" else ("#FFFFFF", "#5A5A5A")

    body = [
        f'<defs>{frame_clip(W, h, top=True)}'
        f'<clipPath id="sphere"><circle cx="{cx}" cy="{cy}" r="{radius}"/></clipPath>'
        f'<radialGradient id="hole" cx=".5" cy=".42" r=".62"><stop offset="0" stop-color="#000"/>'
        f'<stop offset=".5" stop-color="#000" stop-opacity=".8"/><stop offset="1" stop-color="#fff"/></radialGradient>'
        f'<mask id="edges"><rect width="{W}" height="{h}" fill="url(#hole)"/></mask>'
        f'<linearGradient id="light" x1="0" x2="1"><stop offset="0" stop-color="{lit}"/><stop offset=".55" stop-color="#C8C8C8"/>'
        f'<stop offset="1" stop-color="{dark_side}"/></linearGradient>'
        f'<radialGradient id="clear" cx=".5" cy=".42" r=".5"><stop offset="0" stop-color="#222"/><stop offset=".55" stop-color="#555"/>'
        f'<stop offset="1" stop-color="#fff"/></radialGradient><mask id="text"><rect width="{W}" height="{h}" fill="url(#clear)"/></mask>'
        f'<mask id="shade"><rect width="{W}" height="{h}" fill="url(#light)"/></mask>'
        f'<linearGradient id="sink" x1="0" y1="0" x2="0" y2="1"><stop offset=".86" stop-color="#fff"/>'
        f'<stop offset="1" stop-color="#000"/></linearGradient>'
        f'<mask id="bottom"><rect width="{W}" height="{h}" fill="url(#sink)"/></mask></defs>',
        panel(W, h, t["paper"], t["edge"], top=True),
        f'<g clip-path="url(#frame)"><g mask="url(#bottom)">'
        f'<g mask="url(#edges)"><g class="sway"><path d="{contours(h)}" fill="none" stroke="{t["ink"]}" stroke-opacity=".11"/></g></g>'
        f'<g mask="url(#text)"><g class="driftA">{twinkle(nebula, t["ink"], 0.55)}</g></g>'
        f'<g class="up">{twinkle(rising, t["ink"], 0.6)}</g>'
        f'<g class="rise" style="animation-delay:.3s">'
        f'<g class="driftB">{twinkle(dust, t["ink"], 0.5)}</g>'
        f'<g clip-path="url(#sphere)"><g mask="url(#shade)"><g class="spin">{dot_paths(surface, t["ink"], 0.85)}</g></g>'
        f'{dot_paths(rim, t["ink"], 0.7)}</g></g>'
        f"</g></g>",
        f'<circle cx="70" cy="62" r="7" fill="{t["ink"]}"/>',
        f'<text x="88" y="69" class="sansm" font-size="20" fill="{t["ink"]}">cansentay</text>',
        f'<text x="{W - 64}" y="69" text-anchor="end" class="sans" font-size="19" fill="{t["gray"]}">T&#252;rkiye</text>',
        f'<text x="600" y="290" text-anchor="middle" class="display fade" font-size="128" letter-spacing="-3.5" '
        f'fill="{t["ink"]}" style="animation-delay:.15s">Can &#350;entay</text>',
        f'<text x="600" y="362" text-anchor="middle" class="italic" font-size="34" xml:space="preserve">{q1}</text>',
        f'<text x="600" y="406" text-anchor="middle" class="italic" font-size="34" xml:space="preserve">{q2}</text>',
        f'<text x="600" y="462" text-anchor="middle" class="sans fade" font-size="19" letter-spacing=".6" '
        f'fill="{t["gray"]}" style="animation-delay:{d:.2f}s">&#8212; David Starr Jordan</text>',
    ]
    return svg(W, h, "".join(body), "Can Şentay. “The world stands aside to let anyone pass who knows where he is going.” — David Starr Jordan",
               faces=("display", "italic", "sans", "sansm"), css=css)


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
    left = cloud(rng, [(150, 250, 120, 100, 2), (250, 400, 100, 50, 1)], 3000, radii=(0.75, 0.95, 1.2))
    right = cloud(rng, [(1060, 210, 130, 95, 2), (930, 390, 110, 50, 1)], 3000, radii=(0.75, 0.95, 1.2))
    l1, d = reveal("Quiet clusters, clean data,", 0.4, 0.13)
    l2, d = reveal("useful code.", d, 0.13)
    body = [panel(W, h, t["paper"], t["edge"]),
            f'<defs>{frame_clip(W, h)}</defs>',
            f'<g clip-path="url(#frame)"><g class="driftA">{twinkle(left, t["ink"], 0.6)}</g>'
            f'<g class="driftB">{twinkle(right, t["ink"], 0.6)}</g></g>',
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
    body, y, idx = [], 164, 0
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
                block.append(f'<g class="shine" style="animation-delay:{idx * 0.14:.2f}s">{sign}</g>')
                block.append(f'<text x="{x + icon + gap:.1f}" y="{base}" class="sans" font-size="{size}" fill="{t["ink"]}">{escape(name)}</text>')
                x += widths[i] + item_gap
                idx += 1
        y += 50 + (len(lines) - 1) * line_h + 32
        block.append(hairline(y, 64, W - 64, t["hair"]))
        body.append(f'<g class="fade" style="animation-delay:{0.1 + n * 0.08:.2f}s">{"".join(block)}</g>')
    h = int(y + 48)
    rng = random.Random(31)
    corner = cloud(rng, [(1010, 70, 200, 50, 2), (1120, 140, 80, 45, 1)], 2000, radii=(0.75, 0.95, 1.2))
    css = AMBIENT_CSS + (".shine{animation:shine 7s ease-in-out infinite;opacity:.6}"
                         "@keyframes shine{0%,100%{opacity:.6}12%{opacity:1}30%{opacity:.6}}")
    head = [panel(W, h, t["paper"], t["edge"], bottom=True, under=NIGHT["paper"]),
            '<defs><filter id="mono"><feColorMatrix type="saturate" values="0"/></filter>'
            f'{frame_clip(W, h, bottom=True)}</defs>',
            f'<g clip-path="url(#frame)"><g class="driftB">{twinkle(corner, t["ink"], 0.55)}</g></g>',
            f'<text x="64" y="112" class="display" font-size="60" letter-spacing="-1.2" fill="{t["ink"]}">Toolbox</text>',
            f'<text x="{W - 64}" y="112" text-anchor="end" class="sans" font-size="20" fill="{t["gray"]}">things I reach for</text>',
            hairline(164, 64, W - 64, t["hair"])]
    return svg(W, h, "".join(head + body), "Toolbox: " + "; ".join(f"{l}: {', '.join(n for _, n in i)}" for l, i in STACK),
               faces=("display", "sans"), css=css)


# ---------------------------------------------------------------- footer

STATEMENT = [["Building", "the", "kubernetes", "platforms"], ["that", "keep", "python", "code", "and"], ["pandas", "data", "moving."]]


def footer() -> str:
    n = NIGHT
    h = 500
    size, x0, chip_w, chip_h = 64, 64, 68, 46
    space = text_width(" ", "display", size)
    rng = random.Random(41)
    stars = [(rng.uniform(20, W - 20), rng.uniform(20, h - 20), rng.choice((0.6, 0.8, 1.0))) for _ in range(460)]
    gx, gy, gr, period = 975, 215, 128, 300
    surface = globe_surface(rng, gx, gy, gr, period, 5600)
    rim = globe_rim(rng, gx, gy, gr, 1300)
    glow = halo_ring(rng, gx, gy, gr, 700)
    body = [panel(W, h, n["paper"], n["edge"], bottom=True),
            f'<defs>{frame_clip(W, h, bottom=True)}'
            f'<clipPath id="globe"><circle cx="{gx}" cy="{gy}" r="{gr}"/></clipPath>'
            f'<radialGradient id="sun" cx=".3" cy=".28" r=".85"><stop offset="0" stop-color="#fff"/>'
            f'<stop offset=".6" stop-color="#B4B4B4"/><stop offset="1" stop-color="#585858"/></radialGradient>'
            f'<mask id="lit"><rect x="{gx - gr}" y="{gy - gr}" width="{2 * gr}" height="{2 * gr}" fill="url(#sun)"/></mask></defs>',
            f'<g clip-path="url(#frame)">{twinkle(stars, n["ink"], 0.5)}'
            f'<g class="driftA">{twinkle(glow, n["ink"], 0.45)}</g>'
            f'<g class="fade" style="animation-delay:.4s"><g clip-path="url(#globe)"><g mask="url(#lit)">'
            f'<g class="spin">{dot_paths(surface, n["ink"], 0.9)}</g></g></g>'
            f'<g mask="url(#lit)">{dot_paths(rim, n["ink"], 0.8)}</g></g></g>']
    delay = 0.3
    for row, tokens in enumerate(STATEMENT):
        base, x = 152 + row * 88, x0
        for token in tokens:
            if token in ICONS:
                body.append(f'<g class="bob" style="animation-delay:-{delay:.2f}s">'
                            f'<rect x="{x:.1f}" y="{base - chip_h + 2}" width="{chip_w}" height="{chip_h}" rx="12" fill="{n["chip"]}"/>'
                            f'{glyph(token, x + (chip_w - 26) / 2, base - chip_h + 2 + (chip_h - 26) / 2, 26, n["ink"])}</g>')
                x += chip_w + space
            else:
                body.append(f'<text x="{x:.1f}" y="{base}" class="display w" font-size="{size}" letter-spacing="-1.5" '
                            f'style="animation-delay:{delay:.2f}s">{escape(token)}</text>')
                x += text_width(token, "display", size, -1.5) + space
            delay += 0.09
    body.append(f'<line x1="64" y1="412" x2="{W - 64}" y2="412" stroke="{n["hair"]}"/>')
    body.append(f'<text x="64" y="458" class="sans" font-size="19" fill="{n["gray"]}">&#169; 2026 Can &#350;entay</text>')
    body.append(f'<text x="{W - 64}" y="458" text-anchor="end" class="sans" font-size="19" fill="{n["gray"]}">github.com/cansentay</text>')
    css = reveal_loop_css("#3B3833", n["ink"], 18) + AMBIENT_CSS + (
        ".bob{animation:bob 4.5s ease-in-out infinite alternate}@keyframes bob{to{transform:translateY(-5px)}}"
        f".spin{{animation:spin 40s linear infinite}}@keyframes spin{{to{{transform:translateX(-{period}px)}}}}")
    return svg(W, h, "".join(body), "Building the platforms that keep code and data moving.", faces=("display", "sans"), css=css)


# ---------------------------------------------------------------- links

BUTTONS = [("https://www.linkedin.com/in/sentaycan/", "Get in touch", True),
           ("https://www.kaggle.com/canentay", "Kaggle", False),
           ("https://discord.com/users/1549389256764432416", "Discord", False)]
STRIP_H, BUTTON_H, BUTTON_GAP = 124, 54, 12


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

    The cuts fall halfway between buttons, and the pieces add up to the full page width."""
    t = THEMES[theme]
    widths = [round(52 + text_width(label, "sansm", 19) + (0 if filled else 22)) for _, label, filled in BUTTONS]
    x = (W - sum(widths) - BUTTON_GAP * (len(widths) - 1)) / 2
    starts, cuts = [], [0.0]
    for i, w in enumerate(widths):
        starts.append(x)
        x += w + BUTTON_GAP
        cuts.append(x - BUTTON_GAP / 2 if i < len(widths) - 1 else W)
    pieces = []
    for i, (_, label, filled) in enumerate(BUTTONS):
        pw = cuts[i + 1] - cuts[i]
        body = (panel(pw, STRIP_H, t["paper"], t["edge"], left=i == 0, right=i == len(BUTTONS) - 1)
                + button_body(label, filled, theme, starts[i] - cuts[i], (STRIP_H - BUTTON_H) / 2, widths[i]))
        pieces.append((pw, svg(round(pw, 2), STRIP_H, body, label, faces=("sansm",))))
    return pieces


# ---------------------------------------------------------------- readme

def picture(name: str, alt: str, width: str = "100%") -> str:
    return (f'<picture><source media="(prefers-color-scheme: dark)" srcset="./assets/{name}-dark.svg" />'
            f'<img align="top" alt="{escape(alt)}" src="./assets/{name}-light.svg" width="{width}" /></picture>')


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
        '<img align="top" alt="Building the platforms that keep code and data moving." src="./assets/footer.svg" width="100%" />',
    ]
    return "\n".join(lines) + "\n"


def main() -> None:
    ASSETS.mkdir(exist_ok=True)
    for old in ASSETS.glob("*.svg"):
        if not old.name.startswith("oss-"):
            old.unlink()
    widths = []
    for theme in THEMES:
        (ASSETS / f"hero-{theme}.svg").write_text(hero(theme))
        (ASSETS / f"about-{theme}.svg").write_text(about(theme))
        (ASSETS / f"toolbox-{theme}.svg").write_text(toolbox(theme))
        pieces = link_strip(theme)
        for i, (pw, image) in enumerate(pieces):
            (ASSETS / f"link-{i + 1}-{theme}.svg").write_text(image)
        widths = [pw for pw, _ in pieces]
    (ASSETS / "footer.svg").write_text(footer())
    (ROOT / "README.md").write_text(readme(widths))
    for f in sorted(ASSETS.glob("*.svg")):
        print(f"{f.stat().st_size / 1024:7.1f} KB  {f.name}")


if __name__ == "__main__":
    main()
