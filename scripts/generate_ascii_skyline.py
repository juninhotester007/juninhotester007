#!/usr/bin/env python3
"""Gera assets/ascii-skyline.svg:
Skyline noturna autoral em arte ASCII com 3 camadas de parallax em travelling
lateral lento, prédios moldados por densidade de glifos, janelas cintilando,
antenas pulsantes e chuva diagonal sutil em verde fósforo sobre preto de terminal."""

import html
import os
import random

OUTPUT_PATH = os.environ.get("OUTPUT_PATH", "assets/ascii-skyline.svg")

WIDTH = 900
HEIGHT = 350
COLS = 112
CHAR_W = 8.0357
TILE_W = COLS * CHAR_W  # ~900px exato para loop contínuo sem emenda
ROW_H = 13.0
TOP_Y = 38.0
ROWS = 23  # 38 + 23*13 = 337px


def make_buildings(
    seed: int,
    min_w: int,
    max_w: int,
    min_h: int,
    max_h: int,
    gap_chance: float,
    antenna_chance: float,
    roof_styles: bool = True,
) -> list[dict]:
    """Gera uma sequência de prédios cobrindo exatamente COLS colunas sem emenda."""
    rng = random.Random(seed)
    buildings: list[dict] = []
    c = 0
    while c < COLS:
        if rng.random() < gap_chance and c > 0:
            gap = rng.randint(1, 3)
            c += gap
            continue
        remaining = COLS - c
        if remaining < min_w:
            break
        w = min(rng.randint(min_w, max_w), remaining)
        h = rng.randint(min_h, max_h)
        # Estilo do topo: plano, recuado (stepped), inclinado ou com antena
        style = "flat"
        if roof_styles and w >= 7:
            style = rng.choice(["flat", "stepped", "slanted_l", "slanted_r", "flat"])
        antenna = rng.random() < antenna_chance and w >= 5
        antenna_col = c + w // 2
        antenna_h = rng.randint(2, 4) if antenna else 0
        buildings.append(
            {
                "x": c,
                "w": w,
                "h": h,
                "style": style,
                "antenna": antenna,
                "antenna_col": antenna_col,
                "antenna_h": antenna_h,
            }
        )
        c += w + rng.choice([0, 0, 1])
    return buildings


def build_skyline_layer(
    seed: int,
    min_w: int,
    max_w: int,
    min_h: int,
    max_h: int,
    gap_chance: float,
    antenna_chance: float,
    edge_chars: str,
    body_chars: str,
    shadow_chars: str,
    edge_color: str,
    body_color: str,
    shadow_color: str,
    window_color: str,
    window_density: float,
    beacon_color: str | None = None,
) -> str:
    """Constrói uma camada de skyline ASCII + janelas cintilantes + antenas, duplicada em 2 tiles."""
    rng = random.Random(seed)
    buildings = make_buildings(
        seed=seed,
        min_w=min_w,
        max_w=max_w,
        min_h=min_h,
        max_h=max_h,
        gap_chance=gap_chance,
        antenna_chance=antenna_chance,
    )

    grid_edge = [[" "] * COLS for _ in range(ROWS)]
    grid_body = [[" "] * COLS for _ in range(ROWS)]
    grid_shadow = [[" "] * COLS for _ in range(ROWS)]

    lit_windows_static: list[tuple[int, int, str]] = []
    lit_windows_blink: list[tuple[int, int, str, float, float]] = []
    beacons: list[tuple[int, int, float]] = []

    bottom_row = ROWS - 2  # reserva última linha para reflexo do chão

    for b in buildings:
        x0 = b["x"]
        w = b["w"]
        h = b["h"]
        top_r = max(2, bottom_row - h)
        style = b["style"]

        # Antena no topo do prédio
        if b["antenna"]:
            ac = b["antenna_col"]
            ah = b["antenna_h"]
            tip_r = max(1, top_r - ah)
            for rr in range(tip_r + 1, top_r):
                if 0 <= rr < ROWS and 0 <= ac < COLS:
                    grid_edge[rr][ac] = "|"
            if beacon_color and 0 <= tip_r < ROWS and 0 <= ac < COLS:
                beacons.append((ac, tip_r, rng.uniform(0.0, 2.5)))

        for r in range(top_r, bottom_row + 1):
            # Recorte de telhado
            left = x0
            right = x0 + w - 1
            if style == "stepped" and r == top_r:
                left += 1
                right -= 1
            elif style == "slanted_l" and r < top_r + 2:
                left += (top_r + 2 - r)
            elif style == "slanted_r" and r < top_r + 2:
                right -= (top_r + 2 - r)

            if left > right:
                continue

            for c in range(left, right + 1):
                if not (0 <= c < COLS and 0 <= r < ROWS):
                    continue
                is_top = r == top_r
                is_side = c == left or c == right
                depth_from_top = r - top_r
                depth_from_right = right - c

                # Limpa camadas anteriores caso haja sobreposição
                grid_edge[r][c] = " "
                grid_body[r][c] = " "
                grid_shadow[r][c] = " "

                if is_top:
                    grid_edge[r][c] = edge_chars[(c + r) % len(edge_chars)]
                elif is_side:
                    grid_edge[r][c] = "|" if depth_from_top % 3 != 0 else edge_chars[c % len(edge_chars)]
                else:
                    # Grade interna de janelas (colunas e linhas espaçadas)
                    is_window_slot = (
                        depth_from_top >= 1
                        and depth_from_top % 2 == 1
                        and (c - left) % 2 == 1
                        and c < right
                    )
                    if is_window_slot and rng.random() < window_density:
                        wch = rng.choice(["▪", "▫", "■", ":"])
                        if rng.random() < 0.42:
                            lit_windows_blink.append(
                                (c, r, wch, rng.uniform(2.2, 6.0), rng.uniform(0.0, 5.0))
                            )
                        else:
                            lit_windows_static.append((c, r, wch))
                        grid_shadow[r][c] = " "
                    else:
                        # Sombreamento por densidade de glifos (lado direito mais denso)
                        if depth_from_right <= max(1, w // 3) or r >= bottom_row - 2:
                            grid_shadow[r][c] = shadow_chars[(c * 3 + r) % len(shadow_chars)]
                        else:
                            grid_body[r][c] = body_chars[(c + r * 2) % len(body_chars)]

    def render_grid(grid: list[list[str]], color: str) -> str:
        parts = []
        for r in range(ROWS):
            line = "".join(grid[r])
            if line.strip():
                y = TOP_Y + r * ROW_H
                parts.append(
                    f'<text x="0" y="{y:.1f}" fill="{color}" xml:space="preserve">{html.escape(line)}</text>'
                )
        return "\n".join(parts)

    # Janelas estáticas agrupadas por linha para manter o SVG super leve
    win_static_grid = [[" "] * COLS for _ in range(ROWS)]
    for c, r, ch in lit_windows_static:
        win_static_grid[r][c] = ch

    blink_parts = []
    for c, r, ch, dur, delay in lit_windows_blink:
        x = c * CHAR_W + CHAR_W * 0.5
        y = TOP_Y + r * ROW_H
        blink_parts.append(
            f'<text x="{x:.1f}" y="{y:.1f}" class="win-blink" fill="{window_color}" '
            f'text-anchor="middle" style="animation-duration:{dur:.2f}s;animation-delay:{delay:.2f}s;">'
            f"{html.escape(ch)}</text>"
        )

    beacon_parts = []
    if beacon_color:
        for c, r, delay in beacons:
            x = c * CHAR_W + CHAR_W * 0.5
            y = TOP_Y + r * ROW_H
            beacon_parts.append(
                f'<text x="{x:.1f}" y="{y:.1f}" class="beacon" fill="{beacon_color}" '
                f'text-anchor="middle" style="animation-delay:{delay:.2f}s;">✦</text>'
            )

    tile = "\n".join(
        [
            render_grid(grid_shadow, shadow_color),
            render_grid(grid_body, body_color),
            render_grid(grid_edge, edge_color),
            render_grid(win_static_grid, window_color),
            "\n".join(blink_parts),
            "\n".join(beacon_parts),
        ]
    )

    return (
        f'<g class="mono sky-text">\n'
        f"  <g>{tile}</g>\n"
        f'  <g transform="translate({TILE_W:.2f}, 0)">{tile}</g>\n'
        f"</g>"
    )


def build_stars() -> str:
    rng = random.Random(77)
    glyphs = [".", "·", ":", "+", "*"]
    out = []
    for i in range(60):
        x = rng.uniform(18, WIDTH - 18)
        y = rng.uniform(28, 138)
        ch = glyphs[i % len(glyphs)]
        dur = rng.uniform(2.4, 5.8)
        delay = rng.uniform(0.0, 4.5)
        color = "#00FF66" if ch in ("*", "+") else "#15803D"
        out.append(
            f'  <text x="{x:.1f}" y="{y:.1f}" class="mono star" font-size="11" '
            f'fill="{color}" style="animation-duration:{dur:.2f}s;animation-delay:{delay:.2f}s;">'
            f"{html.escape(ch)}</text>"
        )
    return "\n".join(out)


def build_rain_layer(seed: int, count: int, glyphs: str, color: str, opacity: float) -> str:
    """Chuva ASCII diagonal sutil duplicada verticalmente para queda contínua."""
    rng = random.Random(seed)
    drops = []
    for _ in range(count):
        x = rng.uniform(0, WIDTH + 80)
        y = rng.uniform(0, HEIGHT)
        ch = rng.choice(glyphs)
        drops.append(f'<text x="{x:.1f}" y="{y:.1f}" fill="{color}">{html.escape(ch)}</text>')
    tile = "\n".join(drops)
    return (
        f'<g class="mono" font-size="11" opacity="{opacity:.2f}">\n'
        f"  <g>{tile}</g>\n"
        f'  <g transform="translate(36, -{HEIGHT})">{tile}</g>\n'
        f"</g>"
    )


def build_ground_reflection() -> str:
    """Linha de reflexo úmido cintilante na base da skyline."""
    rng = random.Random(505)
    chars_1 = "".join(rng.choice("~=·-_:~· ") for _ in range(COLS))
    y = TOP_Y + (ROWS - 1) * ROW_H + 2
    return (
        f'<g class="mono sky-text" opacity="0.55">\n'
        f'  <text x="0" y="{y:.1f}" fill="#16A34A" xml:space="preserve">{html.escape(chars_1)}</text>\n'
        f'  <text x="{TILE_W:.2f}" y="{y:.1f}" fill="#16A34A" xml:space="preserve">{html.escape(chars_1)}</text>\n'
        f"</g>"
    )


def generate_svg() -> str:
    # Camada 1 — Torres distantes (glifos leves, travelling bem lento 56s)
    far_city = build_skyline_layer(
        seed=11,
        min_w=6,
        max_w=13,
        min_h=9,
        max_h=17,
        gap_chance=0.2,
        antenna_chance=0.45,
        edge_chars="_-~·:",
        body_chars="·.:░",
        shadow_chars=".:░;",
        edge_color="#166534",
        body_color="#0D3B22",
        shadow_color="#082415",
        window_color="#22C55E",
        window_density=0.22,
        beacon_color="#00FF66",
    )

    # Camada 2 — Prédios intermediários (densidade média, travelling 32s)
    mid_city = build_skyline_layer(
        seed=22,
        min_w=7,
        max_w=14,
        min_h=6,
        max_h=13,
        gap_chance=0.28,
        antenna_chance=0.32,
        edge_chars="=_~-+",
        body_chars="░▒:=+",
        shadow_chars="▒░#%=",
        edge_color="#22C55E",
        body_color="#14532D",
        shadow_color="#0A2E1A",
        window_color="#4ADE80",
        window_density=0.35,
        beacon_color="#86EFAC",
    )

    # Camada 3 — Primeiro plano denso com brilho verde fósforo (travelling 18s)
    near_city = build_skyline_layer(
        seed=33,
        min_w=8,
        max_w=15,
        min_h=3,
        max_h=8,
        gap_chance=0.36,
        antenna_chance=0.2,
        edge_chars="═▀=#+",
        body_chars="▓▒#%@",
        shadow_chars="█▓@#M",
        edge_color="#00FF66",
        body_color="#15803D",
        shadow_color="#0B351E",
        window_color="#00FF66",
        window_density=0.44,
        beacon_color=None,
    )

    stars_svg = build_stars()
    rain_back = build_rain_layer(seed=801, count=42, glyphs="/|·'", color="#22C55E", opacity=0.22)
    rain_front = build_rain_layer(seed=802, count=30, glyphs="/|·", color="#86EFAC", opacity=0.32)
    reflection = build_ground_reflection()

    return f"""<svg xmlns="http://www.w3.org/2000/svg" width="{WIDTH}" height="{HEIGHT}" viewBox="0 0 {WIDTH} {HEIGHT}" role="img" aria-label="Skyline noturna animada em arte ASCII verde fósforo em parallax com chuva sutil">
  <defs>
    <filter id="phosphor-glow" x="-10%" y="-10%" width="120%" height="120%">
      <feGaussianBlur stdDeviation="1.5" result="blur" />
      <feMerge>
        <feMergeNode in="blur" />
        <feMergeNode in="SourceGraphic" />
      </feMerge>
    </filter>

    <filter id="moon-glow" x="-20%" y="-20%" width="140%" height="140%">
      <feGaussianBlur stdDeviation="2.4" result="blur" />
      <feMerge>
        <feMergeNode in="blur" />
        <feMergeNode in="SourceGraphic" />
      </feMerge>
    </filter>

    <pattern id="crt-scanlines" width="4" height="4" patternUnits="userSpaceOnUse">
      <rect x="0" y="0" width="4" height="1" fill="#00FF66" opacity="0.045" />
    </pattern>

    <radialGradient id="sky-bg" cx="50%" cy="72%" r="68%">
      <stop offset="0%" stop-color="#072214" />
      <stop offset="55%" stop-color="#030E08" />
      <stop offset="100%" stop-color="#020504" />
    </radialGradient>

    <linearGradient id="bat-beam" x1="0%" y1="100%" x2="100%" y2="0%">
      <stop offset="0%" stop-color="#00FF66" stop-opacity="0.22" />
      <stop offset="55%" stop-color="#00FF66" stop-opacity="0.11" />
      <stop offset="100%" stop-color="#00FF66" stop-opacity="0.03" />
    </linearGradient>

    <clipPath id="stage-clip">
      <rect x="10" y="10" width="880" height="330" rx="6" />
    </clipPath>
  </defs>

  <style>
    .mono {{
      font-family: 'Fira Code', 'JetBrains Mono', 'Cascadia Code', 'Courier New', monospace;
    }}
    .sky-text {{
      font-size: 13px;
      letter-spacing: 0px;
    }}

    @keyframes materialize {{
      0% {{ opacity: 0; }}
      25% {{ opacity: 0.72; }}
      40% {{ opacity: 0.38; }}
      70% {{ opacity: 0.94; }}
      100% {{ opacity: 1; }}
    }}

    @keyframes pan-city {{
      from {{ transform: translateX(0px); }}
      to {{ transform: translateX(-{TILE_W:.2f}px); }}
    }}

    .layer-far {{
      animation: materialize 1.5s ease-out both, pan-city 58s linear infinite;
    }}
    .layer-mid {{
      animation: materialize 2.0s ease-out both, pan-city 34s linear infinite;
    }}
    .layer-near {{
      animation: materialize 2.4s ease-out both, pan-city 19s linear infinite;
    }}
    .layer-reflect {{
      animation: pan-city 19s linear infinite;
    }}

    @keyframes rain-fall {{
      from {{ transform: translate(0px, 0px); }}
      to {{ transform: translate(-36px, {HEIGHT}px); }}
    }}
    .rain-slow {{
      animation: rain-fall 3.1s linear infinite;
    }}
    .rain-fast {{
      animation: rain-fall 1.9s linear infinite;
    }}

    @keyframes twinkle {{
      0%, 100% {{ opacity: 0.14; }}
      45% {{ opacity: 0.95; }}
      70% {{ opacity: 0.35; }}
    }}
    .star {{
      animation: twinkle 3.6s ease-in-out infinite;
    }}

    @keyframes win-flicker {{
      0%, 42% {{ opacity: 1; }}
      45%, 68% {{ opacity: 0.12; }}
      72%, 100% {{ opacity: 0.95; }}
    }}
    .win-blink {{
      animation: win-flicker 4s steps(2, end) infinite;
    }}

    @keyframes beacon-pulse {{
      0%, 100% {{ opacity: 0.15; }}
      50% {{ opacity: 1; }}
    }}
    .beacon {{
      animation: beacon-pulse 1.8s ease-in-out infinite;
    }}

    @keyframes blink {{
      0%, 49% {{ opacity: 1; }}
      50%, 100% {{ opacity: 0; }}
    }}
    .cursor {{
      animation: blink 0.95s steps(1, end) infinite;
    }}

    /* ========== SURPRESAS IMPREVISÍVEIS (CICLOS LONGOS COM NÚMEROS PRIMOS) ========== */
    /* Ciclos primos (113s, 149s, 173s, 211s) impedem repetição previsível de ordem e intervalo */

    /* 1. Escalador balançando na teia — ciclo de 113s (~7s visível), começa aos 14s */
    @keyframes web-swing {{
      0% {{ opacity: 0; transform: rotate(68deg); }}
      0.8% {{ opacity: 1; transform: rotate(56deg); }}
      3.1% {{ opacity: 1; transform: rotate(0deg); }}
      5.5% {{ opacity: 1; transform: rotate(-60deg); }}
      6.4%, 100% {{ opacity: 0; transform: rotate(-72deg); }}
    }}
    .ee-web {{
      transform-origin: 460px 10px;
      opacity: 0;
      animation: web-swing 113s ease-in-out 14s infinite;
    }}

    /* 2. Sinal do morcego no céu + vigilante — ciclo de 149s (~9s visível), começa aos 47s */
    @keyframes bat-signal {{
      0% {{ opacity: 0; }}
      0.9% {{ opacity: 0.95; }}
      1.6% {{ opacity: 0.72; }}
      2.3% {{ opacity: 1; }}
      5.2% {{ opacity: 0.92; }}
      6.2%, 100% {{ opacity: 0; }}
    }}
    .ee-bat {{
      opacity: 0;
      animation: bat-signal 149s ease-in-out 47s infinite;
    }}

    /* 3. Herói voador supersônico — ciclo de 173s (~5.5s visível), começa aos 89s */
    @keyframes super-fly {{
      0% {{ opacity: 0; transform: translate(-180px, 240px) rotate(-12deg); }}
      0.4% {{ opacity: 1; transform: translate(-80px, 218px) rotate(-12deg); }}
      2.9% {{ opacity: 1; transform: translate(940px, 28px) rotate(-12deg); }}
      3.4%, 100% {{ opacity: 0; transform: translate(1040px, 10px) rotate(-12deg); }}
    }}
    .ee-super {{
      opacity: 0;
      animation: super-fly 173s linear 89s infinite;
    }}

    /* 4. OVNI ASCII silencioso — ciclo de 211s (~10s visível), começa aos 132s */
    @keyframes ufo-cruise {{
      0% {{ opacity: 0; transform: translate(940px, 68px); }}
      0.7% {{ opacity: 0.95; transform: translate(840px, 62px); }}
      1.8% {{ opacity: 0.95; transform: translate(560px, 76px); }}
      3.1% {{ opacity: 0.95; transform: translate(260px, 60px); }}
      4.3% {{ opacity: 0.9; transform: translate(-40px, 74px); }}
      4.9%, 100% {{ opacity: 0; transform: translate(-150px, 70px); }}
    }}
    .ee-ufo {{
      opacity: 0;
      animation: ufo-cruise 211s linear 132s infinite;
    }}
  </style>

  <!-- Moldura terminal -->
  <rect x="0" y="0" width="{WIDTH}" height="{HEIGHT}" rx="10" fill="#020504" />
  <rect x="10" y="10" width="880" height="330" rx="6" fill="url(#sky-bg)" stroke="#00FF66" stroke-width="2" />

  <g clip-path="url(#stage-clip)">
    <!-- Estrelas cintilantes -->
    <g filter="url(#phosphor-glow)">
{stars_svg}
    </g>

    <!-- Lua crescente em ASCII -->
    <g class="mono" font-size="11.5" fill="#4ADE80" filter="url(#moon-glow)" xml:space="preserve">
      <text x="772" y="48">  _.._  </text>
      <text x="772" y="61"> .'░ /  </text>
      <text x="772" y="74"> | ▒|   </text>
      <text x="772" y="87"> '._\\  </text>
    </g>

    <!-- Chuva distante sutil -->
    <g class="rain-slow">
      {rain_back}
    </g>

    <!-- Camada 1: Torres distantes (58s) -->
    <g class="layer-far" opacity="0.78">
      {far_city}
    </g>

    <!-- Surpresa 2: Holofote do morcego no céu -->
    <g class="ee-bat">
      <polygon points="210,340 432,52 572,102" fill="url(#bat-beam)" />
      <ellipse cx="502" cy="78" rx="64" ry="26" fill="#00FF66" opacity="0.13" filter="url(#moon-glow)" />
      <g class="mono" font-size="11.5" font-weight="700" fill="#00FF66" filter="url(#phosphor-glow)" xml:space="preserve">
        <text x="456" y="72"> _/\\   /\\_ </text>
        <text x="456" y="84">/   \\v/   \\</text>
        <text x="456" y="96"> \\_/\\_/\\_/ </text>
      </g>
    </g>

    <!-- Surpresa 3: Voador supersônico com capa cruzando o céu -->
    <g class="ee-super mono" font-size="11.5" font-weight="700" filter="url(#phosphor-glow)" xml:space="preserve">
      <text x="0" y="0" fill="#4ADE80">  · ─ ══ ~~~\\  </text>
      <text x="0" y="12" fill="#00FF66">─ ═══ ~~~~&gt;==o/</text>
      <text x="0" y="24" fill="#4ADE80">  · ─ ══ ~~~/  </text>
    </g>

    <!-- Surpresa 4: OVNI ASCII com feixe cintilante -->
    <g class="ee-ufo mono" font-size="11" filter="url(#phosphor-glow)" xml:space="preserve">
      <text x="0" y="0" fill="#86EFAC">   _.---._   </text>
      <text x="0" y="12" fill="#00FF66">.-' o o o '-.</text>
      <text x="0" y="24" fill="#4ADE80">'-----------'</text>
      <text x="0" y="36" fill="#22C55E" opacity="0.65">   ░ ▒ ▓ ░   </text>
      <text x="0" y="48" fill="#15803D" opacity="0.45">    ░ ▒ ░    </text>
    </g>

    <!-- Camada 2: Skyline intermediária (34s) -->
    <g class="layer-mid" opacity="0.94">
      {mid_city}
    </g>

    <!-- Surpresa 1: Escalador balançando na teia entre os prédios -->
    <g class="ee-web" filter="url(#phosphor-glow)">
      <line x1="460" y1="10" x2="460" y2="178" stroke="#86EFAC" stroke-width="1.3" stroke-dasharray="4 3" opacity="0.85" />
      <g class="mono" font-size="12" font-weight="700" fill="#00FF66" xml:space="preserve">
        <text x="444" y="186">  \\o/ </text>
        <text x="444" y="198">  /|\\ </text>
        <text x="444" y="210">  / &gt; </text>
      </g>
    </g>

    <!-- Camada 3: Primeiro plano verde fósforo (19s) -->
    <g class="layer-near" filter="url(#phosphor-glow)">
      {near_city}
    </g>

    <!-- Vigilante encapuzado observando a cidade durante o sinal -->
    <g class="ee-bat mono" font-size="12" font-weight="700" fill="#00FF66" filter="url(#phosphor-glow)" xml:space="preserve">
      <text x="164" y="286">  /^\\  </text>
      <text x="164" y="298"> /| |\\ </text>
      <text x="164" y="310">/ /|\\ \\</text>
    </g>

    <!-- Reflexo úmido na base -->
    <g class="layer-reflect">
      {reflection}
    </g>

    <!-- Chuva próxima sutil -->
    <g class="rain-fast">
      {rain_front}
    </g>

    <!-- Scanlines CRT -->
    <rect x="10" y="10" width="880" height="330" fill="url(#crt-scanlines)" />

    <!-- Prompt discreto -->
    <text x="26" y="34" class="mono" font-size="12" font-weight="700" fill="#00FF66" filter="url(#phosphor-glow)">juninhotester007@github:~$ <tspan class="cursor">█</tspan></text>
  </g>
</svg>
"""


def main() -> int:
    svg = generate_svg()
    os.makedirs(os.path.dirname(OUTPUT_PATH) or ".", exist_ok=True)
    with open(OUTPUT_PATH, "w", encoding="utf-8") as f:
        f.write(svg)
    print(f"[ascii-skyline] Skyline gerada em {OUTPUT_PATH} ({len(svg)} bytes)")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
