"""How well scans are read, straight from the converting code: python scan_base.py"""
import sys, time, tempfile; from scan_make import *; sys.path.insert(0, ROOT); import dropconvert as c
if __name__ == "__main__":
    ims, bad = [], 0
    for k in KINDS: d = fitz.open(make(k)); ims.append(c.scan_picture(d[0])[0])
    t = time.time(); got = c.read_pictures(ims, tempfile.mkdtemp(dir=T)); print("read %d in %.1f s" % (len(ims), time.time() - t))
    for k, (w, turn, tilt) in zip(KINDS, got): n = score(truth(k), [x[0] for x in w]); bad += n < 90; print("%-10s %3d%%  turn %d tilt %.1f  %s" % (k, n, turn, tilt, " ".join(x[0] for x in w)[:60]))
    for k in KINDS:
        src = os.path.join(T, k + ".pdf"); f, r, miss = c.typed_copy(src, tempfile.mkdtemp(dir=T)); txt = fitz.open(f)[0].get_text(); n = score(truth(k), txt.split()); bad += n < 90; print("typed %-10s %3d%% read %d, missed %d" % (k, n, r, miss), repr(txt[:60]))
    print("scan fails", bad)
