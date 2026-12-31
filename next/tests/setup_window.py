"""The built setup exe's own window, in a pretend %LOCALAPPDATA% and with nothing pressed: it opens (a crash shows
"Unhandled exception" instead), and so does the one that takes the app off. python setup_window.py   (DC_BUILD=FOLDER for a trial build)"""
from look import *
B = os.environ.get("DC_BUILD") or os.path.join(NEXT, "out"); T = os.path.join(OUT, "setup window"); shutil.rmtree(T, ignore_errors=True); os.makedirs(T); fails = 0
u = ctypes.windll.user32


def windows(pids):
    got = []; P = ctypes.WINFUNCTYPE(ctypes.c_int, wintypes.HWND, wintypes.LPARAM)
    def one(h, _):
        q = wintypes.DWORD(); u.GetWindowThreadProcessId(h, ctypes.byref(q)); n = ctypes.create_unicode_buffer(200); u.GetWindowTextW(h, n, 200)
        if q.value in pids and u.IsWindowVisible(h) and n.value: got.append((n.value, h))
        return 1
    u.EnumWindows(P(one), 0); return got


def family(pid):
    o = subprocess.run(["powershell", "-NoProfile", "-Command", "(Get-CimInstance Win32_Process -Filter 'ParentProcessId=%d').ProcessId" % pid], capture_output=True, text=True, creationflags=0x08000000).stdout.split()
    return {pid} | set(map(int, o))


for what, exe, args, title in (("setup", os.path.join(B, "dist", "dropconvert-setup.exe"), [], "Install DropConvert"), ("remove", os.path.join(B, "app", "dropconvert", "dropconvert.exe"), ["--uninstall"], "Remove DropConvert?"), ("one-file setup name", shutil.copy(os.path.join(B, "dist", "dropconvert-setup.exe"), os.path.join(T, "dropconvert-setup (1).exe")), [], "Install DropConvert")):
    p = subprocess.Popen([os.path.normpath(exe)] + args, env=dict(os.environ, LOCALAPPDATA=T, PDFCONVERT_SETTINGS=os.path.join(T, "s.json"))); w = []
    for _ in range(60):
        time.sleep(.5); w = windows(family(p.pid))
        if w: break
    time.sleep(.6); good = [t for t, _ in w] == [title]; fails += not good; print("ok   " if good else "FAIL ", what, [t for t, _ in w])
    subprocess.call("taskkill /t /f /pid %d >nul 2>&1" % p.pid, shell=True)
print("setup window fails", fails); sys.exit(bool(fails))
