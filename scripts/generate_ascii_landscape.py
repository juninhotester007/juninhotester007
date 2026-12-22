#!/usr/bin/env python3
"""Gera assets/ascii-landscape.svg:
Uma paisagem artística construída em caracteres ASCII cintilantes, brilho verde
fósforo sobre preto de terminal, com a densidade dos glifos moldando 3 camadas
de colinas em travelling lateral lento (loop contínuo perfeito) e moldura HQ."""

import html
import math
import os
import random

OUTPUT_PATH = os.environ.get("OUTPUT_PATH", "assets/ascii-landscape.svg")

WIDTH = 900
HEIGHT = 360
# Tile de 900px com 112 colunas (~8px por caractere) para loop horizontal perfeito
COLS = 112
CHAR_W = 8.0357
TILE_W = COLS * CHAR_W  # ~900.0px
ROW_H = 13.0
TOP_Y = 56.0
ROWS = 21  # 56 + 21*13 = 329px (cabe folgado com faixa topo e legenda rodapé)


def periodic_height(col: int, harmonics: list[tuple[int, float, float]], base: float) -> float:
    """Calcula altura periódica em linhas (0 = topo, ROWS = base) sem emenda nas bordas."""
    t = 2.0 * math.pi * (col / COLS)
    val = base
    for freq, amp, phase in harmonics:
        val += amp * math.sin(freq * t + phase)
    return val


def build_terrain_layer(
    harmonics: list[tuple[int, float, float]],
    base: float,
    crest_chars: str,
    slope_chars: str,
    body_chars: str,
    deep_chars: str,
    crest_color: str,
    mid_color: str,
    deep_color: str,
    seed: int,
) -> str:
    """Constrói uma camada de colinas ASCII (duplicada em x=0 e x=TILE_W para travelling infinito)."""
    rng = random.Random(seed)
    heights = [periodic_height(c, harmonics, base) for c in range(COLS)]

    lines_crest: list[str] = []
    lines_mid: list[str] = []
    lines_deep: list[str] = []

    for r in range(ROWS):
        row_crest = [" "] * COLS
        row_mid = [" "] * COLS
        row_deep = [" "] * COLS
        for c in range(COLS):
            h = heights[c]
            depth = r - h
            if depth < -0.25:
                continue
            # Inclinação local para variar a densidade dos glifos nas encostas
            slope = heights[(c + 1) % COLS] - heights[(c - 1) % COLS]
            if depth < 1.05:
                # Crista iluminada da colina
                if slope < -0.18:
                    ch = "/"
                elif slope > 0.18:
                    ch = "\\"
                else:
                    ch = crest_chars[(c + r + rng.randint(0, 1)) % len(crest_chars)]
                row_crest[c] = ch
            elif depth < 3.6:
                # Encosta média: densidade intermediária moldando relevo
                idx = int((depth * 2.1 + abs(slope) * 4 + c * 0.37)) % len(slope_chars)
                row_mid[c] = slope_chars[idx]
            elif depth < 7.2:
                idx = int((depth * 1.7 + c * 0.53 + r)) % len(body_chars)
                row_mid[c] = body_chars[idx]
            else:
                idx = int((c * 0.71 + r * 1.3)) % len(deep_chars)
                row_deep[c] = deep_chars[idx]

        y = TOP_Y + r * ROW_H
        s_crest = "".join(row_crest)
        s_mid = "".join(row_mid)
        s_deep = "".join(row_deep)

        if s_crest.strip():
            lines_crest.append(
                f'<text x="0" y="{y:.1f}" fill="{crest_color}" xml:space="preserve">{html.escape(s_crest)}</text>'
            )
        if s_mid.strip():
            lines_mid.append(
                f'<text x="0" y="{y:.1f}" fill="{mid_color}" xml:space="preserve">{html.escape(s_mid)}</text>'
            )
        if s_deep.strip():
            lines_deep.append(
                f'<text x="0" y="{y:.1f}" fill="{deep_color}" xml:space="preserve">{html.escape(s_deep)}</text>'
            )

    tile_content = (
        "\n".join(lines_deep) + "\n" + "\n".join(lines_mid) + "\n" + "\n".join(lines_crest)
    )
    return (
        f'<g class="mono terrain-text">\n'
        f'  <g>{tile_content}</g>\n'
        f'  <g transform="translate({TILE_W:.2f}, 0)">{tile_content}</g>\n'
        f"</g>"
    )


def build_sky_stars() -> str:
    """Estrelas e partículas ASCII cintilando no céu de terminal."""
    rng = random.Random(42)
    glyphs = [".", "·", ":", "+", "*", "✦", "`", "'"]
    out = []
    for i in range(68):
        x = rng.uniform(22, WIDTH - 22)
        y = rng.uniform(62, 168)
        ch = glyphs[i % len(glyphs)]
        dur = rng.uniform(2.2, 5.4)
        delay = rng.uniform(0.0, 4.0)
        color = "#00FF66" if ch in ("*", "✦", "+") else "#16A34A"
        size = 12 if ch in ("*", "✦") else 11
        out.append(
            f'  <text x="{x:.1f}" y="{y:.1f}" class="mono star" font-size="{size}" '
            f'fill="{color}" style="animation-duration:{dur:.2f}s;animation-delay:{delay:.2f}s;">'
            f"{html.escape(ch)}</text>"
        )
    return "\n".join(out)


def build_shimmer_sparks() -> str:
    """Glifos sutis cintilando sobre as cristas (efeito cintilante ao aparecer)."""
    rng = random.Random(99)
    glyphs = ["·", ":", "+", "*", "~", "░"]
    out = []
    for i in range(36):
        x = rng.uniform(26, WIDTH - 26)
        y = rng.uniform(165, 310)
        ch = glyphs[i % len(glyphs)]
        dur = rng.uniform(1.8, 4.2)
        delay = rng.uniform(0.0, 3.5)
        out.append(
            f'  <text x="{x:.1f}" y="{y:.1f}" class="mono glint" font-size="12" '
            f'fill="#86EFAC" style="animation-duration:{dur:.2f}s;animation-delay:{delay:.2f}s;">'
            f"{html.escape(ch)}</text>"
        )
    return "\n".join(out)


def generate_svg() -> str:
    # Camada 1 (fundo — montanhas distantes, glifos leves, travelling bem lento)
    far_hills = build_terrain_layer(
        harmonics=[(1, 2.2, 0.4), (2, 1.4, 1.7), (3, 0.7, 2.9)],
        base=9.2,
        crest_chars="·:-~^.",
        slope_chars="·.:-`~",
        body_chars=".:;~-:",
        deep_chars=":::;;;",
        crest_color="#22C55E",
        mid_color="#14532D",
        deep_color="#0A2E1A",
        seed=101,
    )

    # Camada 2 (meio — colinas onduladas, densidade média, travelling moderado)
    mid_hills = build_terrain_layer(
        harmonics=[(1, 1.9, 2.1), (2, 1.6, 0.3), (4, 0.55, 1.1)],
        base=12.8,
        crest_chars="~^+=*:",
        slope_chars=":=+*~░",
        body_chars="+*%▒░=",
        deep_chars="▒░%#+=",
        crest_color="#4ADE80",
        mid_color="#16A34A",
        deep_color="#0D3B22",
        seed=202,
    )

    # Camada 3 (primeiro plano — colinas densas com brilho verde fósforo, travelling mais próximo)
    near_hills = build_terrain_layer(
        harmonics=[(1, 1.5, 4.2), (2, 1.1, 2.5), (3, 0.65, 0.7)],
        base=16.4,
        crest_chars="*^#%+=~",
        slope_chars="#%&=+*▒",
        body_chars="@#%&WM▓",
        deep_chars="█▓@#%M",
        crest_color="#00FF66",
        mid_color="#22C55E",
        deep_color="#0F5132",
        seed=303,
    )

    stars_svg = build_sky_stars()
    sparks_svg = build_shimmer_sparks()

    return f"""<svg xmlns="http://www.w3.org/2000/svg" width="{WIDTH}" height="{HEIGHT}" viewBox="0 0 {WIDTH} {HEIGHT}" role="img" aria-label="Paisagem animada em arte ASCII verde fósforo sobre preto de terminal com colinas em travelling lateral lento">
  <defs>
    <!-- Brilho fósforo verde de monitor CRT -->
    <filter id="phosphor-glow" x="-10%" y="-10%" width="120%" height="120%">
      <feGaussianBlur stdDeviation="1.6" result="blur" />
      <feMerge>
        <feMergeNode in="blur" />
        <feMergeNode in="SourceGraphic" />
      </feMerge>
    </filter>

    <filter id="soft-glow" x="-15%" y="-15%" width="130%" height="130%">
      <feGaussianBlur stdDeviation="2.6" result="blur" />
      <feMerge>
        <feMergeNode in="blur" />
        <feMergeNode in="SourceGraphic" />
      </feMerge>
    </filter>

    <!-- Scanlines sutis de terminal CRT -->
    <pattern id="crt-scanlines" width="4" height="4" patternUnits="userSpaceOnUse">
      <rect x="0" y="0" width="4" height="1" fill="#00FF66" opacity="0.045" />
    </pattern>

    <!-- Fundo preto de terminal com vinheta verde-escura -->
    <radialGradient id="terminal-bg" cx="50%" cy="42%" r="65%">
      <stop offset="0%" stop-color="#061910" />
      <stop offset="60%" stop-color="#030D08" />
      <stop offset="100%" stop-color="#020504" />
    </radialGradient>

    <clipPath id="stage-clip">
      <rect x="14" y="48" width="872" height="298" rx="3" />
    </clipPath>
  </defs>

  <style>
    .mono {{
      font-family: 'Fira Code', 'JetBrains Mono', 'Cascadia Code', 'Courier New', monospace;
    }}
    .comic-title {{
      font-family: 'Impact', 'Arial Black', 'Trebuchet MS', sans-serif;
      font-weight: 900;
      letter-spacing: 1.8px;
    }}
    .terrain-text {{
      font-size: 13px;
      letter-spacing: 0px;
    }}

    /* Aparição cintilante inicial (materialize) */
    @keyframes materialize {{
      0% {{ opacity: 0; }}
      20% {{ opacity: 0.7; }}
      35% {{ opacity: 0.35; }}
      60% {{ opacity: 0.92; }}
      75% {{ opacity: 0.65; }}
      100% {{ opacity: 1; }}
    }}

    /* Travelling lateral lento contínuo (3 velocidades de parallax) */
    @keyframes pan-far {{
      from {{ transform: translateX(0px); }}
      to {{ transform: translateX(-{TILE_W:.2f}px); }}
    }}
    @keyframes pan-mid {{
      from {{ transform: translateX(0px); }}
      to {{ transform: translateX(-{TILE_W:.2f}px); }}
    }}
    @keyframes pan-near {{
      from {{ transform: translateX(0px); }}
      to {{ transform: translateX(-{TILE_W:.2f}px); }}
    }}

    .layer-far {{
      animation: materialize 1.6s ease-out both, pan-far 54s linear infinite;
    }}
    .layer-mid {{
      animation: materialize 2.1s ease-out both, pan-mid 32s linear infinite;
    }}
    .layer-near {{
      animation: materialize 2.6s ease-out both, pan-near 18s linear infinite;
    }}

    @keyframes twinkle {{
      0%, 100% {{ opacity: 0.12; }}
      45% {{ opacity: 0.95; }}
      65% {{ opacity: 0.4; }}
    }}
    .star {{
      animation: twinkle 3.2s ease-in-out infinite;
    }}

    @keyframes shimmer {{
      0%, 100% {{ opacity: 0; }}
      50% {{ opacity: 0.9; }}
    }}
    .glint {{
      animation: shimmer 2.6s ease-in-out infinite;
    }}

    @keyframes blink {{
      0%, 49% {{ opacity: 1; }}
      50%, 100% {{ opacity: 0; }}
    }}
    .cursor {{
      animation: blink 0.95s steps(1, end) infinite;
    }}

    @keyframes moon-pulse {{
      0%, 100% {{ opacity: 0.82; }}
      50% {{ opacity: 1; }}
    }}
    .ascii-moon {{
      animation: moon-pulse 4.5s ease-in-out infinite;
    }}
  </style>

  <!-- Moldura externa estilo HQ Noir + Terminal -->
  <rect x="0" y="0" width="{WIDTH}" height="{HEIGHT}" rx="10" fill="#020504" />
  <rect x="4" y="4" width="{WIDTH - 8}" height="{HEIGHT - 8}" rx="8" fill="none" stroke="#00FF66" stroke-width="2.5" opacity="0.85" />

  <!-- Faixa superior estilo capa de quadrinhos -->
  <rect x="17" y="14" width="872" height="26" rx="2" fill="#000000" />
  <rect x="14" y="11" width="872" height="26" rx="2" fill="#00FF66" stroke="#000000" stroke-width="2.5" />
  <text x="26" y="28" class="mono" font-size="11.5" font-weight="700" fill="#020806">★ EDIÇÃO #01 • ASCII HORIZON</text>
  <text x="450" y="29" class="comic-title" font-size="14" fill="#020806" text-anchor="middle">JUNINHOTESTER007</text>
  <text x="874" y="28" class="mono" font-size="11" font-weight="700" fill="#020806" text-anchor="end">TERMINAL • PÚBLICO + PRIVADO ★</text>

  <!-- Palco principal da paisagem ASCII -->
  <rect x="14" y="48" width="872" height="298" rx="3" fill="url(#terminal-bg)" stroke="#00FF66" stroke-width="2" />

  <g clip-path="url(#stage-clip)">
    <!-- Estrelas ASCII cintilantes -->
    <g filter="url(#phosphor-glow)">
{stars_svg}
    </g>

    <!-- Lua ASCII brilhando no canto superior direito -->
    <g class="ascii-moon mono" font-size="11.5" fill="#4ADE80" filter="url(#soft-glow)" xml:space="preserve">
      <text x="748" y="80">   .---.   </text>
      <text x="748" y="93">  / · ░ \\  </text>
      <text x="748" y="106"> | ░ ▒ ░ | </text>
      <text x="748" y="119">  \\ ░ · /  </text>
      <text x="748" y="132">   '---'   </text>
    </g>

    <!-- Camada 1: Montanhas distantes (travelling lento 54s) -->
    <g class="layer-far" opacity="0.72">
      {far_hills}
    </g>

    <!-- Camada 2: Colinas intermediárias (travelling médio 32s) -->
    <g class="layer-mid" opacity="0.9">
      {mid_hills}
    </g>

    <!-- Camada 3: Colinas em primeiro plano com brilho verde fósforo (travelling 18s) -->
    <g class="layer-near" filter="url(#phosphor-glow)">
      {near_hills}
    </g>

    <!-- Partículas cintilando sobre o relevo -->
    <g filter="url(#phosphor-glow)">
{sparks_svg}
    </g>

    <!-- Scanlines CRT sutis -->
    <rect x="14" y="48" width="872" height="298" fill="url(#crt-scanlines)" />

    <!-- Caixa de legenda estilo quadrinhos (canto superior esquerdo) -->
    <rect x="29" y="63" width="382" height="44" rx="2" fill="#000000" opacity="0.88" />
    <rect x="26" y="60" width="382" height="44" rx="2" fill="#03120B" stroke="#00FF66" stroke-width="2" />
    <text x="38" y="78" class="mono" font-size="11.5" font-weight="700" fill="#00FF66" filter="url(#phosphor-glow)">&gt; construindo código no escuro do terminal...</text>
    <text x="38" y="95" class="mono" font-size="11" fill="#86EFAC">&gt; projetos públicos &amp; privados em movimento<tspan class="cursor">█</tspan></text>

    <!-- Selo de quadrinhos no canto inferior direito -->
    <rect x="646" y="313" width="228" height="24" rx="2" fill="#000000" opacity="0.9" />
    <rect x="643" y="310" width="228" height="24" rx="2" fill="#03120B" stroke="#00FF66" stroke-width="1.8" />
    <text x="757" y="326" class="mono" font-size="10.5" font-weight="700" fill="#00FF66" text-anchor="middle">● LIVE ASCII • SYNC A CADA 1H</text>
  </g>
</svg>
"""


def main() -> int:
    svg = generate_svg()
    os.makedirs(os.path.dirname(OUTPUT_PATH) or ".", exist_ok=True)
    with open(OUTPUT_PATH, "w", encoding="utf-8") as f:
        f.write(svg)
    print(f"[ascii-landscape] Paisagem gerada em {OUTPUT_PATH} ({len(svg)} bytes)")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
