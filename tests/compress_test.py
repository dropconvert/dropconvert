"""Compress: every kind of archive opens again with the same files in it."""
import os, sys, time
import scratch
from scratch import S
scratch.use_settings(f"compress_settings{os.getpid()}.json")
import shutil
import pymupdf as fitz
from no_window import pc, new_app, update, wait, boxes
W = os.path.join(S, f"compress_{os.getpid()}")
A, B, OUT = os.path.join(W, "Résumé 日本"), os.path.join(W, "b"), os.path.join(W, "out")
for d in (os.path.join(A, "sub"), B, OUT):
    os.makedirs(d)
def put(path, data=b"hello " * 500):
    with open(path, "wb") as f:
        f.write(data)
    return path
put(os.path.join(A, "café.mp4")); put(os.path.join(A, "sub", "b.txt")); put(os.path.join(A, "noext"))
ro = put(os.path.join(B, "b.txt"), b"other"); os.chmod(ro, 0o444)
z = put(os.path.join(B, "in.zip"), b"PK\5\6" + b"\0" * 18)
dup = put(os.path.join(W, "b.txt"))
PDF = os.path.join(W, "p.pdf")
d = fitz.open(); d.new_page(); d.save(PDF); d.close()
fails = 0
def check(what, ok):
    global fails
    fails += not ok
    print("ok  " if ok else "FAIL", what)
app = new_app()
app.do_tool("Compress PDF")
app.add_paths([dup]); check("another kind of file turns it into a ZIP", app.zip_fmt.get() == "ZIP" and app.listbox.size() == 1)
app.do_clear()
app.zip_fmt.set("ZIP"); app._zip_picked()
app.add_paths([A, ro, z, dup, A])
check("files, folders, no doubles", app.listbox.size() == 6)
check("called Archive", app._default_name()[:2] == ("Archive", ".zip"))
app.out_dir.set(OUT)
for k in pc.zip_kinds()[1:]:
    app.zip_fmt.set(k); app._zip_picked()
    app.start(); wait(app)
    f = os.path.join(OUT, "Archive" + pc.ZIP_KINDS[k][1])
    to = os.path.join(W, "x" + k); os.makedirs(to)
    try:
        pc.unpack(f, to)
        got = sorted(os.path.relpath(os.path.join(a, n), to) for a, _, ns in os.walk(to) for n in ns)
    except Exception as e:
        got = repr(e)
    want = sorted([r"Résumé 日本\café.mp4", r"Résumé 日本\sub\b.txt", r"Résumé 日本\noext", "b.txt", "b (1).txt", "in.zip"])
    check(f"{k} has the lot", got == want)
    if got != want: print(got, boxes(app))
    else: check(f"{k} same inside", open(os.path.join(to, "b.txt"), "rb").read() == b"other")
check("originals untouched", not os.access(ro, os.W_OK) and os.path.exists(dup))
check("nothing left behind", not [n for n in os.listdir(OUT) if "part" in n])
app.do_clear(); app.add_paths([A]); check("named after the folder", app._default_name()[0] == "Résumé 日本")
app.do_clear(); app.zip_fmt.set("PDF"); app._zip_picked(); app.add_paths([PDF]); app.start(); wait(app)
check("smaller PDF still works", os.path.exists(os.path.join(OUT, "p (compressed).pdf")))
os.chmod(ro, 0o666)
check("no popups", not boxes(app))
print(boxes(app) or "", "fails:", fails)
sys.exit(bool(fails))
