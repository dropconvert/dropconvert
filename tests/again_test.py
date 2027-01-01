"""Setup run when DropConvert is already here: the same version (says so, installs nothing), an older one (renews it, keeps what was
chosen) and a newer one. In a pretend Start menu, desktop and registry. again_test.py   (pictures: work/tests/again)"""
import ctypes, os, shutil, sys, time, winreg
ctypes.windll.shcore.SetProcessDpiAwareness(1)
from scratch import S
W = os.path.join(S, "again é_%d" % os.getpid()); P = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "work", "tests", "again"); shutil.rmtree(P, ignore_errors=True); os.makedirs(P)
for d in ("Programs", "Desktop", "Local", "set"): os.makedirs(os.path.join(W, d))
os.environ["PDFCONVERT_SETTINGS"] = os.path.join(W, "set", "settings.json")
import dropconvert as pc
from PIL import ImageGrab, Image
TEST = r"Software\dropconvert-again-%d" % os.getpid(); pc.UNINSTALL_KEY, pc.CLASSES_KEY = TEST + r"\Uninstall\dropconvert", TEST + r"\Classes"; os.environ["LOCALAPPDATA"] = os.path.join(W, "Local"); pc.shortcut_path = lambda where: os.path.join(W, where, "dropconvert.lnk"); pc.SetupWindow._others_open = lambda self: set()
R = os.path.dirname(os.path.dirname(os.path.abspath(__file__))); NOW = sys.argv[1] if len(sys.argv) > 1 else os.path.join(R, "dropconvert.exe"); MINE = pc.APP_VERSION; EXE = os.path.join(W, "Local", "Programs", "dropconvert", "dropconvert.exe"); os.makedirs(os.path.dirname(EXE)); sys.executable = os.path.join(W, "dropconvert-setup.exe"); open(sys.executable, "wb").write(os.urandom(3_000_000)); fails = 0
def ok(n, c, note=""):
    global fails; fails += not c; print(("ok    " if c else "FAIL  ") + n + ("" if c else "   " + str(note)[:300]), flush=True)
def settle(w, t):
    e = time.time() + t
    while time.time() < e: w.update(); time.sleep(.01)
def win(name=None, dark=False, lang=""):
    pc.windows_dark_mode = lambda: dark; pc.save_settings({"language": lang}); w = pc.SetupWindow(); w.geometry("+-1500+200"); w.attributes("-topmost", True); settle(w, .5); name and grab(w, name); return w
def grab(w, name): x, y = w.winfo_rootx(), w.winfo_rooty(); ImageGrab.grab((x, y - 34, x + w.winfo_width(), y + w.winfo_height()), all_screens=True).save(os.path.join(P, name + ".png"))
def switches(w): return len([c for c in w.mid.winfo_children() if c.winfo_ismapped()])
opened = []; pc.os.startfile = lambda f, *a: opened.append(f)
shutil.copy(NOW, EXE); there = open(EXE, "rb").read(); V = pc.installed_version(); ok("reads the version that's installed", pc.version_tuple(V) and pc.version_tuple(V)[0] == 0, V)
pc.APP_VERSION = V; w = win("same_light"); ok("same version: says it's already installed", w.head.cget("text") == "Already installed" and V in w.sub.cget("text"), w.sub.cget("text")); ok("nothing to choose", switches(w) == 0, switches(w)); w._go(); settle(w, .6); ok("nothing is installed again", open(EXE, "rb").read() == there and not w.busy); w.go.command(); ok("its button opens the app", opened == [EXE], opened)
w = win("same_dark", True); w._close()
for L in ("de", "fr", "es", "pt"): w = win("same_" + L, lang=L); ok(L + ": nothing cut off", w.winfo_width() <= 1.2 * (w.W + 60) * w.winfo_fpixels("1i") / 96, w.winfo_width()); w._close()
pk = os.path.join(W, "pack"); os.makedirs(os.path.join(pk, "ui")); inn = os.path.join(os.path.dirname(EXE), "_internal"); os.makedirs(os.path.join(inn, "ui")); shutil.copy(EXE, os.path.join(pk, "app.bin")); [open(os.path.join(x, "ui", "app.js"), "w").write("same") for x in (pk, inn)]; sys._MEIPASS = pk
w = win(); ok("the very same build: nothing to do", w.head.cget("text") == "Already installed", w.head.cget("text")); w._close(); open(os.path.join(pk, "ui", "app.js"), "w").write("changed"); w = win("build_light"); ok("another build of the same version: Update", w.head.cget("text") == "Update DropConvert" and "another build" in w.sub.cget("text") and switches(w) == 0, w.sub.cget("text")); w._close(); del sys._MEIPASS; shutil.rmtree(inn)
pc.APP_VERSION = "0.0.9"; w = win("newer_light"); ok("a newer one is there: it stays", "newer" in w.sub.cget("text") and switches(w) == 0, w.sub.cget("text")); w._close()
pc.APP_VERSION = "9.9.9"; pc.make_shortcut("Programs", EXE); pc.set_right_click(True, EXE)
w = win("update_dark", True); w._close(); w = win("update_light"); ok("an older one: update, from which to which", w.head.cget("text") == "Update DropConvert" and V in w.sub.cget("text") and "9.9.9" in w.sub.cget("text"), w.sub.cget("text")); ok("no questions asked again", switches(w) == 0); w._go(); settle(w, 4); grab(w, "updated_light"); ok("renewed", w.head.cget("text") == "DropConvert is ready" and open(EXE, "rb").read() != there, w.head.cget("text")); w._close()
ok("what was chosen stays: Start menu and right-click on, desktop and Open with still off", os.path.isfile(pc.shortcut_path("Programs")) and pc.right_click_on() and not os.path.isfile(pc.shortcut_path("Desktop")) and not pc.SetupWindow._as_it_is("with"))
shutil.rmtree(os.path.dirname(EXE)); w = win("new_light"); ok("nothing there: the usual setup, all four choices", w.head.cget("text") == "Install DropConvert" and switches(w) == 4, switches(w)); w._close()
pc._reg_drop(TEST); shutil.rmtree(W, ignore_errors=True)
N = ["same_light", "newer_light", "update_light", "same_dark", "updated_light", "update_dark"]; I = [Image.open(os.path.join(P, n + ".png")).convert("RGB") for n in N]; a, b = max(i.width for i in I), max(i.height for i in I); O = Image.new("RGB", (3 * a + 64, 2 * b + 48), "#aab0b8"); [O.paste(i, (16 + k % 3 * (a + 16), 16 + k // 3 * (b + 16))) for k, i in enumerate(I)]; O.save(os.path.join(P, "all.png")); print("again fails", fails)
