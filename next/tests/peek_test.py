"""A finished file opens as a card in the window: pictures, text, books, sounds, Word; a PDF in the
viewer; a missing one says so. Nothing starts another app unless its button is pressed."""
from look import *
T = os.path.join(OUT, "peek"); shutil.rmtree(T, ignore_errors=True); os.makedirs(T); from PIL import Image
f = lambda n: os.path.join(T, n); shutil.copy(D + "Sunset hills.jpg", f("Sunset.jpg")); shutil.copy(D + "Garden planner.pdf", f("Garden.pdf")); Image.new("RGBA", (600, 1800), (30, 120, 220, 90)).save(f("tall see-through.png"))
open(f("notes.txt"), "w", encoding="utf-8").write("\n".join("Line %d of the notes" % k for k in range(200))); open(f("Report.docx"), "wb").write(b"PK" + b"x" * 900); shutil.copy(ROOT + "/tests/samples/voice.mp3", f("voice.mp3")); open(f("broken.png"), "wb").write(b"no")
names = ["Sunset.jpg", "tall see-through.png", "notes.txt", "Report.docx", "voice.mp3", "broken.png", "Garden.pdf"]
def tops(): out = subprocess.check_output("tasklist /fo csv /nh", shell=True, text=True, errors="replace"); return {l.split('","')[0].strip('"').lower() for l in out.splitlines() if l}
with Look(name="peek", size=(1540, 980), settings={"recent": [{"path": f(n), "at": time.time() - k} for k, n in enumerate(names)]}) as d:
    was = tops(); t = lambda: d.js("($('.peekbox')||{innerText:''}).innerText")
    for k, n in enumerate(names[:6]):
        d.click(".rec:nth-child(%d)" % (k + 1)); d.wait("modals.length==1", 5); d.settle(250); x = t(); im = d.js("!!$('.peekbox .peek img')")
        d.ok(n, n in x and im == (k < 3) and (k < 3 or {3: "its own app", 4: "its own app", 5: "Can't preview"}[k] in x), (im, x)); d.look("peek%d" % k)
        if n == "notes.txt": d.key("ArrowRight"); d.settle(300); d.ok("pages turn", "Page 2 of" in t(), t())
        d.key("Escape"); d.settle(100); d.ok("Esc closes it", d.js("!modals.length"))
    d.click(".rec:nth-child(1)"); d.wait("modals.length==1", 5); d.click((30, 700)); d.settle(100); d.ok("a click beside it closes it", d.js("!modals.length")); d.ok("no other app started", not {x for x in tops() - was if any(w in x for w in ("photo", "notepad", "word", "media", "music", "vlc"))}, tops() - was)
    d.click(".rec:nth-child(7)"); d.ok("a PDF opens in the viewer", d.wait("S.docs.length==1&&S.action==F.view", 6))
    d.click(".quickbtn"); d.js("await call('quick_set','again');return 1"); d.settle(200); d.drop([f("Sunset.jpg")]); d.wait("S.quick&&S.quick.file", 5); d.js("await call('quick_pick','PNG');await call('quick_go');return 1"); d.wait("S.quick.saved", 15); d.settle(200); d.click("text=OPEN"); d.ok("Quick Convert's Open shows the card", d.wait("modals.length==1", 5) and "Sunset.png" in t(), t()); d.key("Escape")
    os.remove(f("voice.mp3")); d.js("openRecent(%s);return 1" % json.dumps(f("voice.mp3"))); d.settle(300); d.ok("a missing one says so", "isn't there" in d.js("document.querySelector('#layer').innerText")); print("peek fails", d.fails)
