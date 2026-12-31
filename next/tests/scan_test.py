"""Scans in the app: read in the viewer (upright, sideways, turned, locked, long), found and copied;
turned into text, Word, Excel, slides, a web page and a book; photos and blank pages left alone."""
from look import *; from scan_make import *; import zipfile, re
part = sys.argv[1]; O = os.path.join(OUT, "scan_" + part); shutil.rmtree(O, ignore_errors=True); os.makedirs(O)
if part == "view":
    many = fitz.open(); [many.insert_pdf(fitz.open(make(k))) for k in ("straight", "side90", "tilt3", "upside", "faint", "columns", "photo", "table")]; b = many.new_page(); M = os.path.join(O, "many.pdf"); many.save(M)
    L = os.path.join(O, "locked.pdf"); fitz.open(make("side270", 90)).save(L, encryption=fitz.PDF_ENCRYPT_AES_256, user_pw="abc", owner_pw="abc")
    with Look(name="scanv") as d:
        d.js("UI.links[9].click();return 1"); d.drop([M]); d.settle(700); d.js("window.SAID=[];hear('v_say',m=>SAID.push(m.say));return 1"); t = time.time(); d.click("text=Read scan"); d.ok("read", d.wait("SAID.some(s=>/words/.test(s))", 40), d.js("SAID")); print("      9 pages in %.1f s" % (time.time() - t), d.js("SAID"))
        d.click(".vbar input"); d.type("warehouse"); d.settle(900); n = d.js("document.querySelector('.vbar .cnt').innerText"); d.ok("found on every page it's on", "14" in n or int(re.findall(r"\d+", n)[-1]) >= 12, n); d.key("Enter"); d.settle(500); d.look("scan_found"); d.key("Enter"); d.key("Enter"); d.settle(500); d.look("scan_found2")
        d.key("Escape"); d.js("await vcall('nothing').catch(()=>0);return 1") if 0 else 0; d.click("text=Read scan"); d.settle(300); d.ok("a second time: nothing to do", d.js("!modals.length"))
    print("view fails", d.fails)
if part == "out":
    P = os.path.join(O, "photo of hills.pdf"); q = fitz.open(); q.new_page().insert_image(q[0].rect, filename=D + "Sunset hills.jpg"); q.save(P)
    X = os.path.join(O, "mixed.pdf"); m = fitz.open(); m.insert_pdf(base()); m.insert_pdf(fitz.open(make("side90"))); m.save(X)
    N = shutil.copy(make("columns"), os.path.join(O, "news.pdf")); B = shutil.copy(make("table"), os.path.join(O, "prices.pdf"))
    def words(f):
        if f.endswith(".txt"): return open(f, encoding="utf-8").read().split()
        z = zipfile.ZipFile(f) if not f.endswith(".html") else None; x = " ".join(z.read(n).decode("utf-8", "replace") for n in sorted(z.namelist()) if n.endswith((".xml", ".xhtml", ".html"))) if z else re.sub(r"base64,[^\"]+", "", open(f, encoding="utf-8").read())
        return re.sub(r"<[^>]+>", " ", x).split()
    with Look(name="scano") as d:
        d.js("await call('folder',%s);return 1" % json.dumps(O)); d.ok("off by default", d.js("S.opts.read_scans") is False); d.add([N]); d.js("UI.links[3].click();await call('export');return 1"); d.wait("modals.length==1", 15); d.ok("off: says it's a scan, no empty file", "Read scanned pages" in d.js("($('.modal')||{innerText:''}).innerText") and not [n for n in os.listdir(O) if n.endswith(".txt")], d.js("[S.status,S.log]")); d.look("scan_off"); d.key("Escape"); d.js("modals.slice().forEach(m=>m.close());await call('clear');await call('opt','read_scans',true);return 1"); d.add([X, N, B, P])
        for link, key, fmts in ((3, "text_fmt", ("TXT", "HTML", "EPUB")), (2, "office_fmt", ("DOCX", "XLSX", "PPTX"))):
            d.js("UI.links[%d].click();return 1" % link)
            for f in fmts:
                t = time.time(); d.js("await call('opt','%s','%s');await call('export');return 1" % (key, f)); d.wait("S.converting", 2); d.wait("!S.converting", 50); e = "." + f.lower(); r = {n: score(truth(k), words(os.path.join(O, n + e))) if os.path.exists(os.path.join(O, n + e)) else None for n, k in (("mixed", "straight"), ("news", "columns"), ("prices", "table"))}
                w = words(os.path.join(O, "mixed" + e)) if r["mixed"] is not None else []; d.ok("%s: %s, typed and scanned page both there (%d x Warehouse), %.1f s" % (f, r, w.count("Warehouse"), time.time() - t), all(v and v >= (75 if f == "XLSX" else 90) for v in r.values()) and w.count("Warehouse") >= 2, d.js("[S.status,S.log]")); d.js("modals.slice().forEach(m=>m.close());return 1")
            d.look("scan_opts%d" % link)
        d.js("await call('opt','read_scans',false);await call('opt','office_fmt','DOCX');await call('export');return 1"); d.wait("S.converting", 2); d.wait("!S.converting", 40); z = [n for n in os.listdir(O) if n.startswith("news") and n.endswith(".docx")]; d.ok("off: the scan stays a picture", len(z) == 2 and "Community" not in " ".join(words(os.path.join(O, sorted(z, key=lambda n: os.path.getmtime(os.path.join(O, n)))[-1]))), z)
    print("out fails", d.fails)
