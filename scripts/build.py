"""Render the static profile images (header, roles, stack, buttons, footer) for both themes.

Usage: python3 scripts/build.py
"""

import json
from html import escape
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
ASSETS = ROOT / "assets"
ICONS = json.loads((ROOT / "scripts" / "icons.json").read_text())["icons"]

SANS = "'Segoe UI', -apple-system, BlinkMacSystemFont, 'Helvetica Neue', Helvetica, Arial, sans-serif"
MONO = "ui-monospace, 'SF Mono', SFMono-Regular, Menlo, Consolas, 'Liberation Mono', monospace"

THEMES = {
    "dark": {
        "bg0": "#0B1020", "bg1": "#111A2E", "surface": "#0F172A", "tile": "#131C31",
        "border": "#1E293B", "text": "#F1F5F9", "muted": "#94A3B8", "subtle": "#64748B",
        "grid": "#FFFFFF", "glow": 0.32,
        "software": "#22D3EE", "data": "#A78BFA", "devsecops": "#34D399", "oss": "#FBBF24",
    },
    "light": {
        "bg0": "#FFFFFF", "bg1": "#F1F5FF", "surface": "#FFFFFF", "tile": "#F1F5F9",
        "border": "#E2E8F0", "text": "#0F172A", "muted": "#475569", "subtle": "#64748B",
        "grid": "#0F172A", "glow": 0.16,
        "software": "#0891B2", "data": "#7C3AED", "devsecops": "#059669", "oss": "#D97706",
    },
}

# The terminal window stays dark in both themes.
TERM = {"bg": "#0A0F1C", "bar": "#0E1526", "border": "#1F2A44", "text": "#E2E8F0", "muted": "#94A3B8",
        "subtle": "#5B6B85", "software": "#22D3EE", "data": "#A78BFA", "devsecops": "#34D399", "oss": "#FBBF24"}

BASE_CSS = f"""
.sans{{font-family:{SANS}}}
.mono{{font-family:{MONO}}}
.up{{opacity:0;animation:up .7s cubic-bezier(.2,.7,.2,1) forwards}}
@keyframes up{{from{{opacity:0;transform:translateY(8px)}}to{{opacity:1;transform:none}}}}
.float{{animation:float 7s ease-in-out infinite}}
@keyframes float{{0%,100%{{transform:translate(0,0)}}50%{{transform:translate(18px,-12px)}}}}
.blink{{animation:blink 1.1s steps(1) infinite}}
@keyframes blink{{50%{{opacity:0}}}}
@media (prefers-reduced-motion:reduce){{*{{animation:none!important}}.up{{opacity:1}}}}
"""


def luminance(hex_color: str) -> float:
    r, g, b = (int(hex_color.lstrip("#")[i:i + 2], 16) / 255 for i in (0, 2, 4))
    lin = [c / 12.92 if c <= 0.03928 else ((c + 0.055) / 1.055) ** 2.4 for c in (r, g, b)]
    return 0.2126 * lin[0] + 0.7152 * lin[1] + 0.0722 * lin[2]


def mix(hex_color: str, other: str, amount: float) -> str:
    a = [int(hex_color.lstrip("#")[i:i + 2], 16) for i in (0, 2, 4)]
    b = [int(other.lstrip("#")[i:i + 2], 16) for i in (0, 2, 4)]
    return "#" + "".join(f"{round(x + (y - x) * amount):02X}" for x, y in zip(a, b))


def brand(slug: str, theme: str) -> str:
    """Brand color of an icon, adjusted so it stays readable on the theme's tiles."""
    color = "#" + ICONS[slug]["hex"]
    lum = luminance(color)
    if theme == "dark":
        if lum < 0.03:
            return "#E2E8F0"
        if lum < 0.15:
            return mix(color, "#FFFFFF", 0.45)
    else:
        if lum > 0.85:
            return "#334155"
        if lum > 0.5:
            return mix(color, "#000000", 0.3)
    return color


def icon(slug: str, x: float, y: float, size: float, fill: str) -> str:
    scale = size / 24
    return f'<path transform="translate({x} {y}) scale({scale})" fill="{fill}" d="{ICONS[slug]["path"]}"/>'


def monogram(label: str, x: float, y: float, size: float, color: str) -> str:
    """Stand-in for tools without a simple-icons glyph."""
    fs = size * (0.5 if len(label) <= 2 else 0.36)
    return (f'<rect x="{x}" y="{y}" width="{size}" height="{size}" rx="{size * 0.24}" fill="none" '
            f'stroke="{color}" stroke-width="1.6"/>'
            f'<text x="{x + size / 2}" y="{y + size / 2 + fs * 0.36}" text-anchor="middle" class="mono" '
            f'font-size="{fs}" font-weight="700" fill="{color}">{escape(label)}</text>')


def svg(width: int, height: int, body: str, label: str, css: str = "") -> str:
    return (f'<svg xmlns="http://www.w3.org/2000/svg" width="{width}" height="{height}" '
            f'viewBox="0 0 {width} {height}" role="img" aria-label="{escape(label)}">'
            f"<title>{escape(label)}</title><style>{BASE_CSS}{css}</style>{body}</svg>\n")


def delay(seconds: float) -> str:
    return f'style="animation-delay:{seconds:.2f}s"'


def section_title(t: dict, kicker: str, title: str, accent: str) -> str:
    return (f'<text x="8" y="22" class="mono" font-size="13" letter-spacing="4" fill="{accent}">{escape(kicker)}</text>'
            f'<text x="6" y="58" class="sans" font-size="30" font-weight="700" fill="{t["text"]}">{escape(title)}</text>')


# ---------------------------------------------------------------- header

def header(theme: str) -> str:
    t = THEMES[theme]
    w, h = 1200, 420

    defs = f"""<defs>
<linearGradient id="bg" x1="0" y1="0" x2="1" y2="1"><stop offset="0" stop-color="{t['bg0']}"/><stop offset="1" stop-color="{t['bg1']}"/></linearGradient>
<radialGradient id="g1"><stop offset="0" stop-color="{t['software']}" stop-opacity="{t['glow']}"/><stop offset="1" stop-color="{t['software']}" stop-opacity="0"/></radialGradient>
<radialGradient id="g2"><stop offset="0" stop-color="{t['data']}" stop-opacity="{t['glow']}"/><stop offset="1" stop-color="{t['data']}" stop-opacity="0"/></radialGradient>
<radialGradient id="g3"><stop offset="0" stop-color="{t['devsecops']}" stop-opacity="{t['glow'] * 0.8}"/><stop offset="1" stop-color="{t['devsecops']}" stop-opacity="0"/></radialGradient>
<linearGradient id="name" x1="0" y1="0" x2="1" y2="0"><stop offset="0" stop-color="{t['software']}"/><stop offset=".5" stop-color="{t['data']}"/><stop offset="1" stop-color="{t['devsecops']}"/></linearGradient>
<pattern id="grid" width="44" height="44" patternUnits="userSpaceOnUse"><path d="M44 0H0V44" fill="none" stroke="{t['grid']}" stroke-opacity=".07"/></pattern>
<radialGradient id="fade" cx=".35" cy=".45" r=".75"><stop offset="0" stop-color="#fff"/><stop offset="1" stop-color="#fff" stop-opacity="0"/></radialGradient>
<mask id="gridmask"><rect width="{w}" height="{h}" fill="url(#fade)"/></mask>
<clipPath id="frame"><rect width="{w}" height="{h}" rx="28"/></clipPath>
<filter id="shadow" x="-20%" y="-20%" width="140%" height="150%"><feDropShadow dx="0" dy="18" stdDeviation="22" flood-color="#020617" flood-opacity="{0.55 if theme == 'dark' else 0.22}"/></filter>
</defs>"""

    background = f"""<g clip-path="url(#frame)">
<rect width="{w}" height="{h}" fill="url(#bg)"/>
<g class="float"><circle cx="160" cy="40" r="330" fill="url(#g1)"/></g>
<g class="float" style="animation-delay:-3s;animation-duration:9s"><circle cx="1080" cy="400" r="360" fill="url(#g2)"/></g>
<g class="float" style="animation-delay:-5s;animation-duration:11s"><circle cx="620" cy="470" r="260" fill="url(#g3)"/></g>
<rect width="{w}" height="{h}" fill="url(#grid)" mask="url(#gridmask)"/>
</g>
<rect x=".5" y=".5" width="{w - 1}" height="{h - 1}" rx="27.5" fill="none" stroke="{t['grid']}" stroke-opacity=".10"/>"""

    left = [
        f'<g class="up" {delay(0.05)}><text x="74" y="130" class="mono" font-size="15" letter-spacing="3" fill="{t["subtle"]}">hey, i&#8217;m</text></g>',
        f'<g class="up" {delay(0.15)}><text x="68" y="212" class="sans" font-size="80" font-weight="800" letter-spacing="-1.5" fill="url(#name)">Can &#350;entay</text></g>',
        f'<g class="up" {delay(0.35)}><rect x="74" y="246" width="3" height="62" rx="1.5" fill="url(#name)"/>'
        f'<text class="sans" font-size="21" font-style="italic" fill="{t["muted"]}">'
        f'<tspan x="94" y="270">&#8220;The world stands aside to let anyone pass</tspan>'
        f'<tspan x="94" y="300">who knows where he is going.&#8221;</tspan></text></g>',
        f'<g class="up" {delay(0.55)}><text x="94" y="338" class="mono" font-size="13" letter-spacing="1" fill="{t["subtle"]}">&#8212; David Starr Jordan</text></g>',
    ]

    # Terminal window
    tx, ty, tw, th = 712, 54, 432, 312
    lines = [
        [("❯ ", TERM["devsecops"]), ("whoami", TERM["text"])],
        [("can-sentay", TERM["muted"])],
        [("❯ ", TERM["devsecops"]), ("kubectl get pods -n can", TERM["text"])],
        [("NAME                READY   STATUS", TERM["subtle"])],
        [("software-7f9c", TERM["software"]), ("       1/1     ", TERM["muted"]), ("Running", TERM["devsecops"])],
        [("data-science-5b2d", TERM["data"]), ("   1/1     ", TERM["muted"]), ("Running", TERM["devsecops"])],
        [("devsecops-9e1a", TERM["devsecops"]), ("      1/1     ", TERM["muted"]), ("Running", TERM["devsecops"])],
        [("❯ ", TERM["devsecops"]), ("uptime", TERM["text"])],
        [("up 2y+, load average: ", TERM["muted"]), ("coffee, coffee, coffee", TERM["oss"])],
    ]
    term = [f'<g filter="url(#shadow)"><rect x="{tx}" y="{ty}" width="{tw}" height="{th}" rx="16" fill="{TERM["bg"]}" stroke="{TERM["border"]}"/></g>',
            f'<path d="M{tx} {ty + 16}a16 16 0 0 1 16-16h{tw - 32}a16 16 0 0 1 16 16v20h-{tw}z" fill="{TERM["bar"]}"/>',
            f'<line x1="{tx}" y1="{ty + 36}" x2="{tx + tw}" y2="{ty + 36}" stroke="{TERM["border"]}"/>']
    for i, color in enumerate(("#FF5F57", "#FEBC2E", "#28C840")):
        term.append(f'<circle cx="{tx + 22 + i * 20}" cy="{ty + 18}" r="6" fill="{color}"/>')
    term.append(f'<text x="{tx + tw / 2}" y="{ty + 23}" text-anchor="middle" class="mono" font-size="12" fill="{TERM["subtle"]}">can@platform: ~</text>')
    for i, parts in enumerate(lines):
        spans = "".join(f'<tspan fill="{c}">{escape(s)}</tspan>' for s, c in parts)
        term.append(f'<g class="up" {delay(0.6 + i * 0.28)}><text x="{tx + 22}" y="{ty + 66 + i * 25}" class="mono" '
                    f'font-size="14" xml:space="preserve" style="white-space:pre">{spans}</text></g>')
    cy = ty + 66 + len(lines) * 25
    term.append(f'<g class="up" {delay(0.6 + len(lines) * 0.28)}><text x="{tx + 22}" y="{cy}" class="mono" font-size="14" '
                f'fill="{TERM["devsecops"]}">❯ </text><rect class="blink" x="{tx + 40}" y="{cy - 13}" width="8" height="17" fill="{TERM["text"]}"/></g>')

    body = defs + background + "".join(left) + "".join(term)
    return svg(w, h, body, "Can Şentay. “The world stands aside to let anyone pass who knows where he is going.”")


# ---------------------------------------------------------------- roles

ROLES = [
    ("01", "software", "Software", ["python", "go", "typescript", "nodedotjs"],
     ["Services, CLIs and little tools that", "make life easier, mostly in Python,", "Go and TypeScript."],
     "python · go · typescript · node.js"),
    ("02", "data", "Data Science", ["pandas", "scikitlearn", "tensorflow", "jupyter"],
     ["Poking at data until it talks: SQL,", "notebooks, pandas and the occasional", "model on Kaggle."],
     "pandas · numpy · keras · kaggle"),
    ("03", "devsecops", "DevSecOps", ["kubernetes", "cilium", "prometheus", "apachekafka"],
     ["Keeping Kubernetes clusters secure,", "observable and boring, which is the", "best kind of cluster."],
     "falco · istio · helm · gitlab ci"),
]


def roles(theme: str) -> str:
    t = THEMES[theme]
    w, h = 1200, 420
    cw, ch, top = 376, 318, 92
    parts = [section_title(t, "— WHAT I'M INTO", "Things I enjoy building", t["software"])]
    for i, (num, key, title, slugs, desc, tags) in enumerate(ROLES):
        x = i * (cw + 36)
        c = t[key]
        g = [f'<defs><clipPath id="c{i}"><rect x="{x}" y="{top}" width="{cw}" height="{ch}" rx="20"/></clipPath>'
             f'<linearGradient id="a{i}" x1="0" x2="1"><stop offset="0" stop-color="{c}"/><stop offset="1" stop-color="{c}" stop-opacity=".15"/></linearGradient></defs>',
             f'<rect x="{x + .5}" y="{top + .5}" width="{cw - 1}" height="{ch - 1}" rx="20" fill="{t["surface"]}" stroke="{t["border"]}"/>',
             f'<rect x="{x}" y="{top}" width="{cw}" height="4" fill="url(#a{i})" clip-path="url(#c{i})"/>',
             f'<text x="{x + 28}" y="{top + 42}" class="mono" font-size="13" letter-spacing="3" fill="{c}">{num} / {escape(title.split()[0].upper())}</text>']
        for j, slug in enumerate(slugs):
            ix = x + 28 + j * 60
            g.append(f'<rect x="{ix}" y="{top + 64}" width="48" height="48" rx="13" fill="{t["tile"]}" stroke="{t["border"]}"/>')
            g.append(icon(slug, ix + 12, top + 76, 24, brand(slug, theme)))
        g.append(f'<text x="{x + 28}" y="{top + 160}" class="sans" font-size="25" font-weight="700" fill="{t["text"]}">{escape(title)}</text>')
        for k, line in enumerate(desc):
            g.append(f'<text x="{x + 28}" y="{top + 194 + k * 24}" class="sans" font-size="16" fill="{t["muted"]}">{escape(line)}</text>')
        g.append(f'<line x1="{x + 28}" y1="{top + 270}" x2="{x + cw - 28}" y2="{top + 270}" stroke="{t["border"]}"/>')
        g.append(f'<text x="{x + 28}" y="{top + 296}" class="mono" font-size="13" fill="{c}">{escape(tags)}</text>')
        parts.append(f'<g class="up" {delay(0.1 + i * 0.15)}>{"".join(g)}</g>')
    return svg(w, h, "".join(parts), "What I do: software engineering, data science and DevSecOps.")


# ---------------------------------------------------------------- stack

STACK = [
    ("Languages", "software", [("python", "Python"), ("go", "Go"), ("typescript", "TypeScript"), ("javascript", "JavaScript"), ("gnubash", "Bash"), ("SQL", "SQL")]),
    ("Data & ML", "data", [("pandas", "pandas"), ("numpy", "NumPy"), ("scikitlearn", "scikit-learn"), ("tensorflow", "TensorFlow"), ("keras", "Keras"), ("jupyter", "Jupyter"), ("huggingface", "Hugging Face"), ("kaggle", "Kaggle")]),
    ("Backend & data", "software", [("nodedotjs", "Node.js"), ("express", "Express"), ("flask", "Flask"), ("postgresql", "PostgreSQL"), ("mysql", "MySQL"), ("apachekafka", "Kafka")]),
    ("Platform", "devsecops", [("kubernetes", "Kubernetes"), ("docker", "Docker"), ("helm", "Helm"), ("redhatopenshift", "OpenShift"), ("k3s", "K3s"), ("openstack", "OpenStack"), ("linux", "Linux"), ("KZ", "Kustomize")]),
    ("Networking", "devsecops", [("cilium", "Cilium"), ("istio", "Istio"), ("traefikproxy", "Traefik"), ("nginx", "NGINX"), ("haproxy", "HAProxy")]),
    ("Observability", "data", [("prometheus", "Prometheus"), ("grafana", "Grafana"), ("opensearch", "OpenSearch"), ("elasticsearch", "Elastic"), ("kibana", "Kibana"), ("logstash", "Logstash"), ("fluentbit", "Fluent Bit"), ("uptimekuma", "Uptime Kuma")]),
    ("Security", "oss", [("falco", "Falco"), ("WZ", "Wazuh"), ("sonarqubeserver", "SonarQube"), ("SAST", "SAST/DAST"), ("CA", "EJBCA · mTLS")]),
    ("CI/CD & automation", "software", [("gitlab", "GitLab CI"), ("githubactions", "GH Actions"), ("jenkins", "Jenkins"), ("ansible", "Ansible"), ("OPS", "GitOps")]),
    ("Collaboration", "oss", [("git", "Git"), ("github", "GitHub"), ("jira", "Jira"), ("confluence", "Confluence")]),
]


def stack(theme: str) -> str:
    t = THEMES[theme]
    cols, cw, gap, top = 3, 376, 36, 92
    tile, cell, per_row = 52, 82, 4
    row_heights = []
    for r in range(0, len(STACK), cols):
        rows = max((len(items) + per_row - 1) // per_row for _, _, items in STACK[r:r + cols])
        row_heights.append(66 + rows * 92 + 6)
    h = top + sum(row_heights) + gap * (len(row_heights) - 1) + 4
    parts = [section_title(t, "— TOOLBOX", "Stuff I use", t["devsecops"])]
    y = top
    for r, rh in enumerate(row_heights):
        for cidx, (name, key, items) in enumerate(STACK[r * cols:(r + 1) * cols]):
            x = cidx * (cw + gap)
            c = t[key]
            g = [f'<rect x="{x + .5}" y="{y + .5}" width="{cw - 1}" height="{rh - 1}" rx="20" fill="{t["surface"]}" stroke="{t["border"]}"/>',
                 f'<circle cx="{x + 30}" cy="{y + 33}" r="4.5" fill="{c}"/>',
                 f'<text x="{x + 44}" y="{y + 38}" class="sans" font-size="16" font-weight="700" fill="{t["text"]}">{escape(name)}</text>']
            for n, (slug, label) in enumerate(items):
                col, row = n % per_row, n // per_row
                ix = x + 26 + col * cell + (cell - tile) / 2 - 8
                iy = y + 58 + row * 92
                g.append(f'<rect x="{ix}" y="{iy}" width="{tile}" height="{tile}" rx="14" fill="{t["tile"]}" stroke="{t["border"]}"/>')
                if slug in ICONS:
                    g.append(icon(slug, ix + 13, iy + 13, 26, brand(slug, theme)))
                else:
                    g.append(monogram(slug, ix + 11, iy + 11, 30, c))
                g.append(f'<text x="{ix + tile / 2}" y="{iy + tile + 20}" text-anchor="middle" class="sans" font-size="12.5" fill="{t["muted"]}">{escape(label)}</text>')
            parts.append(f'<g class="up" {delay(0.05 + (r * cols + cidx) * 0.07)}>{"".join(g)}</g>')
        y += rh + gap
    return svg(1200, int(h), "".join(parts), "Tech stack: languages, data and ML, backend, platform, networking, observability, security, CI/CD.")


# ---------------------------------------------------------------- buttons

BUTTONS = [("linkedin", "LinkedIn", "#0A66C2"), ("kaggle", "Kaggle", None), ("discord", "Discord", None), ("medium", "Medium", None)]


def button(slug: str, label: str, color: str | None, theme: str) -> str:
    t = THEMES[theme]
    w, h = 196, 52
    body = [f'<rect x=".5" y=".5" width="{w - 1}" height="{h - 1}" rx="14" fill="{t["surface"]}" stroke="{t["border"]}"/>']
    if slug in ICONS:
        body.append(icon(slug, 20, 15, 22, brand(slug, theme)))
    else:  # LinkedIn has no simple-icons glyph
        body.append(f'<rect x="20" y="15" width="22" height="22" rx="5" fill="{color}"/>'
                    f'<text x="31" y="31" text-anchor="middle" class="sans" font-size="13" font-weight="800" fill="#fff">in</text>')
    body.append(f'<text x="56" y="32" class="sans" font-size="16" font-weight="600" fill="{t["text"]}">{label}</text>')
    body.append(f'<path d="M{w - 32} {h / 2 + 5}l9-9m-6 0h6v6" fill="none" stroke="{t["subtle"]}" stroke-width="1.8" stroke-linecap="round" stroke-linejoin="round"/>')
    return svg(w, h, "".join(body), label)


# ---------------------------------------------------------------- footer

def footer(theme: str) -> str:
    t = THEMES[theme]
    w, h = 1200, 120
    css = ".shine{animation:shine 6s linear infinite}@keyframes shine{from{transform:translateX(-400px)}to{transform:translateX(1200px)}}"
    body = f"""<defs><linearGradient id="line" x1="0" x2="1"><stop offset="0" stop-color="{t['software']}" stop-opacity="0"/><stop offset=".2" stop-color="{t['software']}"/><stop offset=".5" stop-color="{t['data']}"/><stop offset=".8" stop-color="{t['devsecops']}"/><stop offset="1" stop-color="{t['devsecops']}" stop-opacity="0"/></linearGradient>
<linearGradient id="spark" x1="0" x2="1"><stop offset="0" stop-color="#fff" stop-opacity="0"/><stop offset=".5" stop-color="#fff" stop-opacity=".9"/><stop offset="1" stop-color="#fff" stop-opacity="0"/></linearGradient>
<clipPath id="lc"><rect x="0" y="30" width="{w}" height="2"/></clipPath></defs>
<rect x="0" y="30" width="{w}" height="2" fill="url(#line)"/>
<g clip-path="url(#lc)"><rect class="shine" x="0" y="30" width="260" height="2" fill="url(#spark)"/></g>
<text x="{w / 2}" y="78" text-anchor="middle" class="sans" font-size="19" fill="{t['muted']}">thanks for stopping by</text>
<text x="{w / 2}" y="104" text-anchor="middle" class="mono" font-size="13" letter-spacing="2" fill="{t['subtle']}">github.com/cansentay</text>"""
    return svg(w, h, body, "Thanks for stopping by.", css)


def main() -> None:
    ASSETS.mkdir(exist_ok=True)
    for theme in THEMES:
        (ASSETS / f"header-{theme}.svg").write_text(header(theme))
        (ASSETS / f"roles-{theme}.svg").write_text(roles(theme))
        (ASSETS / f"stack-{theme}.svg").write_text(stack(theme))
        (ASSETS / f"footer-{theme}.svg").write_text(footer(theme))
        for slug, label, color in BUTTONS:
            (ASSETS / f"btn-{slug}-{theme}.svg").write_text(button(slug, label, color, theme))
    print("wrote", len(list(ASSETS.glob("*.svg"))), "files to", ASSETS.relative_to(ROOT))


if __name__ == "__main__":
    main()
