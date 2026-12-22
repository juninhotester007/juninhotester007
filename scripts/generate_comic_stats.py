#!/usr/bin/env python3
"""Gera o painel em estilo terminal verde fósforo + arte ASCII com linguagens e
estatísticas reais do GitHub (sem expor nomes ou código de projetos)."""

import datetime
import html
import json
import os
import sys
import urllib.error
import urllib.request

USERNAME = os.environ.get("GITHUB_USERNAME", "juninhotester007")
TOKEN = os.environ.get("METRICS_TOKEN", "").strip()
OUTPUT_PATH = os.environ.get("OUTPUT_PATH", "assets/comic-stats.svg")
SKIP_REPOS = {
    r.strip().lower()
    for r in os.environ.get("SKIP_REPOS", "").split(",")
    if r.strip()
}

GRAPHQL_URL = "https://api.github.com/graphql"

REPOS_QUERY = """
query ($login: String!, $cursor: String) {
  user(login: $login) {
    repositories(
      first: 100
      after: $cursor
      ownerAffiliations: [OWNER]
      isFork: false
      orderBy: { field: UPDATED_AT, direction: DESC }
    ) {
      totalCount
      pageInfo {
        hasNextPage
        endCursor
      }
      nodes {
        name
        isPrivate
        isArchived
        languages(first: 15, orderBy: { field: SIZE, direction: DESC }) {
          edges {
            size
            node {
              name
              color
            }
          }
        }
      }
    }
  }
}
"""

CONTRIB_QUERY = """
query ($login: String!) {
  user(login: $login) {
    contributionsCollection {
      totalCommitContributions
      restrictedContributionsCount
      totalPullRequestContributions
      totalIssueContributions
      contributionCalendar {
        totalContributions
        weeks {
          contributionDays {
            date
            contributionCount
            contributionLevel
          }
        }
      }
    }
  }
}
"""


def graphql_request(query: str, variables: dict) -> dict:
    payload = json.dumps({"query": query, "variables": variables}).encode("utf-8")
    req = urllib.request.Request(
        GRAPHQL_URL,
        data=payload,
        headers={
            "Authorization": f"Bearer {TOKEN}",
            "Content-Type": "application/json",
            "User-Agent": "ascii-profile-stats",
        },
        method="POST",
    )
    try:
        with urllib.request.urlopen(req, timeout=30) as resp:
            body = json.loads(resp.read().decode("utf-8"))
    except urllib.error.HTTPError as exc:
        err_body = exc.read().decode("utf-8", errors="replace")
        raise RuntimeError(f"GitHub API HTTP {exc.code}: {err_body}") from exc

    if "errors" in body:
        raise RuntimeError(f"GitHub GraphQL errors: {body['errors']}")
    return body["data"]


def fetch_all_data() -> dict:
    repos = []
    cursor = None
    while True:
        data = graphql_request(REPOS_QUERY, {"login": USERNAME, "cursor": cursor})
        repo_block = data["user"]["repositories"]
        repos.extend(repo_block["nodes"])
        page = repo_block["pageInfo"]
        if not page["hasNextPage"]:
            break
        cursor = page["endCursor"]

    contrib_data = graphql_request(CONTRIB_QUERY, {"login": USERNAME})
    cc = contrib_data["user"]["contributionsCollection"]

    lang_bytes: dict[str, int] = {}
    lang_repos: dict[str, int] = {}
    lang_colors: dict[str, str] = {}
    private_count = 0
    public_count = 0

    for repo in repos:
        if repo["name"].lower() in SKIP_REPOS:
            continue
        if repo.get("isPrivate"):
            private_count += 1
        else:
            public_count += 1
        for edge in repo["languages"]["edges"]:
            size = edge["size"]
            name = edge["node"]["name"]
            color = edge["node"]["color"] or "#00FF66"
            if size <= 0:
                continue
            lang_bytes[name] = lang_bytes.get(name, 0) + size
            lang_repos[name] = lang_repos.get(name, 0) + 1
            lang_colors[name] = color

    total_bytes = sum(lang_bytes.values())
    ranked = sorted(lang_bytes.items(), key=lambda kv: kv[1], reverse=True)
    languages = [
        {
            "name": name,
            "bytes": size,
            "pct": (size / total_bytes * 100.0) if total_bytes > 0 else 0.0,
            "repos": lang_repos[name],
            "color": lang_colors[name],
        }
        for name, size in ranked
    ]

    cal = cc["contributionCalendar"]
    all_days = [
        day for week in cal["weeks"] for day in week["contributionDays"]
    ]
    best_streak = 0
    running = 0
    for day in all_days:
        if day["contributionCount"] > 0:
            running += 1
            if running > best_streak:
                best_streak = running
        else:
            running = 0

    current_streak = 0
    for day in reversed(all_days):
        if day["contributionCount"] > 0:
            current_streak += 1
        elif current_streak == 0 and day == all_days[-1]:
            continue
        else:
            break

    print(
        f"[stats] Repos: {len(repos)} (públicos: {public_count}, privados: {private_count}) | "
        f"Linguagens: {len(languages)} | Contribuições: {cal['totalContributions']}"
    )

    return {
        "total_repos": private_count + public_count,
        "languages": languages,
        "total_contributions": cal["totalContributions"],
        "current_streak": current_streak,
        "best_streak": best_streak,
        "weeks": cal["weeks"][-20:],
    }


def make_ascii_bar(pct: float, width: int = 15) -> tuple[str, str]:
    filled = round((pct / 100.0) * width)
    if pct > 0 and filled == 0:
        filled = 1
    filled = min(width, filled)
    return ("█" * filled, "░" * (width - filled))


def format_number(n: int) -> str:
    return f"{n:,}".replace(",", ".")


def render_svg(stats: dict) -> str:
    brt = datetime.timezone(datetime.timedelta(hours=-3))
    now_str = datetime.datetime.now(brt).strftime("%d/%m/%Y %H:%M BRT")

    langs = stats["languages"][:10]
    unique_langs = len(stats["languages"])

    lang_rows_svg = []
    start_y = 92
    row_step = 31

    if not langs:
        lang_rows_svg.append(
            '<text x="34" y="120" class="mono" font-size="13" fill="#4ADE80">'
            'Nenhuma linguagem encontrada.</text>'
        )
    else:
        for idx, lang in enumerate(langs):
            y = start_y + idx * row_step
            delay = f"{idx * 0.08:.2f}s"
            name = html.escape(lang["name"][:12])
            color = html.escape(lang["color"])
            filled, empty = make_ascii_bar(lang["pct"], width=15)
            pct_str = f"{lang['pct']:5.1f}%"
            repo_label = f"{lang['repos']}p"
            lang_rows_svg.append(
                f'  <g class="lang-row" style="animation-delay: {delay};">\n'
                f'    <circle cx="34" cy="{y - 4}" r="4.5" fill="{color}" />\n'
                f'    <text x="48" y="{y}" class="mono" font-size="12.5" font-weight="700" fill="#ECFDF5">{name}</text>\n'
                f'    <text x="164" y="{y}" class="mono" font-size="12.5" xml:space="preserve">'
                f'<tspan fill="#166534">[</tspan>'
                f'<tspan fill="{color}">{filled}</tspan>'
                f'<tspan fill="#14532D">{empty}</tspan>'
                f'<tspan fill="#166534">]</tspan></text>\n'
                f'    <text x="378" y="{y}" class="mono" font-size="12" font-weight="700" fill="#00FF66" text-anchor="end">{pct_str}</text>\n'
                f'    <rect x="388" y="{y - 13}" width="44" height="17" rx="2" fill="#052E16" stroke="#16A34A" stroke-width="1" />\n'
                f'    <text x="410" y="{y - 1}" class="mono" font-size="10" font-weight="700" fill="#86EFAC" text-anchor="middle">{repo_label}</text>\n'
                f'  </g>'
            )

    level_map = {
        "NONE": ("·", "#14532D", False),
        "FIRST_QUARTILE": ("░", "#15803D", False),
        "SECOND_QUARTILE": ("▒", "#22C55E", False),
        "THIRD_QUARTILE": ("▓", "#4ADE80", False),
        "FOURTH_QUARTILE": ("█", "#00FF66", True),
    }
    heatmap_svg = []
    weeks = stats["weeks"]
    base_x = 534
    base_y = 264
    col_w = 16.5
    row_h = 16

    for w_idx, week in enumerate(weeks):
        days = week["contributionDays"]
        for d_idx, day in enumerate(days):
            char, color, hot = level_map.get(
                day["contributionLevel"], ("·", "#14532D", False)
            )
            x = base_x + w_idx * col_w
            y = base_y + d_idx * row_h
            cls = "mono hot-cell" if hot else "mono"
            heatmap_svg.append(
                f'  <text x="{x:.1f}" y="{y}" class="{cls}" font-size="13" fill="{color}" text-anchor="middle">{char}</text>'
            )

    return f"""<svg xmlns="http://www.w3.org/2000/svg" width="900" height="420" viewBox="0 0 900 420" role="img" aria-label="Linguagens e atividade em estilo terminal ASCII de {html.escape(USERNAME)}">
  <defs>
    <filter id="green-glow" x="-10%" y="-10%" width="120%" height="120%">
      <feGaussianBlur stdDeviation="1.4" result="blur" />
      <feMerge>
        <feMergeNode in="blur" />
        <feMergeNode in="SourceGraphic" />
      </feMerge>
    </filter>
    <pattern id="scanlines-stats" width="4" height="4" patternUnits="userSpaceOnUse">
      <rect x="0" y="0" width="4" height="1" fill="#00FF66" opacity="0.035" />
    </pattern>
    <linearGradient id="term-panel" x1="0%" y1="0%" x2="0%" y2="100%">
      <stop offset="0%" stop-color="#04150C" />
      <stop offset="100%" stop-color="#020805" />
    </linearGradient>
  </defs>

  <style>
    .mono {{
      font-family: 'Fira Code', 'JetBrains Mono', 'Cascadia Code', 'Courier New', monospace;
    }}
    .stat-num {{
      font-family: 'Fira Code', 'JetBrains Mono', 'Trebuchet MS', monospace;
      font-weight: 800;
    }}
    @keyframes fadeSlide {{
      from {{ opacity: 0; transform: translateX(-8px); }}
      to {{ opacity: 1; transform: translateX(0); }}
    }}
    .lang-row {{
      opacity: 0;
      animation: fadeSlide 0.5s ease-out forwards;
    }}
    @keyframes hotPulse {{
      0%, 100% {{ opacity: 1; }}
      50% {{ opacity: 0.35; }}
    }}
    .hot-cell {{
      animation: hotPulse 2.1s ease-in-out infinite;
    }}
  </style>

  <!-- Outer Frame -->
  <rect x="0" y="0" width="900" height="420" rx="10" fill="#020504" />

  <!-- ==================== LEFT PANEL: LANGUAGES ==================== -->
  <rect x="10" y="10" width="446" height="400" rx="6" fill="url(#term-panel)" stroke="#00FF66" stroke-width="2" />
  <rect x="12" y="12" width="442" height="396" rx="5" fill="url(#scanlines-stats)" />

  <text x="28" y="42" class="mono" font-size="13.5" font-weight="700" fill="#00FF66" filter="url(#green-glow)">&gt; LINGUAGENS</text>
  <text x="436" y="42" class="mono" font-size="11" font-weight="700" fill="#86EFAC" text-anchor="end">{unique_langs} total</text>
  <line x1="26" y1="54" x2="438" y2="54" stroke="#166534" stroke-width="1.2" />

{chr(10).join(lang_rows_svg)}

  <text x="28" y="394" class="mono" font-size="10" fill="#4ADE80" opacity="0.7">[█] proporção  •  [Np] repositórios</text>

  <!-- ==================== RIGHT PANEL: STATS + ASCII RADAR ==================== -->
  <rect x="468" y="10" width="422" height="400" rx="6" fill="url(#term-panel)" stroke="#00FF66" stroke-width="2" />
  <rect x="470" y="12" width="418" height="396" rx="5" fill="url(#scanlines-stats)" />

  <text x="486" y="42" class="mono" font-size="13.5" font-weight="700" fill="#00FF66" filter="url(#green-glow)">&gt; ATIVIDADE</text>
  <text x="872" y="42" class="mono" font-size="10.5" fill="#86EFAC" text-anchor="end">{now_str}</text>
  <line x1="484" y1="54" x2="874" y2="54" stroke="#166534" stroke-width="1.2" />

  <!-- 2x2 Metric Boxes -->
  <rect x="484" y="72" width="188" height="62" rx="4" fill="#031A0F" stroke="#16A34A" stroke-width="1.6" />
  <text x="498" y="92" class="mono" font-size="10.5" font-weight="700" fill="#86EFAC">CONTRIBUIÇÕES (1 ANO)</text>
  <text x="498" y="122" class="stat-num" font-size="24" fill="#00FF66" filter="url(#green-glow)">{format_number(stats["total_contributions"])}</text>

  <rect x="686" y="72" width="188" height="62" rx="4" fill="#031A0F" stroke="#16A34A" stroke-width="1.6" />
  <text x="700" y="92" class="mono" font-size="10.5" font-weight="700" fill="#86EFAC">REPOSITÓRIOS</text>
  <text x="700" y="122" class="stat-num" font-size="24" fill="#4ADE80">{format_number(stats["total_repos"])}</text>

  <rect x="484" y="148" width="188" height="62" rx="4" fill="#031A0F" stroke="#16A34A" stroke-width="1.6" />
  <text x="498" y="168" class="mono" font-size="10.5" font-weight="700" fill="#86EFAC">SEQUÊNCIA</text>
  <text x="498" y="198" class="stat-num" font-size="21" fill="#00FF66">{stats["current_streak"]}d <tspan font-size="13" fill="#86EFAC">(máx {stats["best_streak"]}d)</tspan></text>

  <rect x="686" y="148" width="188" height="62" rx="4" fill="#031A0F" stroke="#16A34A" stroke-width="1.6" />
  <text x="700" y="168" class="mono" font-size="10.5" font-weight="700" fill="#86EFAC">LINGUAGENS</text>
  <text x="700" y="198" class="stat-num" font-size="24" fill="#4ADE80">{unique_langs}</text>

  <!-- ASCII Activity Heatmap -->
  <rect x="484" y="226" width="390" height="150" rx="4" fill="#020A06" stroke="#16A34A" stroke-width="1.5" />
  <text x="496" y="244" class="mono" font-size="10.5" font-weight="700" fill="#00FF66">ÚLTIMAS 20 SEMANAS</text>
  <text x="496" y="264" class="mono" font-size="9.5" fill="#4ADE80" opacity="0.7">Dom</text>
  <text x="496" y="296" class="mono" font-size="9.5" fill="#4ADE80" opacity="0.7">Ter</text>
  <text x="496" y="328" class="mono" font-size="9.5" fill="#4ADE80" opacity="0.7">Qui</text>
  <text x="496" y="360" class="mono" font-size="9.5" fill="#4ADE80" opacity="0.7">Sáb</text>

  <g filter="url(#green-glow)">
{chr(10).join(heatmap_svg)}
  </g>

  <text x="486" y="394" class="mono" font-size="10" fill="#4ADE80" opacity="0.75">Intensidade: <tspan fill="#14532D">·</tspan> <tspan fill="#15803D">░</tspan> <tspan fill="#22C55E">▒</tspan> <tspan fill="#4ADE80">▓</tspan> <tspan fill="#00FF66">█</tspan></text>
</svg>
"""


def main() -> int:
    if not TOKEN:
        print("ERRO: variável de ambiente METRICS_TOKEN não definida.", file=sys.stderr)
        return 1
    stats = fetch_all_data()
    svg = render_svg(stats)
    os.makedirs(os.path.dirname(OUTPUT_PATH) or ".", exist_ok=True)
    with open(OUTPUT_PATH, "w", encoding="utf-8") as f:
        f.write(svg)
    print(f"[stats] SVG gerado com sucesso em {OUTPUT_PATH}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
