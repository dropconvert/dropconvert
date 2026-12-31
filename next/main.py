"""DropConvert: starts the window at once, then the tools behind it.

    page (ui/) <-> Window (shell.py) <-> Engine's thread: App (model.py) + Docs (docs.py)

The page calls `{"id", "m", "a"}`; m is a do_… of App, or v:… for the PDF viewer. News goes to
the page as `{"ev": …}`; the biggest is "state", everything that changed since the last one.
"""
import ctypes
import json
import os
import sys
import threading
import time
from urllib.parse import quote

T0 = time.perf_counter()
HERE = getattr(sys, "_MEIPASS", None) or os.path.dirname(os.path.abspath(__file__))
if not getattr(sys, "frozen", False):
    sys.path[:0] = [HERE, os.path.dirname(HERE)]
SETUP_NAME = "dropconvert-setup"
WM_TRAY = 0x8000 + 40
# the plain look, for a first start (the real one is kept in the settings as "boot")
PLAIN = {False: {"bg": "#f3f5f9", "card": "#ffffff", "edge": "#e6ebf3", "text": "#0f172a"},
         True: {"bg": "#1d232c", "card": "#28303b", "edge": "#3a4452", "text": "#f4f6f9"}}


def settings_path():
    return os.environ.get("PDFCONVERT_SETTINGS") or os.path.join(
        os.environ.get("APPDATA") or os.path.expanduser("~"), "dropconvert", "settings.json")


def quick_settings():
    """The settings, read without waking the tools up."""
    try:
        with open(settings_path(), encoding="utf-8") as f:
            s = json.load(f)
        return s if isinstance(s, dict) else {}
    except (OSError, ValueError):
        return {}


def windows_dark():
    import winreg
    try:
        with winreg.OpenKey(winreg.HKEY_CURRENT_USER,
                            r"Software\Microsoft\Windows\CurrentVersion\Themes\Personalize") as k:
            return winreg.QueryValueEx(k, "AppsUseLightTheme")[0] == 0
    except OSError:
        return False


def first_one():
    """True if no other DropConvert is open. (Held until this one closes.)"""
    global _held
    k = ctypes.WinDLL("kernel32", use_last_error=True)
    if os.environ.get("PDFCONVERT_SETTINGS"):  # a test: never mixed up with the real one
        _held = None
        return not os.environ.get("PDFCONVERT_SECOND")
    _held = k.CreateMutexW(None, True, "Local\\dropconvert-2-open")
    return ctypes.get_last_error() != 183


def tools():
    """The converting code. Its hand-over folder gets a name of its own, so this version and
    the old one (which may be sitting in the tray) never take each other's files."""
    import tempfile
    import dropconvert as core
    core._hand_over_dir = lambda: os.path.join(tempfile.gettempdir(), "dropconvert-2-open")
    return core


def small_windows(args):
    """The installer, and "Extract here": their own little windows (Tkinter, as before)."""
    own = os.path.basename(sys.executable).lower()
    frozen = getattr(sys, "frozen", False)
    if frozen and "--update" in args and own.startswith("dropconvert-"):
        import dropconvert as core
        core.apply_update()
        return True
    if frozen and ("--uninstall" in args or own.startswith(SETUP_NAME)):
        ctypes.windll.shcore.SetProcessDpiAwareness(1)
        import dropconvert as core
        core.SetupWindow(remove="--uninstall" in args).mainloop()
        return True
    if args[:1] in (["--extract"], ["--extract-to"]) and len(args) > 1:
        ctypes.windll.shcore.SetProcessDpiAwareness(1)
        import dropconvert as core
        win = core.ExtractWindow(args[1], ask=args[0] == "--extract-to")
        win.mainloop()
        if win.home:
            os.startfile(win.home)
        return True
    return False


class Main:
    def __init__(self, files, to, convert, first):
        import shell
        self.shell, self.start = shell, (files, to, convert)
        shell.dpi_aware()
        s = quick_settings()
        boot = s.get("boot") or {}
        look = s.get("theme")
        dark = look == "dark" or look != "light" and windows_dark()
        T = boot.get("dark" if dark else "light") or PLAIN[dark]
        self.tray_on, self.told = s.get("tray", True) is not False, bool(s.get("tray_told"))
        self.quitting, self.app, self.docs, self.engine = False, None, None, None
        self.panel, self.early, self.icon_on = None, [], False
        place = s.get("win") if isinstance(s.get("win"), list) and len(s.get("win")) == 5 else None
        at = os.environ.get("PDFCONVERT_AT")  # where the tests want it: "x,y"
        size = tuple(place[2:4]) if place else (1500, 940)
        self.ico = os.path.join(HERE if getattr(sys, "frozen", False) else os.path.dirname(HERE),
                                "dropconvert.ico")
        self.data = os.path.join(os.environ.get("LOCALAPPDATA") or os.path.expanduser("~"),
                                 "dropconvert", "page") if not os.environ.get("PDFCONVERT_SETTINGS") \
            else os.path.join(os.path.dirname(settings_path()), "page")
        self.win = shell.Window(
            os.path.join(HERE, "ui"), "index.html#" + quote(json.dumps({"dark": dark, "T": T})),
            self.message, self.data, title="dropconvert", icon=self.ico, bg=T["bg"], dark=dark,
            size=size, least=(1100, 740), on_close=self.closing, on_hook=self.hook,
            at=tuple(int(v) for v in at.split(",")) if at else tuple(place[:2]) if place else None,
            maximized=bool(place and place[4] and not at))
        threading.Thread(target=self.wake, daemon=True).start()
        if self.tray_on:
            self.tray(True)
        if first and (not os.environ.get("PDFCONVERT_SETTINGS") or os.environ.get("PDFCONVERT_WATCH")):
            threading.Thread(target=self.watch, daemon=True).start()

    # ------------------------------------------------ the tools
    def wake(self):
        """Load the tools (about a third of a second) while the window is coming up."""
        core = tools()
        import model
        import docs
        self.core = core
        eng = self.engine = model.Engine(self.win.send)
        ui = {"pick_files": self.pick_files, "pick_folder": self.pick_folder,
              "pick_save": self.pick_save, "show": self.show_file, "theme": self.theme,
              "tray": lambda on: self.win.do(lambda: self.tray(on)), "quit": self.quit,
              "on_window": lambda fn: threading.Thread(target=lambda: fn(self.win.hwnd),
                                                       daemon=True).start()}
        app = self.app = model.App(eng, ui)
        model.patch(app)
        self.docs = docs.Docs(app)
        first_state = app.state
        app.state = lambda: dict(first_state(), docs=self.docs.state())
        eng.app = app
        self.keep_boot(app.T, app.dark.get())
        self.win.send({"ev": "fixed", "f": app.fixed()})
        eng.post(self.given)
        eng.start()
        self.win.do(self.catch_up)  # (on the window's thread, where messages come in)
        eng.later(3000, app.check_updates)
        if getattr(sys, "frozen", False) and "PDFCONVERT_SETTINGS" not in os.environ:  # (never a test run)
            eng.later(1500, lambda: core.renew_right_click(sys.executable))
        self.ready_ms = (time.perf_counter() - T0) * 1000

    def catch_up(self):
        """What the page asked for before the tools were awake."""
        early, self.early = self.early, None
        for m in early:
            self.message(m)

    def given(self):
        """The files it was started with."""
        files, to, convert = self.start
        if not files:
            return
        if to:
            self.app.quick_these([(f, to) for f in files])
        elif convert:
            self.app.convert_these(files)
        elif files[0].lower().endswith(".pdf"):
            self.app.do_tool(self.core.VIEW_ACTION)
            got = self.docs.call("open", None, [f for f in files if f.lower().endswith(".pdf")])
            self.win.send({"ev": "v_open", "id": got.get("id")})
        else:
            if self.core.is_archive(files[0]):
                self.app.do_tool(self.core.UNZIP)
            self.app.do_add(files)
            self.app.given(files)

    def message(self, m):
        """From the page, on the window's thread."""
        if m.get("tray"):
            return self.drop_panel()  # (the tests: the same as a click on the icon)
        if m.get("hello"):
            self.page_ms = (time.perf_counter() - T0) * 1000
            return
        if self.early is not None:
            self.early.append(m)
            return
        if "answer" in m:
            return self.app.answer(m["answer"], m.get("v"))
        if m.get("quit"):
            return self.quit()
        if m.get("show"):
            return self.win.do(self.win.show)
        name, args = m.get("m") or "", m.get("a") or []
        if "paths" in m:
            args = [m["paths"]] + args
        self.engine.post(lambda: self.call(name, args, m.get("id")))

    def call(self, name, args, n):
        try:
            if name.startswith("v:"):
                out = self.docs.call(name[2:], *args) if name[2:] not in (
                    "open", "browse", "recent", "link", "signatures", "forget_signature", "sign_type",
                    "sign_draw", "sign_photo", "sign_keep", "printer", "print_setup") else \
                    self.docs.call(name[2:], None, *args)
            elif name == "timing":
                out = {"page": self.page_ms, "tools": self.ready_ms}
            else:
                out = getattr(self.app, "do_" + name)(*args)
                if name == "set" and args[0] == "language":
                    self.win.send({"ev": "words", "w": self.app.words()})
        except Exception as e:
            import traceback
            traceback.print_exc()
            self.win.send({"ev": "trouble", "text": traceback.format_exc()})
            out = {"no": True, "say": self.core.error_words(e)}
        self.engine.push()  # (first, so the page is up to date when the answer comes)
        if n:
            self.win.send({"ev": "r", "id": n, "v": out})

    # ------------------------------------------------ the look
    def theme(self, T, dark):
        self.keep_boot(T, dark)
        self.win.do(lambda: self.win.set_theme(T["bg"], dark))
        if self.panel:
            self.panel.do(lambda: self.panel.set_theme(T["card"], dark))
            self.panel.send({"ev": "theme", "T": T, "dark": dark})

    def keep_boot(self, T, dark):
        """The colours, kept so the next start has them before the tools are up."""
        s, core = self.app.settings, self.core
        s["boot"] = {k: {n: core.theme_colors(d, s.get("color"), s.get("dark_style") == "black")[n] for n in (
            "bg", "card", "edge", "text")} for k, d in (("light", False), ("dark", True))}
        core.save_settings(s)

    # ------------------------------------------------ Windows' own dialogs
    def dialog(self, make, got, none=None):
        told = os.environ.get("PDFCONVERT_PICK")  # a test answers instead of a person
        if told:
            with open(told, encoding="utf-8") as f:
                out = json.load(f)
            fn = (lambda: got(out)) if out else none
            return fn and self.engine.post(fn)

        def work():
            import pythoncom
            pythoncom.CoInitialize()
            try:
                out = make()
            except pythoncom.com_error:
                out = None  # cancelled
            finally:
                pythoncom.CoUninitialize()
            fn = (lambda: got(out)) if out else none
            if fn:
                self.engine.post(fn)
        threading.Thread(target=work, daemon=True).start()

    def _open(self, save=False):
        import pythoncom
        from win32com.shell import shell
        return pythoncom.CoCreateInstance(
            shell.CLSID_FileSaveDialog if save else shell.CLSID_FileOpenDialog, None,
            pythoncom.CLSCTX_INPROC_SERVER, shell.IID_IFileSaveDialog if save else shell.IID_IFileOpenDialog)

    @staticmethod
    def _at(d, folder):
        from win32com.shell import shell
        if folder and os.path.isdir(folder):
            d.SetFolder(shell.SHCreateItemFromParsingName(folder, None, shell.IID_IShellItem))

    def pick_files(self, title, kinds, got):
        def make():
            d = self._open()
            d.SetOptions(d.GetOptions() | 0x200 | 0x40 | 0x1000)  # several, real files that exist
            d.SetTitle(self.core.tr(title))
            d.SetFileTypes([(self.core.tr(n), p) for n, p in kinds])
            d.Show(self.win.hwnd)
            r = d.GetResults()
            return [r.GetItemAt(i).GetDisplayName(-2147123200) for i in range(r.GetCount())]
        self.dialog(make, got)

    def pick_folder(self, title, start, got):
        def make():
            d = self._open()
            d.SetOptions(d.GetOptions() | 0x20 | 0x40)
            d.SetTitle(self.core.tr(title))
            self._at(d, start)
            d.Show(self.win.hwnd)
            return d.GetResult().GetDisplayName(-2147123200)
        self.dialog(make, got)

    def pick_save(self, title, name, folder, got, none=None):
        def make():
            d = self._open(True)
            d.SetTitle(self.core.tr(title))
            d.SetFileTypes([("PDF", "*.pdf")])
            d.SetDefaultExtension("pdf")
            d.SetFileName(name)
            self._at(d, folder)
            d.Show(self.win.hwnd)
            return d.GetResult().GetDisplayName(-2147123200)
        self.dialog(make, got, none)

    def show_file(self, path):
        """In File Explorer: a folder opened, a file picked out in its folder."""
        if os.path.isdir(path):
            os.startfile(path)
        elif os.path.exists(path):
            import subprocess
            subprocess.Popen('explorer /select,"%s"' % os.path.normpath(path))

    # ------------------------------------------------ the tray
    def tray(self, on):
        import win32gui
        self.tray_on = on
        if on == self.icon_on:
            return
        self.icon_on = on
        icon = win32gui.LoadImage(0, self.ico, 1, 16, 16, 0x10)
        try:
            win32gui.Shell_NotifyIcon(0 if on else 2, (self.win.hwnd, 1, 7, WM_TRAY, icon, "DropConvert"))
        except Exception:
            self.icon_on = False

    def tell(self, title, text):
        import win32gui
        icon = win32gui.LoadImage(0, self.ico, 1, 16, 16, 0x10)
        try:
            win32gui.Shell_NotifyIcon(1, (self.win.hwnd, 1, 0x17, WM_TRAY, icon, "DropConvert", text,
                                          10, title, 0x24))
        except Exception:
            pass

    def hook(self, h, msg, wp, lp):
        if msg == WM_TRAY and lp & 0xFFFF in (0x202, 0x205):
            self.drop_panel()
            return 0
        if msg == 0x001A and self.app and lp:  # Windows went light or dark
            if ctypes.wstring_at(lp) == "ImmersiveColorSet":
                self.engine.post(lambda: self.app.settings.get("theme") in ("light", "dark")
                                 or self.app.wants_dark() != self.app.dark.get() and self.app.retheme())
        if msg == 0x0011:  # Windows is closing down
            self.save_place()

    def drop_panel(self):
        """The little drop area above the taskbar."""
        if self.panel:
            return self.shut_panel()
        if not self.app:
            return
        from ctypes import wintypes
        u = ctypes.windll.user32
        p, area = wintypes.POINT(), wintypes.RECT()
        u.GetCursorPos(ctypes.byref(p))
        u.SystemParametersInfoW(0x30, 0, ctypes.byref(area), 0)
        recent = self.app.state()["recent"][:3]
        T, W, H = self.app.T, 320, 232 + (34 + 34 * len(recent) if recent else 0)
        x = min(max(area.left + 8, p.x - W // 2), area.right - W - 8)
        self.panel = self.shell.Window(
            os.path.join(HERE, "ui"), "tray.html#" + quote(json.dumps(
                {"dark": self.app.dark.get(), "T": T, "recent": recent, "w": self.app.words()})),
            self.panel_message, self.data, title="DropConvert", icon=self.ico, bg=T["card"],
            dark=self.app.dark.get(), size=(W, H), at=(x, area.bottom - H - 10), topmost=True, popup=True,
            main=False, on_hook=self.panel_hook, on_close=lambda: self.shut_panel() or False)

    def panel_hook(self, h, msg, wp, lp):
        if msg == 0x06 and wp & 0xFFFF == 0 and self.panel and not getattr(self.panel, "busy", False):
            pan = self.panel
            self.win.do(lambda: self.panel is pan and self.shut_panel())

    def shut_panel(self):
        p, self.panel = self.panel, None
        if p:
            p.destroy()

    def panel_message(self, m):
        if m.get("busy") is not None:
            self.panel.busy = m["busy"]  # (a file is being dragged over: stay)
            return
        what = m.get("do")
        if m.get("paths"):
            paths = m["paths"]
            self.engine.post(lambda: self.app.tray_take(paths))
        elif what == "pick":
            self.engine.post(lambda: self.app.ui["pick_files"]("Add files", [("All files", "*.*")],
                                                               self.app.tray_take))
        elif what == "recent":
            self.win.send({"ev": "open_recent", "path": m["path"]})
        elif what == "quit":
            self.shut_panel()  # (a tucked-away window stays away, unless the page has something to ask)
            return self.win.send({"ev": "closing"})
        elif what == "shut":
            return self.shut_panel()
        elif what != "open":
            return
        self.shut_panel()
        self.win.show()

    # ------------------------------------------------ closing
    def closing(self):
        """The X: with the tray icon on, the window only hides."""
        if self.quitting:
            return True
        if self.tray_on and self.icon_on:
            self.save_place()
            self.win.hide()
            if not self.told and self.app:
                self.told = True
                self.tell("DropConvert", self.core.tr("Still here in the corner of the taskbar. "
                                                      "Click the icon to drop a file."))
                self.engine.post(lambda: self.app.do_set("tray_told", True))
            return False
        self.win.send({"ev": "closing"})  # (the page asks about unsaved PDFs, then says quit)
        return not self.win.ready

    def save_place(self):
        if not self.app:
            return
        (x, y, w, h), big = self.win.rect()
        self.app.settings["win"] = [x, y, w, h, big]

    def quit(self):
        self.quitting = True

        def put_away():
            try:
                self.app._remember_choices()
                for d in self.docs.docs:
                    d.close()
                self.app._clean_unzipped()
                self.core.save_settings(self.app.settings)
            finally:
                self.win.do(self.win.destroy)
        self.win.do(lambda: (self.save_place(), self.tray(False), self.shut_panel(),
                             u_hide(self.win.hwnd), self.engine.post(put_away)))

    def watch(self):
        """Take in files that another start of the app was given."""
        while True:
            time.sleep(0.35)
            if not self.app or not os.path.isdir(self.core._hand_over_dir()):
                continue
            files = self.core.handed_over()
            if files:
                def take(files=files):
                    self.app.convert_these([f for f, to in files if not to])
                    self.app.quick_these([x for x in files if x[1] and x[1] != "show"])
                self.engine.post(take)
                self.win.do(self.win.show)


def u_hide(hwnd):
    ctypes.windll.user32.ShowWindow(hwnd, 0)


def main():
    args, to = sys.argv[1:], ""
    if small_windows(args):
        return
    if args[:1] == ["--to"] and len(args) > 2:
        to, args = args[1], args[2:]
    files = [os.path.abspath(p) for p in args if os.path.exists(p)]
    convert, first = bool(to) or "--convert" in args, first_one()
    if not first and (convert and files or not args and quick_settings().get("tray", True)):
        tools().hand_over(files, to)
        return
    app = Main(files, to, convert, first)
    app.win.run()


if __name__ == "__main__":
    main()
    os._exit(0)  # (worker threads and the page engine have nothing left to do)
