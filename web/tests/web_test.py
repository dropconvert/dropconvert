"""Every tool from start to finish on a pretend phone, the results checked with the desktop's own MuPDF, then again
with the server switched off. Prints ok / FAIL. Results land in tests/out."""
import io, sys, zipfile, fitz
from drive import *
from PIL import Image, ImageChops, ImageOps, ImageStat
HERE = os.path.dirname(os.path.abspath(__file__)); S = os.path.join(HERE, "samples"); OUT = os.path.join(HERE, "out"); os.makedirs(OUT, exist_ok=True)
F = lambda *n: [os.path.join(S, x) for x in n]
fails = 0
def ok(name, cond, note=""):
    global fails; fails += not cond; print(("ok    " if cond else "FAIL  ") + name + ("" if cond else "   " + str(note)[:300]), flush=True)
def alike(a, b): return max(ImageStat.Stat(ImageChops.difference(a.convert("RGB").resize((200, 200)), b.convert("RGB").resize((200, 200)))).mean)
def img(page, dpi=72): p = page.get_pixmap(dpi=dpi); return Image.frombytes("RGB", (p.width, p.height), p.samples)
def sample(n, pw=None):
    d = fitz.open(F(n)[0]); pw and d.authenticate(pw); return d

def run(p, u, tag, part, shots=None):
    shot = lambda n: shots and p.shot(os.path.join(shots, n + ".png"))
    def tool(name): p.go(u); p.tap("text=" + name); p.wait("document.querySelector('.drop')")
    def add(files, cond): p.js("window.__c=HTMLInputElement.prototype.click;HTMLInputElement.prototype.click=function(){};return 1"); p.tap(".drop" if p.js("return !!document.querySelector('.drop')") else ".head .btn.blue"); p.files("#pick", files); p.wait(cond)
    def export(): p.tap(".go"); p.wait("document.querySelector('.done h2')", 90); time.sleep(.1)
    def got(): return [(n, base64.b64decode(b)) for n, b in p.js("const o=[];for(const f of TOOLS[at].result.files){const b=new Uint8Array(await f.blob.arrayBuffer());let s='';for(let i=0;i<b.length;i+=30000)s+=String.fromCharCode(...b.subarray(i,i+30000));o.push([f.name,btoa(s)])}return o")]
    def pdf(k=0):
        n, b = got()[k]; open(os.path.join(OUT, tag + " " + n), "wb").write(b); return fitz.open("pdf", b)
    def photos():
        tool("Photos to PDF"); shot("empty"); add(F("Sunset hills.jpg", "Lake morning.jpg", "Green valley.jpg"), "document.querySelectorAll('.file img').length==3"); ok(tag + "photos: Auto at first", p.js("return document.querySelector('.seg .on').innerText") == "Auto"); p.tap("text=Letter"); shot("photos"); export(); shot("done"); d = pdf()
        ok(tag + "photos: 3 Letter pages, turned to suit", [tuple(map(round, q.rect[2:])) for q in d] == [(792, 612), (792, 612), (612, 792)], [q.rect for q in d])
        for i, n in enumerate(("Sunset hills.jpg", "Lake morning.jpg", "Green valley.jpg")):
            a = ImageOps.exif_transpose(Image.open(F(n)[0])); b = d[i].get_image_info()[0]["bbox"]; q = img(d[i], 144).crop([round(v * 2) for v in b]); ok(tag + "photos: %s is right way up and whole" % n, alike(a, q) < 6, alike(a, q))
        ok(tag + "photos: the JPEG goes in untouched", d.extract_image(d[0].get_images()[0][0])["image"] == open(F("Sunset hills.jpg")[0], "rb").read())
        p.tap("text=Open"); p.wait("document.querySelector('.paper img')"); shot("open")
        tool("Photos to PDF"); add(F("Clear logo.png", "Sunset hills.jpg"), "document.querySelectorAll('.file img').length==2"); p.tap("text=Auto")
        g = p.at(".grip"); p.drag([(g[0], g[1]), (g[0], g[1] + 20), (g[0], g[1] + 45), (g[0], g[1] + 70)]); ok(tag + "photos: dragging changes the order", p.js("return [...document.querySelectorAll('.file .n')].map(e=>e.textContent).join()") == "Sunset hills.jpg,Clear logo.png")
        for name, want, edge in (("Legal", (612, 1008), 36), ("Photo 4×6", (288, 432), 0), ("A3", (842, 1191), 36)):
            p.tap("text=" + (now if (now := p.js("return [...document.querySelectorAll('.opts .seg button,.seg button')].at(-1).innerText")) else "More")); time.sleep(.3); p.js("[...document.querySelectorAll('.modal .rowb')].find(b=>b.innerText.startsWith(%s)).click();return 1" % json.dumps(name)); time.sleep(.3)
            ok(tag + "photos: More shows " + name, p.js("return document.querySelector('.seg .on').innerText") == name); export(); d = pdf(); r = d[0].rect; b = d[0].get_image_info()[0]["bbox"]; gap = min(b[0], b[1], r.x1 - b[2], r.y1 - b[3]); ok(tag + "photos: on %s, turned to suit" % name, all(tuple(sorted(map(round, q.rect[2:]))) == want for q in d) and abs(gap - edge) < 1, (r, b)); p.js("history.back();return 1"); p.wait("document.querySelectorAll('.file img').length==2"); time.sleep(.3)
        p.tap("text=Auto"); time.sleep(.2); export(); d = pdf(); ok(tag + "photos: fit to photo", [tuple(map(round, q.rect[2:])) for q in d] == [(792, 594), (792, 528)], [q.rect for q in d]); ok(tag + "photos: see-through PNG sits on white", img(d[1]).getpixel((3, 3)) == (255, 255, 255))
    def merge():
        tool("Merge"); add(F("Garden report.pdf", "Travel notes.pdf"), "document.querySelectorAll('.file img').length==2"); shot("merge"); export(); d = pdf()
        want = [t.get_text() for n in ("Garden report.pdf", "Travel notes.pdf") for t in sample(n)]; ok(tag + "merge: 9 pages, same words, in order", [q.get_text() for q in d] == want, len(d)); ok(tag + "merge: looks the same", all(alike(img(a), img(b)) < 1 for a, b in zip(d, list(sample("Garden report.pdf")) + list(sample("Travel notes.pdf")))))
        tool("Merge"); add(F("Travel notes.pdf", "Filled form.pdf"), "document.querySelectorAll('.file img').length==2"); export(); d = pdf(); f = sample("Filled form.pdf")
        ok(tag + "merge: a filled form, a highlight and a web link come along", alike(img(d[3], 144), img(f[0], 144)) < .5 and "Alex Rivera" in d[3].get_text() and [l["uri"] for l in d[3].get_links()] == ["https://example.com/"], (alike(img(d[3], 144), img(f[0], 144)), d[3].get_text(), d[3].get_links()))
        def deep(order, tagx):
            tool("Merge"); add(F(*order), "document.querySelectorAll('.file img').length==%d" % len(order)); export(); d = pdf(); who = {"First full.pdf": ("Ana Lopez", 3), "Second full.pdf": ("Ben Okafor", 4)}; at = 0; bad = []; toc = []; seen = set()
            for n in order:
                f = sample(n); w, k = who[n]; ws = {x.field_name: x for x in d[at].widgets()}; want = [("Tx", w), ("Btn", "Yes"), ("Ch", {"Ana Lopez": "Green", "Ben Okafor": "Blue"}[w])]
                got_ = [(x.field_type_string, x.field_value) for x in ws.values()]; [g[1] == b[1] or bad.append((n, "form", got_)) for g, b in zip(got_, want)]; len(ws) == 3 or bad.append((n, "boxes", list(ws))); seen & set(ws) and bad.append((n, "names clash", list(ws))); seen |= set(ws)
                an = [(x.type[1], x.info["title"], x.info["content"]) for x in d[at].annots()]; [y[0] for y in an] == ["Text", "Highlight"] and an[0][1:] == (w, "A note from " + w) or bad.append((n, "notes", an))
                l = [(x["kind"], x.get("page"), x.get("uri")) for x in d[at].get_links()]; go_ = [x[1] for x in l if x[0] in (fitz.LINK_GOTO, fitz.LINK_NAMED)]; go_ == [at + k - 1, at + 1] and "https://example.com/" + w.split()[0] in [x[2] for x in l] or bad.append((n, "links", l))
                for i in range(k): alike(img(d[at + i], 100), img(f[i], 100)) < .5 or bad.append((n, "looks", i)); 
                toc += [[1, w + " start", at + 1], [2, w + " middle", at + 2], [1, w + " end", at + k]]; at += k
            d.get_toc() == toc or bad.append(("bookmarks", d.get_toc())); at == len(d) or bad.append(len(d)); names_ = sorted(d.embfile_names()); names_ == sorted([w + ".txt" for w, _ in (who[n] for n in order)] + ["same.txt", "same.txt 2"]) or bad.append(names_)
            # the boxes can still be filled in, and the two forms don't copy each other
            ws = [x for q in d for x in q.widgets() if x.field_type_string == "Text"]; q0 = d[0]; x = next(q0.widgets()); x.field_value = "Changed"; x.update(); e = fitz.open("pdf", d.tobytes()); v = [next(q.widgets()).field_value for q in e if q.first_widget]; v[0] == "Changed" and v[1] == who[order[1]][0] or bad.append(("fill", v))
            ok(tag + "merge: forms, notes, bookmarks, links, attachments and hidden layers all come along " + tagx, not bad, bad)
        deep(("First full.pdf", "Second full.pdf"), "(one way)"); deep(("Second full.pdf", "First full.pdf"), "(the other way)")
        tool("Merge"); add(F("Travel notes.pdf", "First full.pdf", "Many marks.pdf"), "document.querySelectorAll('.file img').length==3"); t0 = time.time(); export(); d = pdf(); m = sample("Many marks.pdf"); toc = d.get_toc()
        ok(tag + "merge: 3000 bookmarks and turned pages (%.1f s)" % (time.time() - t0), len(toc) == 3006 and toc[-1][1:] == ["Mark 2999", 6 + m.get_toc()[-1][2]] and [q.rotation for q in d][-6:] == [90] * 6 and len([w for q in d for w in q.widgets()]) == 3 and alike(img(d[-1]), img(m[-1])) < 1, (len(toc), toc[-1:], [q.rotation for q in d]))
    def video():
        import tempfile; os.environ["PDFCONVERT_SETTINGS"] = os.path.join(tempfile.mkdtemp(), "settings.json"); sys.path.insert(0, os.path.dirname(WEB)); import dropconvert as D
        near = lambda a, b: alike(a, b) < 9
        tool("Video & GIF"); shot("video_empty"); add(F("Beach clip.mp4"), "document.querySelector('.clip video')"); time.sleep(.4); shot("video"); t0 = time.time(); export(); print("      GIF took %.1f s" % (time.time() - t0)); shot("video_done"); n, b = got()[0]; open(os.path.join(OUT, tag + " " + n), "wb").write(b); g = Image.open(io.BytesIO(b)); want, secs = D.video_frames(F("Beach clip.mp4")[0], 0, 5, 12.5, 480)
        ok(tag + "video: a GIF of the whole clip, its size and speed", g.size == want[0].size and abs(g.n_frames - secs * 12.5) <= 1.5 and g.info["duration"] == 80 and g.info.get("loop") == 0, (g.size, want[0].size, g.n_frames, secs, g.info))
        bad = []
        for i in range(min(g.n_frames, len(want))): g.seek(i); near(g.convert("RGB"), want[i]) or bad.append((i, alike(g.convert("RGB"), want[i])))
        ok(tag + "video: every picture matches the desktop app's", not bad, bad)
        tool("Video & GIF"); add(F("Beach clip.mp4"), "document.querySelector('.clip video')"); ok(tag + "video: nothing to pick in a 3-second clip", p.js("return !document.querySelector('.strip')&&!document.body.innerText.includes('Length')")); p.tap("text=Small"); export(); g = Image.open(io.BytesIO(got()[0][1])); ok(tag + "video: the size is kept to, all of it is in", max(g.size) == 320 and near(g.convert("RGB"), want[0]) and abs(g.n_frames - secs * 12.5) <= 1.5, (g.size, g.n_frames, alike(g.convert("RGB"), want[12])))
        tool("Video & GIF"); add(F("Bouncing ball.gif"), "document.querySelector('.clip img')"); shot("gif"); export(); n, b = got()[0]; f = os.path.join(OUT, tag + " " + n); open(f, "wb").write(b); fr, secs = D.video_frames(f, 0, 4, 50, 480); g = Image.open(F("Bouncing ball.gif")[0]); ends = []; at = 0; pics = []
        for _ in range(4):
            for i in range(g.n_frames): g.seek(i); at += g.info["duration"] / 1000; ends.append(at); im = g.convert("RGBA"); w = Image.new("RGB", im.size, "white"); w.paste(im, mask=im.getchannel("A")); pics.append(w)
        bad = []
        for i, im in enumerate(fr):
            t = i / 50 + .001; k = next((j for j, e in enumerate(ends) if t < e), len(pics) - 1); min(alike(im, pics[j]) for j in (max(0, k - 1), k, min(k + 1, len(pics) - 1))) < 5 or bad.append((i, alike(im, pics[k])))
        ok(tag + "gif: an MP4 Windows can play, repeated to 3 s or more", abs(secs - 3.76) < .1 and fr[0].size == (202, 122), (secs, fr[0].size)); ok(tag + "gif: its pictures come at the right moments", not bad, bad[:5])
        p.tap("text=Open"); p.wait("document.querySelector('.shots video') && document.querySelector('.shots video').videoWidth"); ok(tag + "gif: the page plays it too", abs(p.js("return document.querySelector('.shots video').duration") - 3.76) < .1)
        tool("Video & GIF"); add(F("Broken.pdf"), "document.querySelector('.modal')"); ok(tag + "not a video: says so", "can't read this kind of video" in p.js("return document.querySelector('.modal').innerText"))
    def picker():  # what the phone is asked for: PDFs come from Files, photos from either
        for name, want, words in (("Merge", ".pdf,application/pdf", "From Files or iCloud"), ("Split", ".pdf,application/pdf", "From Files or iCloud"), ("Convert images", "image/*,.heic,.heif,.tif,.tiff,.pdf,application/pdf", "From Photos or Files"), ("View/Edit PDF", ".pdf,application/pdf", "From Files or iCloud"), ("Photos to PDF", "image/*", "From Photos or Files")):
            tool(name); p.js("HTMLInputElement.prototype.click=function(){};return 1"); p.tap(".drop"); ok(tag + "iPhone: %s asks for the right files" % name, p.js("return document.querySelector('#pick').accept") == want and words in p.js("return document.querySelector('.drop').innerText"))
    def tips():  # the home screen tip: the browser's own box if there is one, else the steps; gone after the X, or once it's added
        see = lambda: p.js("return !!document.querySelector('.tip')"); p.go(u); ok(tag + "tip: shown on the start screen", see())
        p.js("window.asked=0;addHome={prompt(){asked++},userChoice:Promise.resolve({outcome:'dismissed'})};return 1"); p.tap(".tip .btn"); ok(tag + "tip: Add opens the browser's own box, and saying no keeps the tip", p.js("return asked") == 1 and see())
        p.js("addHome=null;return 1"); p.tap(".tip .btn"); ok(tag + "tip: without one, it shows the steps", p.js("return document.querySelectorAll('.modal .hstep').length") >= 2); time.sleep(.3); p.tap("text=OK"); time.sleep(.2)
        p.js("addHome={prompt(){},userChoice:Promise.resolve({outcome:'accepted'})};return 1"); p.tap(".tip .btn"); time.sleep(.2); ok(tag + "tip: gone once added", not see()); p.go(u); ok(tag + "tip: and stays gone", not see())
        p.js("keep.set('tip',null);return 1"); p.go(u); p.tap(".tip .rb"); time.sleep(.2); a = see(); p.go(u); ok(tag + "tip: the X hides it for good", not a and not see()); p.tap(".top .rb"); time.sleep(.4); p.js("addHome=null;return 1"); p.tap("text=Add to home screen"); time.sleep(.3); ok(tag + "tip: Settings still has it", bool(p.js("return document.querySelector('.modal h2').textContent=='Add it to your home screen'")))
        p.js("keep.set('tip',null);return 1"); k = p.cmd("Page.addScriptToEvaluateOnNewDocument", source="const m=matchMedia;window.matchMedia=q=>q.includes('standalone')?{matches:true}:m(q)")["identifier"]; p.go(u); a = see(); on = p.js("return inApp()"); p.cmd("Page.removeScriptToEvaluateOnNewDocument", identifier=k); ok(tag + "tip: not shown inside the home screen app", on and not a, (on, a))
    def split():
        tool("Split"); add(F("Garden report.pdf"), "document.querySelectorAll('.page img').length>=6"); p.tap(".page:nth-child(2)"); p.tap(".page:nth-child(3)"); p.tap(".page:nth-child(5)"); shot("split"); export(); d = pdf(); a = sample("Garden report.pdf")
        ok(tag + "split: pages 2, 3 and 5", [q.get_text() for q in d] == [a[i].get_text() for i in (1, 2, 4)]); ok(tag + "split: name says which", got()[0][0] == "Garden report, pages 2-3, 5.pdf", got()[0][0])
        ok(tag + "split: the other pages are really gone", not any(b"Page 1 of 6" in (d.xref_stream(x) or b"") for x in range(1, d.xref_length()) if d.xref_is_stream(x))); ok(tag + "split: bookmarks follow", [t[1:] for t in d.get_toc()] == [["Part 2", 1], ["Part 3", 2], ["Part 5", 3]], d.get_toc())
        tool("Split"); add(F("Garden report.pdf"), "document.querySelectorAll('.page img').length>=6"); p.tap("text=One PDF per page"); export(); ok(tag + "split: a PDF per page", [fitz.open("pdf", b)[0].get_text() for _, b in got()] == [q.get_text() for q in a] and len(got()) == 6)
        z = zipfile.ZipFile(io.BytesIO(base64.b64decode(p.js("const b=new Uint8Array(await (await zip(TOOLS.split.result.files)).arrayBuffer());let s='';for(let i=0;i<b.length;i+=30000)s+=String.fromCharCode(...b.subarray(i,i+30000));return btoa(s)")))); ok(tag + "zip opens and is whole", z.testzip() is None and [z.read(n) for n in z.namelist()] == [b for _, b in got()], z.namelist())
    def images():
        for t, dpi in (("JPG", 300), ("PNG", 150)):
            tool("Convert images"); add(F("Travel notes.pdf"), "document.querySelectorAll('.page img').length>=3"); p.tap("text=" + t); p.tap("text=%d dpi" % dpi); t == "JPG" and shot("images"); export(); t == "JPG" and shot("images_done"); r = [Image.open(io.BytesIO(b)) for _, b in got()]
            ok(tag + "images: %s at %d dpi, right size" % (t, dpi), len(r) == 3 and all(abs(i.width - 595 * dpi / 72) < 2 and abs(i.height - 842 * dpi / 72) < 2 for i in r), [i.size for i in r]); ok(tag + "images: %s looks right" % t, all(alike(i, img(q, 100)) < 2 for i, q in zip(r, sample("Travel notes.pdf"))))
    def sign():
        for n in ("Rental agreement.pdf", "Turned agreement.pdf", "Cropped agreement.pdf"):
            tool("View/Edit PDF"); add(F(n), "TOOLS.edit.s.doc&&document.querySelector('.leaf img')"); p.tap(".vtabs button:nth-child(5)"); p.wait("document.querySelector('.modal')"); time.sleep(.3)
            if p.js("return !!document.querySelector('.had')"): p.tap("text=Make a new one"); time.sleep(.3)
            x, y = p.at(".pad")[2:4]; P = lambda *q: [(x + a, y + b) for a, b in q]
            p.drag(P((60, 130), (80, 60), (100, 40), (105, 80), (95, 130), (130, 100), (150, 85), (155, 125), (185, 95), (200, 125))); p.drag(P((210, 120), (240, 60), (255, 50), (245, 130), (300, 100))); n[0] == "R" and shot("pad"); p.tap("text=Use it"); p.wait("document.querySelector('.mk.sign')"); time.sleep(.2)
            b = p.at(".mk.sign"); p.drag([(b[0], b[1]), (b[0] - 20, b[1] + 20), (b[0] - 40, b[1] + 45)]); time.sleep(.2); n[0] == "R" and shot("sign"); m = p.js("return TOOLS.edit.s.marks.map(m=>[m.x,m.y,m.w,m.h])")[0]; export(); d = pdf(); a = sample(n)
            df = ImageChops.difference(img(d[0], 144), img(a[0], 144)).convert("L").point(lambda v: 255 if v > 60 else 0).getbbox(); ok(tag + "sign: %s: ink is just where it was put" % n, df and all(abs(u / 2 - v) < k for u, v, k in zip(df, (m[0], m[1], m[0] + m[2], m[1] + m[3]), (3, 8, 3, 3))), (df, m)); ok(tag + "sign: words untouched", d[0].get_text() == a[0].get_text())
    def odd():
        tool("Split"); p.js("HTMLInputElement.prototype.click=function(){};return 1"); p.tap(".drop"); p.files("#pick", F("Locked notes.pdf")); p.wait("document.querySelector('input[type=password]')"); time.sleep(.4); p.cmd("Input.insertText", text="nope"); p.js("document.querySelector('input[type=password]').value='nope';return 1"); p.tap("text=Open"); p.wait("!document.querySelector('.err').hidden"); shot("password"); p.js("document.querySelector('input[type=password]').value='open';return 1"); p.tap("text=Open"); p.wait("document.querySelectorAll('.page img').length==2"); p.tap(".page"); export(); d = pdf()
        ok(tag + "locked: split keeps the password", d.needs_pass and d.authenticate("open") and len(d) == 1)
        for n in ("Broken.pdf", "Empty.pdf"): tool("Merge"); p.js("HTMLInputElement.prototype.click=function(){};return 1"); p.tap(".drop"); p.files("#pick", F(n)); p.wait("document.querySelector('.modal')"); ok(tag + "%s: says so plainly" % n, "Couldn't open " + n in p.js("return document.querySelector('.modal').innerText")); n[0] == "B" and shot("broken"); time.sleep(.4); p.tap("text=OK"); p.wait("document.querySelector('.drop')"); ok(tag + "and carries on", True)
        tool("Photos to PDF"); add(F("Broken.pdf"), "document.querySelector('.modal')"); ok(tag + "not a photo: says so", "Couldn't open" in p.js("return document.querySelector('.modal').innerText"))
    if part == "a": p.go(u); shot("home"); tips(); photos(); merge()
    if part == "b": split(); images()
    if part == "c": sign(); odd()
    if part == "d":
        video(); p.cmd("Emulation.setUserAgentOverride", userAgent="Mozilla/5.0 (iPhone; CPU iPhone OS 18_0 like Mac OS X) AppleWebKit/605.1.15 (KHTML, like Gecko) Version/18.0 Mobile/15E148 Safari/604.1", platform="iPhone"); picker()

if __name__ == "__main__":  # web_test a|b|c|d [offline]; with nothing after it, all of them side by side
    a = sys.argv[1:]
    if not a:
        from concurrent.futures import ThreadPoolExecutor  # (four at a time: more, and some browsers don't start)
        one = lambda c: subprocess.run([sys.executable, __file__] + c, stdout=subprocess.PIPE, stderr=subprocess.STDOUT)
        ps = list(ThreadPoolExecutor(4).map(one, [["d"], ["d", "offline"], ["c"], ["c", "offline"], ["a"], ["b"], ["a", "offline"], ["b", "offline"]])); print("\n".join(q.stdout.decode("utf-8", "replace") for q in ps)); sys.exit(any(q.returncode for q in ps))
    s = serve(); u = "http://127.0.0.1:%d/" % s.server_port
    with Phone(u) as p:
        p.wait("ready", 30)
        if a[1:]:
            s.shutdown(); s.server_close()
            try: urllib.request.urlopen(u, timeout=2); up = True
            except OSError: up = False
            ok("the server is off", not up); p.cmd("Network.emulateNetworkConditions", offline=True, latency=0, downloadThroughput=0, uploadThroughput=0); run(p, u, "offline ", a[0])
        else: run(p, u, "", a[0], OUT)
        out = [q for q in p.asked if not q[1].startswith((u, "blob:", "data:"))]; ok("nothing went anywhere else, and nothing was sent", not out and all(m == "GET" for m, _ in p.asked), out); ok("no errors in the page", not p.errors, p.errors)
    print("%d failed" % fails); sys.exit(fails > 0)
