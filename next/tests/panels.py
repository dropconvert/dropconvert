"""Every panel, menu and the viewer, pictured and checked."""
from look import *
def quick(d):
    d.click("text=Quick Convert"); d.look("q1")
    d.drop([D + "Garden planner.pdf"]); d.look("q2"); d.click("#quick .qrow .chip:nth-child(2)"); d.look("q3")
def many(d):
    d.add([D + "Garden planner.pdf", D + "Sunset hills.jpg"])
    d.click(".cog"); d.look("p_set"); d.key("Escape")
    d.click(".help"); d.look("p_help"); d.key("Escape")
    d.click(".brand"); d.look("p_brand"); d.key("Escape")
    d.click("#opts .head .chip"); d.look("p_prof"); d.type("Photos for print"); d.click("text=Save"); d.look("p_prof2"); d.key("Escape")
    d.js("UI.links[1].click(); return 1"); d.settle(200); d.click("text=More" if d.js("!tight") else "#opts .pick"); d.look("p_more"); d.key("Escape")
    d.click(".file:nth-child(2)"); d.settle(300); d.click("text=Crop"); d.settle(300); d.look("p_crop"); d.key("Escape")
def viewer(d):
    d.js("UI.links[9].click(); return 1"); d.settle(300); d.look("v_none")
    d.drop([D + "Garden planner.pdf"]); d.settle(700); d.look("v_open")
    d.click("text=Text"); d.look("v_text"); d.click("text=Draw"); d.look("v_draw"); d.click("text=Highlight"); d.look("v_mark"); d.click("text=Sign"); d.look("v_sign"); d.key("Escape")
    d.click("text=Numbers"); d.look("v_num"); d.key("Escape"); d.click("text=Password"); d.look("v_pw"); d.key("Escape"); d.click("#vtools .go"); d.look("v_exp"); d.key("Escape"); d.click("text=Print"); d.settle(500); d.look("v_print"); d.key("Escape")
if __name__ == "__main__":
    w, size = sys.argv[1], (1100, 740) if "small" in sys.argv else (1500, 940)
    with Look(size=size, name="p_" + w + str(size[0]), settings={"theme": "dark"} if "dark" in sys.argv else {}) as d:
        globals()[w](d)
        print(w, "problems", d.fails)
