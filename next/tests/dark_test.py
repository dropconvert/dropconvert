"""Dark mode's two styles in every colour: they switch at once, come back after a restart, everything
stays readable, and Quick Convert is the same colour as Add files."""
from look import *
sys.path.insert(0, ROOT); import dropconvert as c
bad = 0
for black in (False, True):
    for k in list(c.COLORS) + ["#7a5cff", "#101010", "#ffe100"]:
        T = c.theme_colors(True, k, black); r = {n: c.contrast(T[a], T[b]) for n, a, b in (("text", "text", "card"), ("muted", "muted", "card"), ("dim", "dim", "card"), ("accent", "accent", "card"), ("on accent", "on_accent", "accent"), ("export", "on_go", "go"))}
        low = {n: round(v, 1) for n, v in r.items() if v < dict(text=7, muted=4.5, dim=3.8).get(n, 3)}; bad += bool(low); low and print("FAIL ", k, "black" if black else "slate", low); black and T["bg"] != "#000000" and print("FAIL  not black", k)
print("ok    readable in every colour" if not bad else "")
same = "getComputedStyle($('.quickbtn')).backgroundColor===getComputedStyle($('.btn.blue')).backgroundColor"
with Look(name="darkt", size=(1190, 860), keep=True, settings={"theme": "dark"}) as d:
    d.js("await call('set','theme','dark');await call('set','dark_style','slate');await call('set','color','Blue');return 1"); d.settle(300); d.ok("slate at first", d.js("S.T.bg") == "#1d232c"); d.click(".cog"); d.click("text=True black"); d.settle(300); d.ok("one click, true black", d.js("S.T.bg") == "#000000" and d.js("getComputedStyle(document.body).backgroundColor") == "rgb(0, 0, 0)", d.js("getComputedStyle(document.body).backgroundColor")); d.look("dark_black"); d.key("Escape")
    d.add([D + "Sunset hills.jpg"]); d.settle(200)
    for k in ("Teal", "Cream", "Blue"): d.js("await call('set','color','%s');return 1" % k); d.settle(150); d.ok(k + ": Quick Convert matches", d.js(same))
    d.js("await call('set','dark',false);return 1"); d.settle(150); d.ok("light: matches too", d.js(same) and d.js("S.T.card") == "#ffffff"); d.js("await call('set','dark',true);return 1"); d.settle(150); d.ok("dark again: still black", d.js("S.T.bg") == "#000000"); bad += d.fails
with Look(name="darkt", size=(1190, 860), keep=True) as d: d.ok("and after a restart", d.js("S.T.bg") == "#000000" and d.js("S.set.dark_style") == "black"); bad += d.fails
print("dark fails", bad)
