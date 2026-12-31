"""Right-click "Extract here": the folder it makes, and its small window."""
import ctypes, os, shutil, subprocess, time, winreg, zipfile
ctypes.windll.shcore.SetProcessDpiAwareness(1)
import scratch
from scratch import S
W = os.path.join(S, f"extract_{os.getpid()}")
os.makedirs(W)
scratch.use_settings("extract.json")
from no_window import pc, new_app, update, wait
from PIL import ImageGrab

errors = []


def check(what, ok):
    print("ok  " if ok else "FAIL", what)
    if not ok:
        errors.append(what)


def A(n):
    return os.path.join(W, n)


def make(n, *names):
    with zipfile.ZipFile(A(n), "w") as z:
        for x in names:
            z.writestr(x, x)
    return A(n)


def tree(d):
    return sorted(os.path.relpath(os.path.join(b, f), d) for b, _, fs in os.walk(d) for f in fs)


plain = make("My v1.2 files.zip", "a.txt", "sub/é.txt", "../out.txt")
with open(plain + ":Zone.Identifier", "w") as f:
    f.write("[ZoneTransfer]\nZoneId=3\n")
h = pc.extract_here(plain)
check("beside the zip", h == A("My v1.2 files") and tree(h) == ["a.txt", "out.txt", "sub\\é.txt"])
check("still marked as downloaded", "ZoneId=3" in open(os.path.join(h, "a.txt:Zone.Identifier")).read())
check("twice: nothing replaced", pc.extract_here(plain) == A("My v1.2 files (1)"))
check("one folder, not two", tree(pc.extract_here(make("Photos.zip", "Photos/1.txt", "Photos/b/2.txt")))
      == ["1.txt", "b\\2.txt"])
for n, names in (("empty.zip", ()),):
    try:
        pc.extract_here(make(n, *names)); check(n, False)
    except ValueError as e:
        check(f"{n}: {e}", True)
SEVEN, RAR = r"C:\Program Files\7-Zip\7z.exe", r"C:\Program Files\WinRAR\Rar.exe"
for n, cmd in (("s.7z", [SEVEN, "a"]), ("r.rar", [RAR, "a", "-ep"])):
    if os.path.isfile(cmd[0]):
        subprocess.run(cmd + [A(n), A("Photos\\1.txt")], stdout=subprocess.DEVNULL)
        check(n, tree(pc.extract_here(A(n))) == ["1.txt"])
locked = A("locked.zip")
subprocess.run([SEVEN, "a", "-ptest", locked, A("Photos\\1.txt")], stdout=subprocess.DEVNULL)
open(A("bad.zip"), "wb").write(b"PK\x03\x04 nonsense")
check("nothing half done left", not [x for x in os.listdir(W) if x.endswith(".part")])


def run(win, until, t=20):
    end = time.time() + t
    while time.time() < end:
        try:
            win.update()
        except pc.tk.TclError:
            return
        if until():
            return
        time.sleep(0.01)


def grab(win, n):
    win.attributes("-topmost", True)
    e = time.time() + 0.5
    run(win, lambda: time.time() > e)
    x, y = win.winfo_rootx(), win.winfo_rooty()
    ImageGrab.grab((x - 8, y - 40, x + win.winfo_width() + 8, y + win.winfo_height() + 8)).save(A(n))


win = pc.ExtractWindow(make("quick.zip", "a.txt"))
run(win, lambda: False)
check("quick one: never shown", not win.shown and win.home == A("quick"))
pc.save_settings({"theme": "dark", "color": "Teal"})
win = pc.ExtractWindow(locked)
run(win, lambda: hasattr(win, "entry"))
grab(win, "ask.png")
win.entry.insert(0, "nope"); old = win.entry; win.ok()
run(win, lambda: win.entry is not old)
check("wrong password asks again", win.note.cget("text").startswith("That"))
win.entry.insert(0, "test"); win.ok(); run(win, lambda: False)
check("right password", win.home == A("locked") and tree(win.home) == ["1.txt"])
pc.save_settings({"theme": "light"})
win = pc.ExtractWindow(A("bad.zip"))
run(win, lambda: win.shown and not win.working)
grab(win, "bad.png")
check("a bad one says so", win.note.cget("text").startswith("It couldn't") and win.home is None)
win.close()
real = pc.unpack
pc.unpack = lambda *a: (time.sleep(2.5), real(*a))[1]
win = pc.ExtractWindow(make("slow.zip", "a.txt"))
run(win, lambda: win.shown)
grab(win, "slow.png")
win.close(); run(win, lambda: False)
check("cancelled: nothing left", not os.path.exists(A("slow")) and not [x for x in os.listdir(W) if x.endswith(".part")])

pc.unpack = real
D = A("dest"); os.makedirs(D)
three = make("three.zip", "three/a.txt", "three/b.txt")
for loose in (False, True, True):
    win = pc.ExtractWindow(three, ask=True)
    win.dest.set(A("nowhere")); win._chosen()
    check("no such folder", "not exist" in win.warn.cget("text") and not win.working)
    win.dest.set(D)
    if loose:
        win.own.set(False); win._own()
    else:
        win.name.set("My folder")
    grab(win, f"to{int(loose)}.png")
    win._chosen(); run(win, lambda: False)
    print(win.home, tree(D))
check("extract to: a named folder, then loose twice, nothing replaced", tree(D) == sorted(
    ["My folder\\a.txt", "My folder\\b.txt", "three\\a.txt", "three\\b.txt",
     "three\\a (1).txt", "three\\b (1).txt"]))

# the same switch in the app
app = new_app(); app.do_tool(pc.UNZIP)
E2 = A("dest2"); os.makedirs(E2)
app.out_dir.set(E2); app.add_paths([plain])
wait(app, lambda: app.listbox.size() == 3)
app.unzip_own.set(False)
check("remembered", pc.load_settings().get("unzip_own") is False)
app.start(); wait(app)
check("loose, from the app", tree(E2) == ["a.txt", "out.txt", "sub\\é.txt"])
app.unzip_own.set(True); app.start(); wait(app)
check("a folder, from the app", "My v1.2 files\\a.txt" in tree(E2))

pc.CLASSES_KEY = TEST = rf"Software\pdfconvert-menu-test-{os.getpid()}"
pc.set_right_click(True, "x.exe")
with winreg.OpenKey(winreg.HKEY_CURRENT_USER, pc._menu_key(".rar") + r"-extract\command") as k:
    check("in the menu", winreg.QueryValueEx(k, "")[0] == '"x.exe" --extract "%1"')
pc.set_right_click(False)
try:
    winreg.OpenKey(winreg.HKEY_CURRENT_USER, pc._menu_key(".rar") + "-extract"); check("out of it", False)
except OSError:
    check("out of it", True)
# a copy from before "Open with" was there gets it when it's updated; one that has it off keeps it off
pc.set_right_click(True, pc.sys.executable); pc._reg_set(pc._menu_key(".pdf"), Version=6); pc.renew_right_click(pc.sys.executable)
def with_(ext, prog):
    try:
        with winreg.OpenKey(winreg.HKEY_CURRENT_USER, TEST + rf"\{ext}\OpenWithProgids") as k: winreg.QueryValueEx(k, prog); return True
    except OSError: return False
check("an update adds it to Open with", with_(".pdf", pc.PDF_PROGID) and with_(".jpg", pc.FILE_PROGID) and not with_(".mp4", pc.FILE_PROGID))
pc._open_with(False); pc.renew_right_click(pc.sys.executable); check("off stays off", not with_(".pdf", pc.PDF_PROGID) and not with_(".jpg", pc.FILE_PROGID)); pc.set_right_click(False); pc._reg_drop(TEST)
print("errors:", errors)
print(W)
raise SystemExit(bool(errors))
