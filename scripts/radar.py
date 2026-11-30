"""Render assets/radar.svg: a radar sweep over my PRs merged into other people's repos.

Stdlib only so the GitHub Action needs no install. Reads GITHUB_TOKEN if set.
"""
import html
import json
import math
import os
import urllib.parse
import urllib.request
from datetime import datetime

LOGIN = "Shanmukh-l33t"
OUT = os.path.join(os.path.dirname(__file__), "..", "assets", "radar.svg")
BG, ACCENT, DIM, GRID = "#050805", "#57e255", "#2e8b2e", "#0e1a0e"
W, H = 1200, 600
CX, CY, R = 300, 330, 230
SWEEP = 6.0  # seconds per revolution
LIST_MAX = 12
# CTF easter egg, hinted at in README.md
FLAG_B64 = "bDMzdHtyNGQ0cl9zMzNzX3kwdX0="


def api(path):
    req = urllib.request.Request("https://api.github.com/" + path, headers={"Accept": "application/vnd.github+json"})
    token = os.environ.get("GITHUB_TOKEN")
    if token:
        req.add_header("Authorization", "Bearer " + token)
    with urllib.request.urlopen(req, timeout=30) as r:
        return json.load(r)


def search(q):
    return api("search/issues?per_page=100&q=" + urllib.parse.quote(q))


def is_listing(repo):
    # awesome-list entries are directory listings, not code fixes
    return "awesome" in repo.lower()


def fetch():
    merged = []
    for it in search(f"author:{LOGIN} is:pr is:merged -user:{LOGIN}")["items"]:
        repo = "/".join(it["repository_url"].split("/")[-2:])
        if repo.split("/")[0].lower() == LOGIN.lower() or is_listing(repo):
            continue
        pr = api(f"repos/{repo}/pulls/{it['number']}")
        if not pr.get("merged"):  # search can lag; only count real merges
            continue
        merged.append({
            "repo": repo, "n": pr["number"], "title": pr["title"],
            "at": pr["merged_at"], "by": (pr.get("merged_by") or {}).get("login", ""),
            "add": pr["additions"], "del": pr["deletions"],
        })
    merged.sort(key=lambda m: m["at"], reverse=True)
    open_items = search(f"author:{LOGIN} is:pr is:open -user:{LOGIN}")
    open_prs = [i for i in open_items["items"]
                if not is_listing(i["repository_url"]) and f"/{LOGIN}/" not in i["repository_url"]]
    repos = {m["repo"] for m in merged} | {"/".join(i["repository_url"].split("/")[-2:]) for i in open_prs}
    return merged, len(open_prs), len(repos)


def blip_pos(i, total, at, oldest, newest):
    # spread blips by golden angle; newer patches sit closer to the centre
    ang = (i * 137.508 + 20) % 360
    span = max((newest - oldest), 1)
    frac = (newest - at) / span
    rad = R * (0.28 + 0.62 * frac)
    a = math.radians(ang)
    return ang, CX + rad * math.cos(a), CY + rad * math.sin(a)


def render(merged, n_open, n_repos):
    ts = [datetime.fromisoformat(m["at"].replace("Z", "+00:00")).timestamp() for m in merged] or [0]
    oldest, newest = min(ts), max(ts)
    o = [f'<svg xmlns="http://www.w3.org/2000/svg" width="{W}" height="{H}" viewBox="0 0 {W} {H}" font-family="ui-monospace,SFMono-Regular,Menlo,Consolas,monospace">',
         f"<!-- you read the source. flag (base64): {FLAG_B64} -->",
         f'<rect width="{W}" height="{H}" fill="{BG}"/>']
    for x in range(0, W, 40):
        o.append(f'<rect x="{x}" y="0" width="1" height="{H}" fill="{GRID}"/>')
    for y in range(0, H, 40):
        o.append(f'<rect x="0" y="{y}" width="{W}" height="1" fill="{GRID}"/>')
    # header
    o.append(f'<text x="40" y="52" fill="{ACCENT}" font-size="22" font-weight="700" letter-spacing="3">&gt; UPSTREAM PATCH RADAR</text>')
    o.append(f'<text x="40" y="78" fill="{DIM}" font-size="13" letter-spacing="1">fixes of mine that maintainers merged into their own code · rescanned daily</text>')
    o.append(f'<rect x="398" y="34" width="12" height="22" fill="{ACCENT}"><animate attributeName="opacity" values="1;1;0;0" keyTimes="0;0.5;0.5;1" dur="1s" repeatCount="indefinite"/></rect>')
    # radar scope
    for k in (1, 2, 3, 4):
        o.append(f'<circle cx="{CX}" cy="{CY}" r="{R * k / 4:.0f}" fill="none" stroke="{DIM}" stroke-opacity="{0.25 + 0.1 * k:.2f}" stroke-width="1"/>')
    o.append(f'<line x1="{CX - R}" y1="{CY}" x2="{CX + R}" y2="{CY}" stroke="{DIM}" stroke-opacity="0.35"/>')
    o.append(f'<line x1="{CX}" y1="{CY - R}" x2="{CX}" y2="{CY + R}" stroke="{DIM}" stroke-opacity="0.35"/>')
    for deg in range(0, 360, 10):
        a = math.radians(deg)
        r1 = R - (10 if deg % 30 == 0 else 5)
        o.append(f'<line x1="{CX + r1 * math.cos(a):.1f}" y1="{CY + r1 * math.sin(a):.1f}" x2="{CX + R * math.cos(a):.1f}" y2="{CY + R * math.sin(a):.1f}" stroke="{DIM}" stroke-opacity="0.6"/>')
    # sweep: trailing slices behind a bright leading edge, rotated clockwise
    o.append("<g>")
    for s in range(14):
        a0, a1 = math.radians(-(s + 1) * 4), math.radians(-s * 4)
        o.append(f'<path d="M{CX},{CY} L{CX + R * math.cos(a0):.1f},{CY + R * math.sin(a0):.1f} A{R},{R} 0 0 1 {CX + R * math.cos(a1):.1f},{CY + R * math.sin(a1):.1f} Z" fill="{ACCENT}" fill-opacity="{0.28 * (1 - s / 14):.3f}"/>')
    o.append(f'<line x1="{CX}" y1="{CY}" x2="{CX + R}" y2="{CY}" stroke="{ACCENT}" stroke-width="2"/>')
    o.append(f'<animateTransform attributeName="transform" type="rotate" from="0 {CX} {CY}" to="360 {CX} {CY}" dur="{SWEEP}s" repeatCount="indefinite"/></g>')
    o.append(f'<circle cx="{CX}" cy="{CY}" r="4" fill="{ACCENT}"/>')
    # blips light up as the sweep passes them
    for i, (m, t) in enumerate(zip(merged, ts)):
        ang, x, y = blip_pos(i, len(merged), t, oldest, newest)
        begin = f"{ang / 360 * SWEEP:.2f}s"
        o.append(f'<circle cx="{x:.1f}" cy="{y:.1f}" r="5" fill="{ACCENT}" opacity="0.2"><animate attributeName="opacity" values="1;0.2;0.2" keyTimes="0;0.6;1" dur="{SWEEP}s" begin="{begin}" repeatCount="indefinite"/></circle>')
        o.append(f'<circle cx="{x:.1f}" cy="{y:.1f}" r="5" fill="none" stroke="{ACCENT}" opacity="0"><animate attributeName="r" values="5;22;22" keyTimes="0;0.35;1" dur="{SWEEP}s" begin="{begin}" repeatCount="indefinite"/><animate attributeName="opacity" values="0.9;0;0" keyTimes="0;0.35;1" dur="{SWEEP}s" begin="{begin}" repeatCount="indefinite"/></circle>')
        o.append(f'<text x="{x + 9:.1f}" y="{y - 7:.1f}" fill="{DIM}" font-size="11">{i + 1:02d}</text>')
    # contact log
    lx, ly = 590, 128
    o.append(f'<text x="{lx}" y="{ly}" fill="{DIM}" font-size="13" letter-spacing="1">CONTACTS · MERGED UPSTREAM</text>')
    for i, m in enumerate(merged[:LIST_MAX]):
        y = ly + 32 + i * 34
        title = m["title"] if len(m["title"]) <= 46 else m["title"][:45] + "…"
        meta = f'+{m["add"]} −{m["del"]} · by @{m["by"]}'
        o.append(f'<g opacity="0"><animate attributeName="opacity" from="0" to="1" begin="{0.4 + i * 0.22:.2f}s" dur="0.3s" fill="freeze"/>')
        o.append(f'<text x="{lx}" y="{y}" font-size="14"><tspan fill="{DIM}">{i + 1:02d} </tspan><tspan fill="{ACCENT}" font-weight="700">[PATCHED]</tspan><tspan fill="{ACCENT}"> {html.escape(m["repo"])} #{m["n"]}</tspan></text>')
        o.append(f'<text x="{lx + 36}" y="{y + 15}" fill="{DIM}" font-size="11">{html.escape(title)}  ·  {html.escape(meta)}</text></g>')
    if len(merged) > LIST_MAX:
        o.append(f'<text x="{lx}" y="{ly + 32 + LIST_MAX * 34}" fill="{DIM}" font-size="12">+{len(merged) - LIST_MAX} more contacts on scope</text>')
    # footer stats
    stats = f"{len(merged)} MERGED UPSTREAM   ·   {n_open} IN REVIEW   ·   {n_repos} REPOS TOUCHED"
    o.append(f'<text x="40" y="{H - 22}" fill="{ACCENT}" font-size="14" letter-spacing="2">{stats}</text>')
    o.append(f'<text x="{W - 40}" y="{H - 22}" fill="{DIM}" font-size="12" text-anchor="end">newest contact {merged[0]["at"][:10] if merged else "none"}</text>')
    o.append("</svg>")
    return "\n".join(o)


if __name__ == "__main__":
    merged, n_open, n_repos = fetch()
    assert all(not is_listing(m["repo"]) and not m["repo"].startswith(LOGIN + "/") for m in merged)
    svg = render(merged, n_open, n_repos)
    with open(OUT, "w", encoding="utf-8") as f:
        f.write(svg)
    print(f"merged={len(merged)} open={n_open} repos={n_repos}")
