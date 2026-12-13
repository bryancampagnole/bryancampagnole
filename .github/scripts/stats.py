#!/usr/bin/env python3
"""Gera cards SVG de estatísticas do GitHub incluindo repositórios privados.

Usa a API GraphQL com um token pessoal (escopo `repo`) passado em GH_TOKEN.
Só números agregados e linguagens vão para os SVGs, nunca nomes de repositórios.

Uso: GH_TOKEN=... python3 stats.py <pasta-de-saida>
     python3 stats.py <pasta-de-saida> --demo   (dados de exemplo, sem API)
"""
import json
import os
import sys
import urllib.request
from html import escape

IGNORED_LANGS = {"HTML", "CSS", "Batchfile", "PLpgSQL", "Shell", "Dockerfile", "PowerShell"}
MAX_LANGS = 6

# Paleta do perfil
BG = "#0D1117"
BORDER = "#1E293B"
TITLE = "#F97316"
TEXT = "#CBD5E1"
MUTED = "#94A3B8"
VALUE = "#FFFFFF"
ICON = "#FB923C"
FONT = "'Segoe UI', Ubuntu, 'Helvetica Neue', Sans-Serif"

QUERY = """
query($cursor: String) {
  viewer {
    login
    contributionsCollection {
      totalCommitContributions
      restrictedContributionsCount
      totalPullRequestContributions
      totalIssueContributions
      contributionCalendar { totalContributions }
    }
    pullRequests { totalCount }
    repositories(ownerAffiliations: OWNER, isFork: false, first: 100, after: $cursor) {
      totalCount
      pageInfo { hasNextPage endCursor }
      nodes {
        isPrivate
        stargazerCount
        languages(first: 20, orderBy: {field: SIZE, direction: DESC}) {
          edges { size node { name color } }
        }
      }
    }
  }
}
"""


def gql(token, variables):
    req = urllib.request.Request(
        "https://api.github.com/graphql",
        data=json.dumps({"query": QUERY, "variables": variables}).encode(),
        headers={"Authorization": f"bearer {token}", "Content-Type": "application/json",
                 "User-Agent": "profile-stats"},
    )
    with urllib.request.urlopen(req, timeout=60) as r:
        data = json.load(r)
    if "errors" in data:
        raise SystemExit(f"GraphQL error: {data['errors']}")
    return data["data"]["viewer"]


def collect(token):
    cursor, repos, viewer = None, [], None
    while True:
        v = gql(token, {"cursor": cursor})
        viewer = viewer or v
        page = v["repositories"]
        repos += page["nodes"]
        if not page["pageInfo"]["hasNextPage"]:
            break
        cursor = page["pageInfo"]["endCursor"]
    cc = viewer["contributionsCollection"]
    langs = {}
    for repo in repos:
        for e in repo["languages"]["edges"]:
            name = e["node"]["name"]
            if name in IGNORED_LANGS:
                continue
            entry = langs.setdefault(name, {"size": 0, "color": e["node"]["color"] or MUTED})
            entry["size"] += e["size"]
    return {
        "commits": cc["totalCommitContributions"] + cc["restrictedContributionsCount"],
        "contributions": cc["contributionCalendar"]["totalContributions"],
        "prs": viewer["pullRequests"]["totalCount"],
        "repos": len(repos),
        "private": sum(1 for r in repos if r["isPrivate"]),
        "stars": sum(r["stargazerCount"] for r in repos),
        "langs": langs,
    }


def demo():
    return {"commits": 1342, "contributions": 1520, "prs": 37, "repos": 18, "private": 14, "stars": 1,
            "langs": {"TypeScript": {"size": 3700000, "color": "#3178c6"},
                      "JavaScript": {"size": 160000, "color": "#f1e05a"},
                      "Python": {"size": 20000, "color": "#3572A5"}}}


def fmt(n):
    if n >= 10000:
        return f"{n / 1000:.0f}k"
    if n >= 1000:
        return f"{n / 1000:.1f}k".replace(".0k", "k")
    return str(n)


def frame(width, height, title, body):
    return f"""<svg xmlns="http://www.w3.org/2000/svg" width="{width}" height="{height}" viewBox="0 0 {width} {height}" fill="none" role="img" aria-label="{escape(title)}">
  <style>
    .t {{ font: 600 18px {FONT}; fill: {TITLE}; }}
    .l {{ font: 400 14px {FONT}; fill: {TEXT}; }}
    .v {{ font: 700 14px {FONT}; fill: {VALUE}; }}
    .s {{ font: 400 12px {FONT}; fill: {MUTED}; }}
    .big {{ font: 800 26px {FONT}; fill: {VALUE}; }}
    .fade {{ opacity: 0; animation: in .6s ease-in-out forwards; }}
    @keyframes in {{ to {{ opacity: 1; }} }}
    @keyframes grow {{ from {{ stroke-dashoffset: 251; }} }}
  </style>
  <rect x="0.5" y="0.5" rx="8" width="{width - 1}" height="{height - 1}" fill="{BG}" stroke="{BORDER}"/>
  <text x="25" y="35" class="t">{escape(title)}</text>
{body}
</svg>
"""


# Ícones simples (16x16, traço)
ICONS = {
    "commit": '<circle cx="8" cy="8" r="3"/><path d="M1 8h4M11 8h4"/>',
    "pr": '<circle cx="4" cy="3" r="2"/><circle cx="4" cy="13" r="2"/><circle cx="12" cy="13" r="2"/><path d="M4 5v6M12 11V6a2 2 0 0 0-2-2H7"/>',
    "repo": '<path d="M3 2h9a1 1 0 0 1 1 1v10H4a1 1 0 0 1-1-1z"/><path d="M3 12a1 1 0 0 1 1-1h9"/>',
    "lock": '<rect x="3" y="7" width="10" height="7" rx="1"/><path d="M5 7V5a3 3 0 0 1 6 0v2"/>',
    "star": '<path d="M8 1.5l2 4.2 4.5.6-3.3 3.1.8 4.5L8 11.7l-4 2.2.8-4.5L1.5 6.3 6 5.7z"/>',
}


def stats_svg(d):
    rows = [
        ("commit", "Commits (último ano)", d["commits"]),
        ("pr", "Pull requests", d["prs"]),
        ("repo", "Repositórios", d["repos"]),
        ("lock", "Privados", d["private"]),
        ("star", "Estrelas", d["stars"]),
    ]
    parts = []
    for i, (icon, label, value) in enumerate(rows):
        y = 58 + i * 25
        parts.append(
            f'  <g class="fade" style="animation-delay:{150 + i * 120}ms" transform="translate(25,{y})">'
            f'<g stroke="{ICON}" stroke-width="1.4" stroke-linecap="round" stroke-linejoin="round" fill="none">{ICONS[icon]}</g>'
            f'<text x="26" y="12.5" class="l">{label}</text>'
            f'<text x="225" y="12.5" class="v">{fmt(value)}</text></g>'
        )
    # anel com total de contribuições
    parts.append(f"""  <g transform="translate(395,105)">
    <circle r="40" stroke="{BORDER}" stroke-width="6"/>
    <circle r="40" stroke="{TITLE}" stroke-width="6" stroke-linecap="round" stroke-dasharray="251" stroke-dashoffset="0" transform="rotate(-90)" style="animation: grow 1s ease-out"/>
    <text y="8" text-anchor="middle" class="big">{fmt(d["contributions"])}</text>
    <text y="64" text-anchor="middle" class="s">contribuições no ano</text>
  </g>""")
    return frame(495, 195, "Estatísticas (públicas + privadas)", "\n".join(parts))


def langs_svg(d):
    items = sorted(d["langs"].items(), key=lambda kv: -kv[1]["size"])
    total = sum(v["size"] for _, v in items) or 1
    top = items[:MAX_LANGS]
    rest = sum(v["size"] for _, v in items[MAX_LANGS:])
    if rest:
        top.append(("Outras", {"size": rest, "color": "#475569"}))
    width, bar_w = 495, 445
    parts = [f'  <mask id="m"><rect x="25" y="55" width="{bar_w}" height="10" rx="5" fill="#fff"/></mask>',
             '  <g mask="url(#m)">']
    x = 25.0
    for name, v in top:
        w = bar_w * v["size"] / total
        parts.append(f'    <rect x="{x:.2f}" y="55" width="{w + 0.5:.2f}" height="10" fill="{v["color"]}"/>')
        x += w
    parts.append("  </g>")
    for i, (name, v) in enumerate(top):
        col, row = i % 2, i // 2
        px, py = 25 + col * 230, 92 + row * 28
        pct = 100 * v["size"] / total
        parts.append(
            f'  <g class="fade" style="animation-delay:{150 + i * 120}ms" transform="translate({px},{py})">'
            f'<circle cx="5" cy="-4" r="5" fill="{v["color"]}"/>'
            f'<text x="16" y="0" class="l">{escape(name)}</text>'
            f'<text x="200" y="0" text-anchor="end" class="s">{pct:.1f}%</text></g>'
        )
    return frame(width, 195, "Linguagens mais usadas", "\n".join(parts))


def main():
    out = sys.argv[1] if len(sys.argv) > 1 else "dist"
    os.makedirs(out, exist_ok=True)
    if "--demo" in sys.argv:
        data = demo()
    else:
        token = os.environ.get("GH_TOKEN")
        if not token:
            raise SystemExit("GH_TOKEN não definido (configure o secret METRICS_TOKEN).")
        data = collect(token)
    with open(os.path.join(out, "stats.svg"), "w", encoding="utf-8") as f:
        f.write(stats_svg(data))
    with open(os.path.join(out, "languages.svg"), "w", encoding="utf-8") as f:
        f.write(langs_svg(data))
    print(f"Cards gerados em {out}/: {data['repos']} repositórios, {len(data['langs'])} linguagens")


if __name__ == "__main__":
    main()
