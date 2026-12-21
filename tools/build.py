"""Build thewartimereport.com from content/ and data/. Standard library only.

    python3 tools/build.py          write the site
    python3 tools/check.py          validate it (run before every publish)
"""
import csv, datetime as dt, html, json, pathlib, re, sys
sys.path.insert(0, str(pathlib.Path(__file__).parent))
import md

ROOT = pathlib.Path(__file__).resolve().parent.parent
C = ROOT / "content"
SITE = "https://thewartimereport.com"
DAY1 = dt.date(2026, 2, 28)
E = html.escape
Q = '"'
cfg = json.loads((C / "site.json").read_text())
NAV = [("/", "Home"), ("/pages/start-here.html", "Start here"), ("/reports/", "Daily reports"), ("/pages/timeline.html", "Timeline"),
       ("/analysis/", "Analysis"), ("/economics/", "Economy"), ("/investigations/", "Investigations"), ("/pages/about.html", "About")]
KIND = {"chapter": "Month by month", "analysis": "Analysis", "explainer": "Explainer", "investigation": "Investigation"}
cfg["facts"] = json.loads((C / "facts.json").read_text())
pages = {}

D = dt.date.fromisoformat
def day_no(d): return (d - DAY1).days + 1
def day_date(n): return DAY1 + dt.timedelta(n - 1)
def long(d): return f"{d:%B} {d.day}, {d.year}"
def short(d): return f"{d:%b} {d.day}"
def tm(d, f=long): return f'<time datetime="{d}">{f(d)}</time>'
def month_name(m): return f"{D(m + '-01'):%B}" + ("" if m[:4] == "2026" else f" {m[:4]}")
def month_full(m): return f"{D(m + '-01'):%B %Y}"
def strip(h): return html.unescape(re.sub(r"\s+", " ", re.sub(r"<[^>]+>", " ", h))).strip()


# ---------------------------------------------------------------- content
def load_md(folder):
    out = []
    for f in sorted((C / folder).glob("*.md")):
        meta, body = md.front(f.read_text())
        meta.update(slug=f.stem, body=body, html=md.render(body), d=D(meta["date"]), mins=max(1, round(md.words(body) / 230)))
        out.append(meta)
    return out


articles = load_md("articles")
reports = {int(r["day"]): r for r in load_md("reports")}
for f in (C / "legacy").glob("day-*.json"):
    r = json.loads(f.read_text())
    r.update(d=day_date(r["day"]), mins=max(1, round(len(strip(r["html"]).split()) / 230)), legacy=True)
    reports.setdefault(r["day"], r)
timeline = sorted((dict(e, d=D(e["date"])) for f in sorted((C / "timeline").glob("*.json")) for e in json.loads(f.read_text())), key=lambda e: e["d"])
notes = sorted(load_md("markets"), key=lambda n: n["d"], reverse=True) if (C / "markets").is_dir() else []
chapters = sorted((a for a in articles if a["kind"] == "chapter"), key=lambda a: a["month"])
invest = sorted((a for a in articles if a["kind"] == "investigation"), key=lambda a: a["d"], reverse=True)
analysis = sorted((a for a in articles if a["kind"] in ("analysis", "explainer")), key=lambda a: (a["slug"] != cfg["lead"], -a["d"].toordinal(), a["title"]))
corrections = json.loads((C / "corrections.json").read_text()) if (C / "corrections.json").exists() else []
LATEST = max(reports)
TODAY = max([day_date(LATEST), timeline[-1]["d"]] + [n["d"] for n in notes[:1]])
NOW = day_no(TODAY)


def url_of(a):
    return {"chapter": f"/months/{a.get('month')}.html", "investigation": f"/investigations/{a['slug']}.html"}.get(a["kind"], f"/analysis/{a['slug']}.html")


# ---------------------------------------------------------------- day strip
majors = {}
for e in timeline:
    if e.get("major"):
        majors.setdefault(e["d"], e["title"])


def phase(d):
    return next(p for p in reversed(cfg["phases"]) if d >= D(p["from"]))


def strip_svg():
    w, bars, labels, ph = 1000 / NOW, [], [], cfg["phases"]
    for n in range(1, NOW + 1):
        d = day_date(n)
        m = majors.get(d)
        y, h = (0, 40) if m else (12, 28)
        t = f' data-t="{E(m)}"' if m else ""
        bars.append(f'<rect class="ph-{phase(d)["key"]}{" mj" if m else ""}" x="{(n-1)*w:.2f}" y="{y}" width="{w+.05:.2f}" height="{h}" data-n="{n}"{t}/>')
    for i, p in enumerate(ph):
        a = day_no(D(p["from"]))
        b = day_no(D(ph[i + 1]["from"])) - 1 if i + 1 < len(ph) else NOW
        labels.append(f'<li style="flex:{b-a+1} 1 0"><i class="ph-{p["key"]}"></i><b>{E(p["name"])}</b> <span>{short(day_date(a))} to {"now" if b == NOW else short(day_date(b))}</span></li>')
    return (f'<div class="strip"><svg viewBox="0 0 1000 40" preserveAspectRatio="none" shape-rendering="crispEdges" role="img" aria-label="{NOW} days from February 28, 2026, coloured by phase. '
            f'Taller bars mark major events; the timeline lists them all.">{"".join(bars)}</svg><div class="strip-tip" hidden></div><ol class="strip-key">{"".join(labels)}</ol></div>')


# ---------------------------------------------------------------- page shell
def page(url, title, body, desc, *, kind="page", date=None, updated=None, index=True, current=None, crumbs=None, text=None, wide=False):
    full = title if title == cfg["name"] else f"{title} | {cfg['name']}"
    canon = SITE + url
    ld = {"@context": "https://schema.org", "@type": "NewsArticle" if date else "WebPage", "headline": title[:110], "description": desc, "url": canon,
          "publisher": {"@type": "Organization", "name": cfg["name"], "url": SITE}}
    if date:
        ld.update(datePublished=str(date), dateModified=str(updated or date), author={"@type": "Organization", "name": cfg["name"]}, image=f"{SITE}/images/og-image.png")
    here = current or url
    cur = ' aria-current="page"'
    nav = "".join(f'<li><a href="{u}"{cur if u == here else ""}>{t}</a></li>' for u, t in NAV)
    cr = ""
    if crumbs:
        last = title if len(title) < 60 else title[:57].rsplit(" ", 1)[0] + "…"
        cr = '<nav class="crumbs" aria-label="Breadcrumb"><ol>' + "".join(f'<li><a href="{u}">{E(t)}</a></li>' for u, t in crumbs) + f'<li aria-current="page">{E(last)}</li></ol></nav>'
    out = f'''<!DOCTYPE html>
<html lang="en">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>{E(full)}</title>
<meta name="description" content="{E(desc)}">
{'' if index else '<meta name="robots" content="noindex">'}
<link rel="canonical" href="{canon}">
<link rel="icon" type="image/svg+xml" href="/favicon.svg">
<link rel="preload" href="/assets/fonts/stix-two-text.woff2" as="font" type="font/woff2" crossorigin>
<link rel="stylesheet" href="/assets/css/style.css">
<link rel="alternate" type="application/rss+xml" title="{cfg['name']}" href="/feed.xml">
<meta property="og:type" content="{'article' if date else 'website'}">
<meta property="og:site_name" content="{cfg['name']}">
<meta property="og:title" content="{E(title)}">
<meta property="og:description" content="{E(desc)}">
<meta property="og:url" content="{canon}">
<meta property="og:image" content="{SITE}/images/og-image.png">
<meta name="twitter:card" content="summary_large_image">
<meta name="twitter:site" content="@wartimereport">
<script type="application/ld+json">{json.dumps(ld).replace("</", "<" + chr(92) + "/")}</script>
</head>
<body>
<a class="skip" href="#main">Skip to content</a>
<header class="top">
<div class="wrap mast"><a class="brand" href="/">The Wartime Report</a>
<p class="today"><b>Day {NOW}</b> {tm(TODAY)}</p>
<button class="icon-btn" id="search-open" type="button" aria-haspopup="dialog"><svg width="18" height="18" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2.2" aria-hidden="true"><circle cx="11" cy="11" r="7"/><path d="m20 20-4-4"/></svg><span>Search</span></button>
<button class="icon-btn" id="menu" type="button" aria-expanded="false" aria-controls="nav">Menu</button></div>
<nav class="wrap" id="nav" aria-label="Main"><ul>{nav}</ul></nav>
</header>
<main id="main" class="wrap{' wide' if wide else ''}">
{cr}{body}
</main>
<footer class="foot"><div class="wrap">
<div><a class="brand" href="/">The Wartime Report</a><p>An independent, open-source record of the 2026 Iran war. Every report links to its sources.</p></div>
<ul><li><a href="/pages/about.html">About and contact</a></li><li><a href="/pages/corrections.html">Corrections</a></li><li><a href="/reports/">All daily reports</a></li><li><a href="/feed.xml">RSS feed</a></li></ul>
<ul><li><a href="https://github.com/thewartimereport/thewartimereport.github.io" rel="noopener">GitHub</a></li><li><a href="https://bsky.app/profile/wartimereport.bsky.social" rel="noopener">Bluesky</a></li><li><a href="https://x.com/wartimereport" rel="noopener">X</a></li><li><a href="https://t.me/wartimereport" rel="noopener">Telegram</a></li></ul>
</div></footer>
<dialog id="search" aria-label="Search the site"><form method="dialog"><label for="q">Search reports, analysis and the timeline</label><div><input id="q" type="search" autocomplete="off"><button>Close</button></div></form><div id="hits" aria-live="polite"></div></dialog>
<script src="/assets/js/site.js" defer></script>
<script data-goatcounter="https://thewartimereport.goatcounter.com/count" async src="//gc.zgo.at/count.js"></script>
</body>
</html>
'''
    path = ROOT / (url.lstrip("/") + ("index.html" if url.endswith("/") else ""))
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(re.sub(r"\n{2,}", "\n", out))
    pages[url] = dict(title=title, desc=desc, type=kind, date=str(date) if date else "", updated=str(updated or date or TODAY), index=index, text=strip(text if text is not None else body))


SIGNUP = '''<section class="signup" aria-labelledby="su"><div><h2 id="su">Get the daily report by email</h2><p>One message each morning when there is a new report. Free; unsubscribe any time.</p></div>
<form class="su-form"><label for="em">Email address</label><div><input id="em" name="email" type="email" autocomplete="email" required><input class="hp" name="website" tabindex="-1" autocomplete="off" aria-hidden="true"><button>Subscribe</button></div><p class="su-msg" role="status"></p></form></section>'''
SHARE = '<p class="share"><button type="button" data-copy>Copy link</button><a data-share="https://bsky.app/intent/compose?text=%t%20%u" href="https://bsky.app/">Bluesky</a><a data-share="https://twitter.com/intent/tweet?text=%t&amp;url=%u" href="https://x.com/">X</a><a data-share="https://www.reddit.com/submit?url=%u&amp;title=%t" href="https://www.reddit.com/">Reddit</a></p>'


def card(u, label, title, desc, meta="", cls="", h="h3"):
    return f'<article class="card {cls}"><p class="label">{label}</p><{h}><a href="{u}">{E(title)}</a></{h}><p>{E(desc)}</p>{f"<p class=meta>{meta}</p>" if meta else ""}</article>'


def art_card(a, cls=""):
    lab = month_full(a["month"]) if a["kind"] == "chapter" else KIND[a["kind"]]
    return card(url_of(a), lab, a["title"], a["description"], f'{a["mins"]} min read', cls)


def sources_block(text):
    seen, rows = set(), []
    for t, u in md.links(text):
        if u not in seen:
            seen.add(u)
            host = re.sub(r"^www\.", "", u.split("/")[2])
            label = re.sub(r"[*]", "", t)
            rows.append(f'<li><a href="{E(u)}" rel="noopener">{E(host)}</a> <span>{E(label)}</span></li>')
    return f'<details class="sources"><summary>Sources ({len(rows)})</summary><ol>{"".join(rows)}</ol></details>' if rows else ""


def tl_item(e, link_day=True):
    src = ", ".join(f'<a href="{E(s["url"])}" rel="noopener">{E(s["publisher"])}</a>' for s in e["sources"])
    n = day_no(e["d"])
    when = f'<a href="/reports/day-{n}.html">{tm(e["d"], short)}</a>' if link_day and 1 <= n <= NOW else tm(e["d"], short)
    return (f'<li class="ev{" major" if e.get("major") else ""}" data-cat="{e["category"]}"><p class="when">{when}<span>{f"Day {n}" if n > 0 else "Before the war"}</span></p>'
            f'<div><h3>{E(e["title"])}</h3><p>{md.inline(e["summary"])}</p><p class="meta"><span class="cat">{e["category"].capitalize()}</span> {src}</p></div></li>')


def pager(p, n, f):
    def one(x, w, c):
        if not x:
            return "<span></span>"
        u, t = f(x)
        return f'<a class="{c}" href="{u}"><span>{w}</span>{t}</a>'
    return f'<nav class="pager" aria-label="Previous and next">{one(p, "Previous", "prev")}{one(n, "Next", "next")}</nav>'


# ---------------------------------------------------------------- charts
def series(name):
    return [(D(a), float(b)) for a, b in list(csv.reader(open(ROOT / f"data/markets/{name}.csv")))[1:]]


def chart(name, title, sub, unit, fmt, step, ann=(), W=760, H=300, lo=None):
    s = series(name)
    L, R, T, B = 54, 14, 18, 30
    x0, x1 = D("2026-01-01"), max(s[-1][0], TODAY)
    vals = [v for _, v in s]
    lo = step * (min(vals) // step) if lo is None else lo
    hi = step * -(-max(vals) // step)
    def X(d): return L + (W - L - R) * (d - x0).days / (x1 - x0).days
    def Y(v): return T + (H - T - B) * (hi - v) / (hi - lo)
    g, v = [], lo
    while v <= hi + 1e-9:
        g.append(f'<path class="grid" d="M{L} {Y(v):.1f}H{W-R}"/><text class="ax" x="{L-8}" y="{Y(v)+4:.1f}" text-anchor="end">{fmt(v)}</text>')
        v += step
    for k in range(0, (x1.year - 2026) * 12 + x1.month):
        m, d = k + 1, dt.date(2026 + k // 12, k % 12 + 1, 1)
        if d < x1 - dt.timedelta(8):
            g.append(f'<text class="ax{"" if m % 2 else " alt"}" x="{X(d):.1f}" y="{H-8}">{d:%b}</text>')
    for d, t, dy, anchor in ann:
        d = D(d)
        g.append(f'<path class="ann" d="M{X(d):.1f} {T}V{H-B}"/><text class="ann-t" x="{X(d) + (5 if anchor == "start" else -5):.1f}" y="{T+dy}" text-anchor="{anchor}">{E(t)}</text>')
    line = "M" + "L".join(f"{X(d):.1f} {Y(v):.1f}" for d, v in s)
    ld, lv = s[-1]
    data = json.dumps([[str(d), v, round(X(d), 1), round(Y(v), 1)] for d, v in s], separators=(",", ":"))
    monthly = {}
    for d, v in s:
        monthly.setdefault(month_name(str(d)[:7]), []).append(v)
    rows = "".join(f'<tr><th scope="row">{m}</th><td>{fmt(sum(x)/len(x), 1)}</td><td>{fmt(min(x), 1)}</td><td>{fmt(max(x), 1)}</td></tr>' for m, x in monthly.items())
    return (f'<figure class="chart"><figcaption><h3>{title}</h3><p>{sub}. Latest: <b>{fmt(lv, 1)}</b> on {tm(ld, short)}.</p></figcaption>'
            f'<div class="plot"><svg viewBox="0 0 {W} {H}" role="img" aria-label="{E(strip(title))}. A monthly table follows.">{"".join(g)}<path class="ln" d="{line}"/><circle class="dot" cx="{X(ld):.1f}" cy="{Y(lv):.1f}" r="4.5"/><g class="hov" hidden><path d="M0 {T}V{H-B}"/><circle r="5"/></g></svg><div class="tip" hidden></div></div>'
            f'<script type="application/json" data-unit="{E(unit)}">{data}</script>'
            f'<details><summary>Monthly table</summary><div class="table-wrap"><table><thead><tr><th scope="col">Month</th><th scope="col">Average</th><th scope="col">Low</th><th scope="col">High</th></tr></thead><tbody>{rows}</tbody></table></div></details></figure>')


def usd(v, p=0): return f"${v:.2f}" if p else f"${v:.0f}"
def gal(v, p=0): return f"${v:.2f}"
def num(v, p=0): return f"{v:,.2f}" if p else f"{v:,.0f}"


def brent(W=None, H=None):
    if not W:
        return brent(1180, 380).replace('class="chart"', 'class="chart only-wide"', 1) + brent(570, 300).replace('class="chart"', 'class="chart only-narrow"', 1)
    return chart("brent", "Brent crude, dollars a barrel", 'Daily spot price, <a href="https://fred.stlouisfed.org/series/DCOILBRENTEU" rel="noopener">EIA via FRED</a>. Spot prices can differ by several dollars from the futures prices quoted in the news', "$", usd, 20, [tuple(a) for a in cfg["chart_marks"]], W=W, H=H)


# ---------------------------------------------------------------- pages
def article_page(a):
    back = ("/investigations/", "Investigations") if a["kind"] == "investigation" else ("/analysis/", "Analysis")
    upd = D(a["updated"]) if a.get("updated") else None
    when = f'Published {tm(a["d"])}' + (f', updated {tm(upd)}' if upd and upd != a["d"] else "")
    kind, nav, evs = KIND[a["kind"]], "", ""
    if a["kind"] == "chapter":
        i = chapters.index(a)
        nav = pager(chapters[i-1] if i else None, chapters[i+1] if i + 1 < len(chapters) else None, lambda c: (url_of(c), month_name(c["month"])))
        kind = month_full(a["month"])
        ev = [e for e in timeline if e["date"][:7] == a["month"]]
        evs = f'<section class="ch-ev"><h2>Key dates</h2><ol class="tl">{"".join(tl_item(e) for e in ev if e.get("major"))}</ol><p><a href="/pages/timeline.html#m{a["month"]}">All {len(ev)} timeline entries for the month</a></p></section>'
    extra = brent(760, 330) if a["slug"] == "war-and-oil-prices" else ""
    body = (f'<article class="story"><header><p class="label">{kind}</p><h1>{E(a["title"])}</h1><p class="stand">{E(a["description"])}</p><p class="meta">{when}. {a["mins"]} min read.</p></header>'
            f'<div class="prose">{a["html"]}</div>{extra}{evs}{sources_block(a["body"])}{SHARE}{nav}</article>{SIGNUP}')
    page(url_of(a), a["title"], body, a["description"], kind=a["kind"], date=a["d"], updated=upd, current=back[0], crumbs=[("/", "Home"), back], text=a["html"])


def day_pages():
    end = max(NOW, LATEST)
    for n in range(1, end + 1):
        d = day_date(n)
        nav = pager(n - 1 if n > 1 else None, n + 1 if n < end else None, lambda k: (f"/reports/day-{k}.html", f"Day {k}, {short(day_date(k))}"))
        cr = [("/", "Home"), ("/reports/", "Daily reports")]
        u = f"/reports/day-{n}.html"
        if n in reports:
            r = reports[n]
            old = r.get("legacy")
            note = ('<p class="note">First published in the opening weeks of the war. It was fact-checked in December 2026, and passages that were wrong were <a href="/pages/corrections.html">corrected or rewritten</a>. Figures are those available that day.' + (" Some smaller items rest on reports we could not reopen." if n >= 23 else "") + '</p>' if old else "")
            body = (f'<article class="story"><header><p class="label">Day {n}, {tm(d)}</p><h1>{E(r["title"])}</h1><p class="stand">{E(r["description"])}</p><p class="meta">{r["mins"]} min read</p></header>{note}'
                    f'<div class="prose{" legacy" if old else ""}">{r["html"]}</div>{"" if old else sources_block(r["body"])}{SHARE}{nav}</article>{SIGNUP}')
            page(u, f"Day {n}: {r['title']}", body, r["description"], kind="report", date=d, updated=D(cfg["overhaul"]) if old else None, current="/reports/", crumbs=cr, text=r["html"])
            continue
        on = [e for e in timeline if e["d"] == d]
        near = [e for e in timeline if e["d"] < d][-1:] + [e for e in timeline if e["d"] > d][:1]
        note = ('<p class="note">The daily report first published here was withdrawn on December 21, 2026 because it was written without checking news sources. <a href="/pages/corrections.html">Read what happened</a>.</p>'
                if n in cfg["withdrawn"] else '<p class="note">No daily report was published for this date.</p>')
        rec = f'<ol class="tl">{"".join(tl_item(e, False) for e in on)}</ol>' if on else "<p>The timeline has no separate entry for this date. The entries on either side of it are below.</p>"
        ch = next((c for c in chapters if c["month"] == str(d)[:7]), None)
        more = f'<p>For the wider picture, read <a href="{url_of(ch)}">{E(ch["title"])}</a>.</p>' if ch else ""
        body = (f'<article class="story"><header><p class="label">Day {n}</p><h1>{long(d)}</h1></header>{note}<div class="prose"><h2>What the record shows</h2>{rec}'
                f'<h2>Before and after</h2><ol class="tl">{"".join(tl_item(e) for e in near)}</ol>{more}</div>{nav}</article>')
        page(u, f"Day {n}: {long(d)}", body, f"Verified events in the 2026 Iran war on and around {long(d)} (Day {n}).", kind="day", date=d, index=False, current="/reports/", crumbs=cr)


def reports_index():
    months = {}
    for n in range(max(NOW, LATEST), 0, -1):
        months.setdefault(month_name(str(day_date(n))[:7]), []).append(n)
    def cell(n, m):
        f = n in reports
        return (f'<a href="/reports/day-{n}.html" class="ph-{phase(day_date(n))["key"]}{" full" if f else ""}" title="Day {n}"{f' style="grid-column:{day_date(n).weekday() + 1}"' if day_date(n).day == 1 or n == 1 else ""}>{day_date(n).day}'
                f'<span class="sr"> {m}, day {n}{", full report" if f else ""}</span></a>')
    grid = "".join(f'<section class="cal"><h2>{m}</h2><div>{"".join(cell(n, m) for n in sorted(ns))}</div></section>' for m, ns in months.items())
    lst = "".join(card(f"/reports/day-{n}.html", f"Day {n}, {short(day_date(n))}", reports[n]["title"], reports[n]["description"]) for n in sorted(reports, reverse=True))
    page("/reports/", "Daily reports", f'<header class="ph"><h1>Daily reports</h1><p class="stand">Every day of the war has a page. Dates with a full report are ringed; the others list the verified events around that day.</p></header><div class="cals">{grid}</div><h2>Full reports</h2><div class="grid">{lst}</div>',
         "Every day of the 2026 Iran war, with full reports and verified events.", current="/reports/", wide=True, text="Daily reports index")


def timeline_page():
    by = {}
    for e in reversed(timeline):
        by.setdefault(e["date"][:7], []).append(e)
    jump = "".join(f'<a href="#m{m}">{month_name(m)[:3]}</a>' for m in by)
    tl = "".join(f'<section id="m{m}"><h2>{month_name(m)}</h2><ol class="tl">{"".join(tl_item(e) for e in es)}</ol></section>' for m, es in by.items())
    opts = [("", "Everything"), ("major", "Major events")] + [(c, c.capitalize()) for c in sorted({e["category"] for e in timeline})]
    fil = '<fieldset class="filter" hidden><legend class="sr">Show</legend>' + "".join(f'<label><input type="radio" name="cat" value="{v}"{"" if v else " checked"}><span>{t}</span></label>' for v, t in opts) + "</fieldset>"
    page("/pages/timeline.html", "Timeline of the war", f'<header class="ph"><h1>Timeline of the war</h1><p class="stand">{len(timeline)} events, newest first, each linked to its source. Major events carry a red square.</p></header>{strip_svg()}<nav class="jump" aria-label="Jump to month">{jump}</nav>{fil}<div class="tl-wrap">{tl}</div>',
         f"A sourced timeline of the 2026 Iran war: {len(timeline)} events from the first strikes to {long(TODAY)}.", current="/pages/timeline.html", text="Timeline")


def hubs():
    page("/analysis/", "Analysis", f'<header class="ph"><h1>Analysis</h1><p class="stand">Longer pieces on how the war reached this point, and the story of each month.</p></header><div class="grid">{"".join(art_card(a, "lead" if i == 0 else "") for i, a in enumerate(analysis))}</div><h2>The war, month by month</h2><div class="grid">{"".join(art_card(a) for a in chapters)}</div>',
         "Analysis and explainers on the 2026 Iran war, plus a chapter for every month.", current="/analysis/", wide=True, text="Analysis index")
    page("/investigations/", "Investigations", f'<header class="ph"><h1>Investigations</h1><p class="stand">Money, influence and secrecy around the war. These pieces were re-reported and corrected in December 2026.</p></header><div class="grid">{"".join(art_card(a) for a in invest)}</div>',
         "Investigations into money, influence and secrecy around the 2026 Iran war.", current="/investigations/", wide=True, text="Investigations index")
    econ = [a for a in analysis if a["slug"] in cfg["economy"]]
    nt = "".join(f'<article class="mnote"><h3>{E(n["title"])}</h3><p class="meta">{tm(n["d"])}</p><div class="prose">{n["html"]}</div></article>' for n in notes[:5])
    fred = "https://fred.stlouisfed.org/series/"
    page("/economics/", "The war economy", f'<header class="ph"><h1>The war economy</h1><p class="stand">Oil, fuel and markets since January 2026, from official data.</p></header>{brent()}<div class="pair">'
         + chart("gasoline", "US regular gasoline, dollars a gallon", f'Weekly average, <a href="{fred}GASREGW" rel="noopener">EIA via FRED</a>', "$", gal, 0.5, W=570, H=240)
         + chart("sp500", "S&amp;P 500", f'Daily close, <a href="{fred}SP500" rel="noopener">S&amp;P via FRED</a>', "", num, 500, W=570, H=240)
         + chart("vix", "VIX volatility index", f'Daily close, <a href="{fred}VIXCLS" rel="noopener">Cboe via FRED</a>', "", num, 10, W=570, H=240, lo=10)
         + f'<div class="readnext"><h2>Read next</h2>{"".join(art_card(a) for a in econ)}</div></div>' + (f"<h2>Market notes</h2>{nt}" if nt else "")
         + '<p class="note">This page reports prices. It is not investment advice, and the site no longer publishes stock recommendations.</p>',
         "Brent crude, US gasoline, the S&P 500 and the VIX since the 2026 Iran war began, from official data.", kind="economics", current="/economics/", wide=True)


def static_pages():
    sub = {"{{day}}": str(NOW), "{{date}}": long(TODAY), "{{events}}": str(len(timeline)), "{{withdrawn}}": str(len(cfg["withdrawn"]))}
    for f in sorted((C / "pages").glob("*.md")):
        meta, b = md.front(f.read_text())
        for k, v in sub.items():
            b = b.replace(k, v)
        h, tail = md.render(b), ""
        if f.stem == "corrections" and corrections:
            groups = {}
            for c in corrections:
                groups.setdefault(c["page"].split(" and ")[0], []).append(c)
            def cut(t, n=420): return t if len(t) <= n else t[:n].rsplit(" ", 1)[0] + "…"
            def num(k): return (0, int(k.split("day-")[1].split(".")[0])) if "day-" in k else (-1, 0)
            for k in sorted(groups, key=num):
                label = k.split("/")[-1].replace(".html", "").replace("-", " ").capitalize()
                rows = "".join(f'<tr><td>{E(cut(c["was"]))}</td><td>{E(cut(c["now"]))}' + (f' <a href="{E(c["source"])}" rel="noopener">Source</a>' if str(c.get("source", "")).startswith("http") else "") + "</td></tr>" for c in groups[k])
                tail += (f'<details class="corr"><summary>{E(label)} <span>{len(groups[k])} change{"s" if len(groups[k]) > 1 else ""}</span></summary><p><a href="/{E(k)}">Open the corrected page</a></p>'
                         f'<div class="table-wrap"><table><thead><tr><th scope="col">What it said</th><th scope="col">Now</th></tr></thead><tbody>{rows}</tbody></table></div></details>')
        page(f"/pages/{f.stem}.html", meta["title"], f'<article class="story"><header><h1>{E(meta["title"])}</h1><p class="stand">{E(meta["description"])}</p></header>{strip_svg() if f.stem == "start-here" else ""}<div class="prose">{h}{tail}</div></article>', meta["description"], text=h)


def home():
    lead = next(a for a in analysis if a["slug"] == cfg["lead"])
    r = reports[LATEST]
    facts = "".join(f'<li><b>{E(x["value"])}</b><span>{E(x["label"])}</span><small>{E(x["detail"])} <a href="{E(x["url"])}" rel="noopener">{E(x["source"])}</a></small></li>' for x in cfg["facts"])
    body = f'''<h1 class="sr">The Wartime Report: the 2026 Iran war, day {NOW}</h1>
{strip_svg()}
<section class="hero"><div class="hero-t"><p class="label">Where things stand</p><h2><a href="{url_of(lead)}">{E(lead["title"])}</a></h2><p class="stand">{E(lead["description"])}</p><p class="acts"><a class="btn" href="{url_of(lead)}">Read the analysis</a><a href="/pages/start-here.html">New here? Start with the basics</a></p></div>
<figure class="hero-m">{(ROOT / "assets/map/gulf.svg").read_text()}<figcaption>Coastline: Natural Earth. Water shading is decorative.</figcaption></figure></section>
<section class="facts" aria-label="Key figures"><ul>{facts}</ul></section>
<div class="cols"><section><h2>Latest report</h2>{card(f"/reports/day-{LATEST}.html", f"Day {LATEST}, {tm(day_date(LATEST))}", r["title"], r["description"], f'{r["mins"]} min read', "lead")}<h2>Explaining the war</h2><div class="stack">{"".join(art_card(a) for a in analysis if a is not lead)}</div></section>
<section><h2>Latest events</h2><ol class="tl compact">{"".join(tl_item(e) for e in list(reversed(timeline))[:12])}</ol><p><a href="/pages/timeline.html">Full timeline, {len(timeline)} events</a></p></section></div>
<section>{brent()}</section>
<section><h2>The war, month by month</h2><ol class="months">{"".join(f'<li><a href="{url_of(c)}"><b>{month_name(c["month"])}</b><span>{E(c["title"])}</span></a></li>' for c in chapters)}</ol></section>
<section><h2>Investigations</h2><div class="grid">{"".join(art_card(a) for a in invest)}</div></section>
<p class="note">On December 21, 2026 we withdrew {len(cfg["withdrawn"])} daily reports that did not meet our sourcing standard and rebuilt the site. <a href="/pages/corrections.html">Read the full correction</a>.</p>
{SIGNUP}'''
    page("/", cfg["name"], body, "An independent, sourced record of the 2026 Iran war: daily reports, a full timeline, analysis and economic data.", wide=True, text="Home")


def extras():
    page("/404.html", "Page not found", '<article class="story"><header><h1>Page not found</h1><p class="stand">The address may be old or mistyped.</p></header><div class="prose"><p>Try the <a href="/pages/timeline.html">timeline</a>, the <a href="/reports/">daily reports</a> or the <a href="/">home page</a>.</p></div></article>', "Page not found.", index=False)
    for old, new in cfg["redirects"].items():
        (ROOT / old).parent.mkdir(exist_ok=True)
        (ROOT / old).write_text(f'<!DOCTYPE html><html lang="en"><head><meta charset="utf-8"><title>Moved</title><meta name="robots" content="noindex"><link rel="canonical" href="{SITE}{new}"><meta http-equiv="refresh" content="0; url={new}"></head><body><p>This page has moved to <a href="{new}">{new}</a>.</p></body></html>\n')
    def rfc(s): return D(s).strftime("%a, %d %b %Y 10:00:00 +0000")
    items = [k for k, p in pages.items() if p["index"] and p["type"] in ("report", *KIND)]
    items = sorted(items, key=lambda k: (pages[k]["date"], k), reverse=True)[:60]
    feed = "".join(f'<item><title>{E(pages[k]["title"])}</title><link>{SITE}{k}</link><guid>{SITE}{k}</guid><description>{E(pages[k]["desc"])}</description><pubDate>{rfc(pages[k]["date"])}</pubDate></item>\n' for k in items)
    (ROOT / "feed.xml").write_text('<?xml version="1.0" encoding="UTF-8"?>\n<rss version="2.0" xmlns:atom="http://www.w3.org/2005/Atom"><channel>'
        f'<title>{cfg["name"]}</title><link>{SITE}/</link><description>A sourced record of the 2026 Iran war.</description><language>en</language><lastBuildDate>{rfc(str(TODAY))}</lastBuildDate><atom:link href="{SITE}/feed.xml" rel="self" type="application/rss+xml"/>\n{feed}</channel></rss>\n')
    urls = "".join(f"<url><loc>{SITE}{k}</loc><lastmod>{p['updated']}</lastmod></url>\n" for k, p in pages.items() if p["index"])
    (ROOT / "sitemap.xml").write_text(f'<?xml version="1.0" encoding="UTF-8"?>\n<urlset xmlns="http://www.sitemaps.org/schemas/sitemap/0.9">\n{urls}</urlset>\n')
    idx = [dict(t=p["title"], u=k, d=p["desc"], k=p["type"], w=p["date"], b=p["text"][:6000]) for k, p in pages.items() if p["index"] and k != "/"]
    idx += [dict(t=e["title"], u=f"/reports/day-{day_no(e['d'])}.html" if day_no(e["d"]) > 0 else "/pages/timeline.html", d=e["summary"], k="timeline", w=e["date"], b="") for e in timeline]
    (ROOT / "assets/js/search-index.json").write_text(json.dumps(idx, ensure_ascii=False, separators=(",", ":")))


def build():
    for a in articles:
        article_page(a)
    day_pages(); reports_index(); timeline_page(); hubs(); static_pages(); home(); extras()
    print(f"built {len(pages)} pages, {len(timeline)} timeline entries, day {NOW}")


if __name__ == "__main__":
    build()
