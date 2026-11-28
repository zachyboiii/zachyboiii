"""Regenerates the pixel-room profile SVGs in assets/. Needs Pillow and GITHUB_TOKEN."""
import hashlib, io, json, os, re, textwrap, unicodedata, urllib.request
from html import escape
from pathlib import Path

from PIL import Image

USER = "zachyboiii"
NAME = "Zac"
TAGLINE = "Aspiring AI / Software Engineer. Building multi-agent systems and RAG pipelines."
FACTS = "Singapore · Computer Science and Design @ SUTD · GPA 4.65/5.0 · Global Distinguished Scholar"
LAT, LON = 1.35, 103.82
OUT = Path(__file__).parent / "assets"

BG, EDGE, TEXT, DIM, GREEN = "#161b22", "#262d36", "#e6edf3", "#8b949e", "#3fb950"
LANG_COLORS = {"Python": "#3572A5", "TypeScript": "#3178c6", "JavaScript": "#f1e05a",
               "Jupyter Notebook": "#DA5B0B", "CSS": "#663399", "HTML": "#e34c26",
               "Rust": "#dea584", "Java": "#b07219", "C": "#8a8a8a", "Swift": "#F05138"}

# privacy: PUBLIC keeps private repo names and commit messages out, even with a personal token
QUERY = """query($u: String!) { user(login: $u) {
  databaseId followers { totalCount }
  contributionsCollection {
    totalCommitContributions totalPullRequestContributions
    contributionCalendar { totalContributions weeks { contributionDays { contributionCount contributionLevel weekday } } }
  }
  pinnedItems(first: 6, types: REPOSITORY) { nodes { ... on Repository {
    name description isPrivate stargazerCount primaryLanguage { name } } } }
  repositories(first: 100, privacy: PUBLIC, ownerAffiliations: OWNER, isFork: false,
               orderBy: {field: PUSHED_AT, direction: DESC}) {
    totalCount nodes { name stargazerCount
      languages(first: 10) { edges { size node { name } } }
      defaultBranchRef { target { ... on Commit { history(first: 4) { nodes { messageHeadline } } } } } } }
} }"""


def get(url, data=None, headers=None):
    req = urllib.request.Request(url, data, {"User-Agent": "profile-readme", **(headers or {})})
    with urllib.request.urlopen(req, timeout=30) as r:
        return r.read()


def fetch_user():
    body = json.dumps({"query": QUERY, "variables": {"u": USER}}).encode()
    res = json.loads(get("https://api.github.com/graphql", body,
                         {"Authorization": f"Bearer {os.environ['GITHUB_TOKEN']}"}))
    if res.get("errors"):
        raise SystemExit(res["errors"])
    return res["data"]["user"]


def fetch_weather():
    try:
        url = (f"https://api.open-meteo.com/v1/forecast?latitude={LAT}&longitude={LON}"
               "&current=weather_code,is_day&timezone=auto")
        cur = json.loads(get(url))["current"]
        code, day = cur["weather_code"], bool(cur["is_day"])
    except (OSError, ValueError, KeyError):
        code, day = 0, False
    kind = "rain" if code >= 51 else "cloud" if code >= 2 else "clear"
    return kind, day


def streaks(counts):
    """(current, best). A zero on the last day (today) does not break the current streak yet."""
    best = run = 0
    for c in counts:
        run = run + 1 if c else 0
        best = max(best, run)
    cur = 0
    for c in reversed(counts if counts and counts[-1] else counts[:-1]):
        if not c:
            break
        cur += 1
    return cur, best


# 5x7 bitmap font for ASCII 32-126, five column bytes per glyph, bit 0 on top; bit 7 is a descender. GitHub serves SVGs
# with a CSP that blocks embedded fonts and data: images, so text and avatar are drawn as shapes.
FONT = bytes.fromhex(
    "0000000000" "00005f0000" "0007000700" "147f147f14" "242a7f2a12" "2313086462" "3649552250" "0005030000"
    "001c224100" "0041221c00" "082a1c2a08" "08083e0808" "0050300000" "0808080808" "0060600000" "2010080402"
    "3e5149453e" "00427f4000" "4261514946" "2141454b31" "1814127f10" "2745454539" "3c4a494930" "0171090503"
    "3649494936" "064949291e" "0036360000" "0056360000" "0008142241" "1414141414" "4122140800" "0201510906"
    "324979413e" "7e1111117e" "7f49494936" "3e41414122" "7f4141221c" "7f49494941" "7f09090901" "3e41415132"
    "7f0808087f" "00417f4100" "2040413f01" "7f08142241" "7f40404040" "7f0204027f" "7f0408107f" "3e4141413e"
    "7f09090906" "3e4151215e" "7f09192946" "4649494931" "01017f0101" "3f4040403f" "1f2040201f" "7f2018207f"
    "6314081463" "0304780403" "6151494543" "00007f4141" "0204081020" "41417f0000" "0402010204" "4040404040"
    "0001020400" "2054545478" "7f48444438" "3844444420" "384444487f" "3854545418" "087e090102" "18a4a4a47c"
    "7f08040478" "00447d4000" "2040443d00" "007f102844" "00417f4000" "7c04180478" "7c08040478" "3844444438"
    "fc24242418" "18242418fc" "7c08040408" "4854545420" "043f444020" "3c4040207c" "1c2040201c" "3c4030403c"
    "4428102844" "1ca0a0a07c" "4464544c44" "0008364100" "00007f0000" "0041360800" "0804081008")
EXTRA = {"·": bytes.fromhex("0000080000"), "★": bytes.fromhex("241c0f1c24")}


def clean(s):
    """Reduce to characters the font has; accents are folded, emoji and the like are dropped."""
    s = s.replace("…", "...").replace("—", "-").replace("–", "-").replace("’", "'")
    return "".join(c for c in unicodedata.normalize("NFKD", s) if " " <= c <= "~" or c in EXTRA)


def rect(x, y, w, h, fill, extra=""):
    return f'<rect x="{x}" y="{y}" width="{w}" height="{h}" fill="{fill}" {extra}/>'


def text(x, y, s, px=2, fill=TEXT, anchor="start", bold=False):
    """Pixel text with its baseline at y. Each font pixel is px wide, a character 6*px."""
    s = clean(s)
    width = len(s) * 6 * px - px
    x -= {"start": 0, "middle": width // 2, "end": width}[anchor]
    w = px + (px // 2 if bold else 0)
    d = []
    for i, ch in enumerate(s):
        cols = EXTRA.get(ch) or FONT[(ord(ch) - 32) * 5:(ord(ch) - 31) * 5]
        for cx, bits in enumerate(cols):
            d += [f"M{x + (i * 6 + cx) * px} {y + (row - 7) * px}h{w}v{px}h-{w}z"
                  for row in range(8) if bits >> row & 1]
    return f'<path fill="{fill}" d="{"".join(d)}"/>'


def sprite(x, y, rows, colors, cell=4, extra=""):
    """Draws a string map; characters missing from colors are transparent."""
    return f"<g {extra}>" + "".join(
        rect(x + m.start() * cell, y + j * cell, len(m[0]) * cell, cell, colors[m[1]])
        for j, row in enumerate(rows) for m in re.finditer(r"(.)\1*", row) if m[1] in colors) + "</g>"


def label(x, y, s, size=14, fill=TEXT, anchor="start", bold=False,
          family="-apple-system,Segoe UI,Helvetica,Arial,sans-serif"):
    """Unpixelated text; pixel text() is kept for headers and the room's sign."""
    return (f'<text x="{x}" y="{y}" font-family="{family}" '
            f'font-size="{size}" font-weight="{700 if bold else 400}" fill="{fill}" '
            f'text-anchor="{anchor}">{escape(s)}</text>')


def clip(s, n):
    return s if len(s) <= n else s[:n - 1] + "…"


def svg(name, w, h, body, css=""):
    OUT.mkdir(exist_ok=True)
    (OUT / f"{name}.svg").write_text(
        f'<svg xmlns="http://www.w3.org/2000/svg" width="{w}" height="{h}" viewBox="0 0 {w} {h}" '
        f'shape-rendering="crispEdges"><style>{css}</style>{body}</svg>\n', encoding="utf-8")


def box(x, y, w, h, fill, c=4):
    """Rectangle with stepped corners."""
    return rect(x + c, y, w - 2 * c, h, fill) + rect(x, y + c, w, h - 2 * c, fill)


def panel(w, h):
    return box(0, 0, w, h, EDGE) + rect(4, 4, w - 8, h - 8, BG)


CAT = ["..............o....o..",
       "..............oo..oo..",
       "..............ooooooo.",
       "....oooooooooooooooooo",
       "..oosoosoosooooookkokk",
       ".oooosoosoosoooooooppo",
       "oo.ooooooooooooowwwwo.",
       "dddddddddddd.ww....ww."]
LEAVES = [".....gg.......",
          "....gGGg..gg..",
          "..g.gGGg.gGGg.",
          ".gGg.gg.gGGg..",
          "gGGGg.s.gGg...",
          ".gGGGgs.sg....",
          "..ggGGssg.gg..",
          "......ss.gGGg.",
          "..gg..ssgGGg..",
          ".gGGg.ssgg....",
          "..gGGgss......",
          "....ggss......",
          "......ss......",
          "......ss......"]
POT = ["rrrrrrrrrrrrrr",
       "rllllllllllllr",
       ".rrrrrrrrrrrr.",
       ".rlrrrrrrrrdr.",
       ".rlrrrrrrrrdr.",
       "..rlrrrrrrdr..",
       "..rlrrrrrrdr..",
       "..dddddddddd.."]
CLOCK = ["....kkkkkk....",
         "..kkffffffkk..",
         ".kffffkkffffk.",
         ".kffffffffffk.",
         "kffffffffffffk",
         "kffffffffffffk",
         "kfkffffffffkfk",
         "kfkffffffffkfk",
         "kffffffffffffk",
         "kffffffffffffk",
         ".kffffffffffk.",
         ".kffffkkffffk.",
         "..kkffffffkk..",
         "....kkkkkk...."]
MOON = ["...mmm..", ".mmm....", "mmm.....", "mmm.....", "mmm.....", "mmmm...m", ".mmmmmm.", "..mmmm.."]
SUN = ["...mm...", ".mmmmmm.", ".mmmmmm.", "mmmmmmmm", "mmmmmmmm", ".mmmmmm.", ".mmmmmm.", "...mm..."]
CLOUD = [".....cccc.......", "...cccccccc.....", "..ccccccccccccc.", "cccccccccccccccc", ".dddddddddddddd."]
MUG = ["wwwwww..", "wkkkkw..", "wwwwwwww", "wwwwww.w", "wrrrrwww", "wwwwww..", ".wwww..."]
STEAM = ["s.", ".s", "s.", ".s"]
LAMP = ["...yyyyyy...", "..yyyyyyyy..", ".yyyyyyyyyy.", "yyyyyyyyyyyy", "dddddddddddd", "....wwww...."]
TROPHY = ["yyyyyyy", ".yyyyy.", "..yyy..", "...y...", "...y...", "..yyy..", ".ddddd."]


def room(commits, languages, weather):
    kind, day = weather
    ink = "#10131f"
    b = ['<clipPath id="s"><rect x="296" y="112" width="264" height="124"/></clipPath>',
         rect(0, 0, 840, 420, "#1d2233")]
    # striped, speckled wallpaper and a plank floor
    b += [rect(x, 0, 8, 332, "#212741") for x in range(24, 840, 64)]
    b += [rect(x, y, 4, 4, "#2b3252") for y in range(16, 320, 32) for x in range(56 + y % 64 // 2, 840, 64)]
    b += [rect(0, 324, 840, 8, "#6b4532"), rect(0, 332, 840, 4, ink), rect(0, 336, 840, 84, "#4a3028")]
    for row, y in enumerate(range(336, 420, 20)):
        b.append(rect(0, y + 16, 840, 4, "#34201a"))
        b += [rect(x, y, 4, 16, "#34201a") for x in range(row * 52 % 160, 840, 160)]
        b += [rect(x, y + 8, 24, 4, "#573a30") for x in range(row * 88 % 120 + 20, 840, 120)]

    # window with a city skyline
    sky = ("#6cb6ff" if kind == "clear" else "#8899aa") if day else "#0b1026"
    b += [box(24, 44, 208, 164, ink), rect(32, 52, 192, 148, "#6b4532"), rect(40, 60, 176, 132, sky)]
    if not day:
        b.append(sprite(168, 72, MOON, {"m": "#f4ecc2"}))
        b += [rect(x, y, 4, 4, "#fff", f'class="tw" style="animation-delay:{i * .4}s"')
              for i, (x, y) in enumerate([(56, 76), (100, 112), (148, 96), (196, 132), (64, 132), (116, 68)])]
    elif kind == "clear":
        b.append(sprite(168, 72, SUN, {"m": "#ffe066"}))
    for x, top in zip(range(40, 216, 24), [164, 148, 172, 140, 160, 152, 168, 144]):
        b.append(rect(x, top, min(24, 216 - x), 192 - top, "#171c33"))
        b += [rect(x + wx, wy, 4, 4, "#f2c94c") for wy in range(top + 8, 188, 12) for wx in (4, 12)
              if x + wx + 4 <= 216 and (x // 8 + wx // 4 + wy // 12) % 3 == 0]
    if kind != "clear":
        b += [sprite(x, y, CLOUD, {"c": "#c9d1d9", "d": "#8b949e"}) for x, y in [(52, 72), (124, 104)]]
    if kind == "rain":
        b += [rect(48 + i * 14, 128, 4, 12, "#9ecbff",
                    f'class="rain" style="animation-delay:-{(i * 7 % 12) / 10}s"') for i in range(12)]
    b += [rect(124, 60, 8, 132, "#6b4532"), rect(40, 120, 176, 8, "#6b4532"),
          rect(16, 208, 224, 12, "#8a5a3c"), rect(16, 216, 224, 4, "#5c3a28")]

    # name sign and clock
    sign_w = len(NAME) * 24 + 32
    left = 428 - sign_w // 2
    b += [box(left, 24, sign_w, 56, ink), rect(left + 4, 28, sign_w - 8, 48, "#f4ecc2"),
          rect(left + 4, 72, sign_w - 8, 4, "#c9b98a"), text(428, 66, NAME.upper(), 4, ink, "middle", True)]
    b += [sprite(700, 28, CLOCK, {"k": ink, "f": "#f4ecc2"}),
          rect(728, 40, 4, 20, "#e5534b", 'class="hand"'), rect(728, 56, 16, 4, ink)]

    # shelves: one book per language, then a trophy and a box
    for i, lang in enumerate(languages[:7]):
        x, h = 660 + i * 20, 56 - 4 * (i * 3 % 6)
        b += [rect(x, 164 - h, 16, h, ink),
              rect(x + 4, 168 - h, 8, h - 4, LANG_COLORS.get(lang, "#8250df")),
              rect(x + 4, 176 - h, 8, 4, "#f4ecc2")]
    for y in (164, 236):
        b += [rect(644, y, 172, 8, "#8a5a3c"), rect(644, y + 8, 172, 4, "#5c3a28"),
              rect(656, y + 12, 8, 12, "#5c3a28"), rect(796, y + 12, 8, 12, "#5c3a28")]
    b += [sprite(668, 208, TROPHY, {"y": "#f2c94c", "d": "#8a5a3c"}),
          box(744, 208, 48, 28, "#3a4152"), rect(756, 216, 24, 4, "#8b949e")]

    # lamp, monitor scrolling the latest commits, desk
    b += ['<path d="M236 168h40v12h8v16h8v24h8v36h-88v-36h8v-24h8v-16h8z" fill="#f2c94c" opacity=".08"/>',
          sprite(232, 144, LAMP, {"y": "#f2c94c", "d": "#c99a2e", "w": "#fff3b0"}),
          rect(252, 168, 8, 88, "#3a4152"), rect(236, 248, 40, 8, "#3a4152")]
    b += [box(284, 100, 288, 148, ink), rect(288, 104, 280, 140, "#3a4152"), rect(296, 112, 264, 124, "#0d1117"),
          rect(552, 236, 4, 4, GREEN), rect(412, 244, 32, 12, "#3a4152"), rect(396, 252, 64, 4, "#8b949e")]
    lines = ["$ git log --oneline"] + [clip(c, 36) for c in commits]
    rows = "".join(label(304, 125 + i * 18, s, 11, GREEN, family="ui-monospace,Consolas,Menlo,monospace")
                   for i, s in enumerate(lines + lines))
    b.append(f'<g clip-path="url(#s)"><g class="scroll">{rows}</g></g>')
    b += [rect(212, 256, 412, 8, "#a8744c"), rect(212, 264, 412, 8, "#8a5a3c"), rect(212, 272, 412, 4, ink)]
    for x in (228, 592):
        b += [rect(x, 276, 16, 80, "#5c3a28"), rect(x, 276, 4, 80, "#8a5a3c")]
    # chair
    b += [box(384, 288, 88, 52, ink), rect(392, 292, 72, 40, "#2f6f4f"), rect(392, 292, 72, 4, "#3fb950"),
          rect(424, 340, 8, 28, "#3a4152"), rect(396, 368, 64, 8, "#3a4152"),
          rect(392, 376, 12, 8, ink), rect(452, 376, 12, 8, ink)]

    # mug with steam, plant, sleeping cat
    b.append(sprite(584, 228, MUG, {"w": "#e6edf3", "k": "#6b4532", "r": "#e5534b"}))
    b += [sprite(588 + i * 12, 208, STEAM, {"s": "#c9d1d9"}, 4,
                 f'class="steam" style="animation-delay:{i * .8}s"') for i in range(2)]
    b += [sprite(80, 252, LEAVES, {"g": "#2f8f46", "G": "#3fb950", "s": "#236b35"}),
          sprite(80, 308, POT, {"r": "#a8552f", "l": "#cf7447", "d": "#75391f"})]
    b.append(sprite(652, 348, CAT, {"o": "#e8a04c", "s": "#b8722a", "d": "#2a1a15", "k": ink,
                                    "p": "#f28b9b", "w": "#f4ecc2"}, 5, 'class="breathe"'))
    b += [f'<g class="zz" style="animation-delay:{i}s">{text(768 + i * 16, 336 - i * 16, "z", 2, DIM)}</g>'
          for i in range(3)]

    css = (f"@keyframes scroll{{to{{transform:translateY(-{len(lines) * 18}px)}}}}"
           f".scroll{{animation:scroll {len(lines) * 1.5}s steps({len(lines)}) infinite}}"
           "@keyframes tw{50%{opacity:.2}}.tw{animation:tw 2s steps(2) infinite}"
           "@keyframes rain{to{transform:translateY(52px)}}.rain{animation:rain 1.2s steps(13) infinite}"
           "@keyframes spin{to{transform:rotate(360deg)}}.hand{transform-origin:730px 58px;animation:spin 60s steps(8) infinite}"
           "@keyframes steam{from{opacity:1}to{opacity:0;transform:translateY(-16px)}}.steam{animation:steam 1.6s steps(4) infinite}"
           "@keyframes breathe{50%{transform:translateY(4px)}}.breathe{animation:breathe 3s steps(1) infinite}"
           "@keyframes zz{50%{opacity:1}}.zz{opacity:0;animation:zz 3s steps(2) infinite}")
    svg("room", 840, 420, "".join(b), css)


def header(name, title):
    svg(f"header-{name}", 840, 44, panel(840, 44) + text(28, 33, f"> {title}", 3, GREEN))


def about(avatar, followers, repos, stars):
    b = [panel(840, 210), text(28, 44, "> ABOUT", 2, GREEN), label(28, 86, NAME, 28, bold=True)]
    b += [label(28, 116 + i * 22, s, 15) for i, s in enumerate(textwrap.wrap(TAGLINE, 80)[:2])]
    b += [label(28, 162 + i * 18, s, 12, DIM) for i, s in enumerate(textwrap.wrap(FACTS, 95)[:2])]
    b.append(label(28, 190, f"{followers} followers · {repos} public repositories · ★ {stars}", 12, DIM))
    img = Image.open(io.BytesIO(avatar)).convert("RGB").resize((29, 29))
    b.append(box(686, 42, 124, 124, TEXT))
    b += [rect(690 + x * 4, 46 + y * 4, 4, 4, "#%02x%02x%02x" % img.getpixel((x, y)))
          for y in range(29) for x in range(29)]
    svg("about", 840, 210, "".join(b))


def stats(items):
    b = [panel(840, 100)]
    for i, (value, name) in enumerate(items):
        x = 28 + i * 210
        b += [label(x, 54, value, 32, bold=True), label(x, 78, name, 12, DIM)]
    svg("stats", 840, 100, "".join(b))


def project(i, repo):
    lang = (repo["primaryLanguage"] or {}).get("name", "")
    color = LANG_COLORS.get(lang, "#8250df")
    b = [panel(414, 160), box(16, 20, 90, 90, "#0d1117")]
    # identicon: 7x7 mirrored sprite seeded by the repo name
    seed = int.from_bytes(hashlib.sha256(repo["name"].encode()).digest(), "big")
    for y in range(7):
        for x in range(4):
            if seed >> (y * 4 + x) & 1:
                b += [rect(23 + cx * 11, 27 + y * 11, 11, 11, color) for cx in {x, 6 - x}]
    name = repo["name"] if len(repo["name"]) <= 30 else repo["name"][:29] + "…"
    b.append(label(122, 38, name, 16, bold=True))
    desc = repo["description"] or "A project in progress."
    b += [label(122, 62 + n * 18, s, 13, DIM)
          for n, s in enumerate(textwrap.wrap(desc, 40, max_lines=4, placeholder=" …"))]
    b += [label(20, 140, f"★ {repo['stargazerCount']}", 13, GREEN), rect(122, 130, 10, 10, color),
          label(140, 140, lang, 12, DIM)]
    svg(f"project-{i}", 414, 160, "".join(b))


def activity(weeks, current, best, total):
    shades = {"NONE": "#222a35", "FIRST_QUARTILE": "#0e4429", "SECOND_QUARTILE": "#006d32",
              "THIRD_QUARTILE": "#26a641", "FOURTH_QUARTILE": "#39d353"}
    b = [panel(840, 190), text(28, 40, "> ACTIVITY", 2, GREEN)]
    for x, week in enumerate(weeks[-53:]):
        b += [rect(28 + x * 12, 74 + d["weekday"] * 12, 10, 10, shades[d["contributionLevel"]])
              for d in week["contributionDays"]]
    for i, (name, value) in enumerate([("CURRENT STREAK", f"{current} day{'s' * (current != 1)}"),
                                       ("BEST STREAK", f"{best} day{'s' * (best != 1)}"),
                                       ("LAST 12 MONTHS", str(total))]):
        y = 44 + i * 50
        b += [label(692, y, name, 11, DIM), label(692, y + 22, value, 20, bold=True)]
    svg("activity", 840, 190, "".join(b))


def main():
    u = fetch_user()
    repos = u["repositories"]["nodes"]
    sizes, commits = {}, []
    for r in repos:
        for e in r["languages"]["edges"]:
            sizes[e["node"]["name"]] = sizes.get(e["node"]["name"], 0) + e["size"]
        if r["name"] != USER and r["defaultBranchRef"] and len(commits) < 10:
            history = r["defaultBranchRef"]["target"]["history"]["nodes"]
            commits += [f"{r['name']}: {c['messageHeadline']}" for c in history]
    cc = u["contributionsCollection"]
    cal = cc["contributionCalendar"]
    current, best = streaks([d["contributionCount"] for w in cal["weeks"] for d in w["contributionDays"]])
    stars = sum(r["stargazerCount"] for r in repos)

    room(commits[:10], sorted(sizes, key=sizes.get, reverse=True), fetch_weather())
    about(get(f"https://avatars.githubusercontent.com/u/{u['databaseId']}?s=48"),
          u["followers"]["totalCount"], u["repositories"]["totalCount"], stars)
    stats([(str(cc["totalCommitContributions"]), "COMMITS"),
           (str(cc["totalPullRequestContributions"]), "PULL REQS"),
           (str(stars), "STARS"), (f"{best}D", "BEST STREAK")])
    for i, repo in enumerate([r for r in u["pinnedItems"]["nodes"] if not r["isPrivate"]]):
        project(i, repo)
    activity(cal["weeks"], current, best, cal["totalContributions"])
    header("projects", "PROJECTS")


if __name__ == "__main__":
    assert streaks([1, 1, 0, 1, 1, 1, 0]) == (3, 3) and streaks([1, 0, 0]) == (0, 1) and streaks([]) == (0, 0)
    main()
