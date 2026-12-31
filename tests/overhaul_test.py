"""Putting an update in place when nearly everything in the app changed, and when Windows refuses any one step of it: afterwards it's
wholly the new version or wholly the old one, never a mix. Pretend files only. overhaul_test.py"""
import os, shutil, sys, tempfile
R = os.path.dirname(os.path.dirname(os.path.abspath(__file__))); sys.path.insert(0, R); T = tempfile.mkdtemp(prefix="dc-over-", dir=os.path.join(R, "work", "tmp")); os.environ["PDFCONVERT_SETTINGS"] = os.path.join(T, "s.json")
import dropconvert as dc
fails = 0
def ok(n, c, note=""):
    global fails; fails += not c; print(("ok    " if c else "FAIL  ") + n + ("" if c else "   " + str(note)[:300]))
def write(root, files):
    for n, t in files.items(): p = os.path.join(root, n); os.makedirs(os.path.dirname(p), exist_ok=True); open(p, "w", encoding="utf-8").write(t)
def read(root): return {os.path.relpath(os.path.join(d, n), root).replace("\\", "/"): open(os.path.join(d, n), encoding="utf-8").read() for d, _, ns in os.walk(root) for n in ns}
OLD = {"dropconvert.exe": "old exe", **{"_internal/" + n: "old" for n in ("base.dll", "ui/app.js", "ui/start.js", "fonts/a.ttf", "gone/deep/er/x.txt", "was a file")}}
PACK = {"app.bin": "new exe", "app.bin.manifest": "m", "python315.dll": "new", "ui2/index.html": "new", "ui2/deep/a/b/c/d.js": "new", "fonts/é ü 日本.ttf": "new", "was a file/now a folder.txt": "new", **{"many/%03d.bin" % i: "new" for i in range(400)}}
NEW = {"dropconvert.exe": "new exe", **{"_internal/" + n: t for n, t in PACK.items() if not n.startswith("app.bin")}}
def fresh(): shutil.rmtree(os.path.join(T, "a"), ignore_errors=True); shutil.rmtree(os.path.join(T, "p"), ignore_errors=True); write(os.path.join(T, "a"), OLD); write(os.path.join(T, "p"), PACK); return os.path.join(T, "p"), os.path.join(T, "a")
p, a = fresh(); dc._put_folder(p, a, lambda f: None); ok("everything changed: only the new version is there", read(a) == NEW, sorted(set(read(a)) ^ set(NEW))[:6])
p, a = fresh(); write(a, {"_new/half": "x", "_old/left": "x", "dropconvert.exe.old": "x", "dropconvert.exe.part": "x"}); dc._put_folder(p, a, lambda f: None); ok("leftovers of an update that was cut off: gone", read(a) == NEW)
p, a = fresh(); shutil.rmtree(os.path.join(a, "_internal")); dc._put_folder(p, a, lambda f: None); ok("over a broken one: whole again", read(a) == NEW)
rename, replace = os.rename, os.replace
def run(at, times, patience):
    """Refuses step `at`, that many times."""
    n = [0]; left = [times]
    def wrap(f):
        def g(x, y):
            n[0] += 1
            if n[0] == at or getattr(wrap, "same", None) == (os.path.basename(x), os.path.basename(y)):
                if left[0] > 0: wrap.same = (os.path.basename(x), os.path.basename(y)); left[0] -= 1; raise PermissionError(13, "in use")
            return f(x, y)
        return g
    wrap.same = None; os.rename, os.replace = wrap(rename), wrap(replace); err = None
    try: dc._put_folder(p, a, lambda f: None, patience)
    except OSError as e: err = e
    finally: os.rename, os.replace = rename, replace
    return err
for at, step in ((1, "the old files moved aside"), (2, "the old exe moved aside"), (3, "the new exe put in"), (4, "the new files put in")):
    p, a = fresh(); e = run(at, 1, 5); ok("refused once: " + step + ": tried again, and it's the new one", e is None and read(a) == NEW, (e, sorted(set(read(a)) ^ set(NEW))[:6]))
    p, a = fresh(); e = run(at, 10 ** 6, .6); ok("refused for good: " + step + ": wholly the old one, and it works", e is not None and read(a) == OLD, (e, sorted(set(read(a)) ^ set(OLD))[:6]))
# the app itself still open, as a program really is: nothing may be moved until it has closed
import subprocess, threading, time
p, a = fresh(); x = os.path.join(a, "dropconvert.exe"); shutil.copyfile(os.path.join(os.environ["SystemRoot"], "System32", "ping.exe"), x); run_ = subprocess.Popen([x, "-n", "60", "127.0.0.1"], stdout=subprocess.DEVNULL); time.sleep(.5); done = []
t = threading.Thread(target=lambda: (dc._put_folder(p, a, lambda f: None, 30), done.append(1)), daemon=True); t.start(); time.sleep(2.5); seen = sorted(os.listdir(a)); ok("while the app is open: its files stay where they are", not done and "_internal" in seen and "_old" not in seen and "dropconvert.exe.old" not in seen, seen); run_.kill(); run_.wait(); t.join(20); ok("once it has closed: the new version", bool(done) and read(a) == NEW, sorted(os.listdir(a)))
p, a = fresh(); c = shutil.copyfile; k = [0]
def full(x, y):
    k[0] += 1
    if k[0] == 200: raise OSError(28, "No space left on device")
    return c(x, y)
shutil.copyfile = full
try: dc._put_folder(p, a, lambda f: None); e = None
except OSError as x: e = x
finally: shutil.copyfile = c
ok("the disk is full halfway: the old one stays as it was", e is not None and read(a) == OLD, sorted(set(read(a)) ^ set(OLD))[:6])
shutil.rmtree(T, ignore_errors=True); print("overhaul fails", fails)
