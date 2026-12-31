"""The built setup exe, in a pretend %LOCALAPPDATA%: it unpacks the app, the app opens from
there at once, a second update over a running one waits, and nothing half-copied is left."""
from look import *
def keep_listed():
    """An update writes its version in Windows' own list of apps, a pretend one too: afterwards it says again what it said."""
    import atexit, winreg
    K = r"Software\Microsoft\Windows\CurrentVersion\Uninstall\dropconvert"; was = []
    try:
        with winreg.OpenKey(winreg.HKEY_CURRENT_USER, K) as k: was = [(n,) + winreg.QueryValueEx(k, n) for n in ("DisplayVersion", "EstimatedSize")]
    except OSError: return
    def back():
        with winreg.OpenKey(winreg.HKEY_CURRENT_USER, K, 0, winreg.KEY_SET_VALUE) as k: [winreg.SetValueEx(k, n, 0, t, v) for n, v, t in was]
    atexit.register(back)
keep_listed()
T = os.path.join(OUT, "setup é real"); shutil.rmtree(T, ignore_errors=True); L = os.path.join(T, "Local"); os.makedirs(L)
setup = shutil.copy(os.path.join(os.environ.get("DC_BUILD") or os.path.join(NEXT, "out"), "dist", "dropconvert-setup.exe"), T); A = os.path.join(L, "Programs", "dropconvert"); exe = os.path.join(A, "dropconvert.exe")
S1 = os.path.join(T, "s.json"); x, y, _, _ = left_screen(); json.dump({"tray": False, "check_updates": False, "theme": "light"}, open(S1, "w"))
env = dict(os.environ, LOCALAPPDATA=L, PDFCONVERT_SETTINGS=S1, PDFCONVERT_AT="%d,%d" % (x + 20, y + 20))
def pids(): return [int(l.split('","')[1]) for l in subprocess.check_output('tasklist /fo csv /nh /fi "imagename eq dropconvert.exe"', shell=True, text=True, errors="replace").splitlines() if l.startswith('"dropconvert')]
fails = 0
def ok(n, c, note=""):
    global fails; fails += not c; print(("ok    " if c else "FAIL  ") + n, "" if c else note, flush=True)
mine = set(pids()); t = time.time(); p = subprocess.Popen([setup, "--update"], env=env); p.wait(40)
ok("unpacked in %.1f s" % (time.time() - t), os.path.isfile(exe) and os.path.isdir(os.path.join(A, "_internal")), os.listdir(A) if os.path.isdir(A) else "nothing")
ok("nothing left over", sorted(os.listdir(A)) == ["_internal", "dropconvert.exe"], os.listdir(A)); time.sleep(2.5); new = set(pids()) - mine; ok("and opened the app", len(new) >= 1, new)
size = sum(os.path.getsize(os.path.join(d, f)) for d, _, fs in os.walk(A) for f in fs); print("      %.0f MB on disk" % (size / 1e6))
q = subprocess.Popen([setup, "--update"], env=env); time.sleep(6); ok("waits while the app is open, which keeps working", q.poll() is None and os.path.isfile(exe) and os.path.isdir(os.path.join(A, "_internal")), q.poll())
for k in new: subprocess.call("taskkill /pid %d /f >nul 2>&1" % k, shell=True)
t = time.time(); q.wait(30); ok("then finishes, %.1f s after it closed" % (time.time() - t), sorted(os.listdir(A)) == ["_internal", "dropconvert.exe"], os.listdir(A)); time.sleep(2)
for k in set(pids()) - mine: subprocess.call("taskkill /pid %d /f >nul 2>&1" % k, shell=True)
time.sleep(1); os.environ["LOCALAPPDATA"] = L
with Drive(name="inst", cmd=[exe]) as d:
    print("      installed copy, click to usable %.2f s" % (time.perf_counter() - d.t0 - .35)); d.drop([D + "Garden planner.pdf"]); d.js("await call('folder',%s);UI.links[1].click();await call('export');return 1" % json.dumps(T)); ok("converts", d.wait("S.status.kind=='ok'", 20), d.js("S.status")); d.js("UI.links[2].click();await call('export');return 1"); ok("to Word", d.wait("S.status.kind=='ok'", 20), d.js("S.status")); d.shot("built")
print("fails", fails)
