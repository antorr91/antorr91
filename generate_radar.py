#!/usr/bin/env python3
"""
Generate a language radar SVG from a user's public GitHub repositories.

It reads the per-repository language byte counts that GitHub computes
automatically, aggregates them, keeps the top N, and draws a radar in the
same style as the profile page (azzurrino accent, white labels).

Configuration via environment variables (all optional):
  GH_USER             GitHub username            (default: antorr91)
  GITHUB_TOKEN        token for higher API limit (set automatically in Actions)
  RADAR_TOP_N         how many languages to show  (default: 6)
  RADAR_EXCLUDE       comma list to ignore        (e.g. "HTML,CSS")
  RADAR_INCLUDE_FORKS "true" to count forks too    (default: false)
  RADAR_OUTPUT        output file path             (default: languages_radar.svg)
"""

import os
import json
import math
import urllib.request
from collections import Counter

USER = os.environ.get("GH_USER", "antorr91")
TOKEN = os.environ.get("GITHUB_TOKEN", "")
TOP_N = int(os.environ.get("RADAR_TOP_N", "6"))
EXCLUDE = {x.strip() for x in os.environ.get("RADAR_EXCLUDE", "").split(",") if x.strip()}
INCLUDE_FORKS = os.environ.get("RADAR_INCLUDE_FORKS", "false").lower() == "true"
OUTPUT = os.environ.get("RADAR_OUTPUT", "languages_radar.svg")

# GitHub labels some languages differently from how you might want them shown.
RENAME = {"TeX": "LaTeX", "Jupyter Notebook": "Python"}

API = "https://api.github.com"

# ---- geometry ----------------------------------------------------------------
W = H = 560
CX, CY, R = 280, 270, 170
LABEL_R = R + 26


def api_get(url):
    req = urllib.request.Request(url)
    req.add_header("Accept", "application/vnd.github+json")
    req.add_header("User-Agent", "language-radar-script")
    if TOKEN:
        req.add_header("Authorization", f"Bearer {TOKEN}")
    with urllib.request.urlopen(req, timeout=30) as r:
        return json.loads(r.read().decode())


def list_repos(user):
    repos, page = [], 1
    while True:
        data = api_get(f"{API}/users/{user}/repos?per_page=100&page={page}&type=owner")
        if not data:
            break
        repos.extend(data)
        if len(data) < 100:
            break
        page += 1
    return repos


def collect_languages(user):
    totals = Counter()
    for repo in list_repos(user):
        if repo.get("fork") and not INCLUDE_FORKS:
            continue
        if repo.get("archived"):
            continue
        for lang, byts in api_get(repo["languages_url"]).items():
            lang = RENAME.get(lang, lang)
            if lang in EXCLUDE:
                continue
            totals[lang] += byts
    return totals


def pt(i, n, radius):
    ang = math.radians(-90 + i * 360.0 / n)
    return CX + radius * math.cos(ang), CY + radius * math.sin(ang)


def f(v):
    return f"{v:.1f}"


def build_svg(items):
    n = len(items)
    maxv = max(v for _, v in items) or 1

    rings = "".join(f'<circle cx="{CX}" cy="{CY}" r="{f(R*k)}"/>'
                    for k in (0.25, 0.5, 0.75, 1.0))
    axes = "".join(f'<line x1="{CX}" y1="{CY}" x2="{f(pt(i,n,R)[0])}" y2="{f(pt(i,n,R)[1])}"/>'
                   for i in range(n))
    poly = " ".join(f"{f(pt(i,n,R*v/maxv)[0])},{f(pt(i,n,R*v/maxv)[1])}"
                    for i, (_, v) in enumerate(items))
    dots = "".join(f'<circle cx="{f(pt(i,n,R*v/maxv)[0])}" cy="{f(pt(i,n,R*v/maxv)[1])}" r="3"/>'
                   for i, (_, v) in enumerate(items))

    labels = []
    for i, (name, _) in enumerate(items):
        lx, ly = pt(i, n, LABEL_R)
        ca = math.cos(math.radians(-90 + i * 360.0 / n))
        sa = math.sin(math.radians(-90 + i * 360.0 / n))
        anchor = "middle" if abs(ca) < 0.30 else ("start" if ca > 0 else "end")
        dy = -2 if sa < -0.5 else (11 if sa > 0.5 else 5)
        labels.append(f'<text x="{f(lx)}" y="{f(ly+dy)}" text-anchor="{anchor}">{name}</text>')

    return (
        f'<svg viewBox="0 0 {W} {H}" xmlns="http://www.w3.org/2000/svg" '
        f'font-family="\'Inter\',-apple-system,\'Segoe UI\',sans-serif" role="img" '
        f'aria-label="Radar chart of programming languages used">\n'
        f'  <defs><linearGradient id="polyGrad" x1="0" y1="0" x2="0" y2="1">'
        f'<stop offset="0%" stop-color="#ffd35c"/>'
        f'<stop offset="55%" stop-color="#ff8a5c"/>'
        f'<stop offset="100%" stop-color="#ff5c8a"/></linearGradient></defs>\n'
        f'  <rect x="0" y="0" width="{W}" height="{H}" rx="18" fill="#1a1640"/>\n'
        f'  <g fill="none" stroke="#463f8c" stroke-width="1">{rings}</g>\n'
        f'  <g stroke="#463f8c" stroke-width="1">{axes}</g>\n'
        f'  <polygon points="{poly}" fill="url(#polyGrad)" fill-opacity="0.30" '
        f'stroke="#ffd35c" stroke-width="2"/>\n'
        f'  <g fill="#6fe3d0">{dots}</g>\n'
        f'  <g fill="#ffffff" font-size="15" letter-spacing="0.3">{"".join(labels)}</g>\n'
        f'</svg>\n'
    )


def main():
    totals = collect_languages(USER)
    if not totals:
        raise SystemExit("No languages found for user " + USER)
    items = totals.most_common(TOP_N)
    while len(items) < 3:               # a radar needs at least 3 axes
        items.append(("", 0))
    with open(OUTPUT, "w") as fh:
        fh.write(build_svg(items))
    print("Wrote", OUTPUT, "->", [name for name, _ in items])


if __name__ == "__main__":
    main()
