"""Render the two data-driven Rain on the Trave panels from existing caches.

The illustrated scenes and instruments are standalone SVGs. Only these panels
depend on the account snapshot, visitor counter or snake artwork.
"""

from datetime import datetime
from html import escape
import json
from pathlib import Path
import re
import xml.etree.ElementTree as ET

from gen_telemetry import load_snapshot, byte_size

DATA = Path(__file__).resolve().parent / "data"

# Precomputed title outlines keep type consistent without installing fonts in CI.
HEADINGS = json.loads((DATA / "rain-headings.json").read_text(encoding="utf-8"))


def heading(title, width):
    return pt(
        HEADINGS[f"{title}-{width}"],
        bone if title != "Source languages" else ink,
        extra=f'aria-label="{title}"',
    )


def short(label, n):
    return label if len(label) <= n else label[: n - 1] + "…"


def date_string(stamp):
    if not stamp:
        return "Time unavailable"
    return datetime.fromisoformat(stamp.replace("Z", "+00:00")).strftime("%d %b %Y  ·  %H:%M UTC")


def calendar(raw):
    """Read the occupancy levels and timed head positions from Platane/snk."""
    tree = ET.fromstring(raw)
    css = tree.findtext("{http://www.w3.org/2000/svg}style", "")
    levels = dict(re.findall(r"@keyframes (c[0-9a-z]+)\{[^}]*?--c([0-4])", css))
    cells = []
    for el in tree.findall("{http://www.w3.org/2000/svg}rect"):
        names = el.get("class", "").split()
        if not names or names[0] != "c":
            continue
        cells.append((int(el.get("x")) // 16, int(el.get("y")) // 16, int(levels.get(names[-1], "0"))))
    if not cells:
        raise ValueError("The snake source has no calendar cells")
    path = []
    section = css.partition("@keyframes s0{")[2].partition("}}")[0]
    for times, x, y in re.findall(
        r"([.\d%,]+)\{transform:translate\(([-.\d]+)px,([-.\d]+)px\)", section
    ):
        for t in times.split(","):
            path.append((float(t[:-1]), float(x) / 16, float(y) / 16))
    if not path:
        raise ValueError("The snake source has no animation path")
    path.sort()
    if path[-1][0] < 100:
        path.append((100, *path[0][1:]))
    timing = re.search(r"\.s\{[^}]*?([0-9]+)ms", css)
    return cells, path, int(timing[1]) / 1000 if timing else 61.9


def snapshots(out):
    caches = {
        kind: load_snapshot(out / (kind + ".svg"), kind) for kind in ("stats", "lang", "repos", "syslog")
    }
    visitors = ET.parse(out / "visitors.svg").getroot().get("data-count")
    cells, route, duration = calendar((DATA / "activity-source.svg").read_text(encoding="utf-8"))
    return {
        "stats_stamp": date_string(caches["stats"]["sampled_at"]),
        "records_stamp": date_string(
            min((caches[k]["sampled_at"] or "" for k in ("repos", "lang", "syslog")))
        ),
        "stats": caches["stats"]["data"],
        "langs": caches["lang"]["data"],
        "repos": caches["repos"]["data"],
        "events": caches["syslog"]["data"],
        "count": int(visitors) if visitors else None,
        "grid": cells,
        "route": route,
        "duration": duration,
    }


mono = "'SFMono-Regular',Consolas,'Liberation Mono',monospace"
sans = "Arial,Helvetica,sans-serif"


def f(n):
    if type(n) == str:
        return n
    return str(int(n)) if int(n) == n else str(round(n, 2)).rstrip("0").rstrip(".")


def txt(x, y, s, z, c, fam=sans, wt=400, ls=0, a="start", ext=""):
    return f'<text x="{f(x)}" y="{f(y)}" font-family="{fam}" font-weight="{wt}" font-size="{f(z)}" fill="{c}" text-anchor="{a}" letter-spacing="{ls}" {ext}>{escape(s)}</text>'


def box(x, y, w, h, c, extra=""):
    return f'<rect x="{f(x)}" y="{f(y)}" width="{f(w)}" height="{f(h)}" fill="{c}" {extra}/>'


def circ(x, y, r, c, extra=""):
    return f'<circle cx="{f(x)}" cy="{f(y)}" r="{f(r)}" fill="{c}" {extra}/>'


def pt(d, col, stroke=None, sw=1, extra=""):
    return (
        f'<path d="{d}" fill="{col}"'
        + (f' stroke="{stroke}" stroke-width="{sw}"' if stroke else "")
        + (" " + extra if extra else "")
        + "/>"
    )


def line(d, stroke, sw=1, extra=""):
    return pt(d, "none", stroke, sw, extra)


def group(s, x=0, y=0, scale=1, extra=""):
    return f'<g transform="translate({f(x)} {f(y)}) scale({scale})" {extra}>{s}</g>'


def grad(name, colors, params='x1="0" y1="0" x2="0" y2="1"'):
    return (
        f'<linearGradient id="{name}" {params}>'
        + "".join(f'<stop offset="{i}" stop-color="{c}"/>' for i, c in colors)
        + "</linearGradient>"
    )


ink = "#d8e6e9"
deep = "#061626"
pale = "#adc5d1"
paper = "#081b2d"
bone = "#f5ecd8"
gold = "#f2be78"
red = "#f2be78"
rule = "#2d5066"
wire = "#2d5066"
grey = "#99b8c8"


def g(body, attrs=""):
    return "<g " + attrs + ">" + body + "</g>"


def motion(body, name, dur, delay=0, ease="ease-in-out", attrs=""):
    return g(body, f'class="fx" style="animation:{name} {f(dur)}s {ease} {f(delay)}s infinite" ' + attrs)


def key(name, seq):
    return "@keyframes " + name + "{" + seq + "}"


def clip(name, x, y, w, h):
    return f'<clipPath id="{name}">' + box(x, y, w, h, "#000") + "</clipPath>"


def lim(key, art):
    return g(art, f'clip-path="url(#{key})"')


def text(x, y, label, z=15, c=ink, weight=400, ls=0, a="start", font=mono, extra=""):
    return txt(x, y, str(label), z, c, font, weight, ls, a, extra)


def horiz(x1, x2, y, c, l=1):
    return line("M" + f(x1) + " " + f(y) + "H" + f(x2), c, l)


def vert(x, y1, y2, c, l=1):
    return line("M" + f(x) + " " + f(y1) + "V" + f(y2), c, l)


def head(m, n, title, tag, dark=False):
    x, W = (24, 432) if m else (42, 960)
    col = "#b9d1db"
    r = gold
    ru = wire
    size = 14 if m else 15
    y = 39 if m else 44
    w0 = x + 42 + len(title) * size * 0.635
    w1 = W - x - len(tag) * size * 0.625 - 18
    a = text(x, y, n, size, r, 700, 0.8) + text(x + 35, y, title, size, col, 700, 0.62)
    if w1 > w0 + 20:
        a += horiz(w0 + 8, w1, y - 5, ru)
    a += text(W - x, y, tag, size, col, 400, 0.3, "end")
    return a


def radial(name, stops):
    return (
        f'<radialGradient id="{name}">'
        + "".join(f'<stop offset="{pos}" stop-color="{co}" stop-opacity="{v}"/>' for pos, co, v in stops)
        + "</radialGradient>"
    )


class Plate:
    def __init__(self, m, name, h, title, desc):
        self.m = m
        self.name = name
        self.w = 432 if m else 960
        self.x = 24 if m else 42
        self.h = h
        self.css = ""
        self.defs = ""
        self.title = title
        self.desc = desc
        self.a = ""
        tn = "base" + name
        self.defs += grad(tn, [(0, deep), (0.27, "#081b2c"), (0.62, "#081b2c"), (1, deep)])
        self.a = box(0, 0, self.w, h, "url(#" + tn + ")")
        self.defs += (
            '<pattern id="grid'
            + name
            + '" patternUnits="userSpaceOnUse" width="72" height="72">'
            + line(
                "M0 0H72V72H0ZM18 0V72M36 0V72M54 0V72M0 18H72M0 36H72M0 54H72",
                "#84c7e9",
                0.48,
                'opacity=".14"',
            )
            + line("M.5 0V72M0 .5H72", "#7bb6cc", 0.72, 'opacity=".18"')
            + "</pattern>"
        )
        self.a += box(0, 0, self.w, self.h, "url(#grid" + name + ")", 'opacity="0.32"')
        self.a += horiz(self.x, self.w - self.x, 1, "#36516a", 1)

    def append(self, s):
        self.a += s

    def svg(self):
        name = "frame-" + self.name
        outline = clip(name, 0, 0, self.w, self.h)
        body = group(
            lim(name, "<defs>" + self.defs + "</defs>" + self.a), 0, 0, 1, f'id="plate-{self.name}"'
        )
        css = self.css + "@media(prefers-reduced-motion:reduce){.fx,.fx *{animation:none!important}}"
        return (
            f'<svg xmlns="http://www.w3.org/2000/svg" xmlns:xlink="http://www.w3.org/1999/xlink" role="img" aria-labelledby="lwTitle lwDesc" width="{self.w}" height="{self.h}" viewBox="0 0 {self.w} {self.h}">'
            f'<defs><title id="lwTitle">{escape(self.title)}</title><desc id="lwDesc">{escape(self.desc)}</desc>{outline}<style>{css}</style></defs>{body}</svg>'
        )


def activity(m, repo):
    stamp = repo["stats_stamp"]
    p = Plate(
        m,
        "activity",
        725 if m else 662,
        "Public activity · GitHub",
        "From the repository snapshot of "
        + stamp
        + ". Five account counters, year contributions, stored Komarev visitors and the contribution calendar. The illuminated trail follows the recorded contribution snake route.",
    )
    x = p.x
    W = p.w
    p.append(head(m, "06", "GITHUB", "SNAPSHOT" if m else "ACCOUNT SNAPSHOT", True))
    p.append(heading("Public activity", W))
    p.append(text(x, 143 if m else 171, stamp.upper(), 14 if m else 15, pale, 500, 0.7))
    dd = repo["stats"]
    visitor = str(repo["count"]).zfill(6) if repo["count"] is not None else "------"
    # Mechanical number drums. A glass reflection crosses the real, fixed reading.
    p.defs += grad(
        "drum",
        [
            (0, "#051728"),
            (0.16, "#214058"),
            (0.49, "#112e43"),
            (0.52, "#06131e"),
            (0.69, "#0e293f"),
            (0.91, "#112f43"),
            (1, "#335166"),
        ],
    )
    p.defs += grad(
        "drumShade", [(0, "#01101a"), (0.14, "#01101a24"), (0.76, "#040c1800"), (1, "#01101aae")]
    )
    p.css += key("drumRoll", "0%,82%{transform:translateY(0)}87%,100%{transform:translateY(-56px)}")
    p.css += key("diskSweep", "0%,15%{transform:translateX(-104px)}50%,100%{transform:translateX(310px)}")
    p.defs += clip("oneWheel", 0, 0, 35, 56)
    p.defs += clip("visitorGlass", 0, 0, len(visitor) * 39, 56)
    roller = ""
    for j, d in enumerate(visitor):
        a = box(0, 0, 35, 56, "url(#drum)", 'rx="2.1"')
        figures = text(17, 41, d, 42, gold, 500, 0, "middle") + text(17, 97, d, 42, gold, 500, 0, "middle")
        a += lim("oneWheel", motion(figures, "drumRoll", 17, -0.135 * j, "cubic-bezier(.77,0,.24,1)"))
        a += horiz(0, 35, 27.5, deep, 1.3) + box(0, 0, 35, 56, "url(#drumShade)")
        roller += group(a, 39 * j, 0)
    roller += lim(
        "visitorGlass",
        motion(pt("M0 56L39 0H63L27 56Z", "#ffedb9", extra='opacity=".07"'), "diskSweep", 9, 0, "linear"),
    )
    vx, vy = (177, 175) if m else (W - x - len(visitor) * 39 + 4, 81)
    p.append(group(roller, vx, vy, min(1, 6 / len(visitor)) if m else 1))
    p.append(
        text(
            x if m else W - x,
            197 if m else 167,
            "VISITORS" if m else "PROFILE VISITORS",
            15 if m else 14,
            bone,
            600,
            1,
            "start" if m else "end",
        )
    )
    p.append(
        text(
            x if m else W - x,
            222 if m else 190,
            "KOMAREV · SAVED" if m else "KOMAREV  /  SAVED COUNT",
            13,
            pale,
            500,
            0.2,
            "start" if m else "end",
        )
    )
    top = 261 if m else 221
    p.append(horiz(x, W - x, top, wire))
    p.css += key("valueScan", "0%,65%,100%{opacity:0}71%,85%{opacity:.9}95%{opacity:0}")
    data = [
        ("STARS", dd.get("stars")),
        ("REPOS", dd.get("repos")),
        ("FOLLOWERS", dd.get("followers")),
        ("PUSH / 90D", dd.get("commits_90d")),
        ("STREAK", dd.get("current_streak")),
        ("YEAR", dd.get("total_year")),
    ]
    ncol = 3 if m else 6
    for j, (label, val) in enumerate(data):
        dx = (W - 2 * x) / ncol
        bx = x + dx * (j % ncol)
        yy = top + 95 * (j // ncol)
        v = format(val, ",") if val is not None else "—"
        if j % ncol > 0:
            p.append(vert(bx, yy + 22, yy + 79, wire))
        px = bx + dx * 0.5
        p.append(text(px, yy + 33, label, 13 if m else 14, pale, 500, 0.36, "middle"))
        p.append(
            text(
                px,
                yy + 75,
                v,
                min(33 if m else 36, (dx - 16) * 1.75 / len(v)),
                bone,
                500,
                -0.9,
                "middle",
                sans,
            )
        )
        p.append(
            motion(
                horiz(px - 17, px + 17, yy + 86, gold, 1.8),
                "valueScan",
                7,
                -(6 - j) * 0.76,
                attrs='opacity="0"',
            )
        )
    bottom = top + (194 if m else 108)
    p.append(horiz(x, W - x, bottom, wire))
    p.append(
        text(
            x,
            bottom + 25,
            "Streak in days  ·  Public commits over 90 days"
            if m
            else "Non-fork repositories  ·  Public push commits over 90 days  ·  Streak in days  ·  Year contributions",
            13 if m else 14,
            pale,
            400,
            0,
        )
    )
    titleY = bottom + (69 if m else 78)
    p.append(heading("Contributions", W))
    grid = repo["grid"]
    N = max(x0 for x0, y0, n in grid) + 1
    p.append(
        text(
            W - x,
            titleY - 2,
            f"{N} COLUMNS" if m else "CONTRIBUTION CALENDAR",
            13 if m else 14,
            pale,
            500,
            0.63,
            "end",
        )
    )
    # Actual 53-column array from the source SVG. The movement path comes from its original snake, including its turns.
    dx = (W - x * 2) / N
    dy = 12.3 if m else 17
    gy = titleY + (29 if m else 37)
    palette = ["#1b3b50", "#835346", "#bc6d42", "#f19448", "#ffcf75"]
    vals = [0] * N
    for col, row, level in grid:
        vals[col] += level
        p.append(
            box(
                x + col * dx + 1.1,
                gy + dy * row + 1.1,
                dx - 2.1,
                dy - 2.4,
                palette[level],
                f'rx="{1.3 if m else 1.8}"',
            )
        )
    # A continuous profile of the same seven daily intensity levels per column.
    base = gy + dy * 7 + (40 if m else 48)
    coords = [
        (f(x + dx * (j + 0.5)), f(base - 2 - k / max(1, max(vals)) * (24 if m else 29)))
        for j, k in enumerate(vals)
    ]
    lineD = "M" + "L".join(f"{u} {v}" for u, v in coords)
    p.defs += grad("tide", [(0, "#df783b99"), (1, "#df783b00")])
    p.append(pt(lineD + f"L{f(coords[-1][0])} {f(base)}H{f(coords[0][0])}Z", "url(#tide)"))
    p.append(
        line(lineD, "#ca874d", 1.25)
        + motion(
            line(lineD, "#ffecb3", 2.4, 'pathLength="100" stroke-dasharray="14 106"'),
            "tideStroke",
            9,
            0,
            "linear",
        )
    )
    p.css += key("tideStroke", "0%{stroke-dashoffset:14}100%{stroke-dashoffset:-106}")
    seq = "".join(
        f"{f(t)}%{{transform:translate({f(dx * (a + 0.5))}px,{f(dy * (b + 0.5))}px)}}"
        for t, a, b in repo["route"]
    )
    p.css += key("wakeTrail", seq)
    p.defs += radial("tideLight", [(0, "#fff6b8", 0.97), (0.33, "#ffc251", 0.6), (1, "#ff922100", 0)])
    for j in range(13, -1, -1):
        z = dx * (0.433 if not m else 0.584) * (1 - j * 0.049)
        node = circ(
            0,
            0,
            z,
            "#fff1c4" if j == 0 else ("#ffbf6a" if j < 5 else "#ff964b"),
            f'opacity="{f(1 - j * 0.062)}"',
        )
        if j == 0:
            node = circ(0, 0, z * 4, "url(#tideLight)") + node
        p.append(group(motion(node, "wakeTrail", repo["duration"], -9.6 + j * 0.088, "linear"), x, gy))
    p.append(
        text(
            x,
            p.h - 21,
            "GITHUB / LORDWARE" if m else "CONTRIBUTION LEVELS   /   WEEKLY PROFILE",
            13,
            pale,
            500,
            0.62,
        )
    )
    p.append(
        text(W - x - 113, p.h - 21, "Less", 13, pale, 400, 0, "end")
        + text(W - x, p.h - 21, "More", 13, pale, 400, 0, "end")
    )
    for j, tint in enumerate(palette):
        p.append(box(W - x - 104 + j * 14, p.h - 31, 10, 10, tint))
    return p


def records(m, repo):
    stamp = repo["records_stamp"]
    row_count = len(repo["repos"])
    langs = sorted(repo["langs"].items(), key=lambda z: -z[1])
    total = sum(l for name, l in langs)
    extra = (len(langs) - 6) * (32 if m else 27)
    repo_height = (row_count - 3) * (67 if m else 26)
    num_bytes = byte_size(total)

    p = Plate(
        m,
        "records",
        (744 if m else 530) + extra + repo_height,
        "Public records · Source bytes and event log",
        "Language usage by byte count across owned public repositories. Public records and the public event journal. Private work is excluded.",
    )
    x = p.x
    W = p.w
    p.append(head(m, "07", "PUBLIC RECORDS", "GITHUB" if m else stamp.upper()))
    p.append(heading("Source languages", W))
    if m:
        p.append(text(x, 137, num_bytes + "   /   OWNED PUBLIC REPOSITORIES", 14, grey))
    else:
        p.append(
            text(W - x, 115, num_bytes + "   /   OWNED PUBLIC REPOSITORIES", 15, grey, 400, 0.37, "end")
        )
    y0 = 170 if m else 164
    p.css += key(
        "byteGrow", "0%,53%,100%{opacity:1}59%{opacity:.6}65%,70%{opacity:1}73%{opacity:.68}76%{opacity:1}"
    )
    p.css += key("byteShine", "0%,66%{transform:translateX(-20px)}98%,100%{transform:translateX(530px)}")
    p.css += key("byteClick", "0%,100%{opacity:.6}50%{opacity:1}")
    p.defs += (
        '<pattern id="memSlots" width="7" height="10" patternUnits="userSpaceOnUse">'
        + box(0, 0, 1.65, 10, paper)
        + "</pattern>"
    )
    for j, (label, n) in enumerate(langs):
        y = y0 + j * (32 if m else 27)
        frac = n / total if total else 0
        u = x + (99 if m else 142)
        swid = 147 if m else 500
        p.append(text(x, y, short(label, 10 if m else 14), 15 if m else 16, ink, 500))
        p.append(box(u, y - 10, swid, 9, "#224052"))
        p.append(
            group(
                motion(
                    box(0, 0, swid * frac, 9, red if not j else ink),
                    "byteGrow",
                    19,
                    -(5 - j) * 0.25,
                    "cubic-bezier(.2,.8,.2,1)",
                ),
                u,
                y - 10,
            )
        )
        p.defs += clip("val" + str(j), u, y - 10, swid * frac, 9)
        p.append(
            lim(
                "val" + str(j),
                group(
                    motion(box(0, 0, 17, 9, gold), "byteShine", 7.4, -j * 0.21, "linear", 'opacity=".94"'),
                    u,
                    y - 10,
                ),
            )
        )
        p.append(box(u, y - 10, swid, 10, "url(#memSlots)"))
        amount = byte_size(n)
        p.append(text(W - x - (63 if m else 116), y, amount, 14 if m else 15, grey, 400, 0, "end"))
        p.append(text(W - x, y, format(frac, ".1%"), 15, ink, 600, 0, "end"))
    top = (386 if m else 345) + extra
    p.append(horiz(x, W - x, top - 29, rule, 1.1))
    p.append(
        text(x, top, "REPOSITORY INDEX", 15, ink, 700, 0.8)
        + text(W - x, top, f"{row_count:02d} PUBLIC", 14, red, 600, 0.62, "end")
    )
    if m:
        for j, row in enumerate(repo["repos"]):
            y = top + 34 + 67 * j
            p.append(text(x, y, short(row["name"], 38), 16, ink, 700))
            label = (
                short(row["lang"] or "—", 12)
                + "   /   "
                + format(row["size"], ",")
                + " KiB   /   "
                + str(row["stars"])
                + " stars   /   "
                + row["pushed_at"][:10]
            )
            p.append(text(x, y + 24, label, 14, grey))
            p.append(horiz(x, W - x, y + 37, rule))
    else:
        xs = [x, 459, 588, 718, 812]
        p.append(horiz(x, W - x, top + 14, rule))
        for xx, lab in zip(xs, ["REPOSITORY", "LANGUAGE", "SIZE / KiB", "STARS", "PUSHED UTC"]):
            p.append(text(xx, top + 37, lab, 13, grey, 500, 0.55))
        for j, row in enumerate(repo["repos"]):
            y = top + 64 + j * 26
            for k, (xx, val) in enumerate(
                zip(
                    xs,
                    [
                        short(row["name"], 42),
                        short(row["lang"] or "—", 12),
                        format(row["size"], ","),
                        row["stars"],
                        row["pushed_at"][:10],
                    ],
                )
            ):
                p.append(text(xx, y, val, 15, ink, 600 if k == 0 else 400))
    end = (640 if m else 504) + extra + repo_height
    p.append(horiz(x, W - x, end - 22, rule))
    p.append(text(x, end + 5, "EVENT LOG", 14, ink, 700, 0.8))
    p.append(motion(circ(x + 100, end, 3, red), "byteClick", 2, 0))
    events = repo["events"]
    if events:
        # Public events only. Cycle in the space reserved for the journal.
        for i, event in enumerate(events):
            label = short(event.get("msg", ""), 40 if m else 60)
            node = text(x + (0 if m else 128), end + (36 if m else 5), label, 15, grey)
            if len(events) > 1:
                node = g(
                    node,
                    f'opacity="{int(i == 0)}" class="fx" style="animation:journal {len(events) * 6}s linear {(i - len(events)) * 6}s infinite"',
                )
            p.append(node)
        if len(events) > 1:
            pct = 100 / len(events)
            p.css += key(
                "journal", f"0%,{f(pct - 0.22)}%{{opacity:1}}{f(pct)}%,99.99%{{opacity:0}}100%{{opacity:1}}"
            )
    else:
        p.append(
            text(
                x + (0 if m else 128),
                end + (36 if m else 5),
                "No public events in this snapshot.",
                15,
                grey,
            )
        )
    if m:
        p.append(text(x, end + 70, stamp.upper(), 14, grey))
    else:
        p.append(text(W - x, end + 5, f"{len(events):02d} ENTRIES", 14, grey, 500, 0.6, "end"))
    return p


def generate(out_dir):
    out = Path(out_dir)
    data = snapshots(out)
    paths = []
    for mobile in (False, True):
        for fn in (activity, records):
            panel = fn(mobile, data)
            svg = panel.svg()
            ET.fromstring(svg)
            path = out / ("rain-" + panel.name + ("-mobile" if mobile else "") + ".svg")
            path.write_text(svg, encoding="utf-8", newline="\n")
            paths.append(path)
    return paths
