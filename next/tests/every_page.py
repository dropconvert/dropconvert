"""Every page, panel, menu and box in one go, checked for anything cut off or out of line, as contact
sheets to look over. python every_page.py light|dark|black [big]"""
from look import *
part = sys.argv[1]; big = "big" in sys.argv; n = []; T = os.path.join(OUT, "My documents " + part + str(big)); shutil.rmtree(T, ignore_errors=True); os.makedirs(T)
P = [shutil.copy(D + x, T) for x in ("Garden planner.pdf", "Sunset hills.jpg", "Lake morning.jpg")]; V = shutil.copy(ROOT + "/tests/samples/clip.avi", os.path.join(T, "Holiday.avi")); import zipfile; Z = os.path.join(T, "Photos.zip"); z = zipfile.ZipFile(Z, "w"); [z.write(p, os.path.basename(p)) for p in P]; z.close()
with Look(name="ep" + part + str(big), size=(1640, 980) if big else (1190, 860), settings={"theme": "light" if part == "light" else "dark", "dark_style": "black" if part == "black" else "slate", "recent": [{"path": p, "at": time.time() - 4000 * i} for i, p in enumerate(P)], "favorites": [T]}) as d:
    def lk(x): d.mouse("mouseMoved", 130, d.js("innerHeight") - 170); d.settle(120); d.look("ep_" + x); shutil.copy(os.path.join(OUT, "ep_" + x + ".png"), os.path.join(OUT, "ep%s%s_%s.png" % (part, big, x))); n.append("ep%s%s_%s" % (part, big, x))
    lk("start"); use = [P, P[:1], P[:1], P[:1], P[:1] * 1, P[:1], P[1:], [Z], [V]]
    for i, fs in enumerate(use):
        d.js("await call('clear');UI.links[%d].click();return 1" % i); d.settle(100); d.add(fs); d.settle(500 if i == 7 else 250); lk("tool%d" % i)
    d.js("await call('opt','media_fmt','GIF');return 1"); d.settle(150); lk("gif"); d.js("await call('clear');UI.links[1].click();return 1"); d.add(P[:1]); d.js("await call('export');return 1"); d.wait("S.status.kind=='ok'", 20); d.settle(200); lk("saved")
    d.click(".brand"); d.settle(200); lk("brand"); d.key("Escape"); d.click(".help"); d.settle(200); lk("help"); d.key("Escape"); d.click("#opts .head .chip"); d.settle(150); lk("profiles"); d.key("Escape"); d.click(".cog"); d.settle(200); lk("settings"); d.key("Escape")
    d.js("await call('clear');UI.links[0].click();return 1"); d.add(P[1:2]); d.js("cropPanel();return 1"); d.settle(500); lk("crop"); d.key("Escape"); d.js("openRecent(%s);return 1" % json.dumps(P[1])); d.settle(500); lk("card"); d.key("Escape")
    d.js("await call('clear');UI.links[4].click();return 1"); d.add(P[:1]); d.js("await call('export');return 1"); d.settle(400); lk("box"); d.key("Escape")
    d.click(".quickbtn"); d.settle(200); lk("quick"); d.drop([P[1]]); d.wait("S.quick&&S.quick.file", 5); d.settle(200); d.click("text=PNG"); d.settle(150); lk("quickfile"); d.js("await call('quick_close',false);UI.links[9].click();return 1"); d.settle(300); lk("viewempty")
    d.drop([P[0]]); d.wait("pane()&&pane().sheets.size", 6); d.settle(700); lk("view"); d.js("setTool('draw');return 1"); d.settle(150); lk("draw"); d.js("setTool('');signPanel(()=>1);return 1"); d.settle(250); lk("sign"); d.key("Escape"); d.js("printPanel();return 1"); d.settle(600); lk("print"); d.key("Escape"); d.js("passwordPop();return 1"); d.settle(150); lk("password"); d.key("Escape"); d.js("numbersPop();return 1"); d.settle(150); lk("numbers"); d.key("Escape")
    print(part, "big" if big else "small", len(n), "pages, problems", d.fails, d.errors[:2])
sheet(n[:15], "every_%s%s_1" % (part, "b" if big else ""), 5, 620); sheet(n[15:], "every_%s%s_2" % (part, "b" if big else ""), 5, 620)
