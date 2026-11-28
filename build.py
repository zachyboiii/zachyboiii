"""Regenerates the pixel-room profile SVGs in assets/. Stdlib only; needs GITHUB_TOKEN."""
import base64, json, os, textwrap, urllib.request
from pathlib import Path
from xml.sax.saxutils import escape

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


def rect(x, y, w, h, fill, extra=""):
    return f'<rect x="{x}" y="{y}" width="{w}" height="{h}" fill="{fill}" {extra}/>'


def text(x, y, s, size=13, fill=TEXT, extra=""):
    return f'<text x="{x}" y="{y}" font-size="{size}" fill="{fill}" {extra}>{escape(s)}</text>'


def clip(s, n):
    return s if len(s) <= n else s[:n - 1] + "…"


def svg(name, w, h, body, css=""):
    OUT.mkdir(exist_ok=True)
    (OUT / f"{name}.svg").write_text(
        f'<svg xmlns="http://www.w3.org/2000/svg" width="{w}" height="{h}" viewBox="0 0 {w} {h}" '
        f'font-family="ui-monospace,Consolas,Menlo,monospace" shape-rendering="crispEdges">'
        f"<style>{css}</style>{body}</svg>\n", encoding="utf-8")


def panel(w, h):
    return rect(0.5, 0.5, w - 1, h - 1, BG, f'rx="8" stroke="{EDGE}"')


def room(commits, languages, weather):
    kind, day = weather
    b = ['<clipPath id="r"><rect width="840" height="420" rx="10"/></clipPath>',
         '<clipPath id="s"><rect x="320" y="108" width="220" height="130"/></clipPath>',
         '<g clip-path="url(#r)">', rect(0, 0, 840, 420, "#1d2233")]
    b += [rect(x, 0, 2, 335, "#222840") for x in range(40, 840, 80)]
    b += [rect(0, 335, 840, 85, "#4a3028")]
    b += [rect(0, y, 840, 2, "#3a241e") for y in range(335, 420, 22)]

    # window
    sky = ("#6cb6ff" if kind == "clear" else "#8899aa") if day else "#0b1026"
    b += [rect(30, 45, 200, 155, "#10131f"), rect(40, 55, 180, 135, sky)]
    if kind == "clear" and day:
        b.append(rect(170, 75, 26, 26, "#ffe066"))
    elif not day:
        b += [rect(180, 72, 10, 30, "#f4ecc2"), rect(180, 92, 24, 10, "#f4ecc2")]
        b += [rect(x, y, 3, 3, "#fff", f'class="tw" style="animation-delay:{i * .4}s"')
              for i, (x, y) in enumerate([(60, 75), (95, 130), (150, 95), (200, 160), (75, 170)])]
    if kind != "clear":
        for x, y in [(55, 70), (95, 135)]:
            b += [rect(x, y + 10, 62, 14, "#c9d1d9"), rect(x + 14, y, 30, 12, "#c9d1d9")]
    if kind == "rain":
        b += [rect(48 + i * 14, 125, 2, 9, "#9ecbff",
                    f'class="rain" style="animation-delay:-{(i * 7 % 12) / 10}s"') for i in range(12)]
    b += [rect(128, 55, 5, 135, "#10131f"), rect(40, 120, 180, 5, "#10131f"), rect(24, 200, 212, 10, "#6b4532")]

    # name sign and clock
    sign_w = len(NAME) * 20 + 24
    b += [rect(430 - sign_w / 2, 36, sign_w, 44, "#f4ecc2", 'stroke="#10131f" stroke-width="4"'),
          text(430, 69, NAME.upper(), 30, "#10131f", 'text-anchor="middle" font-weight="bold"')]
    b += ['<circle cx="730" cy="60" r="26" fill="#f4ecc2" stroke="#10131f" stroke-width="5"/>',
          rect(728, 41, 4, 21, "#10131f", 'class="hand"'), rect(728, 58, 17, 4, "#10131f")]

    # bookshelf: one book per language
    for i, lang in enumerate(languages[:7]):
        h = 52 - (i * 13 % 22)
        b.append(rect(662 + i * 19, 165 - h, 15, h, LANG_COLORS.get(lang, "#8250df"),
                      'stroke="#10131f"'))
    b += [rect(650, 165, 160, 9, "#6b4532"), rect(650, 230, 160, 9, "#6b4532")]
    b.append(text(730, 190, " · ".join(languages[:3]), 9, DIM, 'text-anchor="middle"'))

    # desk, lamp, monitor scrolling the latest commits
    b += [rect(250, 258, 360, 14, "#8a5a3c"), rect(265, 272, 12, 78, "#5c3a28"), rect(583, 272, 12, 78, "#5c3a28")]
    b += [rect(262, 140, 44, 20, "#f2c94c"), rect(281, 160, 5, 98, "#3a4152"), rect(268, 252, 32, 6, "#3a4152")]
    b += [rect(310, 98, 240, 150, "#3a4152"), rect(320, 108, 220, 130, "#0d1117"),
          rect(418, 248, 24, 10, "#3a4152")]
    lines = ["$ git log --oneline"] + [clip(c, 34) for c in commits]
    rows = "".join(text(328, 124 + i * 18, s, 10, GREEN) for i, s in enumerate(lines + lines))
    b.append(f'<g clip-path="url(#s)"><g class="scroll">{rows}</g></g>')

    # mug with steam
    b += [rect(562, 238, 20, 20, "#e6edf3"), rect(582, 243, 7, 10, "#e6edf3")]
    b += [rect(567 + i * 8, 224, 3, 9, "#c9d1d9", f'class="steam" style="animation-delay:{i * .8}s"')
          for i in range(2)]

    # plant
    b += [rect(95, 312, 50, 42, "#a8552f"), rect(117, 245, 7, 67, "#2f8f46")]
    b += [rect(x, y, 26, 11, "#3fb950") for x, y in [(91, 262), (124, 245), (124, 284), (91, 292)]]

    # sleeping cat
    cat = "#e8a04c"
    b += [rect(665, 352, 74, 26, cat, 'class="breathe"'), rect(726, 338, 28, 30, cat),
          rect(726, 330, 8, 10, cat), rect(746, 330, 8, 10, cat), rect(645, 368, 24, 8, cat),
          rect(732, 350, 7, 2, "#10131f"), rect(744, 350, 6, 2, "#10131f")]
    b += [text(762 + i * 10, 326 - i * 10, "z", 14, DIM, f'class="zz" style="animation-delay:{i}s"')
          for i in range(3)]
    b.append("</g>")

    height = len(lines) * 18
    css = (f"@keyframes scroll{{to{{transform:translateY(-{height}px)}}}}"
           f".scroll{{animation:scroll {len(lines) * 1.5}s steps({len(lines)}) infinite}}"
           "@keyframes tw{50%{opacity:.2}}.tw{animation:tw 2s steps(2) infinite}"
           "@keyframes rain{to{transform:translateY(55px)}}.rain{animation:rain 1.2s linear infinite}"
           "@keyframes spin{to{transform:rotate(360deg)}}.hand{transform-origin:730px 60px;animation:spin 60s steps(60) infinite}"
           "@keyframes steam{from{opacity:1}to{opacity:0;transform:translateY(-16px)}}.steam{animation:steam 1.6s steps(6) infinite}"
           "@keyframes breathe{50%{transform:translateY(2px)}}.breathe{animation:breathe 3s steps(2) infinite}"
           "@keyframes zz{0%,100%{opacity:0}50%{opacity:1}}.zz{opacity:0;animation:zz 3s infinite}")
    svg("room", 840, 420, "".join(b), css)


def about(avatar, followers, repos, stars):
    b = [panel(840, 190), text(28, 40, "> ABOUT", 15, GREEN), text(28, 80, NAME, 24, extra='font-weight="bold"')]
    b += [text(28, 110 + i * 18, s) for i, s in enumerate(textwrap.wrap(TAGLINE, 76)[:2])]
    b.append(text(28, 155, FACTS, 10, DIM))
    b.append(text(28, 173, f"{followers} followers · {repos} public repositories · ★ {stars}", 10, DIM))
    b += [rect(690, 34, 122, 122, TEXT),
          f'<image x="693" y="37" width="116" height="116" style="image-rendering:pixelated" '
          f'href="data:image/png;base64,{base64.b64encode(avatar).decode()}"/>']
    svg("about", 840, 190, "".join(b))


def stats(items):
    b = [panel(840, 80)]
    for i, (value, label) in enumerate(items):
        x = 28 + i * 210
        b += [text(x, 42, value, 30, extra='font-weight="bold"'), text(x, 63, label, 12, DIM, 'letter-spacing="2"')]
    svg("stats", 840, 80, "".join(b))


def project(i, repo):
    lang = (repo["primaryLanguage"] or {}).get("name", "")
    color = LANG_COLORS.get(lang, "#8250df")
    b = [panel(414, 150), rect(16, 22, 90, 90, color, 'opacity=".3"')]
    # identicon: 7x7 mirrored sprite seeded by the repo name
    seed = int.from_bytes(__import__("hashlib").sha256(repo["name"].encode()).digest(), "big")
    for y in range(7):
        for x in range(4):
            if seed >> (y * 4 + x) & 1:
                b += [rect(23 + cx * 11, 29 + y * 11, 11, 11, color) for cx in {x, 6 - x}]
    b.append(text(122, 38, clip(repo["name"], 30), 15, extra='font-weight="bold"'))
    desc = repo["description"] or "A project in progress."
    b += [text(122, 62 + n * 16, s, 11, DIM)
          for n, s in enumerate(textwrap.wrap(desc, 41, max_lines=3, placeholder="…"))]
    b += [text(122, 132, f"★ {repo['stargazerCount']}", 12, GREEN), rect(292, 123, 9, 9, color),
          text(307, 132, lang, 11, DIM)]
    svg(f"project-{i}", 414, 150, "".join(b))


def activity(weeks, current, best, total):
    shades = {"NONE": "#222a35", "FIRST_QUARTILE": "#0e4429", "SECOND_QUARTILE": "#006d32",
              "THIRD_QUARTILE": "#26a641", "FOURTH_QUARTILE": "#39d353"}
    b = [panel(840, 190), text(28, 40, "> ACTIVITY", 15, GREEN)]
    for x, week in enumerate(weeks[-53:]):
        b += [rect(28 + x * 12, 70 + d["weekday"] * 12, 10, 10, shades[d["contributionLevel"]])
              for d in week["contributionDays"]]
    for i, (label, value) in enumerate([("CURRENT STREAK", f"{current} days"),
                                        ("BEST STREAK", f"{best} days"), ("LAST 12 MONTHS", str(total))]):
        y = 50 + i * 46
        b += [text(695, y, label, 10, DIM), text(695, y + 22, value, 19, extra='font-weight="bold"')]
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


if __name__ == "__main__":
    assert streaks([1, 1, 0, 1, 1, 1, 0]) == (3, 3) and streaks([1, 0, 0]) == (0, 1) and streaks([]) == (0, 0)
    main()
