"""Updates: on for a new install, and "Check now" in Settings, against a pretend GitHub on this PC."""
from look import *
import http.server, threading
ver, hits = ["0.1.0"], []
class H(http.server.BaseHTTPRequestHandler):
    def log_message(self, *a): pass
    def do_GET(self):
        hits.append(self.path); time.sleep(.4)
        if not ver[0]: self.send_response(404); self.end_headers(); return
        b = json.dumps({"tag_name": "v" + ver[0], "body": "- Something new", "published_at": "2027-01-01T00:00:00Z", "assets": []}).encode(); self.send_response(200); self.send_header("Content-Length", str(len(b))); self.end_headers(); self.wfile.write(b)
srv = http.server.ThreadingHTTPServer(("127.0.0.1", 0), H); threading.Thread(target=srv.serve_forever, daemon=True).start(); os.environ["PDFCONVERT_UPDATE_TEST"] = "http://127.0.0.1:%d" % srv.server_address[1]
say = "$('.modal .set').lastElementChild.querySelector('.hint').textContent"; fails = 0
with Look(name="chk") as d:  # (the shared test settings switch the daily check off)
    v = d.js("S.set.check_updates"); d.settle(3500); n = len(hits); d.ok("switched off: never asks by itself", v is False and n == 0, (v, n))
    d.click(".cog"); d.settle(300); d.look("chk_before"); d.click("text=Check now"); d.settle(120); d.ok("says it's checking", d.js(say) == "Checking…", d.js(say)); d.ok("then that it's the newest", d.wait(say + "=='You have the newest version.'", 5), d.js(say)); d.look("chk_newest")
    ver[0] = ""; d.click("text=Check now"); d.ok("GitHub not answering: says so", d.wait(say + ".startsWith(\"Couldn't reach\")", 5), d.js(say))
    ver[0] = "9.9.9"; d.click("text=Check now"); d.ok("a newer one opens its panel", d.wait("modals.length==0&&$('.pop')&&$('.pop').innerText.includes('9.9.9')", 5)); d.settle(300); d.look("chk_found")
    d.click("text=Later"); d.settle(300); d.ok("Later hides it", d.js("UI.upd.hidden")); d.click(".cog"); d.settle(300); d.click("text=Check now"); d.ok("asking again brings it back", d.wait("modals.length==0&&!UI.upd.hidden", 5)); d.key("Escape")
    n = len(hits); d.js("call('set','check_updates',true);return 1"); d.settle(900); d.js("call('set','check_updates',false);return 1"); d.settle(400); d.ok("switching it off hides the chip", d.js("UI.upd.hidden")); fails += d.fails
f = os.path.join(OUT, "chk_new_settings.json"); os.path.exists(f) and os.remove(f)
sys.path.insert(0, ROOT); os.environ["PDFCONVERT_SETTINGS"] = f; import dropconvert as c
on = c.load_settings().get("check_updates", True) is not False; print("ok   " if on else "FAIL ", "a new install has updates on"); fails += not on
print("check fails", fails)
