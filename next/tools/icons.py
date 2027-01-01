"""Makes ui/icons.js, the logo and the badge font from the old app's own drawings (run once,
or when an icon changes): python next/tools/icons.py"""
import json, math, os, re, shutil, sys
R = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
sys.path.insert(0, R)
os.environ["PDFCONVERT_SETTINGS"] = os.path.join(R, "work", "tests", "icons.json")
import dropconvert as pc
UI = os.path.join(R, "next", "ui")


def svg(shapes):
    s = ""
    for q in shapes:
        pts = lambda p: " ".join("%g,%g" % (round(x, 2), round(y, 2)) for x, y in p)
        if q[0] == "line":
            s += '<polyline points="%s" fill="none" stroke="currentColor" stroke-width="%s"/>' % (pts(q[1]), q[3])
        elif q[0] == "poly":
            s += '<polygon points="%s" fill="%s"/>' % (pts(q[1]), "currentColor" if q[2] == "C" else "var(--hole)")
        else:
            s += '<rect x="%g" y="%g" width="%g" height="%g" rx="%g" fill="%s"/>' % (
                q[0], q[1], q[2] - q[0], q[3] - q[1], min(q[4], (q[2] - q[0]) / 2),
                "currentColor" if q[5] == "C" else "var(--hole)")
    return s


src = open(os.path.join(R, "dropconvert.py"), encoding="utf-8").read()
i = src.index("def _icon(")
body = src[i:src.index("\ndef ", i + 5)]
ic = {}
for k in sorted({"full", "unfull"} | set(re.findall(r'kind == "(\w+)"', body)) | set(re.findall(r'"(\w+)":', body))):
    try:
        ic[k] = svg(pc._icon(k, 12, 12, "C"))
    except Exception:
        pass
for k in ("tray", "bolt", "right", "left", "up", "down", "x", "open"):
    ic["p_" + k] = svg(pc.pill_icon(12, 12, 18, k, "C"))
for a, *_ in pc.NAV:
    ic["nav:" + a] = svg(pc.nav_icon(a, 12, 12, "C", 1.8))
g = []
for i in range(240):
    a = math.tau * i / 240
    r = 11.5 * (0.76 + 0.24 / (1 + math.exp(-7 * math.cos(8 * a))))
    g.append("%.2f,%.2f" % (12 + r * math.cos(a), 12 + r * math.sin(a)))
ic["cog"] = ('<path fill="currentColor" fill-rule="evenodd" d="M%sZM16,12A4,4 0 1 0 8,12A4,4 0 1 0 '
             '16,12Z"/>' % "L".join(g))


def rounded(pts, r):
    """A polygon with its corners rounded (r: one size, or one for each corner)."""
    out = []
    for i, (x, y) in enumerate(pts):
        rr = r[i] if isinstance(r, (list, tuple)) else r
        (ax, ay), (bx, by) = pts[i - 1], pts[(i + 1) % len(pts)]
        la, lb = math.hypot(ax - x, ay - y), math.hypot(bx - x, by - y)
        p, q = (x + (ax - x) * rr / la, y + (ay - y) * rr / la), (x + (bx - x) * rr / lb, y + (by - y) * rr / lb)
        for k in range(7 if rr else 1):
            t = k / 6
            out.append(tuple((1 - t) ** 2 * a + 2 * t * (1 - t) * c + t * t * b for a, c, b in zip(p, (x, y), q)))
    return " ".join("%.2f,%.2f" % p for p in out)


ic["folder_full"] = ('<path fill="currentColor" d="M5.2 3.3h3.6c.8 0 1.4.3 1.9.9l1.9 2.6h6.2a2.7 2.7 0 0 1 2.7 2.7v7.8a2.7 2.7 0 0 1-2.7 2.7'
                     'H5.2a2.7 2.7 0 0 1-2.7-2.7V6A2.7 2.7 0 0 1 5.2 3.3z"/>')  # (smooth corners, by design, and a tall tab, or it looks flat)
ic["file_full"] = '<polygon fill="currentColor" points="%s"/><polygon fill="currentColor" opacity=".5" points="14,4 19,9 14,9"/>' % rounded(
    [(5, 4), (13, 4), (13, 10), (19, 10), (19, 20), (5, 20)], [1.6, 0, 1, 0, 1.6, 1.6])
ic["star"] = '<path fill="none" stroke="currentColor" stroke-width="1.9" stroke-linejoin="round" d="M10.63 5.47Q12.00 2.80 13.37 5.47L14.27 7.23Q14.88 8.44 16.21 8.65L18.17 8.96Q21.13 9.43 19.01 11.56L17.61 12.96Q16.66 13.91 16.87 15.25L17.18 17.20Q17.64 20.17 14.97 18.81L13.20 17.91Q12.00 17.30 10.80 17.91L9.03 18.81Q6.36 20.17 6.82 17.20L7.13 15.25Q7.34 13.91 6.39 12.96L4.99 11.56Q2.87 9.43 5.83 8.96L7.79 8.65Q9.12 8.44 9.73 7.23z"/>'  # (soft points: by design)
ic["star_full"] = ic["star"].replace('fill="none"', 'fill="currentColor"')
ic["chev"] = '<path fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round" d="M7 10l5 5 5-5"/>'
ic["chev_up"] = ic["chev"].replace("M7 10l5 5 5-5", "M7 14l5-5 5 5")
ic["power"] = '<path fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" d="M8 7.200a6.500 6.500 0 1 0 8 0"/><polyline points="12,4 12,11" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round"/>'
ic["pencil"] = '<path fill="currentColor" d="M4 20l1-4.500L15.500 5l3.500 3.500L8.500 19zM16.600 3.900l1-1a1.200 1.200 0 0 1 1.700 0l1.800 1.800a1.200 1.200 0 0 1 0 1.700l-1 1z"/>'
ic["dots"] = "".join('<circle cx="%d" cy="%d" r="1.3" fill="currentColor"/>' % (x, y) for x in (9, 15) for y in (6, 12, 18))
ic["clock"] = '<circle cx="12" cy="12" r="7.500" fill="none" stroke="currentColor" stroke-width="1.700"/><path fill="none" stroke="currentColor" stroke-width="1.700" stroke-linecap="round" d="M12 8v4l2.800 1.800"/>'
ic["alert"] = '<rect x="10" y="3" width="4" height="12" rx="2" fill="currentColor"/><circle cx="12" cy="19" r="2" fill="currentColor"/>'
ic["quest"] = '<path fill="none" stroke="currentColor" stroke-width="3.200" stroke-linecap="round" d="M8 7.800a4.100 4.100 0 1 1 6 3.600c-1.400.800-2 1.500-2 3"/><circle cx="12" cy="20" r="2" fill="currentColor"/>'
ic["info"] = '<circle cx="12" cy="5" r="2" fill="currentColor"/><rect x="10" y="9" width="4" height="12" rx="2" fill="currentColor"/>'
ic["list"] = '<path fill="none" stroke="currentColor" stroke-width="1.800" stroke-linecap="round" d="M5 7h14M8 12h11M8 17h11"/>'
ic["pages"] = '<rect x="6" y="4" width="12" height="16" rx="1.500" fill="none" stroke="currentColor" stroke-width="1.700"/><path fill="none" stroke="currentColor" stroke-width="1.500" stroke-linecap="round" d="M9 9h6M9 12.500h6M9 16h4"/>'
ic["underline"] = '<path fill="none" stroke="currentColor" stroke-width="1.800" stroke-linecap="round" d="M7.500 5v6a4.500 4.500 0 0 0 9 0V5M6.500 19.500h11"/>'
ic["strike"] = '<path fill="none" stroke="currentColor" stroke-width="1.800" stroke-linecap="round" d="M16 7.500C15.300 5.800 13.800 5 12 5 9.700 5 8 6.200 8 8.200c0 1.500 1 2.400 2.500 3M8 16.200c.600 1.900 2.200 2.800 4.100 2.800 2.400 0 4.100-1.200 4.100-3.200 0-.800-.200-1.400-.600-1.900M5 12.500h14"/>'
L = lambda pts, w=1.8: '<polyline points="%s" fill="none" stroke="currentColor" stroke-width="%s" stroke-linecap="round" stroke-linejoin="round"/>' % (pts, w)
# (drawn as heavy as the others: straight lines, so they land on whole pixels)
ic["copy"] = '<rect x="9.500" y="9.500" width="9.500" height="9.500" rx="2" fill="none" stroke="currentColor" stroke-width="1.8"/>' + L("14.500,6 14.500,5 5,5 5,14.500 6,14.500")
ic["edit"] = (L("4,6 16,6") + L("4,11 11,11") + L("4,16 8,16")  # (text with a pencil: by design)
              + '<polygon fill="currentColor" points="10.5,20.5 11.3,17 18,10.3 20.7,13 14,19.7"/>')
ic["prev"], ic["next"] = L("14.500,6 8.500,12 14.500,18", 2.2), L("9.500,6 15.500,12 9.500,18", 2.2)  # (the page arrows)
ic["insert"] = L("10,8 10,4 20,4 20,20 10,20 10,16") + L("3,12 14.500,12") + L("11,8.500 14.500,12 11,15.500")
ic["replace"] = L("4,8 19,8") + L("15.500,4.500 19,8 15.500,11.500") + L("20,16 5,16") + L("8.500,12.500 5,16 8.500,19.500")
ic["logo"] = "".join('<polygon points="%s" fill="%s"/>' % (
    " ".join("%.1f,%.1f" % (x, y) for x, y in pts),
    {"A": "var(--c, var(--accent))", "T1": "color-mix(in srgb, var(--c, var(--accent)) 28%, #fff)", "W": "#fff"}[c])
    for pts, c in pc._logo_shapes())
for k, w in (("chev", 2.1), ("chev_up", 2.1), ("clock", 1.8), ("pages", 1.8)):
    ic[k] = re.sub(r'stroke-width="(1\.[67]\d*|2)"', 'stroke-width="%s"' % w, ic[k])  # (as heavy as their neighbours, small too)
ic["sign"] = ('<path fill="none" stroke="currentColor" stroke-width="1.8" stroke-linecap="round" stroke-linejoin="round" d="M4.500 14.500'
              'C8.500 11.500 11.500 4.500 9.500 4.500C7.300 4.500 7.400 14.500 10 14.500C12.200 14.500 12.300 10 14 10C15.600 10 14.600 14.500 16.800 14.500'
              'C18 14.500 18.500 13.500 19.500 13"/>' + L("4.500,19 19.500,19"))  # (loose enough for bold lines)
for k in ("draw",):  # (thin beside the others)
    ic[k] = re.sub(r'stroke-width="1\.[0-7]\d*"', 'stroke-width="1.8"', ic[k])


def straight(svg):
    """Curved shapes as many-pointed lines, so the page can put them on whole pixels as it does
    the straight ones (drawIcon). Only the gear stays a curve."""
    from fontTools.pens.recordingPen import RecordingPen
    from fontTools.svgLib.path import parse_path

    def one(m):
        a = dict(re.findall(r'([\w-]+)="([^"]*)"', m.group(1)))
        pen, out, at = RecordingPen(), [], None
        parse_path(a.pop("d"), pen)
        for op, pts in pen.value:
            if op == "moveTo":
                out.append([[pts[0]], False])
                at = pts[0]
            elif op == "lineTo":
                out[-1][0].append(pts[0])
                at = pts[0]
            elif op in ("curveTo", "qCurveTo"):
                c = [at, *pts]
                for i in range(1, 13):
                    t, q = i / 12, c
                    while len(q) > 1:
                        q = [tuple((1 - t) * u + t * v for u, v in zip(m1, m2)) for m1, m2 in zip(q, q[1:])]
                    out[-1][0].append(q[0])
                at = pts[-1]
            elif op == "closePath":
                out[-1][1] = True
        look = "".join(' %s="%s"' % kv for kv in a.items())
        return "".join('<%s points="%s"%s/>' % ("polygon" if shut else "polyline", " ".join(
            "%.2f,%.2f" % q for i, q in enumerate(pts) if not i or math.dist(q, pts[i - 1]) > .01), look) for pts, shut in out)
    return re.sub(r"<path([^>]*)/>", one, svg)


for k in ic:
    if k not in ("cog", "logo", "folder_full", "star", "star_full"):  # (these stay curves: on whole pixels their corners went square)
        ic[k] = straight(ic[k])
# the bolt fills its box, like the others (it was cut to the middle of its drawing)
ic["p_bolt"] = re.sub(r"(-?[\d.]+),(-?[\d.]+)", lambda m: "%.2f,%.2f" % tuple((float(v) - 3) * 24 / 18 for v in m.groups()), ic["p_bolt"])
ic["rotate_all"] = ic["rotate"] + '<rect x="10" y="9.500" width="4" height="5" rx=".8" fill="currentColor"/>'  # (round a page)
ic["play"], ic["pause"] = '<polygon points="8,5 19,12 8,19" fill="currentColor"/>', '<rect x="7" y="5" width="4" height="14" fill="currentColor"/><rect x="13" y="5" width="4" height="14" fill="currentColor"/>'
with open(os.path.join(UI, "icons.js"), "w", encoding="utf-8", newline="\n") as f:
    f.write("// made by next/tools/icons.py\nconst ICONS = %s;\n" % json.dumps(ic, indent=0))
shutil.copy(os.path.join(R, "fonts", "Archivo-SemiExpanded-ExtraBold.ttf"), os.path.join(UI, "archivo.ttf"))
print(len(ic), "icons:", " ".join(ic))
