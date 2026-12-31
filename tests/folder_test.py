"""A folder dropped on each tool: the files inside it and in the folders inside that, and Quick Convert's word for it."""
import os, shutil, sys
import scratch
scratch.use_settings(f"folder_settings{os.getpid()}.json")
from no_window import pc, new_app, update, wait, boxes
W = os.path.join(scratch.S, f"folder_{os.getpid()}"); D = os.path.join(W, "Trip é"); I = os.path.join(scratch.ROOT, "work", "cmp", "in"); bad = 0
os.makedirs(os.path.join(D, "Day 2", "Late")); os.makedirs(os.path.join(W, "Empty", "in"))
for f, t in (("Lake morning.jpg", "a.jpg"), ("Sunset hills.heic", "Day 2/b.heic"), ("Garden planner.pdf", "c.pdf"), ("Form.pdf", "Day 2/Late/z.pdf"), ("notes.txt", "Day 2/d.txt"), ("Holiday.avi", "Day 2/e.avi"), ("small.zip", "Day 2/f.zip")):
    shutil.copy(os.path.join(I, f), os.path.join(D, t))


def ok(what, good, note=""):
    global bad
    bad += not good; print("ok  " if good else "FAIL", what, "" if good else note, flush=True)


def drop(tool, folder=D, times=1):
    app = new_app(); app.do_tool(tool)
    for _ in range(times): app.do_add([folder]); wait(app, lambda: not app._unzipping, 10); update(app, .2)
    return app, [os.path.basename(f) for f in app.listbox.files]


for tool in ("Convert files to PDF", "PDF to images"): app, got = drop(tool); ok(tool, got == ["a.jpg", "c.pdf", "b.heic", "d.txt", "z.pdf"], got)
for tool in ("PDF to Word (.docx)", "PDF to text", "Merge PDFs", "Split PDF", "Compress PDF"): app, got = drop(tool); ok(tool, got == ["c.pdf", "z.pdf"], got)
app, got = drop(pc.MEDIA_ACTION); ok("video & audio", got == ["e.avi"], got)
app, got = drop(pc.UNZIP); ok("unzip opens one in a folder inside", len(got) > 0 and all(f in app.origins for f in app.listbox.files), got)
app, got = drop("Merge PDFs", times=2); ok("twice: no doubles", got == ["c.pdf", "z.pdf"], got)
app, got = drop("Merge PDFs", os.path.join(W, "Empty")); ok("nothing in it: says so", not got and "Nothing in that folder" in app.status["text"], (got, dict(app.status)))
app, got = drop("Convert files to PDF"); ok("says what it left out", app.status["text"] == "Skipped 2 files this tool can't use", dict(app.status))
for n in ("desktop.ini", "Thumbs.db", ".hidden", "~$letter.docx"): open(os.path.join(D, n), "w").close()
app, got = drop("Merge PDFs"); ok("not counting hidden ones", app.status["text"] == "Skipped 5 files this tool can't use", dict(app.status))
G = os.path.join(W, "Good"); os.makedirs(G); shutil.copy(os.path.join(D, "a.jpg"), G); app, got = drop("Convert files to PDF", G); ok("quiet when all fit", got == ["a.jpg"] and "Skipped" not in app.status["text"], dict(app.status))
app.do_add([os.path.join(W, "Empty"), os.path.join(D, "c.pdf")]); ok("an empty one beside a good file: quiet", len(app.listbox.files) == 2 and "Nothing" not in app.status["text"], dict(app.status))
app = new_app(); app.do_tool("Convert files to PDF"); app.combine.set(True); app.out_dir.set(W); app.do_add([D]); app.do_export(); wait(app); ok("and they export", os.path.exists(os.path.join(W, "Combined.pdf")), app.log_lines)
app = new_app(); app.do_quick_open(); app.do_quick_take([D]); q = app.state()["quick"]; ok("Quick Convert says it takes one file", "not a folder" in q["note"] and not q["file"], q)
app.do_quick_take([os.path.join(D, "a.jpg")]); q = app.state()["quick"]; ok("then takes one, the note gone", q["file"] and not q["note"], q)
shutil.rmtree(W); print("folder fails", bad); sys.exit(bool(bad))
