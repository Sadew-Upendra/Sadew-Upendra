import json
import os
import urllib.request
from collections import defaultdict

USERNAME = os.environ.get("GITHUB_USERNAME", "Sadew-Upendra")
TOKEN = os.environ.get("GITHUB_TOKEN")

if not TOKEN:
    raise RuntimeError("GITHUB_TOKEN is required")

LANG_COLORS = {
    # Core Application & Web
    "Java": "#b07219",
    "TypeScript": "#3178c6",
    "JavaScript": "#f1e05a",
    "Python": "#3572A5",
    "C#": "#178600",
    "PHP": "#4F5D95",
    "HTML": "#e34c26",
    "CSS": "#563d7c",
    "SCSS": "#c6538c",
    # Systems & Low-Level
    "C": "#555555",
    "C++": "#f34b7d",
    "Assembly": "#6E4C13",
    "Go": "#00ADD8",
    "Rust": "#dea584",
    # Mobile & JVM
    "Kotlin": "#A97BFF",
    "Dart": "#00B4AB",
    # DevOps, Infra & Data
    "HCL": "#844FBA",
    "Dockerfile": "#384d54",
    "Shell": "#89e051",
    "PowerShell": "#012456",
    "PLpgSQL": "#336790",
    "TSQL": "#e38c00",
    "YAML": "#cb171e",
    "Makefile": "#427819",
}

MONTH_NAMES = ["Jan", "Feb", "Mar", "Apr", "May", "Jun", "Jul", "Aug", "Sep", "Oct", "Nov", "Dec"]


def fetch_github_data():
    query = """
    query($login: String!) {
      user(login: $login) {
        followers { totalCount }
        repositories(first: 100, ownerAffiliations: OWNER, isFork: false, privacy: PUBLIC) {
          totalCount
          nodes {
            stargazerCount
            languages(first: 10, orderBy: { field: SIZE, direction: DESC }) {
              edges {
                size
                node { name color }
              }
            }
          }
        }
        contributionsCollection {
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
    payload = json.dumps({"query": query, "variables": {"login": USERNAME}}).encode("utf-8")
    req = urllib.request.Request(
        "https://api.github.com/graphql",
        data=payload,
        headers={
            "Authorization": f"Bearer {TOKEN}",
            "Content-Type": "application/json",
            "User-Agent": "GitHub-Stats-SVG-Generator",
        },
        method="POST",
    )

    with urllib.request.urlopen(req) as resp:
        data = json.loads(resp.read().decode("utf-8"))

    if "errors" in data:
        raise RuntimeError(json.dumps(data["errors"]))

    return data["data"]["user"]


def compute_stats(user):
    calendar = user["contributionsCollection"]["contributionCalendar"]
    days = [day for week in calendar["weeks"] for day in week["contributionDays"]]

    longest_streak = 0
    temp_streak = 0
    for d in days:
        if d["contributionCount"] > 0:
            temp_streak += 1
            longest_streak = max(longest_streak, temp_streak)
        else:
            temp_streak = 0

    current_streak = 0
    for i in range(len(days) - 1, -1, -1):
        if days[i]["contributionCount"] > 0:
            current_streak += 1
        elif i == len(days) - 1:
            continue
        else:
            break

    month_map = defaultdict(int)
    for d in days:
        ym = d["date"][:7]
        month_map[ym] += d["contributionCount"]

    last_12_months = sorted(month_map.items())[-12:]
    monthly = [
        {"label": MONTH_NAMES[int(ym.split("-")[1]) - 1], "count": count}
        for ym, count in last_12_months
    ]

    repos = user["repositories"]["nodes"]
    total_stars = sum(r["stargazerCount"] for r in repos)

    lang_bytes = defaultdict(int)
    colors = dict(LANG_COLORS)
    for repo in repos:
        for edge in repo["languages"]["edges"]:
            name = edge["node"]["name"]
            lang_bytes[name] += edge["size"]
            if edge["node"].get("color") and name not in colors:
                colors[name] = edge["node"]["color"]

    total_bytes = sum(lang_bytes.values()) or 1
    sorted_langs = sorted(lang_bytes.items(), key=lambda x: x[1], reverse=True)[:9]
    top_langs = [
        {
            "name": name,
            "pct": f"{(size / total_bytes) * 100:.1f}",
            "ratio": size / total_bytes,
            "color": colors.get(name, "#00B4D8"),
        }
        for name, size in sorted_langs
    ]

    return {
        "total_contributions": calendar["totalContributions"],
        "current_streak": current_streak,
        "longest_streak": longest_streak,
        "public_repos": user["repositories"]["totalCount"],
        "total_stars": total_stars,
        "followers": user["followers"]["totalCount"],
        "monthly": monthly,
        "top_langs": top_langs,
    }


def build_activity_svg(stats):
    kpis = [
        {"label": "Contributions", "value": stats["total_contributions"], "accent": "#3fb950"},
        {"label": "Current streak", "value": stats["current_streak"], "accent": "#00B4D8"},
        {"label": "Longest streak", "value": stats["longest_streak"], "accent": "#d29922"},
        {"label": "Public repos", "value": stats["public_repos"], "accent": "#a371f7"},
        {"label": "Stars earned", "value": stats["total_stars"], "accent": "#f778ba"},
        {"label": "Followers", "value": stats["followers"], "accent": "#58a6ff"},
    ]

    kpi_cards = []
    for i, k in enumerate(kpis):
        col = i % 3
        row = i // 3
        x = 28 + col * 134
        y = 78 + row * 92
        kpi_cards.append(f"""
        <g transform="translate({x}, {y})">
          <rect width="122" height="80" rx="10" fill="#161b22" stroke="#30363d" stroke-width="1"/>
          <rect x="14" y="14" width="16" height="3" rx="1.5" fill="{k['accent']}"/>
          <text x="14" y="46" fill="#f0f6fc" font-family="Segoe UI, Ubuntu, Sans-Serif" font-size="22" font-weight="700">{k['value']}</text>
          <text x="14" y="65" fill="#8b949e" font-family="Segoe UI, Ubuntu, Sans-Serif" font-size="11">{k['label']}</text>
        </g>""")

    max_count = max((m["count"] for m in stats["monthly"]), default=1) or 1
    chart_base_y = 230
    max_bar_h = 125

    bars = []
    for i, m in enumerate(stats["monthly"]):
        x = 468 + i * 33
        bar_h = max(round((m["count"] / max_count) * max_bar_h), 6 if m["count"] > 0 else 2)
        y = chart_base_y - bar_h
        bars.append(f"""
        <g>
          <text x="{x + 10}" y="{y - 6}" text-anchor="middle" fill="#8b949e" font-family="Segoe UI, Ubuntu, Sans-Serif" font-size="9">{m['count']}</text>
          <rect x="{x}" y="{y}" width="20" height="{bar_h}" rx="4" fill="url(#barGrad)"/>
          <text x="{x + 10}" y="{chart_base_y + 18}" text-anchor="middle" fill="#8b949e" font-family="Segoe UI, Ubuntu, Sans-Serif" font-size="10">{m['label']}</text>
        </g>""")

    return f"""<svg width="880" height="275" viewBox="0 0 880 275" fill="none" xmlns="http://www.w3.org/2000/svg">
  <defs>
    <linearGradient id="barGrad" x1="0" y1="0" x2="0" y2="1">
      <stop offset="0%" stop-color="#38bdf8"/>
      <stop offset="100%" stop-color="#0284c7"/>
    </linearGradient>
    <linearGradient id="topLine" x1="0" y1="0" x2="1" y2="0">
      <stop offset="0%" stop-color="#00B4D8"/>
      <stop offset="100%" stop-color="#0077b6"/>
    </linearGradient>
  </defs>

  <rect x="0.5" y="0.5" width="879" height="274" rx="14" fill="#0d1117" stroke="#30363d"/>
  <path d="M14 1 H866" stroke="url(#topLine)" stroke-width="2.5" stroke-linecap="round"/>

  <text x="28" y="38" fill="#f0f6fc" font-family="Segoe UI, Ubuntu, Sans-Serif" font-size="16" font-weight="700">GitHub Activity</text>
  <text x="28" y="56" fill="#8b949e" font-family="Segoe UI, Ubuntu, Sans-Serif" font-size="12">@{USERNAME}</text>
  <text x="852" y="38" text-anchor="end" fill="#8b949e" font-family="Segoe UI, Ubuntu, Sans-Serif" font-size="11">last 12 months</text>

  <line x1="462" y1="105" x2="855" y2="105" stroke="#21262d" stroke-width="1"/>
  <line x1="462" y1="147" x2="855" y2="147" stroke="#21262d" stroke-width="1"/>
  <line x1="462" y1="189" x2="855" y2="189" stroke="#21262d" stroke-width="1"/>
  <line x1="462" y1="230" x2="855" y2="230" stroke="#30363d" stroke-width="1"/>

  {''.join(kpi_cards)}
  {''.join(bars)}
</svg>"""


def build_languages_svg(stats):
    bar_width = 824
    current_x = 0
    segments = []
    for lang in stats["top_langs"]:
        w = max(round(lang["ratio"] * bar_width), 4)
        segments.append(f'<rect x="{current_x}" y="0" width="{w}" height="10" fill="{lang["color"]}"/>')
        current_x += w

    legend = []
    for i, lang in enumerate(stats["top_langs"]):
        col = i % 3
        row = i // 3
        x = 28 + col * 282
        y = 104 + row * 26
        legend.append(f"""
        <g transform="translate({x}, {y})">
          <circle cx="5" cy="-4" r="5" fill="{lang['color']}"/>
          <text x="18" y="0" fill="#c9d1d9" font-family="Segoe UI, Ubuntu, Sans-Serif" font-size="12" font-weight="600">{lang['name']}</text>
          <text x="255" y="0" text-anchor="end" fill="#8b949e" font-family="Segoe UI, Ubuntu, Sans-Serif" font-size="12">{lang['pct']}%</text>
        </g>""")

    rows_count = max(1, (len(stats["top_langs"]) + 2) // 3)
    svg_height = 100 + rows_count * 26

    return f"""<svg width="880" height="{svg_height}" viewBox="0 0 880 {svg_height}" fill="none" xmlns="http://www.w3.org/2000/svg">
  <defs>
    <clipPath id="barClip">
      <rect x="0" y="0" width="{bar_width}" height="10" rx="5"/>
    </clipPath>
    <linearGradient id="topLineLang" x1="0" y1="0" x2="1" y2="0">
      <stop offset="0%" stop-color="#00B4D8"/>
      <stop offset="100%" stop-color="#0077b6"/>
    </linearGradient>
  </defs>

  <rect x="0.5" y="0.5" width="879" height="{svg_height - 1}" rx="14" fill="#0d1117" stroke="#30363d"/>
  <path d="M14 1 H866" stroke="url(#topLineLang)" stroke-width="2.5" stroke-linecap="round"/>

  <text x="28" y="38" fill="#f0f6fc" font-family="Segoe UI, Ubuntu, Sans-Serif" font-size="16" font-weight="700">Top Languages</text>
  <text x="852" y="38" text-anchor="end" fill="#8b949e" font-family="Segoe UI, Ubuntu, Sans-Serif" font-size="11">by code size, public repos</text>

  <g transform="translate(28, 60)" clip-path="url(#barClip)">
    <rect x="0" y="0" width="{bar_width}" height="10" fill="#21262d"/>
    {''.join(segments)}
  </g>

  {''.join(legend)}
</svg>"""


def main():
    user = fetch_github_data()
    stats = compute_stats(user)

    os.makedirs("assets", exist_ok=True)
    with open("assets/github-activity.svg", "w", encoding="utf-8") as f:
        f.write(build_activity_svg(stats))
    with open("assets/top-languages.svg", "w", encoding="utf-8") as f:
        f.write(build_languages_svg(stats))

    print("Successfully generated assets/github-activity.svg and assets/top-languages.svg")


if __name__ == "__main__":
    main()
