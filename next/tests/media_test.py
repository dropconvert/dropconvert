"""Video & audio on the new page: every kind made from a real clip and a real sound, a sound that
can't be a video, a broken file, and Quick Convert. Uses tests/samples."""
from look import *
O = os.path.join(OUT, "media"); shutil.rmtree(O, ignore_errors=True); os.makedirs(O); X = os.path.join(ROOT, "tests", "samples") + os.sep
V, A, B = shutil.copy(X + "clip.avi", os.path.join(O, "My clip.avi")), shutil.copy(X + "voice.mp3", os.path.join(O, "Voice é.mp3")), os.path.join(O, "broken.mp4"); open(B, "wb").write(b"not a video" * 99)
HEAD = {"MP4": (4, b"ftyp"), "M4A": (4, b"ftyp"), "WMV": (0, b"\x30\x26\xb2\x75"), "WMA": (0, b"\x30\x26\xb2\x75"), "WAV": (0, b"RIFF"), "FLAC": (0, b"fLaC"), "MP3": (0, b""), "MKV": (0, b"\x1a\x45\xdf\xa3"), "WEBM": (0, b"\x1a\x45\xdf\xa3"), "OGG": (0, b"OggS")}
def good(f, k): b = open(f, "rb").read(16) if os.path.isfile(f) else b""; at, m = HEAD[k]; return os.path.isfile(f) and os.path.getsize(f) > 2000 and b[at:at + len(m)] == m
with Look(name="media") as d:
    D2 = os.path.join(O, "out"); os.makedirs(D2); d.js("await call('folder',%s);return 1" % json.dumps(D2)); d.drop([V]); d.ok("a video opens the tool", d.wait("S.action===F.media&&S.files.length==1", 6)); d.js("await call('clear');return 1")
    def run(fs, k):
        d.js("await call('clear');return 1"); d.add(fs); d.js("await call('opt','media_fmt','%s');await call('export');return 1" % k); d.wait("S.converting", 3); d.wait("!S.converting", 40)
    for k in ("MP4", "MP3", "WAV", "M4A", "WMV", "FLAC", "WMA", "MKV", "WEBM", "OGG"):
        run([V] if k in ("MP4", "WMV", "MKV", "WEBM") else [V, A], k); names = ["My clip"] + ([] if k in ("MP4", "WMV", "MKV", "WEBM") else ["Voice é"]); d.ok(k, all(good(os.path.join(D2, n + "." + k.lower()), k) for n in names), (os.listdir(D2), d.js("[S.status,S.log]")))
    d.look("media")
    run([A], "MP4"); d.ok("a sound can't be a video, said plainly", "can't become a video" in d.js("document.body.innerText")); d.js("modals.slice().forEach(m=>m.close());return 1")
    run([B], "MP3"); t = d.js("($('.modal')||{innerText:''}).innerText"); d.ok("a broken one says so", "Windows can't read" in t or "damaged" in t, t); d.js("modals.slice().forEach(m=>m.close());await call('clear');return 1")
    d.click(".quickbtn"); d.drop([V]); d.wait("S.quick&&S.quick.file", 5); d.js("await call('quick_pick','MP3');await call('quick_go');return 1"); d.ok("Quick Convert: a video's sound", d.wait("S.quick.saved", 30) and good(d.js("S.quick.saved"), "MP3"), d.js("S.quick"))
    print("media fails", d.fails)
