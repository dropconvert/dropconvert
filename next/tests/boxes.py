"""Every kind of message box, pictured, and the same in German."""
from look import *
for L in ("en", "de"):
    with Look(name="box" + L, settings={"language": L}) as d:
        n = []
        for k, a in enumerate(('"Add at least two PDFs","Merging needs two or more."', '"Save your changes?","To Garden planner.pdf. If you don\'t, your edits are lost.","ask",[["Don\'t save","no","link"],["Cancel",null,""],["Save","yes","primary"]]', '"Open this link?","It opens in your browser.","ask",[["Cancel",null,""],["Open link",true,"primary"]],"https://example.com/a/long/address"', '"Done. 0 succeeded, 2 failed.","empty.pdf: the file is empty\\njunk.pdf: it may be damaged","error"')):
            d.js("ask(%s);return 1" % a); d.look("box%s%d" % (L, k)); n.append("box%s%d" % (L, k)); d.key("Escape")
        d.js("UI.links[9].click();return 1"); d.drop([D + "Garden planner.pdf"]); d.settle(300); d.js("passwordPop();return 1"); d.look("box%s4" % L); n.append("box%s4" % L); d.key("Escape"); d.js("cropMenu;S;return 1"); d.click(".cog"); d.look("box%s5" % L); d.key("Escape")
        d.js("hears.password[0]({title:'locked.pdf is locked',text:'Type its **password** to open it',id:1});return 1"); d.look("box%s5" % L); n.append("box%s5" % L)
        from PIL import Image
        S = Image.new("RGB", (1620, 700), "#888")
        for i, x in enumerate(n): S.paste(Image.open(os.path.join(OUT, x + ".png")).convert("RGB").crop((470, 300, 1005, 645)), (i % 3 * 540, i // 3 * 350))
        S.save(os.path.join(OUT, "boxes_%s.png" % L)); print(L, "problems", d.fails)
