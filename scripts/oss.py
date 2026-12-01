"""Render the open source card from the GitHub API, for both themes.

Lists pull requests by USER to repositories they don't own: merged ones first,
then shipped ones, then open ones. A pull request is shipped when it was closed
unmerged by a commit (or a merged pull request) that credits USER as an author
or co-author, as maintainers do when they land outside work in their own pull
request. Other closed, unmerged pull requests are left out.

Usage: GITHUB_TOKEN=... python3 scripts/oss.py
"""

import base64
import json
import os
import random
import re
import urllib.parse
import urllib.request
from html import escape

from build import text_width
from common import AMBIENT_CSS, ASSETS, THEMES, cloud, dot_paths, frame_clip, panel, svg, veil

USER = "cansentay"
TOKEN = os.environ.get("GITHUB_TOKEN") or os.environ.get("GH_TOKEN")
W = 1200
# Widths of the status labels at 19px in the medium sans, measured with build.text_width.
LABEL_WIDTH = {"Open": 49.0, "Merged": 70.7, "Shipped": 75.1}
LABEL = {"merged": "Merged", "shipped": "Shipped", "open": "Open"}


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


CLOSER = """query($owner: String!, $name: String!, $number: Int!) {
  repository(owner: $owner, name: $name) { pullRequest(number: $number) {
    timelineItems(itemTypes: [CLOSED_EVENT], last: 1) { nodes { ... on ClosedEvent { createdAt closer {
      ... on Commit { authors(first: 20) { nodes { user { login } } } }
      ... on PullRequest { merged mergeCommit { authors(first: 20) { nodes { user { login } } } } }
    } } } }
  } }
}"""


# Closed pull requests a maintainer landed as their own pull request, crediting USER in its description
# rather than in a commit: (repo, number) -> the maintainer's pull request. Shipped once that one merges.
CREDITED = {("huggingface/huggingface_hub", 5471): 5505}


def shipped_at(repo: str, number: int) -> str | None:
    """When a closed, unmerged pull request was closed by a commit or merged pull request crediting USER."""
    if (repo, number) in CREDITED:
        return api(f"https://api.github.com/repos/{repo}/pulls/{CREDITED[repo, number]}").get("merged_at")
    if not TOKEN:  # the GraphQL API needs a token
        return None
    owner, name = repo.split("/", 1)
    query = json.dumps({"query": CLOSER, "variables": {"owner": owner, "name": name, "number": number}}).encode()
    req = urllib.request.Request("https://api.github.com/graphql", data=query, headers={
        "Authorization": f"Bearer {TOKEN}", "Content-Type": "application/json", "User-Agent": "profile-readme"})
    with urllib.request.urlopen(req, timeout=30) as r:
        pr = ((json.load(r).get("data") or {}).get("repository") or {}).get("pullRequest") or {}
    events = [e for e in pr.get("timelineItems", {}).get("nodes", []) if e]
    if not events:
        return None
    closer = events[-1].get("closer") or {}
    commit = closer if "authors" in closer else (closer.get("mergeCommit") or {}) if closer.get("merged") else {}
    logins = {((a or {}).get("user") or {}).get("login") for a in (commit.get("authors") or {}).get("nodes", [])}
    return events[-1]["createdAt"] if USER in logins else None


def pull_requests() -> list[dict]:
    q = urllib.parse.quote(f"is:pr author:{USER} -user:{USER}")
    items = []
    for page in range(1, 11):  # the search API stops at 1000 results
        batch = api(f"https://api.github.com/search/issues?q={q}&sort=created&order=desc&per_page=100&page={page}")["items"]
        items += batch
        if len(batch) < 100:
            break
    prs = []
    for it in items:
        repo = it["repository_url"].split("/repos/", 1)[1]
        merged = (it.get("pull_request") or {}).get("merged_at")
        if merged:
            status, date = "merged", merged
        elif it["state"] == "open":
            status, date = "open", it["created_at"]
        elif shipped := shipped_at(repo, it["number"]):
            status, date = "shipped", shipped
        else:
            continue
        prs.append({"repo": repo, "number": it["number"], "title": it["title"], "status": status, "date": date})
    return [p for status in LABEL for p in sorted((p for p in prs if p["status"] == status),
                                                    key=lambda p: p["date"], reverse=True)]


PREFIX = re.compile(r"^(?:\[[^\]]+\]\s*|[A-Za-z][\w-]*(?:\([^)]*\))?!?:\s+)")


def clean_title(title: str) -> str:
    """Drop conventional-commit style prefixes and trailing issue refs, which read as noise here."""
    title = PREFIX.sub("", title.strip(), count=1)
    title = re.sub(r"\s*\((?:GH)?#\d+\)\s*$", "", title)
    return title[:1].upper() + title[1:]


def title_spans(title: str, limit: int, code_color: str) -> str:
    """Set `code` parts in medium weight, clipping the visible text to `limit` characters."""
    out, used = [], 0
    for n, part in enumerate(title.split("`")):
        if used >= limit or not part:
            continue
        if used + len(part) > limit:
            part = part[: max(limit - used - 1, 0)].rstrip() + "…"
        used += len(part)
        if n % 2:
            out.append(f'<tspan class="sansm" fill="{code_color}">{escape(part)}</tspan>')
        else:
            out.append(f"<tspan>{escape(part)}</tspan>")
    return "".join(out)


# The card lists the first SHOWN pull requests and sums up the rest in a last row; the whole card links to the
# full list on GitHub.
SHOWN = 15


def arrow(x: float, y: float, color: str) -> str:
    return (f'<path d="M{x} {y + 9}l9-9m-6.5 0H{x + 9}v6.5" fill="none" stroke="{color}" '
            f'stroke-width="1.7" stroke-linecap="round" stroke-linejoin="round"/>')


def card(theme: str, prs: list[dict], avatars: dict[str, str]) -> str:
    t = THEMES[theme]
    top, row, more_row = 164, 96, 84
    shown, rest = prs[:SHOWN], len(prs) - SHOWN
    h = top + max(len(shown), 1) * row + (more_row if rest > 0 else 0) + 40
    projects = len({p["repo"] for p in prs})
    counts = {status: sum(p["status"] == status for p in prs) for status in ("merged", "shipped")}
    summary = f"{len(prs)} pull requests across {projects} projects" + "".join(
        f", {n} {status}" for status, n in counts.items() if n)

    corner = cloud(random.Random(53), [(1010, 66, 210, 46, 2), (1120, 132, 80, 38, 1)], 900, radii=(0.85, 1.05, 1.3))
    # Clear the dots behind the summary however long it gets; for "N pull requests across N projects, N merged"
    # these offsets give the veil it was tuned with, centered at 960 with a 290 radius.
    half = text_width(summary, "sans", 20) / 2
    label_def, label_veil = veil("label", t["paper"], [(0, 0.95), (0.6, 0.85), (1, 0)], W, h,
                                 radial=(round(W - 64 - half + 41), 106, round(half + 73), 46))
    body = [panel(W, h, t["paper"], t["edge"]),
            '<defs><filter id="mono"><feColorMatrix type="saturate" values="0"/></filter>'
            f'{frame_clip(W, h)}{label_def}</defs>',
            f'<g clip-path="url(#frame)"><g class="driftA">{dot_paths(corner, t["ink"], 0.38)}</g>{label_veil}</g>',
            f'<text x="64" y="112" class="display" font-size="60" letter-spacing="-1.2" fill="{t["ink"]}">In the open</text>',
            f'<text x="{W - 64}" y="112" text-anchor="end" class="sans" font-size="20" fill="{t["gray"]}">{escape(summary)}</text>',
            f'<line x1="64" y1="{top}" x2="{W - 64}" y2="{top}" stroke="{t["hair"]}"/>']
    for i, pr in enumerate(shown):
        y = top + i * row
        owner, name = pr["repo"].split("/", 1)
        label = LABEL[pr["status"]]
        label_w = LABEL_WIDTH[label]
        # merged: an accent dot; shipped (landed through someone else's commit): a gray dot; open: a ring
        dot = (f'<circle cx="{W - 64 - label_w - 16:.1f}" cy="{y + 47.5}" r="5" '
               f'fill="{t["accent"] if pr["status"] == "merged" else t["gray"]}"/>' if pr["status"] != "open"
               else f'<circle cx="{W - 64 - label_w - 16:.1f}" cy="{y + 47.5}" r="4.5" '
                    f'fill="none" stroke="{t["gray"]}" stroke-width="1.6"/>')
        g = [f'<defs><clipPath id="a{i}"><circle cx="81" cy="{y + 48}" r="17"/></clipPath></defs>',
             f'<image href="{avatars[owner]}" x="64" y="{y + 31}" width="34" height="34" clip-path="url(#a{i})" filter="url(#mono)" opacity=".9"/>',
             f'<circle cx="81" cy="{y + 48}" r="17" fill="none" stroke="{t["hair"]}"/>',
             f'<text x="120" y="{y + 42}" class="sansm" font-size="22">'
             f'<tspan fill="{t["gray"]}">{escape(owner)}/</tspan><tspan fill="{t["ink"]}">{escape(name)}</tspan></text>',
             f'<text x="120" y="{y + 74}" class="sans" font-size="20" fill="{t["gray"]}" xml:space="preserve">'
             f'{title_spans(clean_title(pr["title"]), 82, t["soft"])}</text>',
             f'<text x="{W - 64 - label_w - 36:.1f}" y="{y + 54}" text-anchor="end" class="sans" font-size="19" fill="{t["faint"]}">#{pr["number"]}</text>',
             dot,
             f'<text x="{W - 64}" y="{y + 54}" text-anchor="end" class="sansm" font-size="19" fill="{t["gray"] if pr["status"] == "open" else t["ink"]}">{label}</text>',
             f'<line x1="64" y1="{y + row}" x2="{W - 64}" y2="{y + row}" stroke="{t["hair"]}"/>']
        body.append(f'<g class="fade" style="animation-delay:{0.1 + i * 0.06:.2f}s">{"".join(g)}</g>')
    if rest > 0:
        y = top + len(shown) * row
        body.append(f'<g class="fade" style="animation-delay:{0.1 + len(shown) * 0.06:.2f}s">'
                    f'<text x="64" y="{y + 50}" class="sansm" font-size="22" fill="{t["ink"]}">+{rest} more pull requests</text>'
                    f'<text x="{W - 64 - 22}" y="{y + 50}" text-anchor="end" class="sans" font-size="19" fill="{t["gray"]}">View all on GitHub</text>'
                    f'{arrow(W - 64 - 10, y + 36, t["gray"])}</g>')
    if not prs:
        body.append(f'<text x="600" y="{top + 56}" text-anchor="middle" class="sans" font-size="20" fill="{t["gray"]}">Nothing here yet.</text>')
    return svg(W, h, "".join(body), f"In the open: {summary}.", faces=("display", "sans", "sansm"), css=AMBIENT_CSS)


def main() -> None:
    prs = pull_requests()
    avatars = {owner: avatar(owner) for owner in {p["repo"].split("/")[0] for p in prs[:SHOWN]}}
    for theme in THEMES:
        (ASSETS / f"oss-{theme}.svg").write_text(card(theme, prs, avatars))
    print(f"rendered {len(prs)} pull requests")


if __name__ == "__main__":
    main()
