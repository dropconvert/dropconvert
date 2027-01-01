"""The window: no Windows title bar, just a page drawn by WebView2, the browser engine that's
part of Windows. Python talks to it directly (ctypes), so there's nothing to install or ship.

    win = Window(folder, "index.html", on_message, title=..., bg="#f5eedf", ...)
    win.run()                    # until it's closed
    win.send(obj)                # to the page, from any thread
    win.do(fn)                   # run fn on the window's own thread

The page draws the bar and its buttons; dragging, resizing, snapping and the shadow are
Windows' own. Keep this file free of the app's own code: it's the part that could be swapped.
"""
import collections
import ctypes
import json
import os
import sys
import winreg
from ctypes import POINTER, WINFUNCTYPE, byref, c_int, c_long, c_uint, c_ulong, c_void_p, wintypes

u32, k32, ole, dwm, gdi = (ctypes.windll.user32, ctypes.windll.kernel32, ctypes.windll.ole32,
                           ctypes.windll.dwmapi, ctypes.windll.gdi32)
LRESULT = ctypes.c_ssize_t
WNDPROC = WINFUNCTYPE(LRESULT, wintypes.HWND, c_uint, wintypes.WPARAM, wintypes.LPARAM)
u32.DefWindowProcW.argtypes = [wintypes.HWND, c_uint, wintypes.WPARAM, wintypes.LPARAM]
u32.DefWindowProcW.restype = LRESULT
u32.CreateWindowExW.restype = wintypes.HWND
u32.CreateWindowExW.argtypes = [c_ulong, wintypes.LPCWSTR, wintypes.LPCWSTR, c_ulong, c_int, c_int,
                                c_int, c_int, wintypes.HWND, c_void_p, c_void_p, c_void_p]
u32.PostMessageW.argtypes = u32.SendMessageW.argtypes = [wintypes.HWND, c_uint, wintypes.WPARAM,
                                                         wintypes.LPARAM]
u32.SendMessageW.restype = LRESULT
u32.GetWindowLongPtrW.restype = u32.SetWindowLongPtrW.restype = ctypes.c_ssize_t
u32.GetWindowLongPtrW.argtypes = [wintypes.HWND, c_int]
u32.SetWindowLongPtrW.argtypes = [wintypes.HWND, c_int, ctypes.c_ssize_t]
u32.SetWindowPos.argtypes = [wintypes.HWND, wintypes.HWND] + [c_int] * 4 + [c_uint]
u32.LoadImageW.restype = c_void_p
u32.LoadImageW.argtypes = [c_void_p, wintypes.LPCWSTR, c_uint, c_int, c_int, c_uint]
u32.LoadCursorW.restype = c_void_p
u32.LoadCursorW.argtypes = [c_void_p, c_void_p]
u32.MonitorFromWindow.restype = u32.MonitorFromRect.restype = c_void_p
u32.MonitorFromWindow.argtypes = [wintypes.HWND, c_ulong]
u32.GetMonitorInfoW.argtypes = [c_void_p, c_void_p]
u32.SetClassLongPtrW.argtypes = [wintypes.HWND, c_int, c_void_p]
u32.SetClassLongPtrW.restype = gdi.CreateSolidBrush.restype = c_void_p
gdi.DeleteObject.argtypes = gdi.DeleteDC.argtypes = gdi.CreateCompatibleDC.argtypes = [c_void_p]
gdi.CreateCompatibleDC.restype = gdi.CreateCompatibleBitmap.restype = gdi.SelectObject.restype = c_void_p
gdi.CreateCompatibleBitmap.argtypes = [c_void_p, c_int, c_int]
gdi.SelectObject.argtypes = [c_void_p, c_void_p]
gdi.BitBlt.argtypes = [c_void_p] + [c_int] * 4 + [c_void_p, c_int, c_int, c_ulong]
u32.UpdateLayeredWindow.argtypes = [wintypes.HWND, c_void_p, c_void_p, c_void_p, c_void_p, c_void_p, c_ulong,
                                    c_void_p, c_ulong]
u32.DestroyWindow.argtypes = [wintypes.HWND]
u32.SetTimer.argtypes = [wintypes.HWND, c_void_p, c_uint, c_void_p]
u32.KillTimer.argtypes = [wintypes.HWND, c_void_p]
u32.FindWindowExW.argtypes = [wintypes.HWND, wintypes.HWND, wintypes.LPCWSTR, wintypes.LPCWSTR]
u32.FindWindowExW.restype = wintypes.HWND
u32.GetDC.argtypes, u32.GetDC.restype = [wintypes.HWND], c_void_p
u32.ReleaseDC.argtypes = [wintypes.HWND, c_void_p]
u32.FillRect.argtypes = [c_void_p, c_void_p, c_void_p]
k32.GetModuleHandleW.restype = c_void_p
k32.LoadLibraryW.restype = c_void_p
k32.LoadLibraryW.argtypes = [wintypes.LPCWSTR]
k32.GetProcAddress.restype = c_void_p
k32.GetProcAddress.argtypes = [c_void_p, ctypes.c_char_p]
ole.CoTaskMemFree.argtypes = [c_void_p]

WM_APP_DO = 0x8000 + 21
CLIENT_KEY = r"Microsoft\EdgeUpdate\ClientState\{F3017226-FE2A-4295-8BDF-00C3A9A7E4C5}"


class WNDCLASS(ctypes.Structure):
    _fields_ = [("style", c_uint), ("proc", WNDPROC), ("a", c_int), ("b", c_int),
                ("inst", c_void_p), ("icon", c_void_p), ("cursor", c_void_p), ("brush", c_void_p),
                ("menu", wintypes.LPCWSTR), ("name", wintypes.LPCWSTR)]


class MONITORINFO(ctypes.Structure):
    _fields_ = [("size", c_ulong), ("full", wintypes.RECT), ("work", wintypes.RECT),
                ("flags", c_ulong)]


class PLACEMENT(ctypes.Structure):
    _fields_ = [("length", c_uint), ("flags", c_uint), ("show", c_uint), ("mn", wintypes.POINT),
                ("mx", wintypes.POINT), ("rect", wintypes.RECT)]


class WINPOS(ctypes.Structure):
    _fields_ = [("hwnd", c_void_p), ("after", c_void_p), ("x", c_int), ("y", c_int), ("w", c_int),
                ("h", c_int), ("flags", c_uint)]


class Cover:
    """The screen as it was a moment ago, held still over the window while the page lays itself
    out for a very different size (full screen and back); then it fades away."""

    def __init__(self, r):
        self.at, self.size = wintypes.POINT(r[0], r[1]), wintypes.SIZE(r[2] - r[0], r[3] - r[1])
        w, h = self.size.cx, self.size.cy
        screen = u32.GetDC(None)
        self.dc = gdi.CreateCompatibleDC(screen)
        self.bmp = gdi.CreateCompatibleBitmap(screen, w, h)
        self.old = gdi.SelectObject(self.dc, self.bmp)
        gdi.BitBlt(self.dc, 0, 0, w, h, screen, r[0], r[1], 0x00CC0020)
        u32.ReleaseDC(None, screen)
        # (layered, click-through, on top, never the active window, not in the taskbar)
        self.hwnd = u32.CreateWindowExW(0x080800A8, "Static", "", 0x80000000, r[0], r[1], w, h,
                                        None, None, None, None)
        self.show(255)
        u32.ShowWindow(self.hwnd, 4)
        dwm.DwmFlush()

    def show(self, alpha):
        blend = (ctypes.c_ubyte * 4)(0, 0, alpha, 0)
        u32.UpdateLayeredWindow(self.hwnd, None, byref(self.at), byref(self.size), self.dc,
                                byref(wintypes.POINT(0, 0)), 0, byref(blend), 2)

    def fade(self, steps=(200, 140, 85, 40, 12)):
        for a in steps:
            self.show(a)
            dwm.DwmFlush()
        self.close()

    def close(self):
        if self.hwnd:
            u32.DestroyWindow(self.hwnd)
            gdi.SelectObject(self.dc, self.old)
            gdi.DeleteObject(self.bmp)
            gdi.DeleteDC(self.dc)
            self.hwnd = None


class MINMAX(ctypes.Structure):
    _fields_ = [("p", wintypes.POINT * 3), ("mintrack", wintypes.POINT), ("maxtrack", wintypes.POINT)]


# ---------------------------------------------------------------- just enough COM

class GUID(ctypes.Structure):
    _fields_ = [("a", c_ulong), ("b", ctypes.c_ushort), ("c", ctypes.c_ushort),
                ("d", ctypes.c_ubyte * 8)]

    def __init__(self, text):
        super().__init__()
        ole.CLSIDFromString(ctypes.c_wchar_p(text), byref(self))


IID_SETTINGS9 = "{0528A73B-E92D-49F4-927A-E547DDDAA37D}"
IID_CONTROLLER2 = "{C979903E-D4CA-4228-92EB-47EE3FA96EAB}"
IID_CONTROLLER3 = "{F9614724-5D2B-41DC-AEF7-73D62B51543B}"
IID_WEBVIEW3 = "{A0D6DF20-3B92-416D-AA0C-437A9C727857}"
IID_MESSAGE2 = "{06FC7AB7-C90C-4297-9389-33CA01CF6D5E}"
IID_FILE = "{F2C19559-6BC1-4583-A757-90021BE9AFEC}"
IMARSHAL = bytes(GUID("{00000003-0000-0000-C000-000000000046}"))


class Com:
    """A pointer to someone else's COM object; methods are called by their place."""

    def __init__(self, ptr, own=False):
        self.p = ptr.value if isinstance(ptr, c_void_p) else ptr
        if not own:
            self.call(1)

    def call(self, slot, *args, types=()):
        table = ctypes.cast(self.p, POINTER(c_void_p))[0]
        fn = WINFUNCTYPE(c_long, c_void_p, *types)(ctypes.cast(table, POINTER(c_void_p))[slot])
        return fn(self.p, *args)

    def get(self, slot):
        out = c_void_p()
        hr = self.call(slot, byref(out), types=(c_void_p,))
        return Com(out, True) if hr >= 0 and out.value else None

    def text(self, slot):
        out = c_void_p()
        if self.call(slot, byref(out), types=(c_void_p,)) < 0 or not out.value:
            return ""
        s = ctypes.wstring_at(out.value)
        ole.CoTaskMemFree(out)
        return s

    def put(self, slot, value, kind=c_int):
        return self.call(slot, value, types=(kind,))

    def ask(self, iid):
        out = c_void_p()
        hr = self.call(0, byref(GUID(iid)), byref(out), types=(c_void_p, c_void_p))
        return Com(out, True) if hr >= 0 and out.value else None

    def __del__(self):
        try:
            if self.p:
                self.call(2)
        except Exception:
            pass


class Handler(ctypes.Structure):
    """One of our own COM objects: a single Invoke(a, b)."""
    _fields_ = [("table", c_void_p)]
    _keep = []

    def __init__(self, fn, first=c_void_p):
        super().__init__()
        Q = WINFUNCTYPE(c_long, c_void_p, c_void_p, POINTER(c_void_p))
        R = WINFUNCTYPE(c_ulong, c_void_p)
        I = WINFUNCTYPE(c_long, c_void_p, first, c_void_p)

        def query(this, iid, out):
            if ctypes.string_at(iid, 16) == IMARSHAL:
                out[0] = None
                return -2147467262  # E_NOINTERFACE
            out[0] = this
            return 0

        def invoke(this, a, b):
            try:
                fn(a, b)
            except Exception:
                sys.excepthook(*sys.exc_info())
            return 0
        self.fns = Q(query), R(lambda t: 1), R(lambda t: 1), I(invoke)
        self.vt = (c_void_p * 4)(*[ctypes.cast(f, c_void_p).value for f in self.fns])
        self.table = ctypes.addressof(self.vt)
        Handler._keep.append(self)


def runtime_folder():
    """Where Windows keeps the engine, or None if this PC doesn't have it."""
    for root, key in ((winreg.HKEY_LOCAL_MACHINE, "SOFTWARE\\WOW6432Node\\" + CLIENT_KEY),
                      (winreg.HKEY_LOCAL_MACHINE, "SOFTWARE\\" + CLIENT_KEY),
                      (winreg.HKEY_CURRENT_USER, "Software\\" + CLIENT_KEY)):
        try:
            with winreg.OpenKey(root, key) as k:
                p = winreg.QueryValueEx(k, "EBWebView")[0]
            if os.path.isfile(os.path.join(p, "EBWebView", "x64", "EmbeddedBrowserWebView.dll")):
                return p
        except OSError:
            pass
    return None


def colorref(c):
    return int(c[5:7], 16) << 16 | int(c[3:5], 16) << 8 | int(c[1:3], 16)


def dpi_aware():
    try:
        u32.SetProcessDpiAwarenessContext(c_void_p(-4))
    except Exception:
        ctypes.windll.shcore.SetProcessDpiAwareness(2)


class Window:
    HOST = "dropconvert.app"  # the page's made-up address: it never leaves the PC

    def __init__(self, folder, page, on_message, data_dir, title="", icon=None, bg="#ffffff",
                 dark=False, size=(1300, 860), least=(900, 640), at=None, on_close=None,
                 on_hook=None, shown=True, resizable=True, topmost=False, popup=False,
                 main=True, maximized=False):
        self.folder, self.page, self.on_message = folder, page, on_message
        self.data_dir, self.bg, self.dark, self.least = data_dir, bg, dark, least
        self.on_close, self.on_hook = on_close, on_hook
        self.todo, self.waiting = collections.deque(), []
        self.view = self.ctl = self.env = None
        self.ready, self.shown, self.resizable = False, shown, resizable
        self.scale, self.popup, self.main, self.maximized = 1.0, popup, main, maximized
        self.glass = sys.getwindowsversion().build >= 22000 and not popup
        ole.OleInitialize(None)
        inst = k32.GetModuleHandleW(None)
        self._proc = WNDPROC(self._message)  # kept, so it isn't garbage collected
        self.brush = self._new_brush()
        self.icons = [u32.LoadImageW(None, icon, 1, n, n, 0x10) if icon else None for n in (48, 16)]
        name = "DropConvertWindow%d" % id(self)
        wc = WNDCLASS(0, self._proc, 0, 0, inst, self.icons[0],
                      u32.LoadCursorW(None, c_void_p(32512)), self.brush, None, name)
        u32.RegisterClassW(byref(wc))
        # (popup: no frame, no taskbar button; it goes when it loses the focus)
        style = 0x80000000 if popup else 0x00CF0000 if resizable else 0x00CA0000
        self.hwnd = u32.CreateWindowExW((8 if topmost else 0) | (0x80 if popup else 0), name, title, style, -32000, -32000, 100,
                                        100, None, None, inst, None)
        for n, ic in enumerate(reversed(self.icons)):
            u32.SendMessageW(self.hwnd, 0x80, n, ic or 0)
        self.set_theme(bg, dark)
        dwm.DwmSetWindowAttribute(self.hwnd, 33, byref(c_int(2)), 4)  # rounded corners
        # New window space starts out black, before anyone can paint it. On Windows 11 the whole
        # window counts as title bar, so unpainted space shows the title bar's colour (ours,
        # see set_theme) and never black. Windows 10 can't colour it: there we paint quickly.
        m = (c_int * 4)(*((-1,) * 4 if self.glass else (0, 0, 1, 0)))
        dwm.DwmExtendFrameIntoClientArea(self.hwnd, byref(m))
        self.place(size, at)
        self._start_engine()

    # ------------------------------------------------------------ the window

    def place(self, size, at=None):
        """Put it on its screen: at = (x, y), or the middle of the main one."""
        if at:
            r = wintypes.RECT(at[0], at[1], at[0] + size[0], at[1] + size[1])
            mon = u32.MonitorFromRect(byref(r), 2)
        else:
            mon = u32.MonitorFromWindow(self.hwnd, 1)
        info = MONITORINFO(ctypes.sizeof(MONITORINFO))
        u32.GetMonitorInfoW(c_void_p(mon), byref(info))
        wk = info.work
        w, h = min(size[0], wk.right - wk.left), min(size[1], wk.bottom - wk.top)
        x, y = at or (wk.left + (wk.right - wk.left - w) // 2, wk.top + (wk.bottom - wk.top - h) // 2)
        x, y = max(wk.left - 8, min(x, wk.right - w + 8)), max(wk.top, min(y, wk.bottom - h + 8))
        for _ in (1, 2):  # (twice: the first may change its scale, and with it its size)
            u32.SetWindowPos(self.hwnd, None, x, y, w, h, 0x0034)

    before_full = None  # (while it fills the screen: its place and frame from before)

    def fill_screen(self, on):
        """The whole screen, over the taskbar and without a frame; or back to how it was."""
        if on == bool(self.before_full):
            return
        style = u32.GetWindowLongPtrW(self.hwnd, -16)
        if on:
            p = PLACEMENT(ctypes.sizeof(PLACEMENT))
            u32.GetWindowPlacement(self.hwnd, byref(p))
            info = MONITORINFO(ctypes.sizeof(MONITORINFO))
            u32.GetMonitorInfoW(u32.MonitorFromWindow(self.hwnd, 2), byref(info))
            m, self.before_full = info.full, (p, style)
            u32.SetWindowLongPtrW(self.hwnd, -16, style & ~0x01C40000)  # (caption, edges, maximized)
            u32.SetWindowPos(self.hwnd, None, m.left, m.top, m.right - m.left, m.bottom - m.top, 0x24)
        else:
            (p, was), self.before_full = self.before_full, None
            u32.SetWindowLongPtrW(self.hwnd, -16, was & ~0x01000000 | style & 0x10000000)
            r = p.rect
            u32.SetWindowPos(self.hwnd, None, r.left, r.top, r.right - r.left, r.bottom - r.top, 0x34)
            p.show = 3 if p.show == 3 else 1
            u32.SetWindowPlacement(self.hwnd, byref(p))

    def rect(self):
        """Its place when not maximized, and whether it is."""
        if self.before_full:
            p = self.before_full[0]
            r = p.rect
            return (r.left, r.top, r.right - r.left, r.bottom - r.top), p.show == 3
        p = PLACEMENT(ctypes.sizeof(PLACEMENT))
        u32.GetWindowPlacement(self.hwnd, byref(p))
        if not self.zoomed() and not u32.IsIconic(self.hwnd):
            r = wintypes.RECT()
            u32.GetWindowRect(self.hwnd, byref(r))
        else:
            r = p.rect
        return (r.left, r.top, r.right - r.left, r.bottom - r.top), bool(self.zoomed())

    def zoomed(self):
        return u32.IsZoomed(self.hwnd)

    def set_theme(self, bg, dark):
        self.bg, self.dark = bg, dark
        for attr, v in ((20, int(dark)), (34, colorref(bg)), (35, colorref(bg))):
            dwm.DwmSetWindowAttribute(self.hwnd, attr, byref(c_int(v)), 4)
        old, self.brush = self.brush, self._new_brush()
        u32.SetClassLongPtrW(self.hwnd, -10, self.brush)
        self._own_child()
        gdi.DeleteObject(old)
        self._page_colour()

    def _new_brush(self):
        return gdi.CreateSolidBrush(0 if self.glass else colorref(self.bg))

    def _page_colour(self):
        c2 = self.ctl and self.ctl.ask(IID_CONTROLLER2)
        if c2:
            n = colorref(self.bg)
            c2.put(27, 255 | (n & 255) << 8 | (n >> 8 & 255) << 16 | (n >> 16) << 24, c_uint)

    def show(self, how=None):
        self.shown = True
        big, self.maximized = self.maximized, False
        u32.ShowWindow(self.hwnd, how or (3 if big else 9 if u32.IsIconic(self.hwnd) else 5))
        u32.SetForegroundWindow(self.hwnd)
        if self.ctl:
            self.ctl.put(4, 1)
            self.ctl.put(12, 0)

    def hide(self):
        self.shown = False
        u32.ShowWindow(self.hwnd, 0)
        if self.ctl:
            self.ctl.put(4, 0)  # the engine rests while nobody looks

    def command(self, what):
        """The bar's own buttons and edges."""
        if what == "min":
            u32.ShowWindow(self.hwnd, 6)
        elif what == "max":
            u32.ShowWindow(self.hwnd, 9 if self.zoomed() else 3)
        elif what in ("full", "unfull"):
            self.fill_screen(what == "full")
        elif what == "close":
            u32.PostMessageW(self.hwnd, 0x10, 0, 0)
        elif what in ("drag", "top", "corner"):
            u32.ReleaseCapture()
            u32.PostMessageW(self.hwnd, 0xA1, {"drag": 2, "top": 12, "corner": 17}[what], 0)

    def destroy(self):
        if self.ctl:
            self.ctl.call(24)
        self.view = self.ctl = None
        u32.DestroyWindow(self.hwnd)

    def _message(self, h, msg, wp, lp):
        try:
            r = self._handle(h, msg, wp, lp)
        except Exception:
            sys.excepthook(*sys.exc_info())
            r = None
        return u32.DefWindowProcW(h, msg, wp, lp) if r is None else r

    def _handle(self, h, msg, wp, lp):
        if self.on_hook:
            r = self.on_hook(h, msg, wp, lp)
            if r is not None:
                return r
        if msg == 0x83 and wp and not self.popup:  # WM_NCCALCSIZE: no title bar, the usual edges
            if self.before_full:
                return 0  # (the page has all of it)
            r = ctypes.cast(lp, POINTER(wintypes.RECT))
            top = r[0].top
            u32.DefWindowProcW(h, msg, wp, lp)
            edge = r[0].bottom
            r[0].top = top
            if u32.IsZoomed(h):  # (a maximized window hangs over the screen by its edge)
                dpi = u32.GetDpiForWindow(h) or 96
                r[0].top = top + u32.GetSystemMetricsForDpi(33, dpi) + u32.GetSystemMetricsForDpi(92, dpi)
            r[0].bottom = edge
            return 0
        if msg == 0x46 and not self.popup:  # WM_WINDOWPOSCHANGING
            self._big_change(ctypes.cast(lp, POINTER(WINPOS))[0])
        elif msg in (0x231, 0x232):  # (being dragged by hand: that's smooth by itself)
            self.dragging = msg == 0x231
        elif msg == 0x113 and wp == 77:  # (the page never said it's done)
            self._uncover()
            return 0
        if msg == 0x05:  # WM_SIZE
            w0, h0, w, h2 = self._fill_new(lp & 0xFFFF, lp >> 16 & 0xFFFF)
            self._fit()
            if self.child and not self.glass and (w > w0 or h2 > h0):
                self._paint_new(self.child, w0, h0, w, h2)
            if wp in (0, 2) and self.ready:
                self.send({"ev": "zoomed", "on": wp == 2})
                if self.cover:
                    self.send({"ev": "settle", "w": round(w / self.scale), "h": round(h2 / self.scale)})
            return 0
        if msg == 0x03 and self.ctl:
            self.ctl.call(23)
        elif msg == 0x24:  # WM_GETMINMAXINFO
            m = ctypes.cast(lp, POINTER(MINMAX))
            m[0].mintrack.x, m[0].mintrack.y = [round(v * self.scale) for v in self.least]
            return 0
        elif msg == 0x02E0:  # WM_DPICHANGED
            r = ctypes.cast(lp, POINTER(wintypes.RECT))[0]
            self._rescale()
            u32.SetWindowPos(h, None, r.left, r.top, r.right - r.left, r.bottom - r.top, 0x14)
            return 0
        elif msg == 0x07 and self.ctl:
            self.ctl.put(12, 0)  # typing goes to the page
        elif msg == WM_APP_DO:
            while self.todo:
                self.todo.popleft()()
            return 0
        elif msg == 0x10:  # WM_CLOSE
            if self.on_close and not self.on_close():
                return 0
            self.destroy()
            return 0
        elif msg == 0x02:
            if self.main:
                u32.PostQuitMessage(0)
            return 0

    _had, child, hwnd = (0, 0), None, None
    cover, dragging = None, False

    def _big_change(self, p):
        """Full screen, back, or snapped to a side: hide the moment in which the window has its
        new size and the page still has its old one."""
        if self.cover or self.dragging or not self.ready or p.flags & 0x81 or p.x <= -30000 \
                or not u32.IsWindowVisible(self.hwnd) or u32.IsIconic(self.hwnd):
            return  # (0x01: no new size, 0x80: being hidden)
        r = wintypes.RECT()
        u32.GetWindowRect(self.hwnd, byref(r))
        if abs(p.w - (r.right - r.left)) + abs(p.h - (r.bottom - r.top)) < 160:
            return
        info = MONITORINFO(ctypes.sizeof(MONITORINFO))
        new = wintypes.RECT(p.x, p.y, p.x + p.w, p.y + p.h)
        u32.GetMonitorInfoW(u32.MonitorFromRect(byref(new), 2), byref(info))
        m = info.full
        box = (max(m.left, min(r.left, new.left)), max(m.top, min(r.top, new.top)),
               min(m.right, max(r.right, new.right)), min(m.bottom, max(r.bottom, new.bottom)))
        if box[2] <= box[0] or box[3] <= box[1]:
            return
        dwm.DwmSetWindowAttribute(self.hwnd, 3, byref(c_int(1)), 4)  # (without Windows' own zoom)
        self.cover = Cover(box)
        u32.SetTimer(self.hwnd, 77, 350, None)

    def _uncover(self):
        u32.KillTimer(self.hwnd, 77)
        cover, self.cover = self.cover, None
        if cover:
            cover.fade()
            dwm.DwmSetWindowAttribute(self.hwnd, 3, byref(c_int(0)), 4)

    def _fill_new(self, w, h):
        """Windows gives new window space as black: paint it at once, before the page gets there."""
        (w0, h0), self._had = self._had, (w, h)
        if self.hwnd and (w > w0 or h > h0) and not self.glass:
            self._paint_new(self.hwnd, w0, h0, w, h)
        return w0, h0, w, h

    def _paint_new(self, hwnd, w0, h0, w, h):
        dc = u32.GetDC(hwnd)
        for r in ((w0 - 4, 0, w, h), (0, h0 - 4, w, h)):
            if r[2] > r[0] and r[3] > r[1]:
                u32.FillRect(dc, byref(wintypes.RECT(*r)), self.brush)
        gdi.GdiFlush()
        u32.ReleaseDC(hwnd, dc)

    def _own_child(self):
        """The engine's outer window is made by us, and clears itself to black: give it the
        theme's colour as well."""
        self.child = u32.FindWindowExW(self.hwnd, None, "Chrome_WidgetWin_0", None)
        if self.child:
            u32.SetClassLongPtrW(self.child, -10, self.brush)

    def _fit(self):
        if self.ctl:
            r = wintypes.RECT()
            u32.GetClientRect(self.hwnd, byref(r))
            self.ctl.call(6, r, types=(wintypes.RECT,))
            if u32.IsWindowVisible(self.hwnd) and not self.popup:
                ctypes.windll.dwmapi.DwmFlush()  # (wait for the screen, or the page trails the window's edge: `lag_test`)

    # ------------------------------------------------------------ the page

    def _start_engine(self):
        folder = runtime_folder()
        if not folder:  # (Windows 11 always has it, Windows 10 nearly always)
            u32.MessageBoxW(None, "DropConvert needs Microsoft Edge WebView2, a free part of Windows that this "
                            "PC doesn't have.\n\nSearch for \"WebView2 Runtime\" on microsoft.com, install it, "
                            "then open DropConvert again.", "DropConvert", 0x40)
            os._exit(1)
        lib = k32.LoadLibraryW(os.path.join(folder, "EBWebView", "x64", "EmbeddedBrowserWebView.dll"))
        fn = k32.GetProcAddress(lib, b"CreateWebViewEnvironmentWithOptionsInternal")
        make = WINFUNCTYPE(c_long, ctypes.c_bool, c_int, wintypes.LPCWSTR, c_void_p, c_void_p)(fn)
        os.makedirs(self.data_dir, exist_ok=True)
        # smooth grey letters, by design: no coloured edges
        extra, name = "--disable-lcd-text", "WEBVIEW2_ADDITIONAL_BROWSER_ARGUMENTS"
        if extra not in os.environ.get(name, ""):
            os.environ[name] = (os.environ.get(name, "") + " " + extra).strip()
        hr = make(True, 0, self.data_dir, None, byref(Handler(self._got_env, c_long)))
        if hr < 0:
            raise OSError("the page engine didn't start (%#x)" % (hr & 0xFFFFFFFF))

    _tries = 0

    def _again(self, hr):
        """Its folder is in use or damaged: start once more with a folder of its own."""
        self._tries += 1
        if self._tries > 2:
            u32.MessageBoxW(None, "DropConvert couldn't start its window (%#x).\n\nRestart the PC and try "
                            "again." % (hr & 0xFFFFFFFF), "DropConvert", 0x10)
            os._exit(1)
        self.data_dir = "%s-%d" % (self.data_dir, os.getpid() if self._tries == 2 else 2)
        self._start_engine()

    def _got_env(self, hr, env):
        if hr < 0 or not env:
            return self._again(hr)
        self.env = Com(env)
        self.env.call(3, self.hwnd, byref(Handler(self._got_ctl, c_long)),
                      types=(wintypes.HWND, c_void_p))

    def _got_ctl(self, hr, ctl):
        if hr < 0 or not ctl:
            return self._again(hr)
        self.ctl = Com(ctl)
        self.view = self.ctl.get(25)
        st = self.view.get(3)
        dev = bool(os.environ.get("DROPCONVERT_DEV"))
        for slot, on in ((8, 0), (10, 0), (12, dev), (14, 0), (16, 0), (18, 0)):
            st.put(slot, int(on))
        s9 = st.ask(IID_SETTINGS9)
        self.regions = bool(s9 and s9.put(38, 1) >= 0)  # the page says which part drags
        if s9:
            for slot in (24, 26, 28, 30, 32, 36):  # browser keys, saved passwords, pinch, swipes
                s9.put(slot, 0)
        self._page_colour()
        self._own_child()
        c3 = self.ctl.ask(IID_CONTROLLER3)
        if c3:
            c3.put(31, 0)  # we say how big things are (see _rescale)
        self._rescale()
        token = ctypes.c_longlong()
        self.view.call(34, byref(Handler(self._got_message)), byref(token), types=(c_void_p, c_void_p))
        self.view.call(44, byref(Handler(lambda s, a: Com(a).put(6, 1))), byref(token),
                       types=(c_void_p, c_void_p))  # (never opens another window)
        home = "https://%s/" % self.HOST  # (nor goes anywhere else, whatever is dropped on it)
        self.view.call(7, byref(Handler(lambda s, a: Com(a).text(3).startswith(home) or Com(a).put(8, 1))),
                       byref(token), types=(c_void_p, c_void_p))
        self.view.ask(IID_WEBVIEW3).call(71, self.HOST, self.folder, 1,
                                         types=(wintypes.LPCWSTR, wintypes.LPCWSTR, c_int))
        self._fit()
        self.view.call(5, "https://%s/%s" % (self.HOST, self.page), types=(wintypes.LPCWSTR,))

    def _rescale(self):
        """1 page pixel = 1 screen pixel up to 125%, as the app was drawn; bigger above."""
        dpi = (u32.GetDpiForWindow(self.hwnd) or 96) / 96
        self.scale = max(1.0, dpi / 1.25)
        c3 = self.ctl and self.ctl.ask(IID_CONTROLLER3)
        if c3:
            c3.put(29, self.scale, ctypes.c_double)

    def _got_message(self, sender, args):
        a = Com(args)
        msg = json.loads(a.text(5) or "null")
        if msg is None:
            return
        if msg.get("files"):  # dropped files: the page may not know where they are; we may
            a2 = a.ask(IID_MESSAGE2)
            objs = a2 and a2.get(6)
            paths, n = [], c_uint()
            if objs:
                objs.call(3, byref(n), types=(c_void_p,))
                for i in range(n.value):
                    out = c_void_p()
                    objs.call(4, i, byref(out), types=(c_uint, c_void_p))
                    f = out.value and Com(out, True).ask(IID_FILE)
                    if f:
                        paths.append(f.text(3))
            msg["paths"] = [p for p in paths if p]
        if msg.get("settled"):
            return self._uncover()
        if msg.get("win"):
            return self.command(msg["win"])
        if msg.get("hello"):
            self.ready = True
            for m in self.waiting:
                self._post(m)
            self.waiting = []
            if self.shown:
                self.show()
        self.on_message(msg)

    def _post(self, text):
        if self.view:
            self.view.call(32, text, types=(wintypes.LPCWSTR,))

    def send(self, obj):
        text = json.dumps(obj)
        self.do(lambda: self._post(text) if self.ready else self.waiting.append(text))

    def do(self, fn):
        self.todo.append(fn)
        u32.PostMessageW(self.hwnd, WM_APP_DO, 0, 0)

    def run(self):
        m = wintypes.MSG()
        while u32.GetMessageW(byref(m), None, 0, 0) > 0:
            u32.TranslateMessage(byref(m))
            u32.DispatchMessageW(byref(m))
