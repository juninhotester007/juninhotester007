#!/usr/bin/env python3
"""Gera o painel em quadrinhos com estética terminal verde fósforo + arte ASCII
animada usando dados reais do GitHub (repositórios públicos + privados,
sem expor nomes ou código de projetos privados)."""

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
            "User-Agent": "comic-ascii-profile-stats",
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
        f"[comic-stats] Repos carregados: {len(repos)} "
        f"(públicos: {public_count}, privados: {private_count}) | "
        f"Linguagens únicas: {len(languages)} | "
        f"Contribuições no ano: {cal['totalContributions']}"
    )
    if private_count == 0:
        print(
            "[comic-stats] AVISO: 0 repositórios privados lidos. "
            "Verifique se o METRICS_TOKEN possui o escopo 'repo' marcado."
        )

    return {
        "total_repos": private_count + public_count,
        "private_repos": private_count,
        "public_repos": public_count,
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
    start_y = 120
    row_step = 30

    if not langs:
        lang_rows_svg.append(
            '<text x="34" y="150" class="mono" font-size="13" fill="#4ADE80">'
            'Nenhuma linguagem encontrada ainda.</text>'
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
                f'    <circle cx="34" cy="{y - 4}" r="4.8" fill="{color}" stroke="#000000" stroke-width="1.3" />\n'
                f'    <text x="48" y="{y}" class="mono" font-size="12.5" font-weight="700" fill="#ECFDF5">{name}</text>\n'
                f'    <text x="164" y="{y}" class="mono" font-size="12.5" xml:space="preserve">'
                f'<tspan fill="#166534">[</tspan>'
                f'<tspan fill="{color}">{filled}</tspan>'
                f'<tspan fill="#14532D">{empty}</tspan>'
                f'<tspan fill="#166534">]</tspan></text>\n'
                f'    <text x="378" y="{y}" class="mono" font-size="12" font-weight="700" fill="#00FF66" text-anchor="end">{pct_str}</text>\n'
                f'    <rect x="388" y="{y - 13}" width="44" height="17" rx="2" fill="#052E16" stroke="#16A34A" stroke-width="1.2" />\n'
                f'    <text x="410" y="{y - 1}" class="mono" font-size="10" font-weight="700" fill="#86EFAC" text-anchor="middle">{repo_label}</text>\n'
                f'  </g>'
            )

    # Radar ASCII verde fósforo das últimas 20 semanas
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
    base_y = 286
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

    return f"""<svg xmlns="http://www.w3.org/2000/svg" width="900" height="456" viewBox="0 0 900 456" role="img" aria-label="Painel em quadrinhos ASCII verde fósforo com linguagens e estatísticas de trabalho de {html.escape(USERNAME)}">
  <defs>
    <filter id="green-glow" x="-10%" y="-10%" width="120%" height="120%">
      <feGaussianBlur stdDeviation="1.4" result="blur" />
      <feMerge>
        <feMergeNode in="blur" />
        <feMergeNode in="SourceGraphic" />
      </feMerge>
    </filter>
    <pattern id="halftone-green" width="10" height="10" patternUnits="userSpaceOnUse">
      <circle cx="3" cy="3" r="1.2" fill="#064E3B" opacity="0.5" />
    </pattern>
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
    .comic-title {{
      font-family: 'Impact', 'Arial Black', 'Trebuchet MS', sans-serif;
      font-weight: 900;
      letter-spacing: 1.5px;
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
    @keyframes badgeBounce {{
      0%, 100% {{ transform: scale(1) rotate(-6deg); }}
      50% {{ transform: scale(1.07) rotate(-2deg); }}
    }}
    .live-burst {{
      transform-origin: 844px 414px;
      animation: badgeBounce 2.2s ease-in-out infinite;
    }}
  </style>

  <!-- Outer Terminal Comic Frame -->
  <rect x="0" y="0" width="900" height="456" rx="10" fill="#020504" />
  <rect x="4" y="4" width="892" height="448" rx="8" fill="none" stroke="#00FF66" stroke-width="2.5" opacity="0.85" />

  <!-- Top Comic Strip -->
  <rect x="17" y="15" width="872" height="28" rx="2" fill="#000000" />
  <rect x="14" y="12" width="872" height="28" rx="2" fill="#00FF66" stroke="#000000" stroke-width="2.5" />
  <text x="26" y="30" class="mono" font-size="11.5" font-weight="700" fill="#020806">★ EDIÇÃO #02 • TELEMETRIA REAL (PÚBLICO + PRIVADO)</text>
  <text x="874" y="30" class="mono" font-size="11" font-weight="700" fill="#020806" text-anchor="end">SYNC: {now_str}</text>

  <!-- ==================== LEFT PANEL: LANGUAGES ==================== -->
  <rect x="18" y="56" width="440" height="386" rx="4" fill="#000000" />
  <rect x="14" y="52" width="440" height="386" rx="4" fill="url(#term-panel)" stroke="#00FF66" stroke-width="2" />
  <rect x="16" y="54" width="436" height="382" rx="3" fill="url(#halftone-green)" />
  <rect x="16" y="54" width="436" height="382" rx="3" fill="url(#scanlines-stats)" />

  <!-- Panel Header -->
  <rect x="27" y="65" width="414" height="28" fill="#000000" />
  <rect x="24" y="62" width="414" height="28" fill="#052E16" stroke="#00FF66" stroke-width="2" />
  <text x="36" y="81" class="comic-title" font-size="15" fill="#00FF66" filter="url(#green-glow)">&gt; ARSENAL DE LINGUAGENS</text>
  <text x="428" y="80" class="mono" font-size="10.5" font-weight="700" fill="#86EFAC" text-anchor="end">{unique_langs} DETECTADAS</text>

  <!-- Language Rows -->
{chr(10).join(lang_rows_svg)}

  <!-- Footer legend inside left panel -->
  <text x="28" y="424" class="mono" font-size="10" fill="#4ADE80" opacity="0.75">[█] proporção em código  •  [Np] nº de projetos com a linguagem</text>

  <!-- ==================== RIGHT PANEL: STATS + ASCII HEATMAP ==================== -->
  <rect x="472" y="56" width="414" height="386" rx="4" fill="#000000" />
  <rect x="468" y="52" width="414" height="386" rx="4" fill="url(#term-panel)" stroke="#00FF66" stroke-width="2" />
  <rect x="470" y="54" width="410" height="382" rx="3" fill="url(#halftone-green)" />
  <rect x="470" y="54" width="410" height="382" rx="3" fill="url(#scanlines-stats)" />

  <!-- Panel Header -->
  <rect x="481" y="65" width="388" height="28" fill="#000000" />
  <rect x="478" y="62" width="388" height="28" fill="#052E16" stroke="#00FF66" stroke-width="2" />
  <text x="490" y="81" class="comic-title" font-size="15" fill="#00FF66" filter="url(#green-glow)">&gt; DIÁRIO DE BATALHA</text>
  <text x="856" y="80" class="mono" font-size="10.5" font-weight="700" fill="#86EFAC" text-anchor="end">ÚLTIMO ANO</text>

  <!-- 2x2 Terminal Comic Stat Boxes -->
  <!-- Box 1: Contributions -->
  <rect x="483" y="107" width="186" height="58" rx="3" fill="#000000" />
  <rect x="480" y="104" width="186" height="58" rx="3" fill="#031A0F" stroke="#16A34A" stroke-width="2" />
  <text x="492" y="122" class="mono" font-size="10.5" font-weight="700" fill="#86EFAC">CONTRIBUIÇÕES</text>
  <text x="492" y="150" class="comic-title" font-size="25" fill="#00FF66" filter="url(#green-glow)">{format_number(stats["total_contributions"])}</text>

  <!-- Box 2: Total Repositories -->
  <rect x="683" y="107" width="186" height="58" rx="3" fill="#000000" />
  <rect x="680" y="104" width="186" height="58" rx="3" fill="#031A0F" stroke="#16A34A" stroke-width="2" />
  <text x="692" y="122" class="mono" font-size="10.5" font-weight="700" fill="#86EFAC">PROJETOS ATIVOS</text>
  <text x="692" y="150" class="comic-title" font-size="25" fill="#4ADE80">{format_number(stats["total_repos"])}</text>

  <!-- Box 3: Streak -->
  <rect x="483" y="177" width="186" height="58" rx="3" fill="#000000" />
  <rect x="480" y="174" width="186" height="58" rx="3" fill="#031A0F" stroke="#16A34A" stroke-width="2" />
  <text x="492" y="192" class="mono" font-size="10.5" font-weight="700" fill="#86EFAC">SEQUÊNCIA (RECORDE)</text>
  <text x="492" y="220" class="comic-title" font-size="22" fill="#00FF66">{stats["current_streak"]}d <tspan font-size="14" fill="#86EFAC">({stats["best_streak"]}d max)</tspan></text>

  <!-- Box 4: Unique Languages -->
  <rect x="683" y="177" width="186" height="58" rx="3" fill="#000000" />
  <rect x="680" y="174" width="186" height="58" rx="3" fill="#031A0F" stroke="#16A34A" stroke-width="2" />
  <text x="692" y="192" class="mono" font-size="10.5" font-weight="700" fill="#86EFAC">LINGUAGENS</text>
  <text x="692" y="220" class="comic-title" font-size="25" fill="#4ADE80">{unique_langs}</text>

  <!-- ASCII Heatmap Container -->
  <rect x="483" y="249" width="386" height="148" rx="3" fill="#000000" />
  <rect x="480" y="246" width="386" height="148" rx="3" fill="#020A06" stroke="#00FF66" stroke-width="1.8" />
  <text x="492" y="264" class="mono" font-size="10.5" font-weight="700" fill="#00FF66">RADAR ASCII DE ATIVIDADE (20 SEMANAS)</text>
  <text x="492" y="286" class="mono" font-size="9.5" fill="#4ADE80" opacity="0.7">Dom</text>
  <text x="492" y="318" class="mono" font-size="9.5" fill="#4ADE80" opacity="0.7">Ter</text>
  <text x="492" y="350" class="mono" font-size="9.5" fill="#4ADE80" opacity="0.7">Qui</text>
  <text x="492" y="382" class="mono" font-size="9.5" fill="#4ADE80" opacity="0.7">Sáb</text>

  <g filter="url(#green-glow)">
{chr(10).join(heatmap_svg)}
  </g>

  <!-- Bottom note + Mini Comic Starburst -->
  <text x="482" y="421" class="mono" font-size="10" fill="#4ADE80" opacity="0.85">Densidade: <tspan fill="#14532D">·</tspan> <tspan fill="#15803D">░</tspan> <tspan fill="#22C55E">▒</tspan> <tspan fill="#4ADE80">▓</tspan> <tspan fill="#00FF66">█</tspan>  •  Sigilo privado garantido</text>

  <g class="live-burst">
    <polygon points="844,390 852,404 868,400 860,414 872,426 856,426 844,438 836,426 820,426 828,414 820,400 836,404" fill="#00FF66" stroke="#000000" stroke-width="2" />
    <text x="844" y="418" class="comic-title" font-size="10.5" fill="#020806" text-anchor="middle">LIVE!</text>
  </g>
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
    print(f"[comic-stats] SVG gerado com sucesso em {OUTPUT_PATH}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
