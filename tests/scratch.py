"""Shared setup for the test scripts: where they write, and which screen they open on.

Everything goes in %PDFCONVERT_TEST_DIR%, or work\\tests beside the app if that isn't set.
Nothing here touches the real settings file: use_settings() points the app at a test copy.
Import this before dropconvert.
"""
import os, sys, tempfile

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
S = os.environ.get("PDFCONVERT_TEST_DIR") or os.path.join(ROOT, "work", "tests")
os.makedirs(S, exist_ok=True)
sys.path.insert(0, ROOT)
if hasattr(sys.stdout, "reconfigure"):  # output may hold characters the console can't show
    sys.stdout.reconfigure(errors="replace")


def use_settings(name):
    """Start from a clean settings file kept in the scratch folder."""
    p = os.path.join(S, name)
    if os.path.exists(p):
        os.remove(p)
    os.environ["PDFCONVERT_SETTINGS"] = p


def _on_left_screen():
    """Test windows open on the left screen (PDFCONVERT_TEST_SCREEN=main to stop):
    window positions move by that screen's offset, and screenshots see every screen."""
    if os.environ.get("PDFCONVERT_TEST_SCREEN", "left") != "left":
        return
    import ctypes, re, tkinter
    try:  # per-screen sizes, so window spots and screenshots agree on every screen
        ctypes.windll.shcore.SetProcessDpiAwareness(2)
    except OSError:
        pass
    try:  # (and for this thread, when the test already chose a process setting)
        ctypes.windll.user32.SetThreadDpiAwarenessContext(ctypes.c_void_p(-4))
    except (OSError, AttributeError):
        pass
    u = ctypes.windll.user32
    left = u.GetSystemMetrics(76)  # SM_XVIRTUALSCREEN: < 0 when a screen is to the left
    if left >= 0:
        return
    real = tkinter.Wm.wm_geometry

    def geometry(self, spec=None):
        if spec:
            m = re.match(r"^(\d+x\d+)?\+(-?\d+)\+(-?\d+)$", spec)
            if m and int(m.group(2)) >= 0:
                spec = f"{m.group(1) or ''}+{int(m.group(2)) + left}+{m.group(3)}"
        return real(self, spec)
    tkinter.Wm.wm_geometry = tkinter.Wm.geometry = geometry
    # an App made with no position of its own opens there too (moved by geometry above)
    os.environ.setdefault("PDFCONVERT_AT", "+40+40")
    try:
        from PIL import ImageGrab
        grab = ImageGrab.grab
        ImageGrab.grab = lambda bbox=None, *a, **k: grab(bbox, *a, **dict(k, all_screens=True))
    except ImportError:
        pass


_on_left_screen()
