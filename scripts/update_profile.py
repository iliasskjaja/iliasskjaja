#!/usr/bin/env python3
"""Refresh the GitHub profile dashboard.

Reads public repositories of the owner through the GitHub REST API, then writes
- stats.json
- assets/languages.svg
- the block between the DASHBOARD markers in README.md

Only the standard library is used. Set GITHUB_TOKEN to avoid rate limits.
"""
from __future__ import annotations

import datetime as dt
import json
import os
import re
import sys
import urllib.request
from collections import Counter
from pathlib import Path

OWNER = os.environ.get("PROFILE_OWNER", "iliasskjaja")
ROOT = Path(__file__).resolve().parent.parent
START, END = "<!-- DASHBOARD:START -->", "<!-- DASHBOARD:END -->"
COLORS = ["#38bdf8", "#a78bfa", "#34d399", "#fbbf24", "#f87171", "#60a5fa", "#f472b6", "#94a3b8"]


def api(path: str, token: str | None):
    req = urllib.request.Request("https://api.github.com" + path, headers={"Accept": "application/vnd.github+json", "User-Agent": "profile-dashboard"})
    if token:
        req.add_header("Authorization", "Bearer " + token)
    with urllib.request.urlopen(req, timeout=30) as r:
        return json.load(r)


def fetch_repos(token):
    repos, page = [], 1
    while True:
        batch = api("/users/%s/repos?per_page=100&type=owner&sort=pushed&page=%d" % (OWNER, page), token)
        repos += batch
        if len(batch) < 100:
            return repos
        page += 1


def recent_commits(repo: str, since: str, token) -> int:
    try:
        total, page = 0, 1
        while page <= 5:
            batch = api("/repos/%s/%s/commits?per_page=100&since=%s&page=%d" % (OWNER, repo, since, page), token)
            total += len(batch)
            if len(batch) < 100:
                break
            page += 1
        return total
    except Exception:
        return 0


def summarize(repos, commits_by_repo, now: dt.datetime) -> dict:
    keep = [r for r in repos if not r.get("fork") and not r.get("archived") and not r.get("private") and r["name"].lower() != OWNER.lower()]
    langs = Counter(r["language"] for r in keep if r.get("language"))
    rows = sorted(keep, key=lambda r: r["pushed_at"], reverse=True)
    return {
        "generated": now.strftime("%Y-%m-%d"),
        "repos": len(keep),
        "stars": sum(r.get("stargazers_count", 0) for r in keep),
        "commits_30d": sum(commits_by_repo.get(r["name"], 0) for r in keep),
        "languages": dict(langs.most_common()),
        "projects": [
            {"name": r["name"], "url": r["html_url"], "description": (r.get("description") or "").strip(),
             "language": r.get("language") or "", "stars": r.get("stargazers_count", 0),
             "pushed": r["pushed_at"][:10], "commits_30d": commits_by_repo.get(r["name"], 0)}
            for r in rows
        ],
    }


def languages_svg(languages: dict) -> str:
    total = sum(languages.values()) or 1
    width, bar_y = 600, 20
    parts, x = [], 0.0
    legend = []
    for i, (name, n) in enumerate(languages.items()):
        w = width * n / total
        color = COLORS[i % len(COLORS)]
        parts.append('<rect x="%.1f" y="%d" width="%.1f" height="14" fill="%s"/>' % (x, bar_y, w, color))
        x += w
        lx = (i % 4) * 150
        ly = 56 + (i // 4) * 22
        legend.append('<circle cx="%d" cy="%d" r="5" fill="%s"/><text x="%d" y="%d" fill="#8b9bb0" font-size="13" font-family="system-ui,sans-serif">%s %d%%</text>' % (lx + 6, ly - 4, color, lx + 18, ly, name, round(100 * n / total)))
    rows = (len(languages) + 3) // 4
    height = 56 + rows * 22 + 6
    return ('<svg xmlns="http://www.w3.org/2000/svg" width="%d" height="%d" viewBox="0 0 %d %d">'
            '<rect width="100%%" height="100%%" rx="10" fill="#0d141f"/>'
            '<text x="0" y="12" fill="#e6edf5" font-size="13" font-weight="600" font-family="system-ui,sans-serif">Languages across repositories</text>'
            '<g transform="translate(0,0)">%s</g>%s</svg>') % (width, height, width, height, "".join(parts), "".join(legend))


def render_block(stats: dict) -> str:
    lines = [
        START,
        "### Dashboard",
        "",
        "Updated automatically every Monday from the GitHub API (last run: %s)." % stats["generated"],
        "",
        "| Public projects | Stars | Commits (30 days) | Languages |",
        "| --- | --- | --- | --- |",
        "| %d | %d | %d | %d |" % (stats["repos"], stats["stars"], stats["commits_30d"], len(stats["languages"])),
        "",
        "![Languages](assets/languages.svg)",
        "",
        "| Repository | Language | Stars | Last push | Commits (30 d) |",
        "| --- | --- | --- | --- | --- |",
    ]
    for p in stats["projects"]:
        lines.append("| [%s](%s) | %s | %d | %s | %d |" % (p["name"], p["url"], p["language"] or "-", p["stars"], p["pushed"], p["commits_30d"]))
    lines += ["", END]
    return "\n".join(lines)


def inject(readme: str, block: str) -> str:
    if START in readme and END in readme:
        return re.sub(re.escape(START) + r".*?" + re.escape(END), lambda m: block, readme, flags=re.S)
    return readme.rstrip() + "\n\n" + block + "\n"


def main() -> int:
    token = os.environ.get("GITHUB_TOKEN")
    now = dt.datetime.now(dt.timezone.utc)
    since = (now - dt.timedelta(days=30)).strftime("%Y-%m-%dT%H:%M:%SZ")
    repos = fetch_repos(token)
    names = [r["name"] for r in repos if not r.get("fork") and not r.get("archived")]
    commits = {n: recent_commits(n, since, token) for n in names}
    stats = summarize(repos, commits, now)
    (ROOT / "stats.json").write_text(json.dumps(stats, indent=2) + "\n")
    (ROOT / "assets").mkdir(exist_ok=True)
    (ROOT / "assets" / "languages.svg").write_text(languages_svg(stats["languages"]))
    readme = ROOT / "README.md"
    readme.write_text(inject(readme.read_text(), render_block(stats)))
    print("repos=%d stars=%d commits_30d=%d" % (stats["repos"], stats["stars"], stats["commits_30d"]))
    return 0


if __name__ == "__main__":
    sys.exit(main())
