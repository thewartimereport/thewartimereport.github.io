"""Draw the Gulf and Strait of Hormuz as an SVG in the manner of a nautical chart.

One-off tool. Input: Natural Earth 10m GeoJSON (public domain) in the folder given as argv[1].
Output: assets/map/gulf.svg
"""
import json, math, pathlib, sys

W0, E0, S0, N0 = 46.6, 61.2, 22.1, 30.7
WIDTH = 1200
merc = lambda lat: math.degrees(math.log(math.tan(math.pi / 4 + math.radians(lat) / 2)))
SC = WIDTH / (E0 - W0)
HEIGHT = round((merc(N0) - merc(S0)) * SC)
pt = lambda lon, lat: ((lon - W0) * SC, (merc(N0) - merc(lat)) * SC)

def clip(ring, pad=0.6):
    edges = [(0, W0 - pad, 1), (0, E0 + pad, -1), (1, S0 - pad, 1), (1, N0 + pad, -1)]
    for ax, lim, sg in edges:
        out = []
        for i, b in enumerate(ring):
            a = ring[i - 1]
            ia, ib = sg * (a[ax] - lim) >= 0, sg * (b[ax] - lim) >= 0
            if ia != ib:
                t = (lim - a[ax]) / (b[ax] - a[ax])
                out.append((a[0] + t * (b[0] - a[0]), a[1] + t * (b[1] - a[1])))
            if ib:
                out.append((b[0], b[1]))
        ring = out
        if not ring:
            return []
    return ring

def simplify(p, eps):
    if len(p) < 3:
        return p
    keep, stack = {0, len(p) - 1}, [(0, len(p) - 1)]
    while stack:
        a, b = stack.pop()
        (x1, y1), (x2, y2) = p[a], p[b]
        L = math.hypot(x2 - x1, y2 - y1)
        best, bi = 0, None
        for i in range(a + 1, b):
            x, y = p[i]
            d = abs((x2 - x1) * (y1 - y) - (x1 - x) * (y2 - y1)) / L if L else math.hypot(x - x1, y - y1)
            if d > best:
                best, bi = d, i
        if best > eps:
            keep.add(bi); stack += [(a, bi), (bi, b)]
    return [p[i] for i in sorted(keep)]

def path(ring, close=True):
    return "M" + "L".join(f"{x:.1f} {y:.1f}" for x, y in ring) + ("Z" if close else "")

src = pathlib.Path(sys.argv[1])
land = []
for name in ("ne_10m_land", "ne_10m_minor_islands"):
    for f in json.load(open(src / f"{name}.geojson"))["features"]:
        g = f["geometry"]
        for poly in g["coordinates"] if g["type"] == "MultiPolygon" else [g["coordinates"]]:
            r = clip(poly[0])
            if len(r) > 2:
                r = simplify([pt(*q[:2]) for q in r], 0.45)
                if len(r) > 2:
                    land.append(path(r))
borders = []
for f in json.load(open(src / "ne_10m_admin_0_boundary_lines_land.geojson"))["features"]:
    g = f["geometry"]
    for ln in g["coordinates"] if g["type"] == "MultiLineString" else [g["coordinates"]]:
        run = []
        for q in ln + [None]:
            if q and W0 - 1 < q[0] < E0 + 1 and S0 - 1 < q[1] < N0 + 1:
                run.append(pt(*q[:2]))
            else:
                if len(run) > 1:
                    borders.append(path(simplify(run, 0.5), False))
                run = []
d = "".join(land)
o = [f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 {WIDTH} {HEIGHT}" role="img" aria-labelledby="mt">'
     '<title id="mt">Map of the Persian Gulf, the Strait of Hormuz and the Gulf of Oman, with principal ports and islands</title>'
     '<style>text{font-family:Archivo,Arial,sans-serif;fill:#1b2a38}.w{font-family:"STIX Two Text",Georgia,serif;font-style:italic;fill:#2b6186}'
     '.c{font-size:21px;font-weight:600;letter-spacing:.26em;fill:#6d5f35}.p{font-size:16px;font-weight:500;paint-order:stroke;stroke:#fff;stroke-opacity:.75;stroke-width:4px}'
     '.g{font-size:11px;fill:#5d7484}.k{fill:#a3195b;font-weight:600}</style>',
     f'<rect width="{WIDTH}" height="{HEIGHT}" fill="#f7fafb"/>']
for w, c in ((58, "#e3eff4"), (34, "#cfe3ec"), (14, "#b4d3e1")):
    o.append(f'<path d="{d}" fill="none" stroke="{c}" stroke-width="{w}" stroke-linejoin="round"/>')
for lon in range(48, 62, 2):
    x = pt(lon, 25)[0]
    o.append(f'<path d="M{x:.1f} 0V{HEIGHT}" stroke="#2b6186" stroke-opacity=".22"/>')
for lat in range(24, 31, 2):
    y = pt(50, lat)[1]
    o.append(f'<path d="M0 {y:.1f}H{WIDTH}" stroke="#2b6186" stroke-opacity=".22"/>')
o.append(f'<path d="{d}" fill="#f1e4bd" stroke="#4a4431" stroke-width="1.1" stroke-linejoin="round"/>')
o.append(f'<path d="{"".join(borders)}" fill="none" stroke="#8a7a48" stroke-width="1.2" stroke-dasharray="9 4 2 4"/>')
for lon in range(48, 62, 2):
    o.append(f'<text class="g" x="{pt(lon,25)[0]+5:.1f}" y="{HEIGHT-9}">{lon}°E</text>')
for lat in range(24, 31, 2):
    o.append(f'<text class="g" x="8" y="{pt(50,lat)[1]-6:.1f}">{lat}°N</text>')
for t, lon, lat, rot, size in (("Persian Gulf", 51.0, 27.05, 38, 38), ("Gulf of Oman", 58.55, 24.75, 24, 32)):
    x, y = pt(lon, lat)
    o.append(f'<text class="w" x="{x:.0f}" y="{y:.0f}" font-size="{size}" text-anchor="middle" transform="rotate({rot} {x:.0f} {y:.0f})">{t}</text>')
for t, lon, lat in (("IRAN", 55.2, 29.3), ("SAUDI ARABIA", 48.9, 24.3), ("UAE", 54.6, 23.3), ("OMAN", 57.3, 22.75), ("QATAR", 51.18, 25.55), ("IRAQ", 47.25, 30.45)):
    x, y = pt(lon, lat)
    o.append(f'<text class="c" x="{x:.0f}" y="{y:.0f}" text-anchor="middle"{" style=%sfont-size:12px;letter-spacing:.08em%s" % (chr(34), chr(34)) if t in ("QATAR", "IRAQ") else ""}>{t}</text>')
PLACES = [("Kuwait City", 47.98, 29.37, "s", 0, 24), ("Kharg Island", 50.32, 29.24, "s", 12, 5), ("Bushehr", 50.83, 28.97, "s", 12, 14),
          ("Manama", 50.58, 26.22, "e", -12, -6), ("Doha", 51.53, 25.29, "s", 12, 5), ("Abu Dhabi", 54.37, 24.45, "s", 10, 20), ("Dubai", 55.30, 25.27, "e", -10, -4),
          ("Fujairah", 56.36, 25.13, "s", 11, 6), ("Bandar Abbas", 56.27, 27.18, "e", -11, -6), ("Khasab", 56.24, 26.18, "e", -10, 6),
          ("Chabahar", 60.63, 25.30, "e", -4, -12), ("Muscat", 58.40, 23.60, "s", 11, 4)]
for t, lon, lat, a, dx, dy in PLACES:
    x, y = pt(lon, lat)
    o.append(f'<circle cx="{x:.1f}" cy="{y:.1f}" r="4" fill="#fff" stroke="#1b2a38" stroke-width="2"/><text class="p" x="{x+dx:.0f}" y="{y+dy:.0f}" text-anchor="{"start" if a=="s" else "end"}">{t}</text>')
x, y = pt(56.45, 26.57)
o.append(f'<circle cx="{x:.0f}" cy="{y:.0f}" r="27" fill="none" stroke="#a3195b" stroke-width="2.2" stroke-dasharray="6 5"/>'
         f'<path d="M{x+20:.0f} {y-19:.0f}L{x+88:.0f} {y-78:.0f}" stroke="#a3195b" stroke-width="1.6"/>'
         f'<text class="w k" x="{x+94:.0f}" y="{y-80:.0f}" font-size="27" style="fill:#a3195b">Strait of Hormuz</text>')
o.append("</svg>")
out = pathlib.Path(__file__).resolve().parent.parent / "assets/map/gulf.svg"
out.write_text("".join(o))
print(out, len("".join(o)) // 1024, "KB", WIDTH, HEIGHT)
