#!/usr/bin/env python3
"""
Render the profile README cards into cards/ as animated SVGs.

Theme: "Scorecard". The profile reads like a live cricket scoreboard: contributions are
runs, the monthly chart is a Manhattan, the calendar is the pitch, and the three tiles are
BAT / BOWL / FIELD, the three sides of an all-rounder.

GitHub shows README images through <img>, so each card is a standalone SVG: CSS keyframes
and SMIL only, fonts embedded as data URIs, no scripts or external requests. Fonts in
fonts/ are subset WOFFs of Big Shoulders Display, Space Grotesk and JetBrains Mono (SIL OFL).

Inputs: data/contributions.json and data/profile.json (scripts/fetch_data.py).
Set STATIC=1 to render every animation at its final frame (handy for previews).
"""
import base64
import datetime
import json
import os
import re
from html import escape

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.join(HERE, "..")
OUT = os.path.join(ROOT, "cards")
STATIC = bool(os.environ.get("STATIC"))

# ---- content: edit these ------------------------------------------------------------
NAME = ("ARKA", "GHOSH")
KICKER = "MTS (INTERN) @ ARCFRONT  ·  BENGALURU"
TAGLINE = ["All-rounder in Hello World & Web-Dev.",
           "RL environments and agent evals by day,",
           "MCP security and full-stack apps by night."]
HANDLE = "@godatcode"

REPOS = [  # (repo, one-liner, language, accent)
    ("Praesidio", "Rust proxy for MCP servers that flags poisoned tool descriptions and redacts leaked secrets.", "Rust", "ball"),
    ("incident-response-openenv", "OpenEnv RL environment that trains LLM agents on production incident response.", "Python", "pitch"),
    ("RecodeAI", "Turns GitHub repos into a searchable AI code memory with semantic search and patches.", "TypeScript", "gold"),
    ("GreenTrace", "Carbon-credit platform on Django REST and React, verified by Solidity contracts on Avalanche.", "TypeScript", "pitch"),
    ("FinVoice", "Voice-first expense tracker in 7 languages. Led the hackathon team; ~70% faster entry.", "JavaScript", "ball"),
    ("BharatMesh", "Offline-first business management for Tier 2/3 Indian SMBs, built on the MERN stack.", "TypeScript", "gold"),
]

# ---- tokens -----------------------------------------------------------------------
W = 880
CREAM, CREAM_DEEP = "#f5f0e4", "#e6dfcb"
INK, INK_SOFT, MUTED, RULE = "#13201a", "#34443b", "#6c7769", "#d8d0bb"
PITCH, PITCH_LINE = "#0f3b2c", "#1f5a44"
BALL, GOLD = "#c8102e", "#f2b632"
ACCENT = {"ball": BALL, "pitch": PITCH, "gold": GOLD}
TURF = [CREAM_DEEP, "#cfe2c0", "#9cc786", "#5fa152", "#2e7a3a", "#124f2a"]

DISPLAY = "'Big Shoulders Display', Impact, 'Arial Narrow', sans-serif"
SANS = "'Space Grotesk', system-ui, -apple-system, sans-serif"
MONO = "'JetBrains Mono', ui-monospace, SFMono-Regular, Menlo, monospace"
FONTS = {
    "display": ("Big Shoulders Display", 800, "display-800.woff"),
    "sans": ("Space Grotesk", 400, "grotesk-400.woff"),
    "sans-b": ("Space Grotesk", 600, "grotesk-600.woff"),
    "mono": ("JetBrains Mono", 400, "mono-400.woff"),
}

CSS = """
@keyframes up{from{opacity:0;transform:translateY(14px)}to{opacity:1;transform:none}}
@keyframes in{from{opacity:0}to{opacity:1}}
@keyframes bar{from{transform:scaleY(0)}to{transform:scaleY(1)}}
@keyframes pop{0%{opacity:0;transform:scale(.2)}70%{opacity:1;transform:scale(1.18)}100%{opacity:1;transform:none}}
@keyframes blink{0%,100%{opacity:1}50%{opacity:.2}}
@keyframes drop{0%{opacity:0;transform:translateY(-70px) rotate(-6deg)}60%{opacity:1;transform:translateY(6px) rotate(1deg)}80%{transform:translateY(-2px)}100%{opacity:1;transform:none}}
@keyframes slide{from{opacity:0;transform:translateX(-22px)}to{opacity:1;transform:none}}
@keyframes nudge{0%,100%{transform:none}50%{transform:translateX(4px)}}
@keyframes spin{to{transform:rotate(360deg)}}
@keyframes bowl{0%{transform:translate(-120px,-40px) rotate(-200deg);opacity:0}15%{opacity:1}70%{transform:translate(0,0) rotate(0)}85%{transform:translate(6px,-8px) rotate(30deg)}100%{transform:none}}
@keyframes sweep{0%{transform:translateX(-200px) skewX(-18deg)}25%,100%{transform:translateX(460px) skewX(-18deg)}}
.u{opacity:0;animation:up .7s cubic-bezier(.2,.7,.2,1) both;transform-box:fill-box}
.i{opacity:0;animation:in .8s ease-out both}
.b{transform-box:fill-box;transform-origin:bottom;transform:scaleY(0);animation:bar .7s cubic-bezier(.2,.7,.2,1) both}
.p{opacity:0;transform-box:fill-box;transform-origin:center;animation:pop .35s ease-out both}
.k{animation:blink 1.4s ease-in-out infinite}
.dr{opacity:0;transform-box:fill-box;transform-origin:50% 100%;animation:drop 1s cubic-bezier(.2,.8,.2,1) both}
.s{opacity:0;transform-box:fill-box;animation:slide .55s cubic-bezier(.2,.7,.2,1) both}
.n{transform-box:fill-box;animation:nudge 1.8s ease-in-out infinite}
.sp{transform-box:fill-box;transform-origin:center;animation:spin 6s linear infinite}
.bw{transform-box:fill-box;transform-origin:center;animation:bowl 1.3s cubic-bezier(.3,.6,.2,1) both}
.sw{animation:sweep 6s ease-in-out infinite}
"""
FREEZE = (".u,.i,.b,.p,.k,.dr,.s,.n,.sp,.bw{animation:none!important;opacity:1!important;transform:none!important}"
          ".sw{display:none}")
CSS += "@media (prefers-reduced-motion: reduce){" + FREEZE + "}"

GAP = 12
COL = W / 3


# ---- helpers ------------------------------------------------------------------------
def font_css(keys):
    css = []
    for k in keys:
        fam, wt, fn = FONTS[k]
        b64 = base64.b64encode(open(os.path.join(ROOT, "fonts", fn), "rb").read()).decode()
        css.append(f"@font-face{{font-family:'{fam}';font-weight:{wt};src:url(data:font/woff;base64,{b64}) format('woff')}}")
    return "".join(css)


def svg(w, h, body, fonts, label, left=0, right=0, bottom=GAP):
    """Wrap a card drawn at (0,0) in a transparent canvas padded so rows of cards tile evenly."""
    if left:
        body = f'<g transform="translate({left:.3f} 0)">{body}</g>'
    w, h = w + left + right, h + bottom
    css = font_css(fonts) + CSS + (FREEZE if STATIC else "")
    return (f'<svg xmlns="http://www.w3.org/2000/svg" width="{w:.3f}" height="{h}" viewBox="0 0 {w:.3f} {h}" '
            f'role="img" aria-label="{escape(label)}"><title>{escape(label)}</title><style>{css}</style>{body}</svg>')


def write(name, content):
    os.makedirs(OUT, exist_ok=True)
    with open(os.path.join(OUT, name), "w") as f:
        f.write(content)
    print(f"cards/{name}  {len(content) // 1024} KB")


def at(t):
    return f'style="animation-delay:{t:.2f}s"'


def wrap(text, width):
    lines, cur = [], ""
    for word in text.split():
        if cur and len(cur) + 1 + len(word) > width:
            lines.append(cur)
            cur = word
        else:
            cur = f"{cur} {word}".strip()
    return lines + ([cur] if cur else [])


def lines(x, y, rows, lh, attrs):
    return "".join(f'<text x="{x}" y="{y + i * lh}" {attrs}>{escape(r)}</text>' for i, r in enumerate(rows))


def count_up(value, x, y, attrs, begin, suffix="", dur=1.2, frames=20):
    """A number that ticks up from zero, done with SMIL <set> so it runs inside <img>."""
    if STATIC:
        return f'<text x="{x}" y="{y}" {attrs}>{value:,}{suffix}</text>'
    out = []
    for i in range(frames + 1):
        shown = round(value * (1 - (1 - i / frames) ** 3))
        on = begin + dur * i / frames
        off = "" if i == frames else f'<set attributeName="opacity" to="0" begin="{begin + dur * (i + 1) / frames:.3f}s"/>'
        out.append(f'<text x="{x}" y="{y}" {attrs} opacity="0">{shown:,}{suffix}'
                   f'<set attributeName="opacity" to="1" begin="{on:.3f}s"/>{off}</text>')
    return "".join(out)


def cricket_ball(cx, cy, r, cls="", delay=0):
    return (f'<g class="{cls}" {at(delay)}><g class="sp">'
            f'<circle cx="{cx}" cy="{cy}" r="{r}" fill="{BALL}"/>'
            f'<path d="M{cx - r * .45},{cy - r * .89} Q{cx + r * .25},{cy} {cx - r * .45},{cy + r * .89}" fill="none" '
            f'stroke="{CREAM}" stroke-width="{r * .09:.2f}" stroke-dasharray="{r * .12:.2f} {r * .1:.2f}" opacity=".85"/>'
            f'<path d="M{cx + r * .45},{cy - r * .89} Q{cx - r * .25},{cy} {cx + r * .45},{cy + r * .89}" fill="none" '
            f'stroke="{CREAM}" stroke-width="{r * .09:.2f}" stroke-dasharray="{r * .12:.2f} {r * .1:.2f}" opacity=".85"/>'
            f'<circle cx="{cx - r * .35}" cy="{cy - r * .4}" r="{r * .22}" fill="#fff" opacity=".18"/></g></g>')


def fmt_date(iso):
    return datetime.date.fromisoformat(iso).strftime("%-d %b") if iso else ""


# ---- 1 · hero: name + live scoreboard --------------------------------------------------
def hero(c):
    h = 420
    cs, ls = c["current_streak"]["length"], c["longest_streak"]["length"]
    last6 = c["days"][-6:]
    bx, by, bw, bh = 528, 40, 312, 340  # scoreboard panel

    balls = []
    for i, d in enumerate(last6):
        n = d["count"]
        x = bx + 40 + i * 46
        fill = BALL if n >= 6 else (GOLD if n >= 4 else ("none" if n == 0 else PITCH_LINE))
        txt = "•" if n == 0 else (str(n) if n < 100 else "99+")
        ink = INK if fill == GOLD else CREAM
        balls.append(
            f'<g class="p" {at(2.0 + i * 0.12)}><circle cx="{x}" cy="{by + 300}" r="16" fill="{fill}" '
            f'stroke="{CREAM}" stroke-opacity=".35"/><text x="{x}" y="{by + 305}" text-anchor="middle" '
            f'font-family="{MONO}" font-size="{13 if len(txt) < 3 else 10}" fill="{ink}">{txt}</text>'
            f'<title>{d["date"]}: {n}</title></g>')

    streak_val = f"{cs} {'day' if cs == 1 else 'days'}" if cs else "padding up"
    rows = [
        ("NOT OUT", streak_val),
        ("BEST INNINGS", f"{ls}-day streak"),
        ("HIGH SCORE", f"{c['best_day']['count']} on {fmt_date(c['best_day']['date'])}"),
        ("AT THE CREASE", f"{c['active_days']} / {len(c['days'])} days"),
    ]
    stat_rows = "".join(
        f'<g class="s" {at(1.5 + i * 0.1)}>'
        f'<text x="{bx + 24}" y="{by + 162 + i * 28}" font-family="{MONO}" font-size="11" letter-spacing="1" fill="{CREAM}" opacity=".6">{k}</text>'
        f'<text x="{bx + bw - 24}" y="{by + 162 + i * 28}" text-anchor="end" font-family="{MONO}" font-size="12.5" fill="{CREAM}">{escape(v)}</text>'
        f'<rect x="{bx + 24}" y="{by + 171 + i * 28}" width="{bw - 48}" height="1" fill="{CREAM}" opacity=".12"/></g>'
        for i, (k, v) in enumerate(rows))

    tagline = lines(48, 300, TAGLINE, 26, f'font-family="{SANS}" font-size="18" fill="{INK_SOFT}"')
    body = f"""
<defs>
  <clipPath id="board"><rect x="{bx}" y="{by}" width="{bw}" height="{bh}" rx="12"/></clipPath>
  <linearGradient id="glint" x1="0" x2="1"><stop offset="0" stop-color="#fff" stop-opacity="0"/>
    <stop offset=".5" stop-color="#fff" stop-opacity=".09"/><stop offset="1" stop-color="#fff" stop-opacity="0"/></linearGradient>
</defs>
<rect width="{W}" height="{h}" rx="16" fill="{CREAM}"/>
<g class="i" {at(0)}>
  <circle class="k" cx="52" cy="58" r="4.5" fill="{BALL}"/>
  <text x="66" y="62" font-family="{MONO}" font-size="12" letter-spacing="1.2" fill="{MUTED}">{escape(KICKER)}</text>
</g>
<text class="u" {at(0.15)} x="42" y="178" font-family="{DISPLAY}" font-weight="800" font-size="128" letter-spacing="1" fill="{INK}">{NAME[0]}</text>
<text class="u" {at(0.3)} x="42" y="270" font-family="{DISPLAY}" font-weight="800" font-size="128" letter-spacing="1" fill="{BALL}">{NAME[1]}</text>
{cricket_ball(318, 132, 22, "bw", 0.6)}
<g class="u" {at(0.55)}>{tagline}</g>
<g class="i" {at(0.9)}>
  <text x="48" y="392" font-family="{MONO}" font-size="13" fill="{INK}">{escape(HANDLE)}</text>
  <text class="n" x="{48 + len(HANDLE) * 7.9 + 8:.0f}" y="392" font-family="{MONO}" font-size="13" fill="{BALL}">→</text>
</g>

<g class="dr" {at(0.5)}>
  <rect x="{bx}" y="{by}" width="{bw}" height="{bh}" rx="12" fill="{PITCH}"/>
  <g clip-path="url(#board)"><rect class="sw" style="animation-delay:3s" x="{bx}" y="{by}" width="110" height="{bh}" fill="url(#glint)"/></g>
  <text x="{bx + 24}" y="{by + 34}" font-family="{MONO}" font-size="11" letter-spacing="1.4" fill="{GOLD}">GODATCODE · LAST 12 MONTHS</text>
  <circle class="k" cx="{bx + bw - 28}" cy="{by + 30}" r="4" fill="{BALL}"/>
  {count_up(c["total"], bx + 20, by + 110, f'font-family="{DISPLAY}" font-weight="800" font-size="84" fill="{GOLD}"', 0.9, "/0")}
  <text x="{bx + 24}" y="{by + 132}" font-family="{MONO}" font-size="11" letter-spacing="1" fill="{CREAM}" opacity=".6">RUNS (CONTRIBUTIONS) · ALL OUT: NEVER</text>
  {stat_rows}
  <text x="{bx + 24}" y="{by + 270}" font-family="{MONO}" font-size="11" letter-spacing="1" fill="{CREAM}" opacity=".6">THIS OVER · LAST 6 DAYS</text>
  {''.join(balls)}
</g>
"""
    write("hero.svg", svg(W, h, body, ["display", "sans", "mono"],
                          f"Arka Ghosh. {' '.join(TAGLINE)} {c['total']} contributions in the last 12 months."))


# ---- 2 · the pitch: contribution calendar ------------------------------------------------
def pitch(c):
    days = c["days"]
    nz = sorted(d["count"] for d in days if d["count"])
    # Bucket by quantiles of active days, so a quiet month and a busy one both read well.
    cuts = [nz[int(len(nz) * q)] for q in (.25, .5, .75, .92)] if nz else [1, 2, 3, 4]

    def level(n):
        return 0 if n == 0 else 1 + sum(n > t for t in cuts)

    lead = (datetime.date.fromisoformat(days[0]["date"]).weekday() + 1) % 7
    cell, step, gx, gy = 12, 15, 44, 96
    cells, months, seen = [], [], set()
    for i, d in enumerate(days):
        col, row = divmod(i + lead, 7)
        dt = datetime.date.fromisoformat(d["date"])
        if row == 0 and dt.day <= 7 and dt.month not in seen:
            seen.add(dt.month)
            months.append((col, dt.strftime("%b")))
        n = d["count"]
        cells.append(
            f'<rect class="p" style="animation-delay:{0.6 + col * 0.025 + row * 0.02:.2f}s" x="{gx + col * step}" '
            f'y="{gy + row * step}" width="{cell}" height="{cell}" rx="3" fill="{TURF[min(level(n), 5)]}">'
            f'<title>{d["date"]}: {n} contribution{"" if n == 1 else "s"}</title></rect>')
    ncols = (len(days) + lead + 6) // 7
    right = gx + ncols * step - 3
    base = gy + 7 * step
    labels = "".join(f'<text x="{gx + col * step}" y="{base + 16}" font-family="{MONO}" font-size="11" fill="{MUTED}">{m}</text>'
                     for col, m in months if col < ncols - 14)
    lx = right - len(TURF) * 14
    legend = "".join(f'<rect x="{lx + i * 14}" y="{base + 6}" width="11" height="11" rx="2.5" fill="{t}"/>' for i, t in enumerate(TURF))
    h = base + 44
    body = f"""
<rect width="{W}" height="{h}" rx="16" fill="{CREAM}"/>
<text class="u" {at(0.4)} x="42" y="64" font-family="{DISPLAY}" font-weight="800" font-size="38" letter-spacing=".5" fill="{INK}">EVERY DAY ON <tspan fill="{TURF[4]}">THE PITCH</tspan></text>
<text class="i" {at(0.4)} x="{right}" y="60" text-anchor="end" font-family="{MONO}" font-size="12" letter-spacing="1" fill="{MUTED}">REFRESHED DAILY</text>
{''.join(cells)}
<g class="i" {at(2.2)}>{labels}
  <text x="{lx - 8}" y="{base + 16}" text-anchor="end" font-family="{MONO}" font-size="11" fill="{MUTED}">dot ball</text>{legend}
  <text x="{lx + len(TURF) * 14 + 2}" y="{base + 16}" font-family="{MONO}" font-size="11" fill="{MUTED}">six</text></g>
"""
    write("pitch.svg", svg(W, h, body, ["display", "mono"], f"Contribution calendar: {c['total']} contributions in the last year"))


# ---- 3 · the Manhattan: runs per month --------------------------------------------------
def manhattan(c):
    h = 340
    months = c["monthly"][-12:]
    best = max(months[:-1] or months, key=lambda m: m["total"])
    top = max(m["total"] for m in months) or 1
    x0, x1, base, maxh, gap = 40, 600, 290, 150, 10
    bw = (x1 - x0 - gap * (len(months) - 1)) / len(months)
    bars = []
    for i, m in enumerate(months):
        partial = i == len(months) - 1
        bh = max(4, round(m["total"] / top * maxh))
        x = x0 + i * (bw + gap)
        fill = BALL if m is best else (TURF[3] if partial else PITCH)
        mon = datetime.date.fromisoformat(m["month"] + "-01").strftime("%b")
        t = 1.2 + i * 0.07
        bars.append(f'<rect class="b" {at(t)} x="{x:.1f}" y="{base - bh}" width="{bw:.1f}" height="{bh}" rx="3" fill="{fill}">'
                    f'<title>{mon}: {m["total"]}</title></rect>'
                    f'<text class="i" {at(t)} x="{x + bw / 2:.1f}" y="{base + 22}" text-anchor="middle" font-family="{MONO}" '
                    f'font-size="11" fill="{MUTED}">{mon}</text>')
        if m is best or partial:
            bars.append(f'<text class="p" {at(2.3)} x="{x + bw / 2:.1f}" y="{base - bh - 9}" text-anchor="middle" '
                        f'font-family="{MONO}" font-size="11" fill="{BALL if m is best else TURF[4]}">{m["total"]}</text>')
    cs, ls = c["current_streak"]["length"], c["longest_streak"]["length"]
    side = [
        (f'{cs if cs else ls}<tspan font-size="24"> days</tspan>',
         "current partnership" + ("" if cs >= ls else f", best {ls}") if cs else "best partnership (streak)"),
        (f'{c["per_active_day"]}', "strike rate per active day"),
        (f'{c["best_day"]["count"]}', f'high score, {fmt_date(c["best_day"]["date"])}'),
    ]
    stats = []
    for i, (big, small) in enumerate(side):
        y = 104 + i * 88
        stats.append(f'<g class="u" {at(1.8 + i * 0.15)}><text x="650" y="{y}" font-family="{DISPLAY}" font-weight="800" '
                     f'font-size="44" fill="{INK}">{big}</text><text x="650" y="{y + 24}" font-family="{SANS}" font-size="13" '
                     f'fill="{MUTED}">{escape(small)}</text></g>')
        if i < 2:
            stats.append(f'<rect class="i" {at(1.8)} x="650" y="{y + 42}" width="190" height="1" fill="{RULE}"/>')
    body = f"""
<rect width="{W}" height="{h}" rx="16" fill="{CREAM}"/>
<text class="i" {at(1.0)} x="40" y="56" font-family="{MONO}" font-size="12" letter-spacing="1.2" fill="{MUTED}">THE MANHATTAN · RUNS PER MONTH</text>
<text class="u" {at(1.05)} x="38" y="108" font-family="{DISPLAY}" font-weight="800" font-size="52" fill="{INK}">{c["total"]:,} RUNS <tspan fill="{MUTED}" font-size="30">IN 12 MONTHS</tspan></text>
<rect x="{x0}" y="{base}" width="{x1 - x0}" height="1" fill="{RULE}"/>
{''.join(bars)}
{''.join(stats)}
"""
    write("manhattan.svg", svg(W, h, body, ["display", "sans", "mono"], f"{c['total']} contributions in 12 months, by month"))


# ---- 4 · BAT / BOWL / FIELD tiles --------------------------------------------------------
TILE_W, TILE_H = COL - 8, 210


def tile(pos, key, role, bg, fg, value, unit, blurb, delay):
    size = min(62, (TILE_W - 48) / (len(f"{value}{unit}") * 0.45))  # condensed face: ~0.45em per glyph
    blurb_svg = "".join(f'<text class="u" {at(delay + 0.7 + i * 0.08)} x="24" y="{150 + i * 20}" font-family="{SANS}" '
                        f'font-size="14" fill="{fg}" opacity=".9">{escape(l)}</text>' for i, l in enumerate(wrap(blurb, 34)))
    body = f"""
<defs><clipPath id="t"><rect width="{TILE_W:.2f}" height="{TILE_H}" rx="14"/></clipPath>
<linearGradient id="g" x1="0" x2="1"><stop offset="0" stop-color="#fff" stop-opacity="0"/>
<stop offset=".5" stop-color="#fff" stop-opacity=".25"/><stop offset="1" stop-color="#fff" stop-opacity="0"/></linearGradient></defs>
<g class="dr" {at(delay)}>
  <g clip-path="url(#t)">
    <rect width="{TILE_W:.2f}" height="{TILE_H}" fill="{bg}"/>
    <rect x="{TILE_W - 70:.1f}" y="0" width="1.5" height="{TILE_H}" fill="{fg}" opacity=".12"/>
    <rect x="{TILE_W - 58:.1f}" y="0" width="1.5" height="{TILE_H}" fill="{fg}" opacity=".12"/>
    <rect x="{TILE_W - 46:.1f}" y="0" width="1.5" height="{TILE_H}" fill="{fg}" opacity=".12"/>
    <rect class="sw" style="animation-delay:{delay + 1.5:.2f}s" x="0" y="-20" width="80" height="{TILE_H + 40}" fill="url(#g)"/>
  </g>
  <text class="s" {at(delay + 0.3)} x="24" y="38" font-family="{MONO}" font-size="12" letter-spacing="1.4" fill="{fg}">{key} · {role}</text>
  <text class="n" x="{TILE_W - 32:.1f}" y="38" font-family="{MONO}" font-size="14" fill="{fg}">→</text>
  {count_up(value, 22, 116, f'font-family="{DISPLAY}" font-weight="800" font-size="{size:.0f}" fill="{fg}"', delay + 0.4, unit)}
  {blurb_svg}
</g>
"""
    write(f"tile-{key.lower()}.svg", svg(TILE_W, TILE_H, body, ["display", "sans", "mono"],
                                         f"{key} ({role}): {value}{unit}. {blurb}", left=4 * pos, right=8 - 4 * pos))


# ---- 5 · repo cards ---------------------------------------------------------------------
REPO_W, REPO_H = COL - 8, 176


def repo_card(i, name, desc, lang, accent, stars, live):
    t = 0.3 + (i % 3) * 0.12
    meta = "  ·  ".join(x for x in (lang, f"★ {stars}" if stars else "", "live" if live else "") if x)
    title = name if len(name) <= 26 else name[:25] + "…"
    tsize = 18 if len(name) <= 18 else 15
    body = f"""
<rect width="{REPO_W:.2f}" height="{REPO_H}" rx="14" fill="{CREAM}"/>
<rect width="{REPO_W:.2f}" height="4" rx="2" fill="{ACCENT[accent]}" class="i" {at(t)}/>
<g class="u" {at(t)}>
  <circle cx="30" cy="35" r="5" fill="{ACCENT[accent]}"/>
  <text x="44" y="41" font-family="{SANS}" font-weight="600" font-size="{tsize}" fill="{INK}">{escape(title)}</text>
  {lines(24, 74, wrap(desc, 34)[:3], 21, f'font-family="{SANS}" font-size="14" fill="{INK_SOFT}"')}
  <text x="24" y="{REPO_H - 22}" font-family="{MONO}" font-size="12" fill="{MUTED}">{escape(meta)}</text>
</g>
"""
    write(f"repo-{name}.svg", svg(REPO_W, REPO_H, body, ["sans", "sans-b", "mono"], f"{name}: {desc}",
                                  left=4 * (i % 3), right=8 - 4 * (i % 3)))


def section_title(main, sub, theme):
    fg, mut = ("#e6edf3", "#8b949e") if theme == "dark" else (INK, MUTED)
    body = (f'<text class="u" {at(0.2)} x="2" y="48" font-family="{DISPLAY}" font-weight="800" font-size="38" fill="{fg}">{escape(main)} '
            f'<tspan fill="{BALL}">{escape(sub)}</tspan></text>')
    write(f"title-innings-{theme}.svg", svg(W, 64, body, ["display"], f"{main} {sub}", bottom=0))


if __name__ == "__main__":
    c = json.load(open(os.path.join(ROOT, "data", "contributions.json")))
    p = json.load(open(os.path.join(ROOT, "data", "profile.json")))
    hero(c)
    pitch(c)
    manhattan(c)
    tile(0, "BAT", "BUILD", PITCH, CREAM, p["original_repos"], " repos",
         "Solo builds, from a Rust firewall for MCP servers to offline-first apps for Indian SMBs.", 0.2)
    tile(1, "BOWL", "SHIP", BALL, CREAM, 20, "K+ evals",
         "Model-training and eval engagements on RL environments I build at Arcfront.", 0.4)
    tile(2, "FIELD", "LEAD", GOLD, INK, 450, "+ hackers",
         "Lead organizer of Scaler's first 24-hour hackathon. Next: Apple Developer Academy.", 0.6)
    section_title("CURRENT", "INNINGS", "dark")
    section_title("CURRENT", "INNINGS", "light")
    for i, (name, desc, lang, accent) in enumerate(REPOS):
        repo_card(i, name, desc, lang, accent, p["stars"].get(name, 0), name in p["live"])
