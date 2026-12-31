"""A second start gives its files to the first (as Explorer's right-click does), then goes."""
from look import *
E = {"PDFCONVERT_WATCH": "1"}; os.environ.update(E)
with Look(name="hand", keep=False) as d:
    env = dict(os.environ, PDFCONVERT_SETTINGS=d.settings, PDFCONVERT_SECOND="1")
    ps = [subprocess.Popen([sys.executable, os.path.join(NEXT, "main.py"), "--convert", D + n], env=env) for n in ("Sunset hills.jpg", "Lake morning.jpg")]
    d.ok("they close themselves", all(p.wait(15) == 0 for p in ps)); d.ok("both files arrive", d.wait("S.files.length==2", 6), d.js("S.files.length"))
    d.js("await call('clear');return 1"); subprocess.Popen([sys.executable, os.path.join(NEXT, "main.py"), "--to", "PNG", D + "Green valley.jpg"], env=env).wait(15); d.ok("and one to turn into PNG", d.wait("S.quick&&S.quick.saved", 10)); g = d.js("S.quick&&S.quick.saved"); g and g.lower().endswith(".png") and os.remove(g)
