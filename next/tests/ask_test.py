"""Every question gets its answer: 40 in a row, each picked button coming back right."""
from look import *
with Look(name="ask") as d:
    y = os.path.join(OUT, "ask.zip"); L = [os.path.join(a, x) for a, _, xs in os.walk(ROOT + "/work/tests/uz1") for x in xs if x == "aes.zip"][0]
    d.js("pickTool(F.unzip);window.N=0;hear('password',()=>N++);return 1"); d.drop([L]); good = 0
    for k in range(40):
        good += d.wait("modals.length==1&&N==%d" % (k + 1), 8); d.type("bad%d" % k); d.js("$('.modal .btn.blue').click();return 1")
    d.ok("40 wrong passwords, asked again every time", good == 40, good)
