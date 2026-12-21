"""Checks that must pass before anything is published. Exits 1 and prints every problem if one fails.

    python3 tools/check.py                 content and built site
    python3 tools/check.py --links FILE    also open every external link in FILE
    python3 tools/check.py --links-all     also open every external link in content/
"""
import collections, datetime as dt, difflib, html.parser, json, pathlib, re, subprocess, sys, xml.dom.minidom
from concurrent.futures import ThreadPoolExecutor
sys.path.insert(0, str(pathlib.Path(__file__).parent))
import md

ROOT = pathlib.Path(__file__).resolve().parent.parent
C = ROOT / "content"
DAY1 = dt.date(2026, 2, 28)
bad = []
err = lambda w, m: bad.append(f"{w}: {m}")
FILLER = re.compile(r"will be updated|developments expected|to be confirmed|\bTBD\b|lorem ipsum|as an AI|placeholder", re.I)
ADVICE = re.compile(r"\b(buy zone|price target|strong buy|accumulate shares|stop[- ]loss)\b", re.I)
CATS = {"military", "diplomacy", "shipping", "economy", "politics", "humanitarian"}
MAXDATE = dt.date.today() + dt.timedelta(days=1)


def host(u):
    return re.sub(r"^www\.", "", u.split("/")[2])


def check_md(f):
    w = str(f.relative_to(ROOT))
    try:
        meta, body = md.front(f.read_text())
        d = dt.date.fromisoformat(meta["date"])
    except Exception as e:
        return err(w, f"front matter: {e}")
    for k in ("title", "description"):
        if not meta.get(k):
            err(w, f"missing {k}")
    if len(meta.get("description", "")) > 200:
        err(w, "description over 200 characters")
    if d > MAXDATE:
        err(w, f"dated in the future: {d}")
    if m := FILLER.search(body):
        err(w, f"filler text: {m.group()!r}")
    if m := ADVICE.search(body):
        err(w, f"investment advice: {m.group()!r}")
    if re.search(r"^# |<[a-z]+[ >]|!\[", body, re.M):
        err(w, "contains an H1, raw HTML or an image")
    ext = md.links(body)
    if f.parent.name == "reports":
        n = int(meta.get("day", 0))
        if f.stem != f"day-{n}" or d != DAY1 + dt.timedelta(n - 1):
            err(w, f"file name, day {n} and date {d} do not agree")
        if len({u for _, u in ext}) < 8:
            err(w, f"only {len({u for _, u in ext})} distinct sources; at least 8 needed")
        if len({host(u) for _, u in ext}) < 4:
            err(w, "sources come from fewer than 4 sites")
        if md.words(body) < 350:
            err(w, "under 350 words")
        prev = C / f"reports/day-{n-1}.md"
        if prev.exists() and difflib.SequenceMatcher(None, body.split(), prev.read_text().split(), autojunk=False).ratio() > 0.6:
            err(w, "too similar to the previous day's report")
    if f.parent.name in ("reports", "articles"):
        paras = [p for p in re.split(r"\n\s*\n", body) if len(p.split()) > 25 and not p.startswith(("#", "|"))]
        bare = sum(1 for p in paras if not md.links(p))
        if paras and bare / len(paras) > 0.35:
            err(w, f"{bare} of {len(paras)} paragraphs have no source link")
    if f.parent.name == "markets" and not ext:
        err(w, "no source link")


def check_timeline():
    seen = set()
    for f in sorted((C / "timeline").glob("*.json")):
        w = f"content/timeline/{f.name}"
        try:
            rows = json.loads(f.read_text())
        except Exception as e:
            err(w, f"invalid JSON: {e}")
            continue
        for e in rows:
            t = e.get("title", "?")
            if not str(e.get("date", "")).startswith(f.stem):
                err(w, f"{t}: date {e.get('date')} is in the wrong file")
            elif dt.date.fromisoformat(e["date"]) > MAXDATE:
                err(w, f"{t}: future date")
            if e.get("category") not in CATS:
                err(w, f"{t}: unknown category {e.get('category')}")
            if not e.get("summary") or not e.get("sources") or not all(s.get("publisher") and str(s.get("url", "")).startswith("http") for s in e["sources"]):
                err(w, f"{t}: missing summary or source")
            if (e.get("date"), t) in seen:
                err(w, f"{t}: duplicate entry")
            seen.add((e.get("date"), t))


class Page(html.parser.HTMLParser):
    VOID = {"meta", "link", "img", "input", "br", "hr", "path", "rect", "circle", "source"}
    def __init__(self):
        super().__init__(convert_charrefs=True)
        self.stack, self.refs, self.ids, self.ld, self.h1, self.inld, self.bad = [], [], [], "", 0, False, []
    def handle_starttag(self, t, a):
        a = dict(a)
        if t not in self.VOID:
            self.stack.append(t)
        if "id" in a: self.ids.append(a["id"])
        if t == "h1": self.h1 += 1
        for k in ("href", "src"):
            if a.get(k): self.refs.append(a[k])
        if t == "img" and "alt" not in a: self.bad.append("image without alt text")
        self.inld = t == "script" and a.get("type") == "application/ld+json"
    def handle_startendtag(self, t, a):
        self.handle_starttag(t, a)
        if t not in self.VOID: self.stack.pop()
    def handle_endtag(self, t):
        if t in self.VOID: return
        if not self.stack or self.stack[-1] != t: self.bad.append(f"mismatched </{t}>")
        elif self.stack: self.stack.pop()
        self.inld = False
    def handle_data(self, d):
        if self.inld: self.ld += d


def check_site():
    files = [f for f in ROOT.rglob("*.html") if not {"content", "tools", "skills", "drafts", "agents", "scripts", "newsletters", "research"} & set(f.relative_to(ROOT).parts)]
    parsed, redirects = {}, json.loads((C / "site.json").read_text())["redirects"]
    for f in files:
        rel = str(f.relative_to(ROOT))
        p = Page(); p.feed(f.read_text()); parsed[rel] = p
        if rel in redirects: continue
        for b in set(p.bad): err(rel, b)
        if p.stack: err(rel, f"unclosed tags {p.stack[-3:]}")
        if p.h1 != 1: err(rel, f"{p.h1} h1 elements")
        if dup := [i for i, c in collections.Counter(p.ids).items() if c > 1]: err(rel, f"duplicate ids {dup[:3]}")
        try: json.loads(p.ld)
        except Exception as e: err(rel, f"structured data: {e}")
    for rel, p in parsed.items():
        for r in p.refs:
            if r.startswith("//") or not r.startswith(("/", "#")): continue
            path, _, frag = r.partition("#")
            path = path.split("?")[0]
            t = rel if not path else path.lstrip("/") + ("index.html" if path.endswith("/") else "")
            if not (ROOT / t).exists(): err(rel, f"broken link {r}")
            elif frag and t in parsed and frag not in parsed[t].ids: err(rel, f"missing anchor {r}")
    for x in ("feed.xml", "sitemap.xml"):
        try: xml.dom.minidom.parse(str(ROOT / x))
        except Exception as e: err(x, str(e))
    return len(files)


def status(u):
    r = subprocess.run(["curl", "-sL", "-o", "/dev/null", "-m", "25", "-A", "Mozilla/5.0 (compatible; link-check)", "-w", "%{http_code}", u], capture_output=True, text=True)
    return u, r.stdout.strip() or "000"


def check_links(files):
    urls = sorted({u for f in files for u in re.findall(r'https?://[^\s"<>]+?(?=\)[\s,.;:|*)"]|\)$|"|\s|$)', f.read_text(), re.M)})
    with ThreadPoolExecutor(16) as ex:
        res = list(ex.map(status, urls))
    # 401, 403, 429 and similar mean the site refuses automated visitors, not that the page is missing
    gone = [(u, s) for u, s in res if s in ("404", "410")]
    unsure = [(u, s) for u, s in res if s in ("000",) or s.startswith("5")]
    for u, s in gone: err("link", f"{s} {u}")
    for u, s in unsure: print(f"note: no answer ({s}) from {u}")
    print(f"opened {len(urls)} links: {len(gone)} dead, {len(unsure)} unanswered")
    if urls and len(unsure) > len(urls) / 2: err("link", "most links did not answer; is the network down?")


if __name__ == "__main__":
    mds = [f for d in ("articles", "reports", "markets") for f in sorted((C / d).glob("*.md"))]
    for f in mds: check_md(f)
    check_timeline()
    n = check_site() if "--content-only" not in sys.argv else 0
    if "--links" in sys.argv: check_links([pathlib.Path(sys.argv[sys.argv.index("--links") + 1])])
    if "--links-all" in sys.argv: check_links(mds + sorted((C / "timeline").glob("*.json")) + [C / "facts.json"])
    for b in bad[:80]: print("FAIL", b)
    print(f"{len(mds)} articles and reports, {n} pages: " + (f"{len(bad)} problems" if bad else "all checks passed"))
    sys.exit(1 if bad else 0)
