"""Small Markdown subset used by the site. Raw HTML in the source is always escaped."""
import html, re

LINK = re.compile(r"\[([^\]]+)\]\((https?://(?:[^()\s]|\([^()\s]*\))+|/[^)\s]*)\)")

def inline(s):
    links = []
    def stash(m):
        links.append((m.group(1), m.group(2)))
        return f"\x00{len(links)-1}\x00"
    s = LINK.sub(stash, s)
    def style(t):
        t = html.escape(t, quote=False)
        t = re.sub(r"\*\*(.+?)\*\*", r"<strong>\1</strong>", t)
        return re.sub(r"(?<![\w*])\*(?!\s)(.+?)(?<!\s)\*(?![\w*])", r"<em>\1</em>", t)
    s = style(s)
    def back(m):
        text, url = links[int(m.group(1))]
        ext = ' rel="noopener"' if url.startswith("http") else ""
        return f'<a href="{html.escape(url)}"{ext}>{style(text)}</a>'
    return re.sub("\x00(\\d+)\x00", back, s)

def slug(t):
    return re.sub(r"[^a-z0-9]+", "-", re.sub(r"<[^>]+>", "", t).lower()).strip("-")

def render(text):
    out, lines, i = [], text.strip().splitlines(), 0
    block = lambda l: re.match(r"(#{2,3} |[-*] |\d+\. |>|\|)", l)
    while i < len(lines):
        l = lines[i].rstrip()
        if not l.strip():
            i += 1
        elif m := re.match(r"(#{2,3}) (.+)", l):
            n = len(m.group(1)); t = inline(m.group(2))
            out.append(f'<h{n} id="{slug(t)}">{t}</h{n}>'); i += 1
        elif re.match(r"[-*] |\d+\. ", l):
            pat = r"[-*] " if re.match(r"[-*] ", l) else r"\d+\. "
            items = []
            while i < len(lines) and lines[i].strip():
                if re.match(pat, lines[i]):
                    items.append(re.sub("^" + pat, "", lines[i].strip()))
                elif items and not block(lines[i]):
                    items[-1] += " " + lines[i].strip()
                else:
                    break
                i += 1
            tag = "ul" if pat.startswith("[") else "ol"
            out.append(f"<{tag}>" + "".join(f"<li>{inline(x)}</li>" for x in items) + f"</{tag}>")
        elif l.startswith(">"):
            q = []
            while i < len(lines) and lines[i].startswith(">"):
                q.append(lines[i].lstrip("> ").strip()); i += 1
            out.append(f"<blockquote><p>{inline(' '.join(q))}</p></blockquote>")
        elif l.startswith("|"):
            rows = []
            while i < len(lines) and lines[i].startswith("|"):
                rows.append([c.strip() for c in lines[i].strip().strip("|").split("|")]); i += 1
            body = [r for r in rows[1:] if not all(re.fullmatch(r":?-+:?", c) for c in r)]
            out.append('<div class="table-wrap"><table><thead><tr>' + "".join(f'<th scope="col">{inline(c)}</th>' for c in rows[0]) + "</tr></thead><tbody>"
                       + "".join("<tr>" + "".join(f"<td>{inline(c)}</td>" for c in r) + "</tr>" for r in body) + "</tbody></table></div>")
        else:
            p = []
            while i < len(lines) and lines[i].strip() and not (p and block(lines[i])):
                p.append(lines[i].strip()); i += 1
            out.append(f"<p>{inline(' '.join(p))}</p>")
    return "\n".join(out)

def front(text):
    m = re.match(r"---\n(.*?)\n---\n(.*)", text, re.S)
    if not m:
        raise ValueError("missing front matter")
    meta = {}
    for l in m.group(1).splitlines():
        if ":" in l:
            k, v = l.split(":", 1)
            v = v.strip()
            meta[k.strip()] = v[1:-1] if len(v) > 1 and v[0] == v[-1] and v[0] in "\"'" else v
    return meta, m.group(2)

def links(text):
    return [(a, u) for a, u in LINK.findall(text) if u.startswith("http")]

def words(text):
    return len(re.sub(r"[#>*|\-]", " ", LINK.sub(r"\1", text)).split())
