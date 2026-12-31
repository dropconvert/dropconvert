"""A whole update, start to finish: the installed app (in a pretend %LOCALAPPDATA%) finds a newer
version on a pretend GitHub on this PC, shows the chip, downloads the setup, closes, is replaced and
opens again. Needs a build."""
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
import http.server, threading, hashlib
T = os.path.join(OUT, "update é real"); shutil.rmtree(T, ignore_errors=True); L = os.path.join(T, "Local"); os.makedirs(L); A = os.path.join(L, "Programs", "dropconvert"); exe = os.path.join(A, "dropconvert.exe")
SETUP = os.path.join(os.environ.get("DC_BUILD") or os.path.join(NEXT, "out"), "dist", "dropconvert-setup.exe"); OLD = os.environ.get("DC_OLD") or os.path.join(NEXT, "out", "app", "dropconvert"); shutil.copytree(OLD, A)  # (DC_OLD: the version people have now)
mark = os.path.join(A, "_internal", "from-the-old-version.txt"); open(mark, "w").write("old"); [(os.makedirs(os.path.join(A, "_internal", "old parts", str(i))), open(os.path.join(A, "_internal", "old parts", str(i), "x.dll"), "w").write("old")) for i in range(60)]; seen = []  # (as if a lot had been taken out since)
class H(http.server.BaseHTTPRequestHandler):
    def log_message(self, *a): pass
    def do_GET(self):
        seen.append((self.path, self.headers.get("User-Agent")))
        if self.path.endswith("/releases/latest"):
            b = json.dumps({"tag_name": "v9.9.9", "name": "Test", "body": "- Something new\n- Something fixed", "published_at": "2027-01-01T00:00:00Z", "assets": [{"name": "dropconvert-setup.exe", "browser_download_url": "http://127.0.0.1:%d/get/dropconvert-setup.exe" % port, "size": os.path.getsize(SETUP)}]}).encode()
            self.send_response(200); self.send_header("Content-Length", str(len(b))); self.end_headers(); self.wfile.write(b)
        else:
            self.send_response(200); self.send_header("Content-Length", str(os.path.getsize(SETUP))); self.end_headers()
            with open(SETUP, "rb") as f: shutil.copyfileobj(f, self.wfile)
srv = http.server.ThreadingHTTPServer(("127.0.0.1", 0), H); port = srv.server_address[1]; threading.Thread(target=srv.serve_forever, daemon=True).start()
def pids(): return {int(l.split('","')[1]) for l in subprocess.check_output('tasklist /fo csv /nh /fi "imagename eq dropconvert.exe"', shell=True, text=True, errors="replace").splitlines() if l.startswith('"dropconvert')}
mine = pids(); os.environ.update(LOCALAPPDATA=L, PDFCONVERT_UPDATE_TEST="http://127.0.0.1:%d" % port)
d = Drive(name="upd", cmd=[exe], settings={"check_updates": True, "tray": False, "color": "Cream", "fav_brands": ["png"]}); d.__enter__(); SG = os.path.join(os.path.dirname(d.settings), "signatures"); had = os.path.isdir(SG); os.makedirs(SG, exist_ok=True); sig = os.path.join(SG, "update-test.png"); open(sig, "wb").write(b"kept")
d.ok("the newer version is found", d.wait("S.update&&S.update.version=='9.9.9'", 12), d.js("S.update")); d.ok("the chip shows", d.js("!UI.upd.hidden")); d.click(".upd"); d.settle(300); d.ok("says what's new", "Something new" in d.js("$('.pop').innerText")); d.shot("upd_panel"); first = pids() - mine; t = time.time()
try: d.click("text=Update now")
except (EOFError, OSError): pass
for _ in range(300):
    time.sleep(.2); now = pids() - mine
    if now and not now & first and not os.path.exists(mark): break
d.ok("closed, replaced and opened again in %.1f s" % (time.time() - t), now and not now & first and not os.path.exists(mark), (first, now, os.path.exists(mark))); d.ok("nothing left over", sorted(os.listdir(A)) == ["_internal", "dropconvert.exe"], os.listdir(A)); time.sleep(2); d.ok("and it's running", bool(pids() - mine))
app = os.path.join(NEXT, "out", "app", "dropconvert", "dropconvert.exe"); d.ok("it is the new build", open(exe, "rb").read() == open(app, "rb").read()); st = json.load(open(d.settings, encoding="utf-8")); d.ok("settings are as they were", st.get("color") == "Cream" and st.get("fav_brands") == ["png"], st); d.ok("signatures too", open(sig, "rb").read() == b"kept"); os.remove(sig); had or os.rmdir(SG)
d.ok("told GitHub nothing about the user", all(u in ("dropconvert-update-check", "dropconvert-update") and "?" not in p for p, u in seen), seen); print("     asked:", seen)
for k in pids() - mine: subprocess.call("taskkill /pid %d /f >nul 2>&1" % k, shell=True)
print("update fails", d.fails)
