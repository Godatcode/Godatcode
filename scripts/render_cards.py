#!/usr/bin/env python3
"""
Render the profile README cards into cards/ as animated SVGs.

Design: paper and ink with one colour per world (BUILD blue, WORK red, LEAD yellow), set in
Instrument Serif, Geist and Geist Mono. Layout and motion adapted from the profile README of
github.com/AVIVASHISHTA29.

GitHub shows README images through <img>, so every card is a standalone SVG: CSS keyframes and
SMIL only, fonts embedded as data URIs, no scripts or external requests. Fonts in fonts/ are
subset WOFFs (SIL OFL).

Inputs (all in data/):
  contributions.json, profile.json   from scripts/fetch_data.py (refreshed daily)
  portrait.json                      from scripts/make_portrait.py (run by hand)
Set STATIC=1 to render every animation at its final frame (for previews).
"""
import base64
import datetime
import json
import os
import re
from html import escape

ROOT = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..")
OUT = os.path.join(ROOT, "cards")
STATIC = bool(os.environ.get("STATIC"))

# ---- content: edit these ------------------------------------------------------------------
FIRST, LAST = "Arka", "Ghosh"
KICKER = "MTS INTERN AT ARCFRONT"
TAGLINE = ["I build RL environments and evals for AI agents,",
           "secure MCP servers, and ship full-stack products."]
HERO_LINK = "linkedin.com/in/arka04"

TILES = [  # (file, label, number, word, blurb)
    ("build", "BUILD", "{repos}", "repos",
     "Praesidio, RecodeAI, GreenTrace and more, each one built solo, end to end."),
    ("work", "WORK", "20K+", "evals",
     "Model-training and eval engagements on RL environments I build at Arcfront."),
    ("lead", "LEAD", "450+", "hackers",
     "Led Scaler's first 24-hour hackathon. Next: Apple Developer Academy, Naples."),
]

REPOS = [  # (repo, one-liner, language)
    ("Praesidio", "A Rust security proxy for MCP servers: flags poisoned tools and redacts leaked secrets.", "Rust"),
    ("incident-response-openenv", "An OpenEnv RL environment that trains LLM agents on production incident response.", "Python"),
    ("RecodeAI", "Turns GitHub repos into a searchable AI code memory, with semantic search and patches.", "TypeScript"),
]

# ---- tokens --------------------------------------------------------------------------------
W = 880
PAPER, PAPER_DEEP = "#f3f3f1", "#e2e2de"
INK, INK_SOFT, MUTED, RULE = "#111111", "#3a3a3c", "#6e6e73", "#dcdcd7"
BLUE, RED, YELLOW = "#2f55ff", "#ef3b2d", "#ffc81a"
WORLD = [(BLUE, "#ffffff"), (RED, "#ffffff"), (YELLOW, INK)]   # (fill, text on it)
HEAT = [PAPER_DEEP, "#c8d3ff", "#94a8ff", "#6280ff", BLUE, "#1a3be0"]

SERIF = "'Instrument Serif', Georgia, serif"
SANS = "Geist, system-ui, -apple-system, sans-serif"
MONO = "'Geist Mono', ui-monospace, SFMono-Regular, Menlo, monospace"
FONTS = {
    "serif": ("Instrument Serif", "normal", 400, "serif-400.woff"),
    "serif-i": ("Instrument Serif", "italic", 400, "serif-italic.woff"),
    "sans": ("Geist", "normal", 400, "geist-400.woff"),
    "sans-b": ("Geist", "normal", 600, "geist-600.woff"),
    "mono": ("Geist Mono", "normal", 400, "geistmono-400.woff"),
}

MOTION = """
@keyframes rise{from{opacity:0;transform:translateY(16px)}to{opacity:1;transform:none}}
@keyframes fade{from{opacity:0}to{opacity:1}}
@keyframes grow{from{transform:scaleY(0)}to{transform:scaleY(1)}}
@keyframes pop{0%{opacity:0;transform:scale(.3)}70%{opacity:1;transform:scale(1.15)}100%{opacity:1;transform:none}}
@keyframes pulse{0%,100%{opacity:1}50%{opacity:.25}}
@keyframes nudge{0%,100%{transform:none}50%{transform:translateX(4px)}}
@keyframes nudgeup{0%,100%{transform:none}50%{transform:translate(3px,-3px)}}
@keyframes land{0%{opacity:0;transform:translateY(90px) scale(.6) rotate(-9deg)}55%{opacity:1;transform:translateY(-10px) scale(1.05) rotate(2deg)}75%{transform:translateY(3px) scale(.98) rotate(-.8deg)}90%{transform:translateY(-1px) scale(1.01) rotate(.2deg)}100%{opacity:1;transform:none}}
@keyframes slide{from{opacity:0;transform:translateX(-26px)}to{opacity:1;transform:none}}
@keyframes dart{0%{opacity:0;transform:translateX(-30px)}60%{opacity:1;transform:translateX(6px)}100%{opacity:1;transform:none}}
@keyframes roll{from{transform:translateY(60px)}to{transform:none}}
@keyframes glint{0%{transform:translateX(-260px) skewX(-20deg)}22%,100%{transform:translateX(420px) skewX(-20deg)}}
@keyframes ripple{0%{opacity:.7;transform:scale(.2)}100%{opacity:0;transform:scale(2.4)}}
.rise{opacity:0;animation:rise .8s cubic-bezier(.2,.7,.2,1) both;transform-box:fill-box}
.fade{opacity:0;animation:fade .9s ease-out both}
.grow{transform-box:fill-box;transform-origin:bottom;transform:scaleY(0);animation:grow .8s cubic-bezier(.2,.7,.2,1) both}
.pop{opacity:0;transform-box:fill-box;transform-origin:center;animation:pop .4s ease-out both}
.pulse{animation:pulse 1.6s ease-in-out infinite}
.nudge{transform-box:fill-box;animation:nudge 1.8s ease-in-out infinite}
.nudgeup{transform-box:fill-box;animation:nudgeup 1.8s ease-in-out infinite}
.land{opacity:0;transform-box:fill-box;transform-origin:50% 60%;animation:land 1.1s cubic-bezier(.2,.8,.2,1) both}
.slide{opacity:0;transform-box:fill-box;animation:slide .6s cubic-bezier(.2,.7,.2,1) both}
.dart{opacity:0;transform-box:fill-box;animation:dart .7s cubic-bezier(.2,.7,.2,1) both}
.roll{transform-box:fill-box;animation:roll .8s cubic-bezier(.15,.8,.2,1) both}
.glint{animation:glint 5s ease-in-out infinite}
.ripple{opacity:0;transform-box:fill-box;transform-origin:center;animation:ripple 1s ease-out both}
"""
ANIMATED = ".rise,.fade,.grow,.pop,.pulse,.nudge,.nudgeup,.land,.slide,.dart,.roll,.ripple"
FROZEN = ANIMATED + "{animation:none!important;opacity:1!important;transform:none!important}.glint,.ripple{display:none}"
MOTION += "@media (prefers-reduced-motion: reduce){" + FROZEN + "}"

GAP = 12          # gap between cards, baked into the SVGs so rows tile evenly
COL = W / 3       # a card in a row of three gets exactly a third of the column


# ---- helpers --------------------------------------------------------------------------------
def font_css(keys):
    out = []
    for k in keys:
        fam, style, weight, fn = FONTS[k]
        b64 = base64.b64encode(open(os.path.join(ROOT, "fonts", fn), "rb").read()).decode()
        out.append(f"@font-face{{font-family:'{fam}';font-style:{style};font-weight:{weight};"
                   f"src:url(data:font/woff;base64,{b64}) format('woff')}}")
    return "".join(out)


def svg(w, h, body, fonts, label, left=0, right=0, bottom=GAP):
    if left:
        body = f'<g transform="translate({left:.3f} 0)">{body}</g>'
    w, h = w + left + right, h + bottom
    css = font_css(fonts) + MOTION + (FROZEN if STATIC else "")
    return (f'<svg xmlns="http://www.w3.org/2000/svg" width="{w:.3f}" height="{h}" viewBox="0 0 {w:.3f} {h}" '
            f'role="img" aria-label="{escape(label)}"><title>{escape(label)}</title><style>{css}</style>{body}</svg>')


def write(name, content):
    os.makedirs(OUT, exist_ok=True)
    with open(os.path.join(OUT, name), "w") as f:
        f.write(content)
    print(f"cards/{name}  {len(content) // 1024} KB")


def delay(t):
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


def text_rows(x, y, rows, lh, attrs):
    return "".join(f'<text x="{x}" y="{y + i * lh}" {attrs}>{escape(r)}</text>' for i, r in enumerate(rows))


def load(name):
    return json.load(open(os.path.join(ROOT, "data", name)))


# ---- 1 · hero ---------------------------------------------------------------------------------
def hero():
    h = 420
    rows = load("portrait.json")["rows"]
    cell_h = 800 / 180 * 15 / 8                     # 180 cols across 800px, 8:15 cells
    art = "".join(
        f'<text class="fade" style="animation-delay:{0.25 + i * 0.018:.3f}s;animation-duration:.35s" '
        f'xml:space="preserve" x="0" y="{i * cell_h + cell_h * .74:.1f}" fill="{INK}" font-size="7.2" '
        f'textLength="{800 * len(r) / 180:.1f}" lengthAdjust="spacing">{escape(r)}</text>'
        for i, r in enumerate(rows) if r.strip())
    scale = 0.41
    arrow_x = 48 + len(HERO_LINK) * 7.8 + 10
    body = f"""
<defs>
  <linearGradient id="shine" gradientUnits="userSpaceOnUse" x1="0" y1="0" x2="600" y2="0">
    <stop offset="0" stop-color="{INK}"/><stop offset=".42" stop-color="{INK}"/>
    <stop offset=".5" stop-color="{BLUE}"/><stop offset=".58" stop-color="{INK}"/><stop offset="1" stop-color="{INK}"/>
    <animateTransform attributeName="gradientTransform" type="translate" values="-600 0;600 0;600 0"
      keyTimes="0;.45;1" dur="7s" begin="1.6s" repeatCount="indefinite"/>
  </linearGradient>
</defs>
<rect width="{W}" height="{h}" rx="14" fill="{PAPER}"/>
<g class="fade" {delay(0)}>
  <rect class="pulse" x="48" y="49" width="8" height="8" rx="2" fill="{BLUE}"/>
  <text x="66" y="57" font-family="{MONO}" font-size="12" letter-spacing="1" fill="{MUTED}">{escape(KICKER)}</text>
</g>
<text class="rise" {delay(0.15)} x="44" y="190" font-family="{SERIF}" font-size="116" letter-spacing="-2.5" fill="{INK}">{FIRST}</text>
<text class="rise" {delay(0.3)} x="44" y="290" font-family="{SERIF}" font-style="italic" font-size="116" letter-spacing="-2.5" fill="url(#shine)">{LAST}</text>
<g class="rise" {delay(0.55)}>{text_rows(48, 338, TAGLINE, 27, f'font-family="{SANS}" font-size="18" fill="{INK_SOFT}"')}</g>
<g class="fade" {delay(0.8)}>
  <text x="48" y="396" font-family="{MONO}" font-size="13" fill="{INK}">{escape(HERO_LINK)}</text>
  <text class="nudgeup" x="{arrow_x:.0f}" y="396" font-family="{MONO}" font-size="13" fill="{BLUE}">&#8599;</text>
</g>
<g transform="translate(512 46) scale({scale})" font-family="ui-monospace, SFMono-Regular, Menlo, Consolas, monospace">{art}</g>
"""
    write("hero.svg", svg(W, h, body, ["serif", "serif-i", "sans", "mono"],
                          f"{FIRST} {LAST}. {KICKER.capitalize()}. {' '.join(TAGLINE)}"))


# ---- 2 · contribution graph, in blue -----------------------------------------------------------
def heatmap(c):
    days = c["days"]
    active = sorted(d["count"] for d in days if d["count"])
    # Bucket on quantiles of active days so both quiet and busy weeks show shape.
    cuts = [active[int(len(active) * q)] for q in (.3, .55, .8, .93)] if active else [1, 2, 3, 4]

    def level(n):
        return 0 if n == 0 else 1 + sum(n > t for t in cuts)

    lead = (datetime.date.fromisoformat(days[0]["date"]).weekday() + 1) % 7   # Sunday first
    cell, step, gx, gy = 12, 15, 44, 96
    cells, months, seen = [], [], set()
    for i, d in enumerate(days):
        col, row = divmod(i + lead, 7)
        dt = datetime.date.fromisoformat(d["date"])
        if row == 0 and dt.day <= 7 and (dt.year, dt.month) not in seen:
            seen.add((dt.year, dt.month))
            months.append((col, dt.strftime("%b")))
        n = d["count"]
        cells.append(
            f'<rect class="pop" style="animation-delay:{1.0 + col * 0.03 + row * 0.02:.2f}s" x="{gx + col * step}" '
            f'y="{gy + row * step}" width="{cell}" height="{cell}" rx="3" fill="{HEAT[min(level(n), 5)]}">'
            f'<title>{d["date"]}: {n} contribution{"" if n == 1 else "s"}</title></rect>')
    ncols = (len(days) + lead + 6) // 7
    right = gx + ncols * step - 3
    base = gy + 7 * step
    labels = "".join(f'<text x="{gx + col * step}" y="{base + 16}" font-family="{MONO}" font-size="11" fill="{MUTED}">{m}</text>'
                     for col, m in months if col < ncols - 12)
    lx = right - len(HEAT) * 14
    legend = "".join(f'<rect x="{lx + i * 14}" y="{base + 6}" width="11" height="11" rx="2.5" fill="{col}"/>'
                     for i, col in enumerate(HEAT))
    h = base + 44
    body = f"""
<rect width="{W}" height="{h}" rx="14" fill="{PAPER}"/>
<text class="rise" {delay(0.8)} x="42" y="62" font-family="{SERIF}" font-size="34" fill="{INK}">Every day, <tspan font-style="italic" fill="{BLUE}">in blue</tspan></text>
<text class="fade" {delay(0.8)} x="{right}" y="60" text-anchor="end" font-family="{MONO}" font-size="12" letter-spacing="1" fill="{MUTED}">REFRESHED DAILY</text>
{''.join(cells)}
<g class="fade" {delay(2.4)}>{labels}
  <text x="{lx - 8}" y="{base + 16}" text-anchor="end" font-family="{MONO}" font-size="11" fill="{MUTED}">less</text>{legend}
  <text x="{lx + len(HEAT) * 14 + 2}" y="{base + 16}" font-family="{MONO}" font-size="11" fill="{MUTED}">more</text></g>
"""
    write("heatmap.svg", svg(W, h, body, ["serif", "serif-i", "mono"],
                             f"Contribution graph: {c['total']:,} contributions in the last year"))


# ---- 3 · last 12 months -----------------------------------------------------------------------
def activity(c):
    h = 340
    months = c["monthly"][-12:]
    best = max(months[:-1] or months, key=lambda m: m["total"])
    top = max(m["total"] for m in months) or 1
    x0, x1, base, maxh, gap = 40, 600, 292, 140, 10
    bw = (x1 - x0 - gap * (len(months) - 1)) / len(months)
    bars = []
    for i, m in enumerate(months):
        partial = i == len(months) - 1
        bh = max(4, round(m["total"] / top * maxh))
        x = x0 + i * (bw + gap)
        fill = BLUE if m is best else ("#c9c9c4" if partial else INK)
        mon = datetime.date.fromisoformat(m["month"] + "-01").strftime("%b")
        t = 2.2 + i * 0.07
        bars.append(f'<rect class="grow" {delay(t)} x="{x:.1f}" y="{base - bh}" width="{bw:.1f}" height="{bh}" rx="4" '
                    f'fill="{fill}"><title>{mon}: {m["total"]:,}{" so far" if partial else ""}</title></rect>'
                    f'<text class="fade" {delay(t)} x="{x + bw / 2:.1f}" y="{base + 22}" text-anchor="middle" '
                    f'font-family="{MONO}" font-size="11" fill="{MUTED}">{mon}</text>')
        if m is best:
            bars.append(f'<text class="pop" {delay(3.2)} x="{x + bw / 2:.1f}" y="{base - bh - 10}" text-anchor="middle" '
                        f'font-family="{MONO}" font-size="11" fill="{BLUE}">{m["total"]:,}</text>')
    cs, ls = c["current_streak"]["length"], c["longest_streak"]["length"]
    if cs:
        streak = (f'{cs} <tspan font-style="italic">day{"" if cs == 1 else "s"}</tspan>',
                  "current streak, and the longest" if cs >= ls else f"current streak, longest {ls}")
    else:
        streak = (f'{ls} <tspan font-style="italic">days</tspan>', "longest streak this year")
    stats = [
        streak,
        (f'{c["active_days"]}<tspan fill="#8e8e93"> / {len(c["days"])}</tspan>', "days with a commit"),
        (f'{c["best_day"]["count"]}', "on the busiest day"),
    ]
    side = []
    for i, (big, small) in enumerate(stats):
        y = 104 + i * 92
        side.append(f'<g class="rise" {delay(2.6 + i * 0.15)}><text x="650" y="{y}" font-family="{SERIF}" font-size="40" '
                    f'fill="{INK}">{big}</text><text x="650" y="{y + 24}" font-family="{SANS}" font-size="13" '
                    f'fill="{MUTED}">{small}</text></g>')
        if i < 2:
            side.append(f'<rect class="fade" {delay(2.6)} x="650" y="{y + 44}" width="190" height="1" fill="{RULE}"/>')
    body = f"""
<rect width="{W}" height="{h}" rx="14" fill="{PAPER}"/>
<text class="fade" {delay(1.9)} x="40" y="58" font-family="{MONO}" font-size="12" letter-spacing="1" fill="{MUTED}">THE LAST 12 MONTHS ON GITHUB</text>
<text class="rise" {delay(2.0)} x="38" y="114" font-family="{SERIF}" font-size="52" fill="{INK}">{c["total"]:,} <tspan font-style="italic">contributions</tspan></text>
{''.join(bars)}
{''.join(side)}
"""
    write("activity.svg", svg(W, h, body, ["serif", "serif-i", "sans", "mono"],
                              f"{c['total']:,} contributions in the last 12 months, by month"))


# ---- 4 · world tiles ---------------------------------------------------------------------------
TILE_W, TILE_H = COL - 8, 210


def count_up(num, word, x, y, attrs, begin, dur=1.1, frames=18):
    """Number ticks up from zero via SMIL <set> frames (runs inside <img>), easing out."""
    m = re.match(r"([\d.]+)(.*)", num)
    val, suffix = float(m.group(1)), m.group(2)
    places = len(m.group(1).split(".")[1]) if "." in m.group(1) else 0
    tail = f' <tspan font-style="italic">{escape(word)}</tspan>'
    if STATIC:
        return f'<text x="{x}" y="{y}" {attrs}>{escape(num)}{tail}</text>'
    out = []
    for i in range(frames + 1):
        shown = num if i == frames else f"{val * (1 - (1 - i / frames) ** 3):.{places}f}{suffix}"
        off = "" if i == frames else f'<set attributeName="opacity" to="0" begin="{begin + dur * (i + 1) / frames:.3f}s"/>'
        out.append(f'<text x="{x}" y="{y}" {attrs} opacity="0">{escape(shown)}{tail}'
                   f'<set attributeName="opacity" to="1" begin="{begin + dur * i / frames:.3f}s"/>{off}</text>')
    return "".join(out)


def tile(pos, name, label, num, word, blurb):
    fill, on = WORLD[pos]
    t = 3.1 + pos * 0.25
    blurb_svg = "".join(f'<text class="rise" {delay(t + 0.75 + i * 0.1)} x="24" y="{150 + i * 20}" font-family="{SANS}" '
                        f'font-size="14" fill="{on}" opacity=".92">{escape(l)}</text>' for i, l in enumerate(wrap(blurb, 34)))
    body = f"""
<defs>
  <clipPath id="card"><rect width="{TILE_W:.2f}" height="{TILE_H}" rx="14"/></clipPath>
  <clipPath id="slot"><rect x="0" y="62" width="{TILE_W:.2f}" height="62"/></clipPath>
  <linearGradient id="gl" x1="0" x2="1"><stop offset="0" stop-color="#fff" stop-opacity="0"/>
    <stop offset=".5" stop-color="#fff" stop-opacity=".35"/><stop offset="1" stop-color="#fff" stop-opacity="0"/></linearGradient>
</defs>
<g class="land" {delay(t)}>
  <g clip-path="url(#card)">
    <rect width="{TILE_W:.2f}" height="{TILE_H}" fill="{fill}"/>
    <circle class="ripple" {delay(t + 0.5)} cx="{TILE_W - 40:.1f}" cy="{TILE_H - 40}" r="60" fill="none" stroke="{on}" stroke-opacity=".5" stroke-width="2"/>
    <rect class="glint" style="animation-delay:{t + 1.4:.2f}s" x="0" y="-20" width="90" height="{TILE_H + 40}" fill="url(#gl)" transform="translate(-260 0)"/>
  </g>
  <text class="slide" {delay(t + 0.35)} x="24" y="38" font-family="{MONO}" font-size="12" letter-spacing="1.2" fill="{on}">{label}</text>
  <g class="dart" {delay(t + 0.5)}><text class="nudge" style="animation-delay:{t + 1.3:.2f}s" x="250" y="38" font-family="{MONO}" font-size="14" fill="{on}">&#8594;</text></g>
  <g clip-path="url(#slot)"><g class="roll" {delay(t + 0.45)}>
    {count_up(num, word, 22, 112, f'font-family="{SERIF}" font-size="44" fill="{on}"', t + 0.45)}
  </g></g>
  {blurb_svg}
</g>
"""
    write(f"{name}.svg", svg(TILE_W, TILE_H, body, ["serif", "serif-i", "sans", "mono"],
                             f"{label}: {num} {word}. {blurb}", left=4 * pos, right=8 - 4 * pos))


# ---- 5 · what I'm coding -----------------------------------------------------------------------
REPO_W, REPO_H = COL - 8, 176


def section_title(theme):
    fg = "#e6edf3" if theme == "dark" else INK
    body = (f'<text class="rise" {delay(4.4)} x="2" y="46" font-family="{SERIF}" font-size="34" fill="{fg}">What I\'m '
            f'<tspan font-style="italic">coding</tspan></text>')
    write(f"title-coding-{theme}.svg", svg(W, 64, body, ["serif", "serif-i"], "What I'm coding", bottom=0))


def repo_card(i, name, desc, lang, stars, live):
    t = 4.6 + i * 0.12
    meta = "  ·  ".join(x for x in (lang, f"★ {stars}" if stars else "", "live" if live and not stars else "") if x)
    size = 18 if len(name) <= 20 else 15.5
    body = f"""
<rect width="{REPO_W:.2f}" height="{REPO_H}" rx="14" fill="{PAPER}"/>
<g class="rise" {delay(t)}>
  <rect x="24" y="30" width="8" height="8" rx="2" fill="{WORLD[i][0]}"/>
  <text x="40" y="39" font-family="{SANS}" font-weight="600" font-size="{size}" fill="{INK}">{escape(name)}</text>
  {text_rows(24, 72, wrap(desc, 34)[:3], 21, f'font-family="{SANS}" font-size="14" fill="{INK_SOFT}"')}
  <text x="24" y="{REPO_H - 24}" font-family="{MONO}" font-size="12" fill="{MUTED}">{escape(meta)}</text>
</g>
"""
    write(f"repo-{name}.svg", svg(REPO_W, REPO_H, body, ["sans", "sans-b", "mono"], f"{name}: {desc}",
                                  left=4 * i, right=8 - 4 * i))


if __name__ == "__main__":
    c, p = load("contributions.json"), load("profile.json")
    for f in os.listdir(OUT) if os.path.isdir(OUT) else []:
        if f.endswith(".svg"):
            os.remove(os.path.join(OUT, f))
    hero()
    heatmap(c)
    activity(c)
    for pos, (name, label, num, word, blurb) in enumerate(TILES):
        tile(pos, name, label, num.format(repos=p["original_repos"]), word, blurb)
    section_title("dark")
    section_title("light")
    for i, (name, desc, lang) in enumerate(REPOS):
        repo_card(i, name, desc, lang, p["stars"].get(name, 0), name in p["live"])
