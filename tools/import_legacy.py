"""One-time import of the hand-corrected reports for Days 1 to 36 (old HTML) into content/legacy/*.json."""
import html, html.parser, json, pathlib, re, subprocess, sys
ROOT = pathlib.Path(__file__).resolve().parent.parent
OUT = ROOT / "content/legacy"; OUT.mkdir(exist_ok=True)
VOID = {"img", "br", "hr"}
KEEP = {"p", "h2", "h3", "h4", "ul", "ol", "li", "strong", "em", "a", "blockquote", "figure", "figcaption", "img", "table", "thead", "tbody", "tr", "th", "td", "br", "hr"}
REN = {"b": "strong", "i": "em"}
EMOJI = re.compile("[\U0001F000-\U0001FAFF\u2600-\u27BF\u2B00-\u2BFF\uFE0F\u200d\U0001F1E6-\U0001F1FF]+ ?")

class Body(html.parser.HTMLParser):
    def __init__(s): super().__init__(convert_charrefs=True); s.o, s.on, s.depth, s.st, s.skip = [], False, 0, [], 0
    def handle_starttag(s, t, a):
        a = dict(a); cl = a.get("class", "") or ""
        if not s.on:
            if t == "div" and "report-body" in cl.split(): s.on, s.depth = True, 1
            return
        if t == "div": s.depth += 1
        if t in ("script", "style", "svg", "button", "form") or s.skip:
            if t not in VOID and t not in ("input", "path", "meta"): s.skip += 1
            return
        t2 = REN.get(t, t)
        if t == "div" and ("breaking-update" in cl or "update" in cl.split()): s.st.append(("div", '</div>')); s.o.append('<div class="update">'); return
        if t2 in KEEP:
            at = ""
            if t2 == "a" and a.get("href"): at = f' href="{html.escape(a["href"])}"' + (' rel="noopener"' if a["href"].startswith("http") else "")
            if t2 == "img": at = f' src="{html.escape(a.get("src", ""))}" alt="{html.escape(a.get("alt", ""))}" loading="lazy"'
            if t2 == "h4": t2 = "h3"
            s.o.append(f"<{t2}{at}>")
            if t not in VOID: s.st.append((t, f"</{t2}>"))
        elif t not in VOID: s.st.append((t, ""))
    def handle_endtag(s, t):
        if not s.on: return
        if s.skip: s.skip -= 1; return
        if t == "div":
            s.depth -= 1
            if s.depth == 0: s.on = False; s.o += [c for _, c in reversed(s.st)]; s.st = []; return
        if any(x == t for x, _ in s.st):
            while True:
                x, c = s.st.pop(); s.o.append(c)
                if x == t: break
    def handle_data(s, d):
        if s.on and not s.skip: s.o.append(html.escape(EMOJI.sub("", d), quote=False))

def text(h): return html.unescape(re.sub(r"\s+", " ", re.sub("<[^>]+>", "", h))).strip()
for n in range(1, 37):
    f = ROOT / f"reports/day-{n}.html"
    if not f.exists(): continue
    s = f.read_text()
    if "report-body" not in s: print("already converted:", n); continue
    title = text(re.search(r'<div class="report-header">.*?<h1[^>]*>(.*?)</h1>', s, re.S).group(1))
    title = re.sub(rf"^Day {n}\s*[:—–-]\s*", "", EMOJI.sub("", title)).strip()
    desc = html.unescape(re.search(r'<meta name="description" content="([^"]*)"', s).group(1))
    desc = re.sub(r"^(Day \d+[^:]*:|\w+ \d+, 2026:)\s*", "", desc).strip()
    b = Body(); b.feed(s); h = "".join(b.o)
    h = re.sub(r"<(p|li|h2|h3|figure|strong|em)>\s*</\1>", "", h)
    h = re.sub(r"\n\s*\n+", "\n", h).strip()
    (OUT / f"day-{n}.json").write_text(json.dumps(dict(day=n, title=title, description=desc, html=h), ensure_ascii=False, indent=1))
    print(n, len(text(h).split()), len(re.findall('href="http', h)), h.count("<img"), title[:90])
