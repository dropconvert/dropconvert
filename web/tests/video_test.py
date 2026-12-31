"""Picking which part of a video becomes the GIF: lengths that fit, the strip with its frame, the preview that plays only that part, and
the GIF holding exactly it. The videos are made here: every second has its own colour. video_test.py [phone|computer] [folder for pictures]"""
from drive import *
from PIL import Image, ImageDraw; import io, colorsys
KIND = (sys.argv[1:] or ["phone"])[0]; PICS = (sys.argv[2:] or [None])[0]; PH = KIND == "phone"; T = tempfile.mkdtemp(prefix="dc-video-"); fails = 0
def ok(name, cond, note=""):
    global fails; fails += not cond; print(("ok    " if cond else "FAIL  ") + KIND + ": " + name + ("" if cond else "   " + str(note)[:400]), flush=True)
COL = lambda s: tuple(int(v * 255) for v in colorsys.hsv_to_rgb((s * 5 % 60) / 60, .75, .5 + .3 * (s % 2)))
def gif(secs):
    f = []; 
    for i in range(int(secs * 2)): im = Image.new("RGB", (320, 180), COL(i // 2)); ImageDraw.Draw(im).ellipse((i % 2 * 150 + 40, 50, i % 2 * 150 + 120, 130), fill="white"); f.append(im)
    p = os.path.join(T, "%s.gif" % secs); f[0].save(p, save_all=True, append_images=f[1:], duration=500, loop=0); return p
s = serve(); u = "http://127.0.0.1:%d/" % s.server_port
with Phone(u, (390, 844) if PH else (1440, 860), 2, "iphone" if PH else "windows") as p:
    data = lambda: base64.b64decode(p.js("const f=TOOLS.video.result.files[0],b=new Uint8Array(await f.blob.arrayBuffer());let s='';for(let i=0;i<b.length;i+=30000)s+=String.fromCharCode(...b.subarray(i,i+30000));return btoa(s)"))
    def add(f): p.go(u); p.js("HTMLInputElement.prototype.click=function(){};history.pushState({at:'video'},'');show();return 1"); p.tap(".drop"); p.files("#pick", [f]); p.wait("document.querySelector('.clip video,.clip img')", 30); time.sleep(.5)
    def out(): p.js("document.querySelector('.go').click();return 1"); p.wait("document.querySelector('.done h2')", 90); return data()
    motion = lambda v: p.cmd("Emulation.setEmulatedMedia", features=[{"name": "prefers-reduced-motion", "value": v}]); motion("no-preference"); V = {}
    for n in (4, 8, 20, 75): add(gif(n)); V[n] = os.path.join(T, "%s.mp4" % n); open(V[n], "wb").write(out())
    chips = lambda: p.js("return [...document.querySelectorAll('.opts .seg')][1].innerText.split('\\n').filter(Boolean)"); on = lambda: p.js("return document.querySelectorAll('.opts .seg')[1].querySelector('.on').innerText")
    for n, want, pick in ((4, ["3\u202fs", "Whole"], "Whole"), (8, ["3\u202fs", "5\u202fs", "Whole"], "5\u202fs"), (20, ["3\u202fs", "5\u202fs", "10\u202fs", "Whole"], "5\u202fs"), (75, ["3\u202fs", "5\u202fs", "10\u202fs", "30\u202fs"], "5\u202fs")):
        add(V[n]); ok("%s s: the lengths that fit" % n, chips() == want and on() == pick, (chips(), on())); ok("%s s: the strip is there when there's a part to pick" % n, p.js("return !!document.querySelector('.strip')") == (pick != "Whole"))
    add(os.path.join(os.path.dirname(os.path.abspath(__file__)), "samples", "Beach clip.mp4")); ok("3 s: nothing to pick", p.js("return !document.querySelector('.strip')&&document.querySelectorAll('.opts .seg').length") == 2)
    add(V[20]); time.sleep(1.5); PICS and p.shot(os.path.join(PICS, KIND + "_20.png")); near = lambda a, b, d=40: max(abs(i - j) for i, j in zip(a, b)) < d
    film = p.js("const c=document.querySelector('.strip canvas'),g=c.getContext('2d');return [...Array(7).keys()].map(i=>[...g.getImageData(i*96+4,4,1,1).data].slice(0,3))"); ok("the strip shows the video from start to end", all(near(c, COL(int((i + .5) / 7 * 20))) for i, c in enumerate(film)), film)
    at = lambda: p.js("const v=document.querySelector('.clip video');return [v.currentTime,v.paused,TOOLS.video.s.from]"); ok("it plays by itself", not at()[1], at()); seen = []
    b = p.at(".part"); a = p.at(".strip"); y = b[1]; p.drag([(b[0], y), (b[0] + 20, y), (b[0] + 60, y), (b[0] + a[4] * .4, y)]); time.sleep(.4); f = at()[2]; ok("dragging the frame moves the part", 6 < f < 10, f)
    for _ in range(65): seen.append(at()[0]); time.sleep(.1)
    ok("only that part is played, over and over", min(seen) >= f - .1 and max(seen) <= f + 5.15 and max(seen) - min(seen) > 4 and any(j < i - 3 for i, j in zip(seen, seen[1:])), (f, min(seen), max(seen))); PICS and p.shot(os.path.join(PICS, KIND + "_moved.png"))
    say = p.js("return document.querySelector('.lab.row span:last-child').innerText"); ok("its times are shown", say == "0:%02d – 0:%02d" % (int(f), int(f + 5)), say)
    g = Image.open(io.BytesIO(out())); got = []
    for i in (2, g.n_frames - 3): g.seek(i); got.append((g.convert("RGB").getpixel((5, 5)), COL(int(f + (i + .1) / 12.5))))
    ok("the GIF is exactly that part", abs(g.n_frames - 62) <= 2 and all(near(*c) for c in got), (g.n_frames, got))
    p.js("history.back();return 1"); p.wait("document.querySelector('.strip')"); time.sleep(.5); ok("back: the part is still picked, and plays", abs(at()[2] - f) < .11 and not at()[1], at())
    a = p.at(".strip"); p.tap((a[2] + a[4] - 5, a[3] + a[5] / 2)); time.sleep(.2); ok("a tap at the end takes the last part", at()[2] == 15, at()); p.tap("text=10\u202fs"); time.sleep(.3); ok("a longer length still fits", p.js("return partOf(TOOLS.video.s)")["from"] == 10, at()); p.tap("text=Whole"); time.sleep(.2); ok("whole: no frame, all of it", p.js("return !document.querySelector('.strip')&&partOf(TOOLS.video.s).len>19"))
    p.tap(".playb"); time.sleep(.3); q = at(); time.sleep(.3); ok("pause stops it", q[1] and at()[0] == q[0], q); p.tap("text=Small"); time.sleep(.4); ok("and it stays stopped", at()[1]); p.tap(".playb"); time.sleep(.3); ok("play starts it again", not at()[1])
    # quality and size: noise mustn't be drawn again and again, a slow change mustn't leave streaks
    sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "..")); import dropconvert as D; from PIL import ImageChops, ImageStat, ImageFilter
    f = os.path.join(os.path.dirname(os.path.abspath(__file__)), "samples", "A day outside.mp4"); want, _ = D.video_frames(f, 0, 10, 12.5, 480); add(f); p.tap("text=10\u202fs"); time.sleep(.2); b = out(); g = Image.open(io.BytesIO(b)); worst = 0; soft = ImageFilter.GaussianBlur(1.2)
    for i in range(0, min(g.n_frames, len(want)), 6): g.seek(i); q = g.convert("RGB").filter(soft); worst = max(worst, min(sum(ImageStat.Stat(ImageChops.difference(q, want[j].convert("RGB").filter(soft))).rms) / 3 for j in (max(0, i - 1), i, min(i + 1, len(want) - 1))))
    ok("a smooth, slow video: close to it all the way (%.1f), and small (%d KB)" % (worst, len(b) // 1024), worst < 4 and len(b) < 900 * 1024, (worst, len(b)))
    noise = [Image.merge("RGB", [Image.effect_noise((320, 180), 4) for _ in range(3)]) for _ in range(5)]; flat = Image.linear_gradient("L").resize((320, 180)); flat = Image.merge("RGB", (flat, flat.transpose(Image.FLIP_LEFT_RIGHT).rotate(180), flat)); r = p.js("""const f=[];for(const s of %s){const i=new Image;i.src='data:image/png;base64,'+s;await i.decode();const c=new OffscreenCanvas(320,180).getContext('2d');c.drawImage(i,0,0);f.push(c.getImageData(0,0,320,180).data)}
      const g=gifWorker();await g('start',{w:320,h:180,samples:f.map(d=>d.slice().buffer)});for(let i=0;i<30;i++)await g('add',{rgba:f[i%%5].slice().buffer,cs:8});return (await g('end')).length""" % json.dumps([base64.b64encode((lambda o: (ImageChops.add(flat, k, 1, -128).save(o, "PNG"), o.getvalue())[1])(io.BytesIO())).decode() for k in noise])); ok("noise alone hardly costs anything (%d KB for 30 pictures)" % (r // 1024), r < 575 * 1024, r) # (half of what it took before noise was left alone)
    motion("reduce"); add(V[8]); ok("motion switched off: it waits", at()[1]); b = p.at(".part"); p.drag([(b[0], b[1]), (b[0] + 25, b[1]), (b[0] + 50, b[1])]); time.sleep(.5); ok("and plays once the part is moved", not at()[1] and at()[2] > .5, at()); motion("no-preference")
    add(V[75]); p.tap("text=3\u202fs"); time.sleep(.2); w = p.at(".part")[4]; ok("a long video: the frame can still be grabbed", w >= 29, w); p.js("const e=document.querySelector('.strip');e.focus();e.dispatchEvent(new KeyboardEvent('keydown',{key:'End',bubbles:true}));return 1"); time.sleep(.2); ok("the keyboard moves it too", at()[2] == 72, at()); PICS and p.shot(os.path.join(PICS, KIND + "_75.png"))
    ok("no errors in the page", not p.errors, p.errors[:3])
shutil.rmtree(T, True); print("video %s: %d failed" % (KIND, fails)); sys.exit(bool(fails))
