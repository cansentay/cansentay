"""Render the open source card from the GitHub API, for both themes.

Lists pull requests by USER to repositories they don't own: merged ones first,
then open ones. Closed, unmerged pull requests are left out.

Usage: GITHUB_TOKEN=... python3 scripts/oss.py
"""

import base64
import json
import os
import re
import urllib.parse
import urllib.request
from html import escape
from pathlib import Path

from build import ASSETS, THEMES, delay, section_title, svg

USER = "cansentay"
TOKEN = os.environ.get("GITHUB_TOKEN") or os.environ.get("GH_TOKEN")

STATUS = {
    "dark": {"merged": "#A371F7", "open": "#3FB950"},
    "light": {"merged": "#8250DF", "open": "#1A7F37"},
}


def api(url: str) -> dict:
    req = urllib.request.Request(url, headers={"Accept": "application/vnd.github+json", "User-Agent": "profile-readme"})
    if TOKEN:
        req.add_header("Authorization", f"Bearer {TOKEN}")
    with urllib.request.urlopen(req, timeout=30) as r:
        return json.load(r)


def avatar(owner: str) -> str:
    url = api(f"https://api.github.com/users/{owner}")["avatar_url"]
    url += ("&" if "?" in url else "?") + "s=80"
    req = urllib.request.Request(url, headers={"User-Agent": "profile-readme"})
    with urllib.request.urlopen(req, timeout=30) as r:
        data = r.read()
    mime = "image/png" if data[:4] == b"\x89PNG" else "image/jpeg"
    return f"data:{mime};base64,{base64.b64encode(data).decode()}"


def pull_requests() -> list[dict]:
    q = urllib.parse.quote(f"is:pr author:{USER} -user:{USER}")
    items = api(f"https://api.github.com/search/issues?q={q}&sort=created&order=desc&per_page=100")["items"]
    prs = []
    for it in items:
        merged = (it.get("pull_request") or {}).get("merged_at")
        if it["state"] == "closed" and not merged:
            continue
        repo = it["repository_url"].split("/repos/", 1)[1]
        prs.append({"repo": repo, "number": it["number"], "title": it["title"],
                    "status": "merged" if merged else "open", "date": merged or it["created_at"]})
    merged = sorted((p for p in prs if p["status"] == "merged"), key=lambda p: p["date"], reverse=True)
    opened = sorted((p for p in prs if p["status"] == "open"), key=lambda p: p["date"], reverse=True)
    return merged + opened


PREFIX = re.compile(r"^(?:\[[^\]]+\]\s*|[A-Za-z][\w-]*(?:\([^)]*\))?!?:\s+)")


def clean_title(title: str) -> str:
    """Drop conventional-commit style prefixes and trailing issue refs, which read as noise here."""
    title = PREFIX.sub("", title.strip(), count=1)
    title = re.sub(r"\s*\((?:GH)?#\d+\)\s*$", "", title)
    return title[:1].upper() + title[1:]


def title_spans(title: str, limit: int, code_color: str) -> str:
    """Render `code` parts in monospace, clipping the visible text to `limit` characters."""
    out, used = [], 0
    for n, part in enumerate(title.split("`")):
        if used >= limit or not part:
            continue
        if used + len(part) > limit:
            part = part[: max(limit - used - 1, 0)].rstrip() + "…"
        used += len(part)
        if n % 2:
            out.append(f'<tspan class="mono" font-size="13.5" fill="{code_color}">{escape(part)}</tspan>')
        else:
            out.append(f"<tspan>{escape(part)}</tspan>")
    return "".join(out)


def card(theme: str, prs: list[dict], avatars: dict[str, str]) -> str:
    t, s = THEMES[theme], STATUS[theme]
    top, row_h = 92, 74
    h = top + max(len(prs), 1) * row_h + 8
    repos = {p["repo"] for p in prs}
    merged = sum(p["status"] == "merged" for p in prs)
    summary = f"{len(prs)} pull requests · {len(repos)} projects" + (f" · {merged} merged" if merged else "")

    parts = [section_title(t, "— OPEN SOURCE", "Recent pull requests", t["oss"]),
             f'<text x="1192" y="58" text-anchor="end" class="mono" font-size="14" fill="{t["subtle"]}">{escape(summary)}</text>',
             f'<rect x=".5" y="{top + .5}" width="1199" height="{h - top - 9}" rx="20" fill="{t["surface"]}" stroke="{t["border"]}"/>']
    for i, pr in enumerate(prs):
        y = top + i * row_h
        owner = pr["repo"].split("/")[0]
        color = s[pr["status"]]
        label = "Merged" if pr["status"] == "merged" else "Open"
        pill_w = 84
        g = [f'<defs><clipPath id="av{i}"><circle cx="52" cy="{y + 37}" r="20"/></clipPath></defs>',
             f'<circle cx="52" cy="{y + 37}" r="21" fill="{t["tile"]}" stroke="{t["border"]}"/>',
             f'<image href="{avatars[owner]}" x="32" y="{y + 17}" width="40" height="40" clip-path="url(#av{i})"/>',
             f'<text x="90" y="{y + 32}" class="sans" font-size="16.5" font-weight="650" fill="{t["text"]}">{escape(pr["repo"])}</text>',
             f'<text x="90" y="{y + 56}" class="sans" font-size="14.5" fill="{t["muted"]}" xml:space="preserve">{title_spans(clean_title(pr["title"]), 100, t["text"])}</text>',
             f'<text x="{1200 - 32 - pill_w - 16}" y="{y + 42}" text-anchor="end" class="mono" font-size="14" fill="{t["subtle"]}">#{pr["number"]}</text>',
             f'<rect x="{1200 - 32 - pill_w}" y="{y + 23}" width="{pill_w}" height="28" rx="14" fill="{color}" fill-opacity=".14" stroke="{color}" stroke-opacity=".6"/>',
             f'<circle cx="{1200 - 32 - pill_w + 18}" cy="{y + 37}" r="4" fill="{color}"/>',
             f'<text x="{1200 - 32 - pill_w + 30}" y="{y + 42}" class="sans" font-size="13.5" font-weight="600" fill="{color}">{label}</text>']
        if i:
            g.insert(0, f'<line x1="24" y1="{y}" x2="1176" y2="{y}" stroke="{t["border"]}"/>')
        parts.append(f'<g class="up" {delay(0.05 + i * 0.06)}>{"".join(g)}</g>')
    if not prs:
        parts.append(f'<text x="600" y="{top + 44}" text-anchor="middle" class="sans" font-size="15" fill="{t["muted"]}">Nothing here yet.</text>')
    return svg(1200, h, "".join(parts), f"Open source: {summary}.")


def main() -> None:
    prs = pull_requests()
    avatars = {owner: avatar(owner) for owner in {p["repo"].split("/")[0] for p in prs}}
    for theme in THEMES:
        (ASSETS / f"oss-{theme}.svg").write_text(card(theme, prs, avatars))
    print(f"rendered {len(prs)} pull requests")


if __name__ == "__main__":
    main()
