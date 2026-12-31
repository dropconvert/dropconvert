"""Files dropped at awkward moments, and the page refusing to be taken anywhere else."""
from look import *
with Look(name="drop") as d:
    lost = 0
    for k in range(12):
        d.js("UI.links[%d].click();return 1" % (9 if k % 2 else k // 2)); d.drop([D + "Garden planner.pdf"], (300 + 80 * k, 200 + 45 * k))
        if k % 2:
            lost += not d.wait("S.docs.length", 3); d.js("for(const x of S.docs)await call('v:close',x.id);return 1")
        else:
            lost += not d.wait("S.files.length", 3); d.js("await call('clear');return 1")
    d.ok("12 drops, none lost", lost == 0, lost)
    d.js("location.href='https://example.invalid/';return 1"); time.sleep(.6); d.ok("can't be taken to another page", d.js("location.host") == "dropconvert.app" and d.js("!!UI.main"))
    d.js("window.open('https://example.invalid/');return 1"); time.sleep(.4); d.ok("or open another window", d.js("1") == 1 and "access" not in d.said(), d.said())
