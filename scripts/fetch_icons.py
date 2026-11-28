"""Fetch the simple-icons paths and brand colors used by the profile images."""

import json
import re
import unicodedata
import urllib.request
from pathlib import Path

VERSION = "16.38.1"
CDN = f"https://cdn.jsdelivr.net/npm/simple-icons@{VERSION}"
SLUGS = [
    "python", "go", "typescript", "javascript", "gnubash",
    "pandas", "numpy", "scikitlearn", "tensorflow", "keras", "jupyter", "huggingface", "kaggle",
    "nodedotjs", "express", "flask", "postgresql", "mysql", "apachekafka",
    "kubernetes", "docker", "helm", "redhatopenshift", "k3s", "openstack", "linux",
    "cilium", "istio", "traefikproxy", "nginx", "haproxy",
    "prometheus", "grafana", "opensearch", "elasticsearch", "kibana", "logstash", "fluentbit", "uptimekuma",
    "falco", "sonarqubeserver", "sonarqube",
    "gitlab", "githubactions", "jenkins", "ansible", "git", "jira", "confluence",
    "linkedin", "discord", "medium", "github",
]


def title_to_slug(title: str) -> str:
    title = title.lower().replace("+", "plus").replace(".", "dot").replace("&", "and")
    title = unicodedata.normalize("NFD", title)
    return re.sub(r"[^a-z0-9]", "", title)


def get(url: str) -> bytes:
    with urllib.request.urlopen(url, timeout=30) as r:
        return r.read()


data = json.loads(get(f"{CDN}/data/simple-icons.json"))
entries = data if isinstance(data, list) else data.get("icons", [])
by_slug = {e.get("slug") or title_to_slug(e["title"]): e for e in entries}

icons, missing = {}, []
for slug in SLUGS:
    entry = by_slug.get(slug)
    try:
        svg = get(f"{CDN}/icons/{slug}.svg").decode()
    except Exception:
        missing.append(slug)
        continue
    path = re.search(r'<path d="([^"]+)"', svg).group(1)
    icons[slug] = {"title": entry["title"] if entry else slug, "hex": entry["hex"] if entry else "888888", "path": path}

out = Path(__file__).with_name("icons.json")
out.write_text(json.dumps({"version": VERSION, "icons": icons}, indent=1, ensure_ascii=False))
print(f"saved {len(icons)} icons to {out.name}; missing: {missing}")
