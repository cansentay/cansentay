"""Render the profile images (hero, about, toolbox, footer, buttons) for both themes.

Needs fontTools to measure text: pip install "fonttools[woff]"
Usage: python3 scripts/build.py
"""

import json
import math
import random
from html import escape

from fontTools.ttLib import TTFont

from common import ASSETS, FACES, FONTS, HERE, NIGHT, THEMES, panel, reveal, reveal_css, svg

ICONS = json.loads((HERE / "icons.json").read_text())["icons"]
W = 1200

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


def arrow(x: float, y: float, color: str, external: bool = True) -> str:
    if external:
        return (f'<path d="M{x} {y + 9}l9-9m-6.5 0H{x + 9}v6.5" fill="none" stroke="{color}" '
                f'stroke-width="1.7" stroke-linecap="round" stroke-linejoin="round"/>')
    return (f'<path d="M{x} {y + 4.5}h11m-4-4 4 4-4 4" fill="none" stroke="{color}" '
            f'stroke-width="1.7" stroke-linecap="round" stroke-linejoin="round"/>')


# ---------------------------------------------------------------- stipple

def dot_paths(points, color: str, opacity: float) -> str:
    """Draw many dots cheaply: one path per radius, each dot a zero-length round-capped segment."""
    buckets: dict[float, list[str]] = {}
    for x, y, r in points:
        buckets.setdefault(r, []).append(f"M{x:.1f} {y:.1f}h0")
    return "".join(f'<path d="{"".join(segs)}" stroke="{color}" stroke-opacity="{opacity}" stroke-width="{2 * r}" '
                   f'stroke-linecap="round" fill="none"/>' for r, segs in sorted(buckets.items()))


def planet(rng: random.Random, cx: float, cy: float, radius: float, top: float, bottom: float, count: int):
    """Stipple the visible cap of a sphere lit from the upper left: darker areas get more dots."""
    lx, ly, lz = -0.45, -0.7, 0.55
    norm = math.sqrt(lx * lx + ly * ly + lz * lz)
    lx, ly, lz = lx / norm, ly / norm, lz / norm
    points, tries = [], 0
    while len(points) < count and tries < count * 60:
        tries += 1
        x, y = rng.uniform(cx - radius, cx + radius), rng.uniform(top, bottom)
        dx, dy = (x - cx) / radius, (y - cy) / radius
        rr = dx * dx + dy * dy
        if rr > 1:
            continue
        light = max(0.0, dx * lx + dy * ly + math.sqrt(1 - rr) * lz)
        rim = max(0.0, (math.sqrt(rr) - 0.93) / 0.07) * 0.6
        if rng.random() < min(1.0, 0.03 + 0.95 * (1 - light) ** 1.7 + rim):
            points.append((x, y, rng.choice((0.55, 0.55, 0.75, 0.75, 0.75, 1.05))))
    return points


def halo(rng: random.Random, cx: float, cy: float, radius: float, count: int):
    """Loose dust just above the horizon, thinning out with distance."""
    points = []
    while len(points) < count:
        angle = rng.uniform(math.pi * 1.18, math.pi * 1.82)
        dist = rng.expovariate(1 / 22)
        r = radius + dist
        points.append((cx + r * math.cos(angle), cy + r * math.sin(angle), rng.choice((0.5, 0.65, 0.8))))
    return points


def contours(width: int, height: int) -> str:
    """Fine flowing lines for the background."""
    paths = []
    for i in range(52):
        x0 = -260 + i * 32
        amp = 46 + 18 * math.sin(i * 0.6)
        phase = i * 0.21
        pts = [(x0 + amp * math.sin(y / 190 + phase) + y * 0.42, y) for y in range(-20, height + 40, 16)]
        paths.append("M" + "L".join(f"{x:.1f} {y}" for x, y in pts))
    return "".join(paths)


# ---------------------------------------------------------------- hero

def hero(theme: str) -> str:
    t = THEMES[theme]
    h = 680
    rng = random.Random(11)
    cx, cy, radius = 600, 1250, 720
    disc = planet(rng, cx, cy, radius, cy - radius, h, 4600)
    dust = halo(rng, cx, cy, radius, 650)
    loose = [(rng.uniform(40, W - 40), rng.uniform(140, h - 60), 0.6) for _ in range(140)]
    loose = [p for p in loose if not (250 < p[0] < 950 and 170 < p[1] < 470)]

    q1, d = reveal("“The world stands aside to let anyone pass", 1.0, 0.1)
    q2, d = reveal("who knows where he is going.”", d, 0.1)
    css = reveal_css(t["faint"], t["soft"]) + (
        ".drift{animation:drift 14s ease-in-out infinite alternate}"
        "@keyframes drift{to{transform:translate(10px,-6px)}}")

    body = [
        f'<defs><clipPath id="frame"><rect width="{W}" height="{h}" rx="28"/></clipPath>'
        f'<radialGradient id="hole" cx=".5" cy=".46" r=".62"><stop offset="0" stop-color="#000"/>'
        f'<stop offset=".55" stop-color="#000" stop-opacity=".85"/><stop offset="1" stop-color="#fff"/></radialGradient>'
        f'<mask id="edges"><rect width="{W}" height="{h}" fill="url(#hole)"/></mask></defs>',
        panel(W, h, t["paper"], t["edge"]),
        f'<g clip-path="url(#frame)">'
        f'<g class="fade" mask="url(#edges)"><path d="{contours(W, h)}" fill="none" stroke="{t["ink"]}" stroke-opacity=".07"/></g>'
        f'<g class="drift">{dot_paths(loose, t["ink"], 0.35)}</g>'
        f'<g class="rise" style="animation-delay:.3s">{dot_paths(dust, t["ink"], 0.45)}{dot_paths(disc, t["ink"], 0.78)}</g>'
        f"</g>",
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
    l1, d = reveal("Quiet clusters, clean data,", 0.2, 0.13)
    l2, d = reveal("useful code.", d, 0.13)
    body = [panel(W, h, t["paper"], t["edge"]),
            f'<text x="600" y="168" text-anchor="middle" class="text" font-size="68" letter-spacing="-1.5" xml:space="preserve">{l1}</text>',
            f'<text x="600" y="246" text-anchor="middle" class="text" font-size="68" letter-spacing="-1.5" xml:space="preserve">{l2}</text>']
    for i, line in enumerate(ABOUT):
        body.append(f'<text x="600" y="{330 + i * 36}" text-anchor="middle" class="sans fade" font-size="24" '
                    f'fill="{t["gray"]}" style="animation-delay:{d + 0.15 + i * 0.08:.2f}s">{escape(line)}</text>')
    return svg(W, h, "".join(body), "Quiet clusters, clean data, useful code. " + " ".join(ABOUT),
               faces=("text", "sans"), css=reveal_css(t["faint"], t["ink"]))


# ---------------------------------------------------------------- toolbox

STACK = [
    ("Languages", [("python", "Python"), ("go", "Go"), ("typescript", "TypeScript"), ("javascript", "JavaScript"), ("gnubash", "Bash"), (None, "SQL")]),
    ("Data & ML", [("pandas", "pandas"), ("numpy", "NumPy"), ("scikitlearn", "scikit-learn"), ("tensorflow", "TensorFlow"), ("keras", "Keras"), ("jupyter", "Jupyter"), ("huggingface", "Hugging Face"), ("kaggle", "Kaggle")]),
    ("Backend", [("nodedotjs", "Node.js"), ("express", "Express"), ("flask", "Flask"), ("postgresql", "PostgreSQL"), ("mysql", "MySQL"), ("apachekafka", "Kafka")]),
    ("Platform", [("kubernetes", "Kubernetes"), ("docker", "Docker"), ("helm", "Helm"), ("redhatopenshift", "OpenShift"), ("k3s", "K3s"), ("openstack", "OpenStack"), ("linux", "Linux")]),
    ("Networking", [("cilium", "Cilium"), ("istio", "Istio"), ("traefikproxy", "Traefik"), ("nginx", "NGINX"), ("haproxy", "HAProxy")]),
    ("Observability", [("prometheus", "Prometheus"), ("grafana", "Grafana"), ("opensearch", "OpenSearch"), ("elasticsearch", "Elastic"), ("fluentbit", "Fluent Bit"), ("uptimekuma", "Uptime Kuma")]),
    ("Security", [("falco", "Falco"), (None, "Wazuh"), ("sonarqubeserver", "SonarQube"), (None, "SAST & DAST"), (None, "mTLS")]),
    ("Delivery", [("gitlab", "GitLab CI"), ("githubactions", "GitHub Actions"), ("jenkins", "Jenkins"), ("ansible", "Ansible"), (None, "GitOps")]),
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
        lines = []
        for idx in wrap_balanced(widths, x_max - x_items, item_gap):
            x, line = x_items, []
            for i in idx:
                line.append((items[i][0], items[i][1], x))
                x += widths[i] + item_gap
            lines.append(line)
        block = [f'<text x="64" y="{y + 50}" class="sans" font-size="20" fill="{t["gray"]}">{escape(label)}</text>']
        for i, line in enumerate(lines):
            base = y + 50 + i * line_h
            for slug, name, ix in line:
                if slug:
                    block.append(glyph(slug, ix, base - 17, icon, t["ink"], 0.82))
                else:
                    block.append(f'<circle cx="{ix + icon / 2}" cy="{base - 6.5}" r="5" fill="none" stroke="{t["ink"]}" stroke-opacity=".6" stroke-width="1.6"/>')
                block.append(f'<text x="{ix + icon + gap:.1f}" y="{base}" class="sans" font-size="{size}" fill="{t["ink"]}">{escape(name)}</text>')
        y += 50 + (len(lines) - 1) * line_h + 32
        block.append(hairline(y, 64, W - 64, t["hair"]))
        body.append(f'<g class="fade" style="animation-delay:{0.1 + n * 0.08:.2f}s">{"".join(block)}</g>')
    h = int(y + 48)
    head = [panel(W, h, t["paper"], t["edge"]),
            f'<text x="64" y="112" class="display" font-size="60" letter-spacing="-1.2" fill="{t["ink"]}">Toolbox</text>',
            f'<text x="{W - 64}" y="112" text-anchor="end" class="sans" font-size="20" fill="{t["gray"]}">things I reach for</text>',
            hairline(164, 64, W - 64, t["hair"])]
    return svg(W, h, "".join(head + body), "Toolbox: " + "; ".join(f"{l}: {', '.join(n for _, n in i)}" for l, i in STACK),
               faces=("display", "sans"))


# ---------------------------------------------------------------- footer

STATEMENT = [["Building", "the", "kubernetes", "platforms"], ["that", "keep", "python", "code", "and"], ["pandas", "data", "moving."]]


def footer() -> str:
    n = NIGHT
    h = 500
    size, x0, chip_w, chip_h = 64, 64, 68, 46
    space = text_width(" ", "display", size)
    body = [panel(W, h, n["paper"], n["edge"])]
    delay = 0.2
    for row, tokens in enumerate(STATEMENT):
        base, x = 152 + row * 88, x0
        for token in tokens:
            if token in ICONS:
                body.append(f'<g class="fade" style="animation-delay:{delay:.2f}s">'
                            f'<rect x="{x:.1f}" y="{base - chip_h + 2}" width="{chip_w}" height="{chip_h}" rx="12" fill="{n["chip"]}"/>'
                            f'{glyph(token, x + (chip_w - 26) / 2, base - chip_h + 2 + (chip_h - 26) / 2, 26, n["ink"])}</g>')
                x += chip_w + space
            else:
                body.append(f'<text x="{x:.1f}" y="{base}" class="display w" font-size="{size}" letter-spacing="-1.5" '
                            f'style="animation-delay:{delay:.2f}s">{escape(token)}</text>')
                x += text_width(token, "display", size, -1.5) + space
            delay += 0.09
    links = ["LinkedIn", "Kaggle", "Discord", "Medium"]
    body.append(f'<text x="980" y="104" class="sans" font-size="19" fill="{n["gray"]}">Elsewhere</text>')
    for i, link in enumerate(links):
        body.append(f'<text x="980" y="{144 + i * 36}" class="sans" font-size="22" fill="{n["ink"]}">{link}</text>')
    body.append(hairline(412, 64, W - 64, n["hair"]))
    body.append(f'<text x="64" y="458" class="sans" font-size="19" fill="{n["gray"]}">&#169; 2026 Can &#350;entay</text>')
    body.append(f'<text x="{W - 64}" y="458" text-anchor="end" class="sans" font-size="19" fill="{n["gray"]}">github.com/cansentay</text>')
    return svg(W, h, "".join(body), "Building the platforms that keep code and data moving.",
               faces=("display", "sans"), css=reveal_css("#3B3833", n["ink"]))


# ---------------------------------------------------------------- buttons

BUTTONS = [("linkedin", "Get in touch", True), ("kaggle", "Kaggle", False), ("discord", "Discord", False), ("medium", "Medium", False)]


def button(label: str, filled: bool, theme: str) -> str:
    t = THEMES[theme]
    size, h, pad = 19, 54, 26
    tw = text_width(label, "sansm", size)
    w = round(pad * 2 + tw + (0 if filled else 22))
    bg, fg = (t["button"], t["button_text"]) if filled else (t["outline"], t["ink"])
    edge = f'stroke="{t["outline_edge"]}"' if not filled else ""
    body = [f'<rect x=".5" y=".5" width="{w - 1}" height="{h - 1}" rx="11" fill="{bg}" {edge}/>',
            f'<text x="{pad}" y="34" class="sansm" font-size="{size}" fill="{fg}">{escape(label)}</text>']
    if not filled:
        body.append(arrow(pad + tw + 11, 22.5, fg))
    return svg(w, h, "".join(body), label, faces=("sansm",))


def main() -> None:
    ASSETS.mkdir(exist_ok=True)
    for old in ASSETS.glob("*.svg"):
        if not old.name.startswith("oss-"):
            old.unlink()
    for theme in THEMES:
        (ASSETS / f"hero-{theme}.svg").write_text(hero(theme))
        (ASSETS / f"about-{theme}.svg").write_text(about(theme))
        (ASSETS / f"toolbox-{theme}.svg").write_text(toolbox(theme))
        for slug, label, filled in BUTTONS:
            (ASSETS / f"btn-{slug}-{theme}.svg").write_text(button(label, filled, theme))
    (ASSETS / "footer.svg").write_text(footer())
    for f in sorted(ASSETS.glob("*.svg")):
        print(f"{f.stat().st_size / 1024:7.1f} KB  {f.name}")


if __name__ == "__main__":
    main()
