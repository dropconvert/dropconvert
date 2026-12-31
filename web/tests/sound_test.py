"""Just the sound of a video: the M4A holds exactly what the video did, the WAV is right, no sound is said plainly.
sound_test.py [phone|computer] [folder for pictures]   (the videos are made with next/ffmpeg/ffmpeg.exe)"""
from drive import *
import wave, io, math, array
KIND = (sys.argv[1:] or ["phone"])[0]; PICS = (sys.argv[2:] or [None])[0]; PH = KIND == "phone"; T = tempfile.mkdtemp(prefix="dc-sound-"); fails = 0
R = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", ".."); FF = os.path.join(R, "next", "ffmpeg", "ffmpeg.exe")
def ok(name, cond, note=""):
    global fails; fails += not cond; print(("ok    " if cond else "FAIL  ") + KIND + ": " + name + ("" if cond else "   " + str(note)[:400]), flush=True)
def ff(*a): r = subprocess.run([FF, "-hide_banner", "-y", *a], capture_output=True); assert not r.returncode, r.stderr[-600:]; return r.stderr.decode("utf-8", "replace")
def pcm(f): o = os.path.join(T, "x.wav"); ff("-i", f, "-vn", "-c:a", "pcm_s16le", o); w = wave.open(o); return array.array("h", w.readframes(w.getnframes())), w.getframerate(), w.getnchannels()
# a tone that climbs, left and right different, so a wrong order, speed or side shows
tone = os.path.join(T, "tone.wav"); w = wave.open(tone, "w"); w.setparams((2, 2, 48000, 0, "NONE", "")); w.writeframes(array.array("h", [int(9000 * math.sin(2 * math.pi * (300 + 40 * i / 48000 + 200 * c) * i / 48000)) for i in range(48000 * 8) for c in (0, 1)]).tobytes()); w.close()
clip = os.path.join(R, "tests", "samples", "clip.avi"); f = lambda n: os.path.join(T, n); pic = ["-map", "0:v", "-map", "1:a", "-c:v", "h264_mf", "-pix_fmt", "nv12"]
ff("-i", clip, "-i", tone, *pic, "-c:a", "aac", "-b:a", "160k", f("Talk é.mp4")); ff("-i", clip, "-i", tone, *pic, "-c:a", "aac", "-movflags", "+faststart", f("front.mp4")); ff("-i", clip, "-i", tone, *pic, "-c:a", "aac", "-movflags", "frag_keyframe+empty_moov", f("pieces.mp4"))
ff("-i", clip, "-i", tone, "-map", "0:v", "-map", "1:a", "-c:v", "libvpx-vp9", "-deadline", "realtime", "-cpu-used", "8", "-c:a", "libopus", f("web.webm")); ff("-i", clip, "-an", "-c:v", "h264_mf", "-pix_fmt", "nv12", f("silent.mp4")); ff("-i", clip, "-an", "-c:v", "libvpx-vp9", "-deadline", "realtime", f("silent.webm")); os.replace(f("front.mp4"), f("phone.MOV"))
s = serve(); u = "http://127.0.0.1:%d/" % s.server_port
with Phone(u, (390, 844) if PH else (1440, 860), 2, "iphone" if PH else "windows") as p:
    def add(n): p.go(u); p.js("HTMLInputElement.prototype.click=function(){};history.pushState({at:'video'},'');show();return 1"); p.tap(".drop"); p.files("#pick", [f(n)]); p.wait("document.querySelector('.clip video')", 30); time.sleep(.4); p.tap("text=Sound"); time.sleep(.4)
    def out(n):
        p.js("document.querySelector('.go').click();return 1"); p.wait("document.querySelector('.done h2')", 60); name, b = p.js("const f=TOOLS.video.result.files[0],b=new Uint8Array(await f.blob.arrayBuffer());let s='';for(let i=0;i<b.length;i+=30000)s+=String.fromCharCode(...b.subarray(i,i+30000));return [f.name,btoa(s)]"); o = f("out" + n + os.path.splitext(name)[1]); open(o, "wb").write(base64.b64decode(b)); return name, o
    def off(a, b, most=48000 * 4): # how far apart, at the best of a few small shifts (codecs start a little early or late)
        n = min(len(a), len(b), most * 2) - 20000; return min(sum(abs(a[i + 8000 + k] - b[i + 8000]) for i in range(0, n, 97)) / (n / 97) for k in range(-4000, 4001, 2))
    for n in ("Talk é.mp4", "phone.MOV"):
        add(n); ok(n + ": quiet until it's asked for", p.js("const v=document.querySelector('.clip video');return v.paused&&!v.muted")); PICS and n[0] == "T" and p.shot(os.path.join(PICS, KIND + "_sound.png"))
        name, o = out("a"); want, got = pcm(f(n)), pcm(o); ok(n + ": the M4A is exactly the video's sound", name == n.rsplit(".", 1)[0] + ".m4a" and want[1:] == got[1:] and abs(len(want[0]) - len(got[0])) < 4200 and off(want[0], got[0], 12000) < 2, (name, want[1:], got[1:], len(want[0]), len(got[0])))
        ok(n + ": the browser plays it", 7.8 < p.js("const a=new Audio(URL.createObjectURL(TOOLS.video.result.files[0].blob));await new Promise((k,b)=>{a.onloadedmetadata=k;a.onerror=()=>b(new Error('cannot play'))});return a.duration") < 8.2)
    PICS and p.shot(os.path.join(PICS, KIND + "_ready.png")); p.tap("text=Open"); time.sleep(.6); ok("Open: it can be listened to", p.js("return !!document.querySelector('audio[controls]')")); PICS and p.shot(os.path.join(PICS, KIND + "_open.png"))
    src, _, _ = pcm(tone)
    for n in ("Talk é.mp4", "web.webm", "pieces.mp4"):
        add(n); n[0] == "T" and p.tap("text=WAV"); time.sleep(.3); ok(n + ": says what it makes", (".wav" in p.js("return document.querySelector('.dock').innerText")) and p.js("return document.querySelectorAll('.opts .seg').length") == (2 if n[0] == "T" else 1), p.js("return document.querySelector('.dock').innerText"))
        name, o = out("b"); got = pcm(o); ok(n + ": the WAV is right", name.endswith(".wav") and got[1:] == (48000, 2) and abs(len(got[0]) / 96000 - 8) < .1 and off(src, got[0], 12000) < 900, (name, got[1:], len(got[0]) / 96000, off(src, got[0], 12000)))
    add("silent.mp4"); ok("no sound: says so, nothing to press", p.js("return document.querySelector('.opts').innerText.includes('no sound')&&document.querySelector('.go').disabled")); p.tap("text=GIF"); time.sleep(.3); ok("a GIF of it still works", not p.js("return document.querySelector('.go').disabled"))
    add("silent.webm"); p.js("document.querySelector('.go').click();return 1"); time.sleep(2); ok("a WebM without sound says so too", "no sound" in p.js("return document.body.innerText"))
    ok("too long for a WAV: says so", p.js("try{await wav(new Blob([]),{hz:48000,ch:2},7200,()=>{})}catch(e){return e.message}") == "longsound")
print("sound fails", fails)
