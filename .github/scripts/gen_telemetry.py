import json
import math
import os
import urllib.request
from datetime import datetime, timezone

USER = os.environ.get("GITHUB_ACTOR", "Jotharsh")
TOKEN = os.environ.get("GITHUB_TOKEN", "")
OUT_DIR = os.environ.get("OUT_DIR", "dist")


def gql(query, variables):
    req = urllib.request.Request(
        "https://api.github.com/graphql",
        data=json.dumps({"query": query, "variables": variables}).encode(),
        headers={
            "Authorization": f"Bearer {TOKEN}",
            "Content-Type": "application/json",
            "User-Agent": "Jotharsh-Telemetry",
        },
    )
    with urllib.request.urlopen(req, timeout=20) as r:
        data = json.loads(r.read().decode())
    if "errors" in data:
        raise RuntimeError(data["errors"])
    return data["data"]


QUERY = """
query($login: String!) {
  user(login: $login) {
    name
    login
    location
    createdAt
    repositories(first: 100, ownerAffiliations: OWNER, isFork: false) {
      totalCount
      nodes {
        stargazerCount
        primaryLanguage { name }
      }
    }
    pullRequests { totalCount }
    issues { totalCount }
    contributionsCollection {
      totalCommitContributions
      restrictedContributionsCount
      contributionCalendar {
        totalContributions
        weeks {
          contributionDays {
            date
            contributionCount
          }
        }
      }
    }
  }
}
"""


def fetch_data():
    d = gql(QUERY, {"login": USER})["user"]
    repos = d["repositories"]["nodes"]
    stars = sum(r["stargazerCount"] for r in repos)
    lang_counts = {}
    for r in repos:
        if r["primaryLanguage"]:
            n = r["primaryLanguage"]["name"]
            lang_counts[n] = lang_counts.get(n, 0) + 1
    top_langs = sorted(lang_counts.items(), key=lambda x: -x[1])[:5]

    cal = d["contributionsCollection"]["contributionCalendar"]
    monthly = {}
    for w in cal["weeks"]:
        for day in w["contributionDays"]:
            ym = day["date"][:7]
            monthly[ym] = monthly.get(ym, 0) + day["contributionCount"]
    months_sorted = sorted(monthly.items())[-12:]

    created_year = int(d["createdAt"][:4])
    years = max(1, datetime.now(timezone.utc).year - created_year)

    return {
        "name": d["name"] or d["login"],
        "login": d["login"],
        "location": d["location"] or "Bengaluru",
        "years": years,
        "repo_count": d["repositories"]["totalCount"],
        "stars": stars,
        "commits": d["contributionsCollection"]["totalCommitContributions"],
        "prs": d["pullRequests"]["totalCount"],
        "issues": d["issues"]["totalCount"],
        "total_contribs": cal["totalContributions"],
        "months": months_sorted,
        "langs": top_langs,
    }


def make_profile_details(info):
    months = info["months"]
    max_v = max([v for _, v in months] + [10])
    step_y = max(5, math.ceil(max_v / 5 / 5) * 5)
    top_y = step_y * 5

    x0, x1 = 420, 810
    y0, y1 = 172, 52
    pts = []
    for i, (_, val) in enumerate(months):
        x = x0 + (x1 - x0) * (i / max(1, len(months) - 1))
        y = y0 - (y0 - y1) * (val / top_y)
        pts.append((round(x, 1), round(y, 1)))

    line_d = "M " + " L ".join(f"{x},{y}" for x, y in pts)
    area_d = f"M {x0},{y0} L " + " L ".join(f"{x},{y}" for x, y in pts) + f" L {x1},{y0} Z"
    lx, ly = pts[-1]

    y_ticks = ""
    for k in range(6):
        val = k * step_y
        yy = y0 - (y0 - y1) * (val / top_y)
        y_ticks += f'<line x1="{x0}" y1="{yy:.1f}" x2="{x1}" y2="{yy:.1f}" stroke="#261947" stroke-width="1" />'
        y_ticks += f'<text x="{x1 + 8}" y="{yy + 3.5:.1f}" class="axis">{val}</text>'

    x_labels = ""
    for i in range(0, len(months), 2):
        ym = months[i][0][2:].replace("-", "/")
        xx = pts[i][0]
        x_labels += f'<text x="{xx}" y="{y0 + 18}" text-anchor="middle" class="axis">{ym}</text>'

    return f"""<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 880 210" width="100%" height="210">
  <defs>
    <linearGradient id="bg" x1="0%" y1="0%" x2="100%" y2="100%">
      <stop offset="0%" stop-color="#0d0b1a" />
      <stop offset="100%" stop-color="#151029" />
    </linearGradient>
    <linearGradient id="area" x1="0%" y1="0%" x2="0%" y2="100%">
      <stop offset="0%" stop-color="#8b5cf6" stop-opacity="0.55" />
      <stop offset="100%" stop-color="#4c1d95" stop-opacity="0.04" />
    </linearGradient>
    <linearGradient id="strokeG" x1="0%" y1="0%" x2="100%" y2="0%">
      <stop offset="0%" stop-color="#7c3aed" />
      <stop offset="100%" stop-color="#c084fc" />
    </linearGradient>
  </defs>
  <style>
    .title {{ font-family: -apple-system, BlinkMacSystemFont, "Segoe UI", Helvetica, Arial, sans-serif; font-size: 20px; font-weight: 700; fill: #c084fc; }}
    .sub {{ font-family: "JetBrains Mono", ui-monospace, Menlo, monospace; font-size: 11px; fill: #a78bfa; }}
    .row {{ font-family: -apple-system, BlinkMacSystemFont, "Segoe UI", Helvetica, Arial, sans-serif; font-size: 13.5px; fill: #e9d5ff; }}
    .axis {{ font-family: "JetBrains Mono", ui-monospace, Menlo, monospace; font-size: 10px; fill: #8b7bb5; }}
    .pulse {{ animation: ping 2.2s ease-out infinite; transform-origin: {lx}px {ly}px; }}
    @keyframes ping {{ 0% {{ transform: scale(1); opacity: 0.9; }} 100% {{ transform: scale(2.8); opacity: 0; }} }}
  </style>
  <rect width="880" height="210" rx="12" fill="url(#bg)" stroke="#3b2566" stroke-width="1" />
  <text x="28" y="42" class="title">{info["login"]} ({info["name"]})</text>
  <text x="810" y="38" text-anchor="end" class="sub">contributions in the last year</text>

  <circle cx="34" cy="76" r="4" fill="#a78bfa" />
  <text x="50" y="81" class="row">{info["total_contribs"]} Contributions on GitHub</text>

  <circle cx="34" cy="108" r="4" fill="#c084fc" />
  <text x="50" y="113" class="row">{info["repo_count"]} Public Repos</text>

  <circle cx="34" cy="140" r="4" fill="#8b5cf6" />
  <text x="50" y="145" class="row">Joined GitHub {info["years"]} years ago</text>

  <circle cx="34" cy="172" r="4" fill="#7c3aed" />
  <text x="50" y="177" class="row">{info["location"]}</text>

  {y_ticks}
  {x_labels}
  <path d="{area_d}" fill="url(#area)" />
  <path d="{line_d}" fill="none" stroke="url(#strokeG)" stroke-width="2.5" stroke-linecap="round" stroke-linejoin="round" />
  <circle class="pulse" cx="{lx}" cy="{ly}" r="4.5" fill="#c084fc" />
  <circle cx="{lx}" cy="{ly}" r="3.5" fill="#f5f3ff" />
</svg>
"""


def make_stats(info):
    rows = [
        ("Total Stars", info["stars"], "#c084fc"),
        ("Total Commits", info["commits"], "#a78bfa"),
        ("Total PRs", info["prs"], "#8b5cf6"),
        ("Total Issues", info["issues"], "#7c3aed"),
        ("Public Repos", info["repo_count"], "#c4b5fd"),
    ]
    items_svg = ""
    for i, (lbl, val, col) in enumerate(rows):
        y = 74 + i * 26
        items_svg += (
            f'<circle cx="30" cy="{y - 4}" r="3.5" fill="{col}" />'
            f'<text x="44" y="{y}" class="lbl">{lbl}:</text>'
            f'<text x="215" y="{y}" text-anchor="end" class="val">{val}</text>'
        )

    return f"""<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 430 200" width="100%" height="200">
  <defs>
    <linearGradient id="bg" x1="0%" y1="0%" x2="100%" y2="100%">
      <stop offset="0%" stop-color="#0d0b1a" />
      <stop offset="100%" stop-color="#151029" />
    </linearGradient>
    <linearGradient id="ring" x1="0%" y1="0%" x2="100%" y2="100%">
      <stop offset="0%" stop-color="#7c3aed" />
      <stop offset="100%" stop-color="#c084fc" />
    </linearGradient>
  </defs>
  <style>
    .title {{ font-family: -apple-system, BlinkMacSystemFont, "Segoe UI", Helvetica, Arial, sans-serif; font-size: 19px; font-weight: 700; fill: #c084fc; }}
    .lbl {{ font-family: -apple-system, BlinkMacSystemFont, "Segoe UI", Helvetica, Arial, sans-serif; font-size: 13.5px; fill: #c4b5fd; }}
    .val {{ font-family: "JetBrains Mono", ui-monospace, Menlo, monospace; font-size: 13.5px; font-weight: 700; fill: #f5f3ff; }}
    .big {{ font-family: "JetBrains Mono", ui-monospace, Menlo, monospace; font-size: 26px; font-weight: 700; fill: #f5f3ff; }}
    .cap {{ font-family: "JetBrains Mono", ui-monospace, Menlo, monospace; font-size: 10px; fill: #a78bfa; letter-spacing: 1px; }}
    .spin {{ animation: breathe 3.2s ease-in-out infinite; }}
    @keyframes breathe {{ 0%, 100% {{ opacity: 0.65; }} 50% {{ opacity: 1; }} }}
  </style>
  <rect width="430" height="200" rx="12" fill="url(#bg)" stroke="#3b2566" stroke-width="1" />
  <text x="26" y="38" class="title">Stats</text>
  {items_svg}
  <circle cx="326" cy="108" r="52" fill="#1a1233" stroke="#2e1065" stroke-width="2" />
  <circle class="spin" cx="326" cy="108" r="52" fill="none" stroke="url(#ring)" stroke-width="4" stroke-dasharray="220 110" stroke-linecap="round" />
  <text x="326" y="108" text-anchor="middle" class="big">{info["total_contribs"]}</text>
  <text x="326" y="126" text-anchor="middle" class="cap">YEARLY</text>
</svg>
"""


def make_langs(info):
    langs = info["langs"]
    total = max(1, sum(c for _, c in langs))
    palette = ["#c084fc", "#8b5cf6", "#6366f1", "#e879f9", "#4c1d95"]

    cx, cy, r = 326, 108, 44
    circ = 2 * math.pi * r
    offset = 0.0
    arcs = ""
    legend = ""

    for i, (name, count) in enumerate(langs):
        col = palette[i % len(palette)]
        seg = circ * (count / total)
        arcs += (
            f'<circle cx="{cx}" cy="{cy}" r="{r}" fill="none" stroke="{col}" stroke-width="16" '
            f'stroke-dasharray="{seg:.2f} {circ - seg:.2f}" stroke-dashoffset="{-offset:.2f}" '
            f'transform="rotate(-90 {cx} {cy})" />'
        )
        offset += seg
        y = 74 + i * 26
        pct = round((count / total) * 100)
        legend += (
            f'<rect x="26" y="{y - 10}" width="11" height="11" rx="3" fill="{col}" />'
            f'<text x="45" y="{y}" class="lbl">{name}</text>'
            f'<text x="215" y="{y}" text-anchor="end" class="val">{pct}%</text>'
        )

    return f"""<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 430 200" width="100%" height="200">
  <defs>
    <linearGradient id="bg" x1="0%" y1="0%" x2="100%" y2="100%">
      <stop offset="0%" stop-color="#0d0b1a" />
      <stop offset="100%" stop-color="#151029" />
    </linearGradient>
  </defs>
  <style>
    .title {{ font-family: -apple-system, BlinkMacSystemFont, "Segoe UI", Helvetica, Arial, sans-serif; font-size: 19px; font-weight: 700; fill: #c084fc; }}
    .lbl {{ font-family: -apple-system, BlinkMacSystemFont, "Segoe UI", Helvetica, Arial, sans-serif; font-size: 13.5px; fill: #e9d5ff; }}
    .val {{ font-family: "JetBrains Mono", ui-monospace, Menlo, monospace; font-size: 12.5px; fill: #a78bfa; }}
  </style>
  <rect width="430" height="200" rx="12" fill="url(#bg)" stroke="#3b2566" stroke-width="1" />
  <text x="26" y="38" class="title">Top Languages by Repo</text>
  {legend}
  {arcs}
  <circle cx="{cx}" cy="{cy}" r="28" fill="#110d20" />
</svg>
"""


def main():
    os.makedirs(OUT_DIR, exist_ok=True)
    info = fetch_data()
    with open(os.path.join(OUT_DIR, "profile-details.svg"), "w") as f:
        f.write(make_profile_details(info))
    with open(os.path.join(OUT_DIR, "stats.svg"), "w") as f:
        f.write(make_stats(info))
    with open(os.path.join(OUT_DIR, "langs.svg"), "w") as f:
        f.write(make_langs(info))
    print("Generated telemetry SVGs for", info["login"])


if __name__ == "__main__":
    main()
