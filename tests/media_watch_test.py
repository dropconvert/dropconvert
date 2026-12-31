"""Windows' video and sound converter freezing: it's noticed, stopped and tried again, and one that's just busy or long is left alone."""
import ctypes, io, os, struct, subprocess, sys, threading, time
import scratch
scratch.use_settings("watch.json")
from no_window import pc, new_app, wait
from PIL import Image, ImageDraw
W = os.path.join(scratch.S, f"watch_{os.getpid()}"); os.makedirs(W); bad = 0
PS = ["powershell", "-NoProfile", "-NonInteractive", "-Command"]; real = pc._run_watched


def ok(what, good, note=""):
    global bad
    bad += not good; print("ok  " if good else "FAIL", what, "" if good else note, flush=True)


def film(path, w, h, secs, fps=20):
    fr = []; n = secs * fps
    for k in range(40):  # (forty pictures, over and over)
        im = Image.effect_noise((w // 8, h // 8), 60).resize((w, h)).convert("RGB"); ImageDraw.Draw(im).ellipse((k * 20, 40, k * 20 + 200, 240), fill=(250, 200, 60))
        b = io.BytesIO(); im.save(b, "JPEG", quality=80); d = b.getvalue(); fr.append(d + b"\0" * (len(d) % 2))
    ch = lambda i, d: i + struct.pack("<I", len(d)) + d; li = lambda t, d: ch(b"LIST", t + d); m = max(map(len, fr)); movi, idx, off = [], [], 4
    for k in range(n): c = ch(b"00dc", fr[k % 40]); idx.append(b"00dc" + struct.pack("<III", 0x10, off, len(c) - 8)); off += len(c); movi.append(c)
    avih = struct.pack("<14I", 1000000 // fps, m * fps, 0, 0x10, n, 0, 1, m, w, h, 0, 0, 0, 0); strh = b"vidsMJPG" + struct.pack("<IHHIIIIIIIIhhhh", 0, 0, 0, 0, 1, fps, 0, n, m, 10000, 0, 0, 0, w, h); strf = struct.pack("<IiiHH4sIiiII", 40, w, h, 1, 24, b"MJPG", w * h * 3, 0, 0, 0, 0)
    with open(path, "wb") as f: f.write(ch(b"RIFF", b"AVI " + li(b"hdrl", ch(b"avih", avih) + li(b"strl", ch(b"strh", strh) + ch(b"strf", strf))) + li(b"movi", b"".join(movi)) + ch(b"idx1", b"".join(idx))))
    return path


t = time.time(); ok("a frozen helper is stopped", real(PS + ["Start-Sleep 60"], stuck=4) is None and time.time() - t < 15, time.time() - t)
r = real(PS + ["$e=(Get-Date).AddSeconds(9); while((Get-Date) -lt $e){}; 'fine'"], stuck=4); ok("a busy one is left alone", r and b"fine" in r[1], r)
r = real(PS + ["[Console]::Error.WriteLine('oh'); 'x' * 200000; exit 3"], stuck=4); ok("its answer, errors and code come through", r and r[0] == 3 and b"oh" in r[2] and len(r[1]) > 199999, r and (r[0], len(r[1])))
V = film(os.path.join(W, "Long.avi"), 1920, 1080, 90); print("     a video of %d MB" % (os.path.getsize(V) >> 20))
pc._run_watched = lambda c, grows=None: real(c, grows, stuck=3); t = time.time()
pc.windows_media(V, os.path.join(W, "long.mp4"), "mp4"); ok("a long video converts, with no quiet spell of even 3 s (%.0f s)" % (time.time() - t), os.path.getsize(os.path.join(W, "long.mp4")) > 10 ** 6)


def freeze(after, times):
    """Suspends the converter for real, partway."""
    k, nt = ctypes.windll.kernel32, ctypes.windll.ntdll; k.OpenProcess.restype = ctypes.c_void_p; done = set()
    def go():
        end = time.time() + 60
        while len(done) < times and time.time() < end:
            o = subprocess.run(PS + ["Get-CimInstance Win32_Process -Filter \"ParentProcessId=%d\" | ? {$_.CommandLine -match 'dropconvert-media'} | %% {$_.ProcessId}" % os.getpid()], capture_output=True, text=True, creationflags=0x08000000).stdout.split()
            for p in set(map(int, o)) - done:
                time.sleep(after); h = k.OpenProcess(0x0800, False, p)
                if h: nt.NtSuspendProcess(ctypes.c_void_p(h)); k.CloseHandle(ctypes.c_void_p(h)); done.add(p)
    th = threading.Thread(target=go, daemon=True); th.start(); return done


tries = []; pc._run_watched = lambda c, grows=None: tries.append(real(c, grows, stuck=5)) or tries[-1]
d = freeze(.2, 1); out = pc.windows_media(V, os.path.join(W, "again.mp4"), "mp4"); ok("frozen for real once: tried again, and it works", len(d) == 1 and tries[0] is None and len(tries) == 2 and os.path.getsize(out) > 10 ** 6, (d, len(tries)))
if pc.ffmpeg_path():
    d = freeze(.2, 2); out = pc.convert_media(V, os.path.join(W, "saved.wmv"), "wmv"); ok("frozen both times: FFmpeg opens it instead, and it works", len(d) == 2 and os.path.getsize(out) > 10 ** 6, d)
pc.ffmpeg_path = lambda: ""  # (and without it)
tries.clear(); d = freeze(.2, 2); app = new_app(); app.do_tool(pc.MEDIA_ACTION); app.media_fmt.set("WMV"); app.out_dir.set(W); app.do_add([V]); t = time.time(); app.do_export(); wait(app, secs=100)
ok("frozen both times: the export ends and says so", tries == [None, None] and app.status["kind"] == "bad" and "couldn't convert" in app.last_fail, (d, tries, dict(app.status), app.last_fail)); print("     it says:", app.last_fail)
ok("nothing half-made left", not os.path.exists(os.path.join(W, "Long.wmv")))
print("errors:", bad); sys.exit(bool(bad))
