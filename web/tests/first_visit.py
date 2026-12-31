"""First visits, over and over with nothing saved yet: does every file arrive? (first_visit.py [seconds] [lose])
With "lose", the server drops one file each time, as a bad connection might: the page has to recover by itself."""
from drive import *
import drive
LOSE, LOST, slow = set(), [], []
class Bad(drive.H):
    def do_GET(self):
        k = self.path.strip("/").split("?")[0]
        if k in LOSE: LOSE.discard(k); LOST.append(k); self.close_connection = True; self.connection.close(); return
        super().do_GET()
drive.H = Bad
s = serve(); u = "http://127.0.0.1:%d/" % s.server_port; n = 0; bad = []; end = time.time() + float((sys.argv[1:] or [40])[0])
with Phone() as p:
    while time.time() < end:
        t0 = time.time()
        p.go("about:blank"); p.cmd("Storage.clearDataForOrigin", origin=u[:-1], storageTypes="all"); p.cmd("Network.clearBrowserCache"); "lose" in sys.argv and LOSE.add(["words.js", "app.js", "video.js", "crisp.js", "icons.js", "app.css"][n % 6])
        p.go(u); n += 1; "lose" in sys.argv and time.sleep(1)
        p.js("return typeof show!='undefined'&&!!document.querySelector('.tools')&&getComputedStyle(document.querySelector('.tools')).borderRadius=='18px'") or bad.append(n); took = time.time() - t0; took > 5 and slow.append((n, round(took, 1), LOST[-1:], p.js("return JSON.stringify(performance.getEntriesByType('resource').map(e=>[e.name.split('/').pop(),e.startTime|0,e.responseEnd|0]))")))
print("%d first visits, %d broken, %d files lost on purpose" % (n, len(bad), len(LOST)))
print("slow:", slow)
