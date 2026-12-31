"""Videos into moving GIFs: the choices, the moment it starts, its length and size, a phone's turned
video, a sound, a start past the end, Quick Convert, and a profile that keeps the choices."""
from look import *
from PIL import Image, ImageDraw
import io, struct
O = os.path.join(OUT, "gif"); shutil.rmtree(O, ignore_errors=True); os.makedirs(O)
def film(path, W=640, H=360, secs=4, fps=20):  # (a ball crossing the picture, once)
    fr = []; n = secs * fps
    for k in range(n):
        im = Image.new("RGB", (W, H), (30, 60, 120)); x = k * (W - 40) // n; ImageDraw.Draw(im).ellipse((x, H // 2 - 40, x + 80, H // 2 + 40), fill=(250, 200, 60)); b = io.BytesIO(); im.save(b, "JPEG", quality=90); d = b.getvalue(); fr.append(d + b"\0" * (len(d) % 2))
    ch = lambda i, d: i + struct.pack("<I", len(d)) + d; li = lambda t, d: ch(b"LIST", t + d); m = max(map(len, fr)); movi = idx = b""; off = 4
    avih = struct.pack("<14I", 1000000 // fps, m * fps, 0, 0x10, n, 0, 1, m, W, H, 0, 0, 0, 0); strh = b"vidsMJPG" + struct.pack("<IHHIIIIIIIIhhhh", 0, 0, 0, 0, 1, fps, 0, n, m, 10000, 0, 0, 0, W, H); strf = struct.pack("<IiiHH4sIiiII", 40, W, H, 1, 24, b"MJPG", W * H * 3, 0, 0, 0, 0)
    for d in fr: c = ch(b"00dc", d); idx += b"00dc" + struct.pack("<III", 0x10, off, len(d)); off += len(c); movi += c
    open(path, "wb").write(ch(b"RIFF", b"AVI " + li(b"hdrl", ch(b"avih", avih) + li(b"strl", ch(b"strh", strh) + ch(b"strf", strf))) + li(b"movi", movi) + ch(b"idx1", idx))); return path
def about(f):
    g = Image.open(f); ms = 0; at = []
    for k in range(g.n_frames):
        g.seek(k); ms += g.info["duration"]; q = g.convert("RGB"); xs = [x for x in range(q.width) if q.getpixel((x, q.height // 2))[0] > 200]; at.append(xs[0] / q.width if xs else -1)
    return g.size, ms / 1000, at, g.info.get("loop")
if __name__ == "__main__":
    V, T, A = film(os.path.join(O, "Ball.avi")), film(os.path.join(O, "Tall.avi"), 360, 640), shutil.copy(ROOT + "/tests/samples/voice.mp3", O)
    with Look(name="gif", size=(1190, 860)) as d:
        d.drop([V]); d.wait("S.action===F.media&&S.files.length==1", 6); d.click("text=More"); d.settle(150); d.click("text=GIF"); d.ok("the video is looked through", d.wait("filmOf()", 8)); d.settle(900); d.look("gif_opts")
        chips = lambda: d.js("((UI.optBody.querySelectorAll('.opt')[1]||{}).innerText||'').split('\\n').map(x=>x.trim()).filter(Boolean)"); st = lambda: d.js("(p=>[p.from,p.len,p.pick])(gifPart(FILM))")
        d.ok("size to pick, and what a GIF is", all(x in d.js("UI.opts.innerText") for x in ("Size", "moving picture"))); d.ok("only lengths that fit 4 seconds", all(x in chips() for x in ("2\u202fs", "3\u202fs", "Whole")) and "5\u202fs" not in chips(), chips()); d.ok("all of it at first, so no strip is needed", st() == [0, 4, "0"], st())
        L = film(os.path.join(O, "Long.avi"), 480, 270, 20, 10); d.js("await call('clear');return 1"); d.add([L]); d.js("opt('gif_len','5');return 1"); d.ok("a longer one: the strip", d.wait("filmOf()&&FILM.f.endsWith('Long.avi')&&document.querySelector('.strip')", 10)); d.ok("the preview shows it", d.wait("document.querySelector('.pg.film')&&GP.imgs.length===50", 8)); d.settle(400)
        d.ok("5 seconds from the start", st() == [0, 5, "5"] and all(x in chips() for x in ("2\u202fs", "3\u202fs", "5\u202fs", "10\u202fs")), (st(), chips())); d.js("GP.still=false;tickFilm(GP.run=(GP.run||0)+1);return 1"); a = d.js("GP.at"); d.settle(500); d.ok("and plays it", d.js("GP.at") != a, a)
        r = d.js("(b=>[b.x,b.y,b.width,b.height])(document.querySelector('.strip .part').getBoundingClientRect())"); w = d.js("document.querySelector('.strip').getBoundingClientRect().width"); x, y = r[0] + r[2] / 2, r[1] + r[3] / 2; far = (w - r[2]) * .6; d.mouse("mouseMoved", x, y); d.mouse("mousePressed", x, y, button="left", clickCount=1)
        for k in range(1, 11): d.mouse("mouseMoved", x + far * k / 10, y, button="left", buttons=1); d.settle(40)
        d.mouse("mouseReleased", x + far, y, button="left", clickCount=1); d.settle(200); f0 = st(); d.ok("dragging the frame moves the part", abs(f0[0] - 9) < .6 and f0[1] == 5, f0); d.ok("and the preview follows", d.wait("GP.key===partKey()&&GP.imgs.length===50", 6)); d.settle(700); d.look("gif_part"); d.ok("the export is told", abs(d.js("gifSecs(S.opts.gif_from)") - f0[0]) < .06, d.js("S.opts.gif_from"))
        d.js("await call('export');return 1"); d.wait("S.converting", 2); d.wait("!S.converting", 40); s_, secs, at, _ = about(os.path.join(O, "Long.gif")); d.ok("the GIF is just that part", abs(secs - 5) < .1 and abs(at[0] - f0[0] / 20 * 440 / 480) < .04, (secs, at[:2], f0)); d.js("modals.slice().forEach(m=>m.close());return 1")
        d.js("opt('gif_len','0');return 1"); d.settle(400); d.ok("whole: all 20 seconds, no strip", st() == [0, 20, "0"] and not d.js("!!document.querySelector('.strip')"), st()); d.js("opt('gif_len','5');return 1"); d.settle(200)
        d.js("await call('clear');return 1"); d.add([V, L]); d.settle(500); d.ok("two videos: a start to type, as before", "Start at" in d.js("UI.opts.innerText") and not d.js("!!document.querySelector('.strip')"))
        def run(fs, name, **o):
            d.js("await call('clear');return 1"); d.add(fs); len(fs) == 1 and fs[0] != A and (d.wait("filmOf()", 8), d.settle(200))
            for k, v in o.items(): d.js("await call('opt','%s','%s');return 1" % (k, v))
            f = os.path.join(O, name + ".gif"); os.path.exists(f) and os.remove(f); t = time.time(); d.js("await call('export');return 1"); d.wait("S.converting", 2); d.wait("!S.converting", 40); return f if os.path.exists(f) else None, time.time() - t
        f, t = run([V], "Ball", gif_len="3"); s, secs, at, loop = about(f); d.ok("3 seconds, medium, repeating (%.1f s to make, %d KB)" % (t, os.path.getsize(f) // 1024), s == (480, 270) and abs(secs - 3) < .1 and loop == 0 and at[0] < .02 and all(b >= a for a, b in zip(at, at[1:])) and at[-1] > .6, (s, secs, at[::6], loop))
        d.wait("modals.length||S.recent.length", 3); d.look("gif_done"); f, _ = run([V], "Ball", gif_len="2", gif_from="0:02", gif_size="320"); s, secs, at, _ = about(f); d.ok("from 0:02, small", s == (320, 180) and abs(secs - 2) < .15 and .42 < at[0] < .52, (s, secs, at[:2]))
        f, _ = run([T], "Tall", gif_from="0:00", gif_len="10", gif_size="640"); s, secs, at, _ = about(f); d.ok("a tall one, shorter than asked: all of it", s == (360, 640) and abs(secs - 4) < .15, (s, secs))
        f, _ = run([V, T], "Ball", gif_from="0:30"); t = d.js("document.body.innerText"); d.ok("a start past the end says so", not f and "only 0:04 long" in t, t[-300:]); d.js("modals.slice().forEach(m=>m.close());return 1")
        f, _ = run([V, T], "Ball", gif_from="soon"); t = d.js("document.body.innerText"); d.ok("a start that's no time says so", not f and "0:05" in t); d.js("modals.slice().forEach(m=>m.close());return 1")
        f, _ = run([A], "voice", gif_from="0:00"); d.ok("a sound can't be one", not f and "can't become a video" in d.js("document.body.innerText")); d.js("modals.slice().forEach(m=>m.close());await call('clear');return 1")
        d.click(".quickbtn"); d.drop([T]); d.wait("S.quick&&S.quick.file", 5); d.settle(200); d.js("await call('quick_pick','GIF');return 1"); d.settle(200); d.look("gif_quick"); d.js("await call('quick_go');return 1"); d.ok("Quick Convert too", d.wait("S.quick.saved", 30) and about(d.js("S.quick.saved"))[0] == (270, 480), d.js("S.quick"))
        print("gif fails", d.fails)
