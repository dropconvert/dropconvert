"""Remove the sound: every kind of video, from a few kinds of video, comes out silent, whole and as long as it was. mute_test.py"""
import os, shutil, subprocess, sys, tempfile
R = os.path.dirname(os.path.dirname(os.path.abspath(__file__))); sys.path.insert(0, R); T = tempfile.mkdtemp(prefix="dc-mute-", dir=os.path.join(R, "work", "tmp")); os.environ["PDFCONVERT_SETTINGS"] = os.path.join(T, "s.json")
import dropconvert as dc
FF = dc.ffmpeg_path(); fails = 0; f = lambda n: os.path.join(T, n)
def ok(n, c, note=""):
    global fails; fails += not c; print(("ok    " if c else "FAIL  ") + n + ("" if c else "   " + str(note)[:300]), flush=True)
clip = os.path.join(R, "tests", "samples", "clip.avi"); r = subprocess.run([FF, "-hide_banner", "-y", "-i", clip, "-c:v", "h264_mf", "-pix_fmt", "nv12", "-c:a", "aac", f("in.mp4")], capture_output=True); assert not r.returncode, r.stderr[-300:]
for src in (f("in.mp4"), clip):
    was = dc.media_facts(src); ok(os.path.basename(src) + " has sound", bool(was["a"]), was)
    for k in ("mp4", "mkv", "webm", "wmv"):
        out = f("out_" + os.path.splitext(src)[1][1:] + "." + k); dc.convert_media(src, out, k, True); d = dc.media_facts(out); ok("%s to %s: silent, with its picture" % (os.path.basename(src), k), d["v"] and not d["a"] and (d["w"], d["h"]) == (was["w"], was["h"]), d)
out = f("w.mp4"); dc.windows_media(f("in.mp4"), out, "mp4", True); d = dc.media_facts(out); ok("Windows' own converter: silent too", d["v"] and not d["a"], d)
out = f("loud.mp4"); dc.convert_media(f("in.mp4"), out, "mp4"); ok("off: the sound stays", bool(dc.media_facts(out)["a"])); out = f("s.mp3"); dc.convert_media(f("in.mp4"), out, "mp3", True); ok("a sound file isn't silenced", bool(dc.media_facts(out)["a"]))
shutil.rmtree(T, ignore_errors=True); print("mute fails", fails)
