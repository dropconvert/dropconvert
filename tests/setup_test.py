"""The installer and uninstaller, in a pretend Start menu, desktop and registry."""
import ctypes, os, sys, time, winreg
ctypes.windll.shcore.SetProcessDpiAwareness(1)
from scratch import S
W = os.path.join(S, f"setup cases é_{os.getpid()}")  # a space and an accent on purpose
for d in ("Programs", "Desktop", "Local", "set"):
    os.makedirs(os.path.join(W, d))
os.environ["PDFCONVERT_SETTINGS"] = os.path.join(W, "set", "settings.json")
import dropconvert as pc
from PIL import ImageGrab

errors = []


def check(what, ok):
    print("ok  " if ok else "FAIL", what)
    if not ok:
        errors.append(what)


TEST = rf"Software\pdfconvert-setup-test-{os.getpid()}"
pc.UNINSTALL_KEY, pc.CLASSES_KEY = TEST + r"\Uninstall\dropconvert", TEST + r"\Classes"
os.environ["LOCALAPPDATA"] = os.path.join(W, "Local")
pc.shortcut_path = lambda where: os.path.join(W, where, "dropconvert.lnk")
src = os.path.join(W, "dropconvert-setup.exe")
with open(src, "wb") as f:
    f.write(os.urandom(5_000_000))
sys.executable = src
busy = set()
pc.SetupWindow._others_open = lambda self: busy
EXE = os.path.join(W, "Local", "Programs", "dropconvert", "dropconvert.exe")


def value(key, name=""):
    try:
        with winreg.OpenKey(winreg.HKEY_CURRENT_USER, key) as k:
            return winreg.QueryValueEx(k, name)[0]
    except OSError:
        return None


def settle(w, t):
    end = time.time() + t
    while time.time() < end:
        w.update(); time.sleep(0.01)


def grab(w, name):
    x, y = w.winfo_rootx(), w.winfo_rooty()
    ImageGrab.grab((x, y - 34, x + w.winfo_width(), y + w.winfo_height())).save(
        os.path.join(W, name))


w = pc.SetupWindow(); w.attributes("-topmost", True); settle(w, 0.6); grab(w, "1.png")
busy.add(1); w._go(); settle(w, 0.2)
check("asks to close the app first", "Close it" in w.note.cget("text") and not w.busy)
busy.clear(); w._go(); settle(w, 5); grab(w, "2.png")
check("finished", w.exe == EXE and w.head.cget("text") == "DropConvert is ready")
w.destroy()
with open(src, "rb") as a, open(EXE, "rb") as b:
    check("copied whole", a.read() == b.read())
check("shortcuts", all(os.path.isfile(pc.shortcut_path(x)) for x in ("Programs", "Desktop")))
import win32com.client
link = win32com.client.Dispatch("WScript.Shell").CreateShortcut(pc.shortcut_path("Desktop"))
check("shortcut opens the app", link.TargetPath.lower() == EXE.lower())
check("listed in Windows", value(pc.UNINSTALL_KEY, "UninstallString") == f'"{EXE}" --uninstall')
check("in Open with for the rest, on by itself", all(value(pc.CLASSES_KEY + rf"\{x}\OpenWithProgids", "dropconvert.file") == "" for x in pc.OPEN_EXT if x != ".pdf") and not any(value(pc.CLASSES_KEY + rf"\{x}\OpenWithProgids", "dropconvert.file") == "" for x in (".zip", ".mp4", ".mp3", ".txt"))
      and value(pc.CLASSES_KEY + r"\dropconvert.file\shell\open\command") == f'"{EXE}" --convert "%1"')
check("offered for PDFs", value(pc.CLASSES_KEY + r"\.pdf\OpenWithProgids", "dropconvert.pdf") == ""
      and value(pc.CLASSES_KEY + r"\dropconvert.pdf\shell\open\command") == f'"{EXE}" "%1"')
# again, as an update with other choices
w = pc.SetupWindow(); settle(w, 0.4)
check("says Update", w.go.text == "Update")
w.on["desktop"].set(False); w.on["with"].set(False); lock = open(EXE, "rb"); w._go(); settle(w, 3)
check("locked exe: says so, can retry", w.trouble and "couldn't" in w.trouble.text
      and "\\" not in w.trouble.text and not w.busy)
grab(w, "setup_trouble.png")
lock.close(); w._go(); settle(w, 5); w.destroy()
check("desktop icon off", not os.path.isfile(pc.shortcut_path("Desktop")))
check("Open with off", value(pc.CLASSES_KEY + r"\dropconvert.pdf") is None and value(pc.CLASSES_KEY + r"\dropconvert.file") is None and value(pc.CLASSES_KEY + r"\.jpg\OpenWithProgids", "dropconvert.file") is None)
check("no leftovers", os.listdir(os.path.dirname(EXE)) == ["dropconvert.exe"])
# take it off
pc.save_settings({"a": 1}); pc.keep_signature(b"x")
w = pc.SetupWindow(remove=True); settle(w, 0.5); grab(w, "3.png")
check("removing the settings is ticked from the start", w.on["settings"].get() is True); w._go(); settle(w, 5); grab(w, "4.png"); w.destroy()
check("exe and folder gone", not os.path.exists(os.path.dirname(EXE)))
check("shortcuts gone", not os.path.isfile(pc.shortcut_path("Programs")))
check("not listed any more", value(pc.UNINSTALL_KEY, "DisplayName") is None)
check("settings gone", not os.path.exists(os.path.join(W, "set")))
pc._reg_drop(TEST)
print("errors:", errors)
