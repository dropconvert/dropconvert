"""Opening archives: every kind this PC can make, unsafe ones, locked ones, and the tool."""
import bz2, gzip, io, lzma, os, shutil, subprocess, tarfile, time, zipfile
import scratch
from scratch import S
W = os.path.join(S, f"unzip_{os.getpid()}")
os.makedirs(W)
os.environ["PDFCONVERT_SETTINGS"] = os.path.join(W, "settings.json")
import pymupdf as fitz
from no_window import pc, new_app, update, wait, boxes
from PIL import Image

errors = []


def check(what, ok):
    print("ok  " if ok else "FAIL", what)
    if not ok:
        errors.append(what)


SRC = os.path.join(W, "src")
os.makedirs(os.path.join(SRC, "sub"))
Image.new("RGB", (300, 200), "#3366cc").save(os.path.join(SRC, "photo.png"))
with fitz.open() as d:
    d.new_page().insert_text((72, 72), "Inside the zip")
    d.save(os.path.join(SRC, "sub", "doc.pdf"))
for n, s in (("notes.txt", "hello"), ("sub\\été.txt", "accents"), ("tool.exe", "not really")):
    with open(os.path.join(SRC, n), "w", encoding="utf-8") as f:
        f.write(s)
WANT = sorted(["photo.png", "notes.txt", "tool.exe", "sub\\doc.pdf", "sub\\été.txt"])


def run(*cmd):
    return subprocess.run(cmd, cwd=SRC, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL).returncode == 0


def A(n):
    return os.path.join(W, n)


SEVEN, RAR = r"C:\Program Files\7-Zip\7z.exe", r"C:\Program Files\WinRAR\Rar.exe"
TAR = r"C:\Windows\System32\tar.exe"
made = []
shutil.make_archive(A("plain"), "zip", SRC); made.append("plain.zip")
for n, mode in (("a.tar", "w"), ("a.tar.gz", "w:gz"), ("a.tbz2", "w:bz2"), ("a.txz", "w:xz")):
    with tarfile.open(A(n), mode) as z:
        z.add(SRC, ".")
    made.append(n)
for n, args in (("a.7z", ()), ("deflate64.zip", ("-mm=Deflate64",)), ("lzma.zip", ("-mm=LZMA",))):
    if os.path.isfile(SEVEN) and run(SEVEN, "a", *args, A(n), "*"):
        made.append(n)
if os.path.isfile(RAR) and run(RAR, "a", "-r", A("a.rar"), "*"):
    made.append("a.rar")
if run(TAR, "--format", "iso9660", "--options", "joliet", "-cf", A("a.iso"), "*") or run(TAR, "--format=iso9660", "-cf", A("a.iso"), "photo.png", "notes.txt", "tool.exe", "sub"):
    made.append("a.iso")
if run(TAR, "--zstd", "-cf", A("a.tar.zst"), "photo.png", "notes.txt", "tool.exe", "sub"):
    made.append("a.tar.zst")
for n in made:
    out = A("out_" + n); os.makedirs(out)
    try:
        got = pc.unpack(A(n), out)
        check(f"{n}: {len(got)} files", sorted(got) == WANT)
    except Exception as e:
        check(f"{n}: {type(e).__name__} {e}", False)
for n, op in (("one.txt.gz", gzip.open), ("one.txt.bz2", bz2.open), ("one.txt.xz", lzma.open)):
    with op(A(n), "wb") as f:
        f.write(b"single")
    out = A("out_" + n); os.makedirs(out)
    check(n, pc.unpack(A(n), out) == ["one.txt"])
# nasty names can't get out of the folder
with zipfile.ZipFile(A("bad.zip"), "w") as z:
    for n in ("../escape.txt", "..\\..\\up.txt", "C:/Windows/x.txt", "/abs.txt", "ok/CON.txt", "fine.txt"):
        z.writestr(n, "x")
    z.writestr("a" * 5 + "/same.txt", "1")
out = A("out_bad"); os.makedirs(out)
got = pc.unpack(A("bad.zip"), out)
check("nothing escapes: " + ", ".join(got), len(got) == 7 and not os.path.exists(A("escape.txt"))
      and not any(".." in g for g in got))
with tarfile.open(A("bad.tar"), "w") as z:
    for n, kind in (("../t.txt", None), ("link", tarfile.SYMTYPE)):
        i = tarfile.TarInfo(n)
        if kind:
            i.type, i.linkname = kind, "C:/Windows"
            z.addfile(i)
        else:
            i.size = 1; z.addfile(i, io.BytesIO(b"x"))
out = A("out_badtar"); os.makedirs(out)
check("tar: no links, no escaping", pc.unpack(A("bad.tar"), out) == ["t.txt"] and not os.path.exists(A("t.txt")))
# locked ones
for n, args in (("old.zip", ("-mem=ZipCrypto",)), ("aes.zip", ("-mem=AES256",)), ("locked.7z", ())):
    if not os.path.isfile(SEVEN) or not run(SEVEN, "a", "-ptest", *args, A(n), "*"):
        continue
    for pw in (None, "wrong"):
        out = A(f"out_{n}_{pw}"); os.makedirs(out)
        try:
            pc.unpack(A(n), out, pw); check(f"{n} with {pw}", False)
        except pc.NeedsPassword:
            check(f"{n}: asks ({pw})", True)
        except Exception as e:
            check(f"{n} with {pw}: {type(e).__name__} {e}", False)
    out = A(f"out_{n}_ok"); os.makedirs(out)
    check(f"{n}: right password", sorted(pc.unpack(A(n), out, "test")) == WANT)
with open(A("broken.zip"), "wb") as f:
    f.write(b"PK\x03\x04 nonsense")
out = A("out_broken"); os.makedirs(out)
try:
    pc.unpack(A("broken.zip"), out); check("broken zip", False)
except pc.NeedsPassword:
    check("broken zip asks for a password", False)
except Exception:
    check("broken zip says so", True)

# -- the tool itself
os.makedirs(A("out_order"))
app = new_app()
ready = lambda: not app._unzipping


with open(A("plain.zip") + ":Zone.Identifier", "w") as f:
    f.write("[ZoneTransfer]\nZoneId=3\n")
app.do_tool(pc.UNZIP); app.add_paths([A("plain.zip")]); wait(app, ready)
check("opens in Unzip", app.listbox.size() == 5)
files = app.listbox.get(0, "end")
check("listed without unpacking", not any(os.path.exists(f) for f in files if f.endswith(".exe"))
      and [app.origins[f][1] for f in files] == pc.unpack(A("plain.zip"), A("out_order")))
app.listbox.delete([os.path.basename(f) for f in files].index("notes.txt"))  # leave one out
app._refresh_list_hint(); update(app)
check("name is the zip's", app.out_name.get() == "plain")
app.start(); wait(app)
got = sorted(os.path.relpath(os.path.join(b, n), A("plain")) for b, _, ns in os.walk(A("plain")) for n in ns)
check("exported beside the zip", got == sorted(x for x in WANT if x != "notes.txt"))
check("still marked as downloaded", "ZoneId=3" in open(os.path.join(A("plain"), "tool.exe") + ":Zone.Identifier").read())
check("Open folder goes there", app.last_folder == A("plain"))
# a big one appears at once, and a slow kind shows up top while it opens
with zipfile.ZipFile(A("inner.zip"), "w") as z:
    z.writestr("deep.txt", "deep")
with zipfile.ZipFile(A("big.zip"), "w") as z:
    for i in range(2000):
        z.writestr(f"d{i % 20}/f{i}.txt", "x" * 2000)
    z.writestr("same.txt", "1"); z.writestr("SAME.txt", "2")
    z.write(A("inner.zip"), "inner.zip")
app.do_clear(); t = time.time(); app.add_paths([A("big.zip")])
check("shown straight away", app.listbox.opening == [A("big.zip")]); wait(app, ready)
print("   2003 files in", round(time.time() - t, 2), "s")
check("all listed", app.listbox.size() == 2003 and not app.listbox.opening)
inner = next(f for f in app.listbox.get(0, "end") if f.endswith("inner.zip")); app.do_open_inside(inner); wait(app, ready); update(app, 1)
check("a zip inside a zip", any(f.endswith("deep.txt") for f in app.listbox.get(0, "end")))
t = time.time(); app.start(); wait(app)
n = sum(len(x) for _, _, x in os.walk(A("big")))
print("   exported", n, "in", round(time.time() - t, 1), "s")
check("export gets every one", n == 2003 and os.path.isfile(A("inner") + os.sep + "deep.txt"))
check("no leftovers", not any(x.endswith(".part") for _, _, ns in os.walk(A("big")) for x in ns))
# converting straight out of a zip
app.do_clear(); app.origins.clear(); app.do_tool("Convert files to PDF")
app.add_paths([A("plain.zip")]); wait(app, ready)
check("To PDF takes what it can use", app.listbox.size() == 4)
app.combine.set(False)
app.start(); wait(app)
check("PDFs land beside the zip", os.path.isfile(A("photo.pdf")) and os.path.isfile(A("notes.pdf")))
# a locked one, in the app
app.do_clear(); app.origins.clear(); app.do_tool(pc.UNZIP)
if os.path.exists(A("aes.zip")):
    app.add_paths([A("aes.zip")]); wait(app, lambda: app.asks, 15); ask = [n for n in app.news if n["ev"] == "password"]
    check("asks for the password", len(ask) == 1); app.answer(ask[-1]["id"], "test"); wait(app, lambda: app.listbox.size() == 5, 15)
    check("opens with it", app.listbox.size() == 5)
root = app._unzip_root
app._clean_unzipped()
check("unpacked files are cleared away", not os.path.exists(root))
print("errors:", errors)
raise SystemExit(bool(errors))
