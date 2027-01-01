"""
DropConvert's tools: everything that reads, converts, edits and saves files. No window here:
the app's window is in next/ (model.py and docs.py borrow App's and Viewer's functions below).

  * to PDF, to images, PDF to Office, PDF to text, merge, split, compress, unzip, video & audio
  * the PDF editor's working half, reading scans, printing, languages, updates
  * two small windows of their own (Tkinter): the installer and "Extract here"

Built on PyMuPDF (AGPL). Word, Excel and PowerPoint files are turned into PDFs by the installed
Microsoft Office; everything else works on its own.
"""

import collections
import html
import math
import os
import queue
import re
import sys
import tempfile
import threading
import time
import traceback
import tkinter as tk
from tkinter import filedialog

import pymupdf as fitz  # PyMuPDF (its older name, all through the code)

WINDOW_TITLE = "dropconvert"  # lowercase: the title bar and the exe/folder names (by design)
BRAND = "DropConvert"  # capitalised, where the name carries weight: installer, Add/Remove, menus
APP_VERSION = "0.1.1"  # 1.0 once it's considered stable
# What changed for the people who use it, newest first: short, plain, only what they'd notice. Shown under
# "What's new" in Settings (each line is in languages.txt too), and it is the text of the release on GitHub.
CHANGES = [
    ("0.1.1", [
        "Make pictures an exact size, or keep them under a file size",
        "Two pages side by side, and full screen, in View/Edit PDF",
        "Photos you open with DropConvert are ready in View/Edit PDF too",
        "Remove the sound from a video",
        "Bigger, sharper icons in View/Edit PDF",
        "More room for your files in a big window",
        "Setup won't reinstall a version you already have",
        "Safer updates: if one can't finish, your version stays as it was",
        "See what's new here, in Settings",
    ]),
    ("0.1.0", ["Version 0.1"]),
]
# Where releases are published ("owner/repo" on GitHub). Empty = never check.
UPDATE_REPO = "dropconvert/dropconvert"
# Page shown when hovering the FREE · OFFLINE · OPEN SOURCE badge, such as
# "github.com/owner". Empty: the UPDATE_REPO page, or no hover if that's empty too.
GITHUB_URL = ""
UPDATE_EVERY = 24 * 3600  # check at most once a day


def version_tuple(v):
    import re
    return tuple(int(x) for x in re.findall(r"\d+", str(v))[:3]) or (0,)


def unpacked():
    """Whether this is the installed app: a folder, unpacked once, so it opens at once. (The
    one-file exe unpacks itself every time it starts.)"""
    return bool(getattr(sys, "frozen", False)) and os.path.isdir(
        os.path.join(os.path.dirname(sys.executable), "_internal"))


def fetch_latest_release(repo, timeout=8):
    """The newest published release on GitHub, or None. Sends nothing about the
    user: one anonymous GET with a generic User-Agent."""
    import json
    import urllib.request
    home = os.environ.get("PDFCONVERT_UPDATE_TEST", "")  # (the tests' own pretend GitHub: only
    if not re.match(r"http://127\.0\.0\.1:\d+$", home):  # ever a server on this very PC)
        home = "https://api.github.com"
    req = urllib.request.Request(
        f"{home}/repos/{repo}/releases/latest",
        headers={"User-Agent": "dropconvert-update-check",
                 "Accept": "application/vnd.github+json"})
    with urllib.request.urlopen(req, timeout=timeout) as r:
        data = json.loads(r.read().decode("utf-8"))
    exe = next((a for a in data.get("assets", [])
                if a.get("name", "").lower().endswith(".exe")
                and ("setup" in a["name"].lower()) == unpacked()), None)
    return {"version": data.get("tag_name", "").lstrip("vV"),
            "title": data.get("name") or "",
            "notes": data.get("body") or "",
            "date": (data.get("published_at") or "")[:10],
            "url": exe and exe.get("browser_download_url"),
            "size": exe and exe.get("size")}


def download_update(info, progress):
    """Download the new exe next to a temp folder; returns its path.
    `progress(fraction)` is called as it goes."""
    import urllib.request
    folder = os.path.join(tempfile.gettempdir(), "dropconvert-update")
    os.makedirs(folder, exist_ok=True)
    dst = os.path.join(folder, f"dropconvert-{info['version']}.exe")
    req = urllib.request.Request(info["url"], headers={"User-Agent": "dropconvert-update"})
    with urllib.request.urlopen(req, timeout=30) as r, open(dst + ".part", "wb") as fh:
        total = int(r.headers.get("Content-Length") or info.get("size") or 0)
        got = 0
        while True:
            chunk = r.read(1 << 16)
            if not chunk:
                break
            fh.write(chunk)
            got += len(chunk)
            if total:
                progress(got / total)
    if info.get("size") and os.path.getsize(dst + ".part") != info["size"]:
        os.remove(dst + ".part")
        raise IOError("the download was incomplete")
    os.replace(dst + ".part", dst)
    return dst


def swap_in_update(new_exe):
    """Replace the running exe once it has closed, then start the new one."""
    import subprocess
    exe = sys.executable
    if unpacked():  # the new setup does it, once this one has closed (see apply_update)
        subprocess.Popen([new_exe, "--update"], cwd=os.path.dirname(new_exe),
                         env=dict(os.environ, PYINSTALLER_RESET_ENVIRONMENT="1"))
        return
    script = os.path.join(os.path.dirname(new_exe), "apply-update.cmd")
    # the one-file exe runs as two processes (a launcher and the app); the exe
    # stays locked until both have closed
    waits = "".join(f'tasklist /fi "PID eq {pid}" | find "{pid}" >nul '
                    "&& (ping -n 2 127.0.0.1 >nul & goto wait)\r\n"
                    for pid in {os.getpid(), os.getppid()})
    with open(script, "w", encoding="utf-8", newline="") as fh:
        fh.write("@echo off\r\nchcp 65001 >nul\r\nset n=0\r\n"
                 "set PYINSTALLER_RESET_ENVIRONMENT=1\r\n"
                 ":wait\r\nset /a n+=1\r\nif %n% gtr 60 exit /b 1\r\n" + waits +
                 f'move /y "{new_exe}" "{exe}" >nul\r\n'
                 'if errorlevel 1 (ping -n 2 127.0.0.1 >nul & goto wait)\r\n'
                 f'start "" "{exe}"\r\n'
                 'del "%~f0"\r\n')
    subprocess.Popen(["cmd", "/c", script], creationflags=0x08000000)  # no window

IMAGE_EXT = {".png", ".jpg", ".jpeg", ".jpe", ".jfif", ".bmp", ".dib", ".gif", ".tif",
             ".tiff", ".webp", ".pnm", ".pbm", ".pgm", ".ppm", ".jxr", ".psd", ".ico",
             ".tga", ".pcx", ".jp2", ".j2k", ".jpx"}
try:  # iPhone photos (HEIC/HEIF) and AVIF, read through Pillow
    import pillow_heif
    pillow_heif.register_heif_opener()
    IMAGE_EXT |= {".heic", ".heif", ".hif"}
    from PIL import features
    if features.check("avif"):  # (Pillow's own)
        IMAGE_EXT |= {".avif"}
    elif hasattr(pillow_heif, "register_avif_opener"):
        pillow_heif.register_avif_opener()
        IMAGE_EXT |= {".avif"}
except Exception:
    pass
TEXT_EXT = {".txt", ".text", ".md", ".rst", ".log", ".json", ".xml", ".yaml", ".yml",
            ".toml", ".ini", ".cfg", ".conf", ".sql", ".srt", ".vtt", ".tex",
            ".py", ".cs", ".java", ".js", ".ts", ".jsx", ".tsx", ".css", ".scss", ".c",
            ".cpp", ".h", ".hpp", ".go", ".rs", ".rb", ".php", ".kt", ".swift", ".lua",
            ".r", ".pl", ".sh", ".bat", ".cmd", ".ps1", ".vb", ".vbs"}
TABLE_EXT = {".csv", ".tsv"}  # laid out as a real table, not raw text
HTML_EXT = {".html", ".htm", ".xhtml"}
# documents MuPDF reads itself (e-books, XPS, comics, vector SVG)
MUPDF_EXT = {".xps", ".oxps", ".epub", ".fb2", ".mobi", ".cbz", ".svg"}
WORD_EXT = {".doc", ".docx", ".docm", ".dot", ".dotx", ".rtf", ".odt", ".wpd", ".wps"}
EXCEL_EXT = {".xls", ".xlsx", ".xlsm", ".xlsb", ".xltx", ".ods"}
PPT_EXT = {".ppt", ".pptx", ".pptm", ".pps", ".ppsx", ".potx", ".odp"}
TO_PDF_EXT = (IMAGE_EXT | TEXT_EXT | TABLE_EXT | HTML_EXT | MUPDF_EXT | WORD_EXT
              | EXCEL_EXT | PPT_EXT)


def ffmpeg_path():
    """The app's own small FFmpeg (built by next/tools/ffmpeg_build.sh), or "" without it."""
    base = getattr(sys, "_MEIPASS", "") or os.path.join(
        os.path.dirname(os.path.abspath(__file__)), "next", "ffmpeg")
    p = os.path.join(base, "ffmpeg.exe")
    return p if os.path.isfile(p) else ""


# video and sound, converted by that and Windows' own media converter (see convert_media)
VIDEO_EXT = {".mp4", ".m4v", ".mov", ".mkv", ".avi", ".wmv", ".webm", ".3gp", ".3g2",
             ".ts", ".m2ts", ".mts", ".mpg", ".mpeg", ".asf"}
AUDIO_EXT = {".mp3", ".m4a", ".aac", ".wav", ".flac", ".wma", ".ogg", ".opus", ".ac3",
             ".amr"}
MEDIA_EXT = VIDEO_EXT | AUDIO_EXT
MEDIA_ACTION = "Convert video and audio"
MEDIA_KINDS = {  # (name, ending, what convert_media calls it)
    "MP4": ("MP4", ".mp4", "mp4"), "WMV": ("WMV", ".wmv", "wmv"),
    "MP3": ("MP3", ".mp3", "mp3"), "M4A": ("M4A", ".m4a", "m4a"),
    "WAV": ("WAV", ".wav", "wav"), "FLAC": ("FLAC", ".flac", "flac"),
    "WMA": ("WMA", ".wma", "wma"),
    "GIF": ("GIF", ".gif", "gif")}  # (a moving one, made here: video_gif)
if ffmpeg_path():  # (Windows can't make these)
    MEDIA_KINDS.update({"MKV": ("MKV", ".mkv", "mkv"), "WEBM": ("WebM", ".webm", "webm"),
                        "OGG": ("OGG", ".ogg", "ogg")})
    MEDIA_KINDS = {k: MEDIA_KINDS[k] for k in (  # (videos, sounds, then the moving picture)
        "MP4", "MKV", "WEBM", "WMV", "MP3", "M4A", "WAV", "FLAC", "OGG", "WMA", "GIF")}
VIDEO_KINDS = ("MP4", "MKV", "WEBM", "WMV", "GIF")

ACTIONS = [
    "Convert files to PDF",
    "PDF to Word (.docx)",
    "PDF to images",
    "PDF to text",
    "Merge PDFs",
    "Split PDF",
    "Compress PDF",
    "Unzip files",
    "Convert video and audio",
]
UNZIP = "Unzip files"


# --------------------------------------------------------------------------
# helpers
# --------------------------------------------------------------------------

def unique_path(path):
    """Return path, or path with ' (n)' appended so nothing gets overwritten."""
    if not os.path.exists(path):
        return path
    base, ext = os.path.splitext(path)
    n = 1
    while os.path.exists(f"{base} ({n}){ext}"):
        n += 1
    return f"{base} ({n}){ext}"


def stem(path):
    return os.path.splitext(os.path.basename(path))[0]


_KNOWN_OUT_EXT = (".pdf", ".docx", ".txt", ".png", ".jpg", ".jpeg", ".webp", ".tif",
                  ".tiff", ".bmp", ".gif", ".heic", ".avif", ".jp2", ".ico", ".tga")


def clean_name(name):
    """A typed export name made safe for Windows: no \\ / : * ? " < > |, no
    trailing dots or spaces, and no extension (the app adds the right one)."""
    name = "".join("_" if ch in '\\/:*?"<>|' or ord(ch) < 32 else ch for ch in name or "")
    root, ext = os.path.splitext(name.strip())
    if ext.lower() in _KNOWN_OUT_EXT:
        name = root
    name = name.strip().rstrip(". ")
    if name.upper().split(".")[0] in ("CON", "PRN", "AUX", "NUL") or \
            name.upper()[:3] in ("COM", "LPT") and name[3:].isdigit():
        name = "_" + name
    return name[:180]


def human_size(n):
    for unit in ("B", "KB", "MB", "GB"):
        if n < 1024 or unit == "GB":
            return f"{n:.0f} {unit}" if unit == "B" else f"{n:.1f} {unit}"
        n /= 1024


def parse_ranges(text, page_count):
    """'1-3, 5, 8-' -> [(0,2), (4,4), (7,last)] (0-based, inclusive)."""
    ranges = []
    for part in text.replace(" ", "").split(","):
        if not part:
            continue
        if "-" in part:
            a, b = part.split("-", 1)
            start = int(a) if a else 1
            end = int(b) if b else page_count
        else:
            start = end = int(part)
        if start < 1 or end > page_count or start > end:
            raise ValueError(f"Range '{part}' is outside pages 1-{page_count}")
        ranges.append((start - 1, end - 1))
    if not ranges:
        raise ValueError("No page ranges given")
    return ranges


# --------------------------------------------------------------------------
# Office automation (Word / Excel / PowerPoint must be installed)
# --------------------------------------------------------------------------

OFFICE_EXE = {"Word.Application": "WINWORD.EXE",
              "Excel.Application": "EXCEL.EXE",
              "PowerPoint.Application": "POWERPNT.EXE"}
OFFICE_TIMEOUT = 300  # seconds before a stuck Office app is killed


def _pids(exe):
    import subprocess
    try:
        out = subprocess.run(
            ["tasklist", "/FI", f"IMAGENAME eq {exe}", "/FO", "CSV", "/NH"],
            capture_output=True, text=True, creationflags=0x08000000).stdout
    except Exception:
        return set()
    pids = set()
    for line in out.splitlines():
        parts = line.strip().strip('"').split('","')
        if len(parts) > 1 and parts[1].isdigit():
            pids.add(int(parts[1]))
    return pids


# --------------------------------------------------------------------------
# zip files and the like
# --------------------------------------------------------------------------

ARCHIVE_EXT = {".zip", ".zipx", ".rar", ".7z", ".tar", ".gz", ".tgz", ".bz2", ".tbz", ".tbz2",
               ".xz", ".txz", ".lzma", ".zst", ".tzst", ".cab", ".iso", ".lzh", ".lha",
               ".z", ".jar", ".cbr", ".cb7", ".cbt"}
UNZIP_ROOM = 500 * 1024 * 1024  # disk space to leave free while unpacking


class NeedsPassword(Exception):
    pass


def files_in(folder):
    """Every file in a folder and the folders inside it: its own first, then theirs."""
    for base, dirs, names in os.walk(folder):
        dirs.sort(key=str.lower)
        for n in sorted(names, key=str.lower):
            yield os.path.join(base, n)


def unseen(path):
    """A file nobody means to add: hidden ones, and what Windows, Macs and Office leave about."""
    name = os.path.basename(path).lower()
    if name in ("desktop.ini", "thumbs.db") or name.startswith((".", "~$")):
        return True
    try:
        return bool(os.stat(path).st_file_attributes & 6)  # (hidden or system)
    except (OSError, AttributeError):
        return False


def is_archive(path):
    return os.path.splitext(path)[1].lower() in ARCHIVE_EXT


def archive_stem(path):
    """Photos.zip -> Photos, backup.tar.gz -> backup"""
    s = stem(path)
    return s[:-4] if s.lower().endswith(".tar") else s


def _safe_rel(name):
    """A name from inside an archive as a safe relative path: it can't climb out of
    the folder it's unpacked into, whatever the archive says."""
    parts = []
    for p in name.replace("\\", "/").split("/"):
        p = "".join("_" if ch in ':*?"<>|' or ord(ch) < 32 else ch for ch in p)
        p = p.strip().rstrip(". ")
        if not p or p in (".", ".."):
            continue
        if p.split(".")[0].upper() in _RESERVED:
            p = "_" + p
        parts.append(p[:120])
    return os.path.join(*parts) if parts else None


_RESERVED = {"CON", "PRN", "AUX", "NUL"} | {f"{d}{n}" for d in ("COM", "LPT")
                                           for n in range(1, 10)}


def _room(folder):
    import shutil
    if shutil.disk_usage(folder).free < UNZIP_ROOM:
        raise OSError("there isn't enough free disk space to unpack it")


def _pour(src, dst, folder):
    """Copy an open file out of an archive, watching the disk doesn't fill up."""
    os.makedirs(os.path.dirname(dst), exist_ok=True)
    with open(unique_path(dst), "wb") as out:
        n = 0
        while True:
            block = src.read(1 << 20)
            if not block:
                return
            if n % 32 == 0:
                _room(folder)
            out.write(block)
            n += 1


def _unpack_zip(path, folder, password):
    import zipfile
    with zipfile.ZipFile(path) as z:
        infos = [i for i in z.infolist() if not i.is_dir()
                 and (i.external_attr >> 16) & 0o170000 != 0o120000]  # (no symlinks)
        if any(i.flag_bits & 1 for i in infos) and not password:
            raise NeedsPassword()
        for i in infos:
            rel = _safe_rel(i.filename)
            if rel:
                with z.open(i, pwd=password.encode("utf-8") if password else None) as f:
                    _pour(f, os.path.join(folder, rel), folder)


def _unpack_tar(path, folder):
    import tarfile
    with tarfile.open(path, "r:*") as z:
        for m in z:
            rel = _safe_rel(m.name) if m.isfile() else None
            if rel:
                _pour(z.extractfile(m), os.path.join(folder, rel), folder)


def _unpack_one(path, folder):
    """A single squashed file: notes.txt.gz -> notes.txt"""
    import bz2, gzip, lzma
    opener = {".gz": gzip.open, ".bz2": bz2.open, ".xz": lzma.open, ".lzma": lzma.open}[
        os.path.splitext(path)[1].lower()]
    with opener(path, "rb") as f:
        _pour(f, os.path.join(folder, _safe_rel(stem(path)) or "file"), folder)


def _unpack_with(cmd, folder):
    """Run an unpacking program quietly, stopping it if the disk fills up."""
    import subprocess
    p = subprocess.Popen(cmd, stdin=subprocess.DEVNULL, stdout=subprocess.DEVNULL,
                         stderr=subprocess.PIPE, cwd=folder, creationflags=0x08000000)
    said = []
    th = threading.Thread(target=lambda: said.append(p.stderr.read()), daemon=True)
    th.start()
    while True:
        try:
            p.wait(0.5)
            break
        except subprocess.TimeoutExpired:
            try:
                _room(folder)
            except OSError:
                p.kill()
                p.wait()
                raise
    th.join(2)
    if p.returncode:
        text = (said[0] if said else b"").decode("utf-8", "replace").strip()
        low = text.lower()
        if "password" in low or "passphrase" in low or "encrypt" in low:
            raise NeedsPassword()
        odd = not text or "error exit" in low or "unrecognized archive" in low
        raise ValueError("it may be damaged" if odd else text.splitlines()[-1][:200])


def _unpack_programs(path, folder, password):
    """Anything else (RAR, 7Z, CAB, ISO...): Windows' own tar.exe, then 7-Zip or WinRAR
    if they're installed."""
    windir = os.environ.get("WINDIR", r"C:\Windows")
    tries = [[os.path.join(windir, "System32", "tar.exe"), "-xf", path, "-C", folder]]
    if password:
        tries[0][1:1] = ["--passphrase", password]
    for pf in {os.environ.get("ProgramFiles", r"C:\Program Files"),
               os.environ.get("ProgramFiles(x86)", r"C:\Program Files (x86)")}:
        tries.append([os.path.join(pf, "7-Zip", "7z.exe"), "x", "-y", "-o" + folder,
                      "-p" + (password or ""), path])
        tries.append([os.path.join(pf, "WinRAR", "UnRAR.exe"), "x", "-y", "-o-",
                      "-p" + (password or "-"), path, folder + os.sep])
    errs = []
    for cmd in tries:
        if not os.path.isfile(cmd[0]):
            continue
        try:
            _unpack_with(cmd, folder)
            return
        except Exception as e:
            errs.append(e)
            _empty(folder)
            if "disk space" in str(e):
                raise
    if any(isinstance(e, NeedsPassword) for e in errs):
        raise NeedsPassword()
    raise errs[0] if errs else ValueError("this kind of file can't be opened on this PC")


def _empty(folder):
    import shutil
    for name in os.listdir(folder):
        p = os.path.join(folder, name)
        if os.path.isdir(p) and not _is_link(p):
            shutil.rmtree(p, ignore_errors=True)
        else:
            try:
                os.remove(p)
            except OSError:
                pass


# what Compress can make: {key: (name, ending)}. 7Z and RAR need their own programs
ZIP_KINDS = {"PDF": ("Smaller PDF", ".pdf"), "ZIP": ("ZIP", ".zip"), "7Z": ("7Z", ".7z"),
             "RAR": ("RAR", ".rar"), "TAR": ("TAR", ".tar"), "TGZ": ("TAR.GZ", ".tar.gz")}


def _packer(kind):
    """The program that makes this kind of archive, if this PC has it."""
    name = {"7Z": ("7-Zip", "7z.exe"), "RAR": ("WinRAR", "Rar.exe")}[kind]
    for pf in (os.environ.get("ProgramFiles", r"C:\Program Files"),
               os.environ.get("ProgramFiles(x86)", r"C:\Program Files (x86)")):
        p = os.path.join(pf, *name)
        if os.path.isfile(p):
            return p


def zip_kinds():
    return [k for k in ZIP_KINDS if k not in ("7Z", "RAR") or _packer(k)]


def pack(kind, files, dst, step=lambda i: None):
    """Put files [(where it is, its name inside)] in one archive."""
    import shutil, tarfile, zipfile
    part = unique_path(dst + ".part")
    stage = None
    try:
        if kind == "ZIP":
            with zipfile.ZipFile(part, "w", zipfile.ZIP_DEFLATED, strict_timestamps=False) as z:
                for i, (f, name) in enumerate(files):
                    z.write(f, name)
                    step(i)
        elif kind in ("TAR", "TGZ"):
            with tarfile.open(part, "w:gz" if kind == "TGZ" else "w",
                              format=tarfile.PAX_FORMAT) as t:
                for i, (f, name) in enumerate(files):
                    t.add(f, name.replace("\\", "/"), recursive=False)
                    step(i)
        else:  # their programs pack a folder, so make one with everything in it
            part = unique_path(dst[:-len(ZIP_KINDS[kind][1])] + ".part"
                               + ZIP_KINDS[kind][1])
            tmp = tempfile.gettempdir()
            if sum(os.path.getsize(f) for f, _ in files) > shutil.disk_usage(tmp).free / 2:
                tmp = os.path.dirname(dst)
            stage = tempfile.mkdtemp(prefix="dropconvert-pack-", dir=tmp)
            for f, name in files:
                to = os.path.join(stage, name)
                os.makedirs(os.path.dirname(to), exist_ok=True)
                shutil.copyfile(f, to)
                shutil.copystat(f, to)
                os.chmod(to, 0o666)  # (a read-only one couldn't be tidied away)
            exe = _packer(kind)
            _unpack_with([exe, "a", "-t7z", "-y", "-bd", "--", part, "*"] if kind == "7Z" else
                         [exe, "a", "-r", "-y", "-idq", "--", part, "*"], stage)
        os.replace(part, dst)
    finally:
        if stage:
            shutil.rmtree(stage, ignore_errors=True)
        if os.path.exists(part):
            os.remove(part)


def _is_link(p):
    """A shortcut that points somewhere else on the disk (symlink or junction)."""
    try:
        return bool(os.lstat(p).st_file_attributes & 0x400)
    except OSError:
        return True


def _is_zip(path):
    """A zip, and not a TAR or the like with a zip in it."""
    import zipfile
    with open(path, "rb") as f:
        return f.read(2) == b"PK" and zipfile.is_zipfile(path)


def unpack(path, folder, password=None):
    """Unpack any archive into folder. Returns the files inside, as relative paths.
    Raises NeedsPassword if it's locked (or the password is wrong)."""
    import tarfile, zipfile
    _room(folder)
    ext = os.path.splitext(path)[1].lower()
    try:
        if _is_zip(path):
            _unpack_zip(path, folder, password)
        elif ext not in (".rar", ".7z", ".cab", ".iso") and tarfile.is_tarfile(path):
            _unpack_tar(path, folder)
        elif ext in (".gz", ".bz2", ".xz", ".lzma"):
            _unpack_one(path, folder)
        else:
            _unpack_programs(path, folder, password)
    except NeedsPassword:
        raise
    except (NotImplementedError, RuntimeError, zipfile.BadZipFile) as e:
        # newer kinds of zip (or a wrong password): let the other programs try
        _empty(folder)
        try:
            _unpack_programs(path, folder, password)
        except NeedsPassword:
            raise
        except Exception:
            if password or "password" in str(e).lower():
                raise NeedsPassword()
            raise
    out = []
    for base, dirs, names in os.walk(folder):
        dirs[:] = sorted((d for d in dirs if not _is_link(os.path.join(base, d))
                          and d != "__MACOSX"), key=str.lower)
        for n in sorted(names, key=str.lower):
            p = os.path.join(base, n)
            if not _is_link(p) and n not in (".DS_Store", "Thumbs.db"):
                out.append(os.path.relpath(p, folder))
    return out


def peek_zip(path):
    """What's in an ordinary zip without unpacking it: [(relative path, its entry)], in
    the order unpack() gives. None for anything else (locked, RAR, odd kinds of zip)."""
    import zipfile
    if not _is_zip(path):
        return None
    out, used = [], set()
    with zipfile.ZipFile(path) as z:
        for i in z.infolist():
            if i.is_dir() or (i.external_attr >> 16) & 0o170000 == 0o120000:
                continue
            if i.flag_bits & 1 or i.compress_type not in (0, 8, 12, 14):
                return None
            rel = _safe_rel(i.filename)
            if not rel or "__MACOSX" in rel.split(os.sep) or \
                    os.path.basename(rel) in (".DS_Store", "Thumbs.db"):
                continue
            base, ext = os.path.splitext(rel)
            n = 1
            while rel.lower() in used:
                rel, n = f"{base} ({n}){ext}", n + 1
            used.add(rel.lower())
            out.append((rel, i))

    def order(x):
        d, n = os.path.split(x[0].lower())
        return (d.split(os.sep) if d else []), n
    return sorted(out, key=order)


def extract_here(path, password=None, dest="", name="", loose=False, stop=lambda: False):
    """Unpack an archive into a new folder (beside it unless dest says where) and return
    that folder. loose: straight into dest, with no new folder. stop() can call it off."""
    import shutil
    here = dest or os.path.dirname(os.path.abspath(path))
    own = archive_stem(path).strip().rstrip(". ") or "Files"
    name = clean_name(name) or own
    stage = tempfile.mkdtemp(prefix=name[:40] + " ", suffix=".part", dir=here)
    try:
        files = unpack(path, stage, password)
        if not files:
            raise ValueError("there's nothing in it")
        if stop():
            return None
        # Photos.zip with everything in a Photos folder: one's enough
        top = own.lower() + os.sep
        cut = len(top) if not loose and all(
            f.lower().startswith(top) for f in files) else 0
        home = here if loose else os.path.join(here, name)
        if not loose and os.path.exists(home):  # (not unique_path: a folder's name has no ending)
            n = 1
            while os.path.exists(f"{home} ({n})"):
                n += 1
            home = f"{home} ({n})"
        for f in files:
            src, dst = os.path.join(stage, f), os.path.join(home, f[cut:])
            os.makedirs(os.path.dirname(dst), exist_ok=True)
            dst = unique_path(dst)
            os.replace(src, dst)
            copy_zone(path, dst)
        return home
    finally:
        shutil.rmtree(stage, ignore_errors=True)


def copy_zone(src, dst):
    """Files out of a downloaded zip stay marked as downloaded, so Windows still warns
    before running them."""
    try:
        with open(src + ":Zone.Identifier", "rb") as f:
            mark = f.read()
        with open(dst + ":Zone.Identifier", "wb") as f:
            f.write(mark)
    except OSError:
        pass


class Office:
    """Lazily starts hidden Office apps and quits them at the end.
    Each operation is guarded by a watchdog so a hidden dialog can't hang us."""

    def __init__(self):
        self.apps = {}
        self.pids = {}
        self.unlicensed = set()

    def _guard(self, progid, fn):
        killed = []

        def kill():
            killed.append(True)
            for pid in self.pids.get(progid, ()):
                os.system(f"taskkill /F /PID {pid} >nul 2>&1")

        timer = threading.Timer(OFFICE_TIMEOUT, kill)
        timer.start()
        try:
            fn()
        except Exception:
            if killed:
                self.apps.pop(progid, None)
                name = progid.split('.')[0]
                if progid in self.unlicensed:
                    raise RuntimeError(f"{name} isn't activated on this PC and stopped "
                                       "responding")
                raise RuntimeError(f"{name} stopped responding "
                                   f"after {OFFICE_TIMEOUT}s and was closed")
            raise
        finally:
            timer.cancel()

    def _app(self, progid):
        if progid not in self.apps:
            try:
                import win32com.client
            except ImportError:
                raise RuntimeError("pywin32 is not installed")
            before = _pids(OFFICE_EXE[progid])
            try:
                app = win32com.client.DispatchEx(progid)
            except Exception:
                raise RuntimeError(
                    f"{progid.split('.')[0]} is not installed - this file type "
                    "needs Microsoft Office")
            self.pids[progid] = _pids(OFFICE_EXE[progid]) - before
            try:  # ("Word (Unlicensed Product)": it may hang on a hidden message)
                if "unlicensed" in str(app.Caption).lower():
                    self.unlicensed.add(progid)
            except Exception:
                pass
            try:
                app.Visible = False
            except Exception:
                pass
            try:
                app.DisplayAlerts = 0
            except Exception:
                pass
            try:
                app.AutomationSecurity = 3  # never run macros in the files we open
            except Exception:
                pass
            self.apps[progid] = app
        return self.apps[progid]

    def _word_save(self, src, dst, fmt):
        def work():
            word = self._app("Word.Application")
            doc = word.Documents.Open(os.path.abspath(src), ConfirmConversions=False,
                                      ReadOnly=True, AddToRecentFiles=False)
            try:
                doc.SaveAs2(os.path.abspath(dst), FileFormat=fmt)
            finally:
                doc.Close(False)
        self._guard("Word.Application", work)

    def word_to_pdf(self, src, dst):
        self._word_save(src, dst, 17)  # wdFormatPDF

    def excel_to_pdf(self, src, dst):
        def work():
            excel = self._app("Excel.Application")
            wb = excel.Workbooks.Open(os.path.abspath(src), ReadOnly=True)
            try:
                wb.ExportAsFixedFormat(0, os.path.abspath(dst))  # xlTypePDF
            finally:
                wb.Close(False)
        self._guard("Excel.Application", work)

    def ppt_to_pdf(self, src, dst):
        def work():
            ppt = self._app("PowerPoint.Application")
            pres = ppt.Presentations.Open(os.path.abspath(src), ReadOnly=True,
                                          WithWindow=False)
            try:
                pres.SaveAs(os.path.abspath(dst), 32)  # ppSaveAsPDF
            finally:
                pres.Close()
        self._guard("PowerPoint.Application", work)

    def quit(self):
        for progid, app in self.apps.items():
            if progid == "PowerPoint.Application" and not self.pids.get(progid):
                continue  # it was open already: that one's yours
            try:
                app.Quit()
            except Exception:
                pass
        self.apps.clear()


# --------------------------------------------------------------------------
# PDF to PowerPoint, Excel, web page and e-book
# --------------------------------------------------------------------------

def slide_font(name, flags):
    """The Windows font nearest to a PDF's font."""
    n = name.split("+")[-1].lower().replace(" ", "")
    for key, font in (("arial", "Arial"), ("helvetica", "Arial"), ("courier", "Courier New"),
                      ("consol", "Consolas"), ("calibri", "Calibri"), ("cambria", "Cambria"),
                      ("georgia", "Georgia"), ("verdana", "Verdana"), ("tahoma", "Tahoma"),
                      ("segoe", "Segoe UI"), ("garamond", "Garamond"),
                      ("times", "Times New Roman")):
        if key in n:
            return font
    return "Courier New" if flags & 8 else "Times New Roman" if flags & 4 else "Arial"


def _turn_lines(page, blocks):
    """Text from a page that's turned (/Rotate): MuPDF gives it as on the unturned page;
    this puts every box and direction as the page is shown."""
    if not page.rotation:
        return blocks
    m = page.rotation_matrix
    spin = fitz.Matrix(m.a, m.b, m.c, m.d, 0, 0)
    for b in blocks:
        b["bbox"] = tuple(fitz.Rect(b["bbox"]) * m)
        for line in b.get("lines", ()):
            line["bbox"] = tuple(fitz.Rect(line["bbox"]) * m)
            d = fitz.Point(line["dir"]) * spin
            line["dir"] = (round(d.x, 4), round(d.y, 4))
            for x in line["spans"]:
                x["bbox"] = tuple(fitz.Rect(x["bbox"]) * m)
    return blocks


def slide_boxes(page):
    """The level text on a page, as boxes of lines: [{"rect", "lines": [[span]]}]."""
    out = []
    for block in _turn_lines(page, page.get_text(
            "dict", flags=fitz.TEXT_PRESERVE_WHITESPACE)["blocks"]):
        lines = []
        for line in block.get("lines", ()):
            spans = [x for x in line["spans"] if x["text"]]
            if abs(line["dir"][0] - 1) > 0.01 or not "".join(
                    x["text"] for x in spans).strip():
                continue
            lines.append((fitz.Rect(line["bbox"]), spans))
        group = []
        for r, spans in lines:
            # beside the last line rather than under it: a box of its own
            if group and r.y0 < group[-1][0].y0 + group[-1][0].height * 0.5:
                out.append(group)
                group = []
            group.append((r, spans))
        if group:
            out.append(group)
    boxes = []
    for group in out:
        rect = fitz.Rect(group[0][0])
        for r, _ in group:
            rect |= r
        boxes.append({"rect": rect, "rects": [r for r, _ in group],
                      "lines": [x for _, x in group]})
    return boxes


def slide_background(page, boxes):
    """Draw a page without those words (page: from a copy, as the words are taken out).
    None if there's nothing else on it."""
    turn = page.derotation_matrix
    for b in boxes:
        for r in b["rects"]:
            d = r.height * 0.2  # (so the lines above and below aren't touched)
            page.add_redact_annot(fitz.Rect(r.x0, r.y0 + d, r.x1, r.y1 - d) * turn,
                                  fill=False)
    if boxes:
        page.apply_redactions(images=0, graphics=0)
    pix = page.get_pixmap(dpi=min(200, int(6000 * 72 / max(page.rect.width,
                                                           page.rect.height, 1))))
    s = pix.samples  # (all white? one compare in C: PyMuPDF's is_unicolor reads every pixel in Python)
    if s.count(255) == len(s):
        return None
    from PIL import Image
    return Image.frombytes("RGB", (pix.width, pix.height), s)


def slide_picture(im):
    """A slide's picture: JPEG if there are photos in it, else a sharp PNG."""
    import io
    b = io.BytesIO()
    if im.getcolors(20000) is None:
        im.save(b, "JPEG", quality=92, subsampling=0)
    else:
        im.save(b, "PNG")
    return b.getvalue()


def pdf_to_pptx(src, dst):
    """A slide per page, written directly (PowerPoint isn't needed): the page's drawings
    and pictures as a picture behind, and its words as text boxes on top, in place."""
    import zipfile
    emu = 12700
    rel = "http://schemas.openxmlformats.org/officeDocument/2006/relationships"
    pkg = "http://schemas.openxmlformats.org/package/2006"
    ns = ('xmlns:a="http://schemas.openxmlformats.org/drawingml/2006/main" '
          f'xmlns:r="{rel}" xmlns:p="http://schemas.openxmlformats.org/presentationml/2006/main"')
    top = '<?xml version="1.0" encoding="UTF-8" standalone="yes"?>\n'
    tree = ('<p:nvGrpSpPr><p:cNvPr id="1" name=""/><p:cNvGrpSpPr/><p:nvPr/></p:nvGrpSpPr>'
            '<p:grpSpPr><a:xfrm><a:off x="0" y="0"/><a:ext cx="0" cy="0"/><a:chOff x="0" '
            'y="0"/><a:chExt cx="0" cy="0"/></a:xfrm></p:grpSpPr>')

    def box(x, y, w, h):
        return (f'<a:xfrm><a:off x="{round(x * emu)}" y="{round(y * emu)}"/><a:ext '
                f'cx="{max(1, round(w * emu))}" cy="{max(1, round(h * emu))}"/></a:xfrm>'
                '<a:prstGeom prst="rect"><a:avLst/></a:prstGeom>')

    def text_box(n, b, k, ox, oy):
        r, rects = b["rect"], b["rects"]
        pitch = (rects[-1].y1 - rects[0].y1) / (len(rects) - 1) * k if len(rects) > 1 else 0
        paras = []
        for spans in b["lines"]:
            runs = []
            for x in spans:
                font = _xml(slide_font(x["font"], x["flags"]))
                c = x["color"]
                runs.append(
                    f'<a:r><a:rPr lang="en-US" sz="{max(100, min(400000, round(x["size"] * k * 100)))}"'
                    + (' b="1"' if x["flags"] & 16 else "") + (' i="1"' if x["flags"] & 2 else "")
                    + f' dirty="0"><a:solidFill><a:srgbClr val="{c:06X}"/></a:solidFill>'
                    f'<a:latin typeface="{font}"/><a:cs typeface="{font}"/></a:rPr>'
                    f'<a:t>{_xml(x["text"])}</a:t></a:r>')
            paras.append("<a:p>" + (f'<a:pPr><a:lnSpc><a:spcPts val="{round(pitch * 100)}"/>'
                                    '</a:lnSpc></a:pPr>' if pitch else "")
                         + "".join(runs) + "</a:p>")
        return (f'<p:sp><p:nvSpPr><p:cNvPr id="{n}" name="Text {n}"/><p:cNvSpPr txBox="1"/>'
                '<p:nvPr/></p:nvSpPr><p:spPr>'
                + box(ox + r.x0 * k, oy + r.y0 * k, r.width * k + 6, max(4, r.height * k))
                + '<a:noFill/></p:spPr><p:txBody><a:bodyPr wrap="none" lIns="0" tIns="0" '
                'rIns="0" bIns="0" rtlCol="0" anchor="t"><a:noAutofit/></a:bodyPr><a:lstStyle/>'
                + "".join(paras) + "</p:txBody></p:sp>")

    from concurrent.futures import ThreadPoolExecutor
    slides, pics = [], []
    pool = ThreadPoolExecutor(min(8, max(1, (os.cpu_count() or 2) - 1)))
    try:
        with fitz.open(src) as doc:
            if doc.needs_pass:
                raise ValueError("it's locked with a password")
            if not doc.page_count:
                raise ValueError("it has no pages")
            W, H = doc[0].rect.width, doc[0].rect.height
            fit = min(4000 / max(W, H), max(1.0, 72 / max(1, min(W, H))))  # (1 to 56 inches)
            SW, SH = W * fit, H * fit
            # (a copy to take the words out of: copying pages one by one loses form fields)
            work = fitz.open("pdf", doc.tobytes())
            for n, page in enumerate(doc):
                boxes = slide_boxes(page)
                r = page.rect
                k = min(SW / r.width, SH / r.height)
                ox, oy = (SW - r.width * k) / 2, (SH - r.height * k) / 2
                shapes = []
                pic = slide_background(work[n], boxes)
                if pic is not None:
                    pics.append(pool.submit(slide_picture, pic))
                    if len(pics) > 8:  # (never too many waiting in memory)
                        pics[-9].result()
                    shapes.append(
                        f'<p:pic><p:nvPicPr><p:cNvPr id="2" name="Page {n + 1}"/><p:cNvPicPr>'
                        '<a:picLocks noChangeAspect="1"/></p:cNvPicPr><p:nvPr/></p:nvPicPr>'
                        '<p:blipFill><a:blip r:embed="rId2"/><a:stretch><a:fillRect/></a:stretch>'
                        '</p:blipFill><p:spPr>' + box(ox, oy, r.width * k, r.height * k)
                        + "</p:spPr></p:pic>")
                    img = len(pics)
                else:
                    img = 0
                shapes += [text_box(i + 3, b, k, ox, oy) for i, b in enumerate(boxes)]
                slides.append((shapes, img))
        pics = [p.result() for p in pics]
    finally:
        pool.shutdown()
    kinds = ["jpg" if d[:2] == b"\xff\xd8" else "png" for d in pics]

    kind = "application/vnd.openxmlformats-officedocument.presentationml."
    with zipfile.ZipFile(dst, "w", zipfile.ZIP_DEFLATED) as z:
        z.writestr("[Content_Types].xml", top + f'<Types xmlns="{pkg}/content-types">'
                   '<Default Extension="rels" ContentType="application/vnd.openxmlformats-'
                   'package.relationships+xml"/><Default Extension="xml" '
                   'ContentType="application/xml"/><Default Extension="png" '
                   'ContentType="image/png"/><Default Extension="jpg" '
                   'ContentType="image/jpeg"/>'
                   f'<Override PartName="/ppt/presentation.xml" ContentType="{kind}'
                   'presentation.main+xml"/><Override PartName="/ppt/slideMasters/'
                   f'slideMaster1.xml" ContentType="{kind}slideMaster+xml"/><Override '
                   f'PartName="/ppt/slideLayouts/slideLayout1.xml" ContentType="{kind}'
                   'slideLayout+xml"/><Override PartName="/ppt/theme/theme1.xml" '
                   'ContentType="application/vnd.openxmlformats-officedocument.theme+xml"/>'
                   + "".join(f'<Override PartName="/ppt/slides/slide{i + 1}.xml" '
                             f'ContentType="{kind}slide+xml"/>' for i in range(len(slides)))
                   + "</Types>")
        z.writestr("_rels/.rels", top + f'<Relationships xmlns="{pkg}/relationships">'
                   f'<Relationship Id="rId1" Type="{rel}/officeDocument" '
                   'Target="ppt/presentation.xml"/></Relationships>')
        z.writestr("ppt/presentation.xml", top + f'<p:presentation {ns}><p:sldMasterIdLst>'
                   '<p:sldMasterId id="2147483648" r:id="rId1"/></p:sldMasterIdLst><p:sldIdLst>'
                   + "".join(f'<p:sldId id="{256 + i}" r:id="rId{i + 3}"/>'
                             for i in range(len(slides)))
                   + f'</p:sldIdLst><p:sldSz cx="{round(SW * emu)}" cy="{round(SH * emu)}"/>'
                   '<p:notesSz cx="6858000" cy="9144000"/></p:presentation>')
        z.writestr("ppt/_rels/presentation.xml.rels", top
                   + f'<Relationships xmlns="{pkg}/relationships">'
                   f'<Relationship Id="rId1" Type="{rel}/slideMaster" '
                   'Target="slideMasters/slideMaster1.xml"/>'
                   f'<Relationship Id="rId2" Type="{rel}/theme" Target="theme/theme1.xml"/>'
                   + "".join(f'<Relationship Id="rId{i + 3}" Type="{rel}/slide" '
                             f'Target="slides/slide{i + 1}.xml"/>' for i in range(len(slides)))
                   + "</Relationships>")
        z.writestr("ppt/slideMasters/slideMaster1.xml", top + f'<p:sldMaster {ns}><p:cSld>'
                   f'<p:spTree>{tree}</p:spTree></p:cSld><p:clrMap bg1="lt1" tx1="dk1" '
                   'bg2="lt2" tx2="dk2" accent1="accent1" accent2="accent2" accent3="accent3" '
                   'accent4="accent4" accent5="accent5" accent6="accent6" hlink="hlink" '
                   'folHlink="folHlink"/><p:sldLayoutIdLst><p:sldLayoutId id="2147483649" '
                   'r:id="rId1"/></p:sldLayoutIdLst></p:sldMaster>')
        z.writestr("ppt/slideMasters/_rels/slideMaster1.xml.rels", top
                   + f'<Relationships xmlns="{pkg}/relationships"><Relationship Id="rId1" '
                   f'Type="{rel}/slideLayout" Target="../slideLayouts/slideLayout1.xml"/>'
                   f'<Relationship Id="rId2" Type="{rel}/theme" Target="../theme/theme1.xml"/>'
                   "</Relationships>")
        z.writestr("ppt/slideLayouts/slideLayout1.xml", top + f'<p:sldLayout {ns} '
                   'type="blank" preserve="1"><p:cSld name="Blank"><p:spTree>'
                   f'{tree}</p:spTree></p:cSld><p:clrMapOvr><a:masterClrMapping/>'
                   '</p:clrMapOvr></p:sldLayout>')
        z.writestr("ppt/slideLayouts/_rels/slideLayout1.xml.rels", top
                   + f'<Relationships xmlns="{pkg}/relationships"><Relationship Id="rId1" '
                   f'Type="{rel}/slideMaster" Target="../slideMasters/slideMaster1.xml"/>'
                   "</Relationships>")
        colors = "".join(f'<a:{n}><a:srgbClr val="{v}"/></a:{n}>' for n, v in (
            ("dk1", "000000"), ("lt1", "FFFFFF"), ("dk2", "44546A"), ("lt2", "E7E6E6"),
            ("accent1", "4472C4"), ("accent2", "ED7D31"), ("accent3", "A5A5A5"),
            ("accent4", "FFC000"), ("accent5", "5B9BD5"), ("accent6", "70AD47"),
            ("hlink", "0563C1"), ("folHlink", "954F72")))
        fill = '<a:solidFill><a:schemeClr val="phClr"/></a:solidFill>'
        line = f'<a:ln w="9525">{fill}</a:ln>'
        z.writestr("ppt/theme/theme1.xml", top + '<a:theme xmlns:a="http://schemas.'
                   'openxmlformats.org/drawingml/2006/main" name="Plain"><a:themeElements>'
                   f'<a:clrScheme name="Plain">{colors}</a:clrScheme><a:fontScheme '
                   'name="Plain"><a:majorFont><a:latin typeface="Arial"/><a:ea typeface=""/>'
                   '<a:cs typeface=""/></a:majorFont><a:minorFont><a:latin typeface="Arial"/>'
                   '<a:ea typeface=""/><a:cs typeface=""/></a:minorFont></a:fontScheme>'
                   f'<a:fmtScheme name="Plain"><a:fillStyleLst>{fill * 3}</a:fillStyleLst>'
                   f'<a:lnStyleLst>{line * 3}</a:lnStyleLst><a:effectStyleLst>'
                   + "<a:effectStyle><a:effectLst/></a:effectStyle>" * 3
                   + f"</a:effectStyleLst><a:bgFillStyleLst>{fill * 3}</a:bgFillStyleLst>"
                   "</a:fmtScheme></a:themeElements></a:theme>")
        for i, (shapes, img) in enumerate(slides):
            z.writestr(f"ppt/slides/slide{i + 1}.xml", top + f'<p:sld {ns}><p:cSld><p:spTree>'
                       f'{tree}{"".join(shapes)}</p:spTree></p:cSld><p:clrMapOvr>'
                       '<a:masterClrMapping/></p:clrMapOvr></p:sld>')
            z.writestr(f"ppt/slides/_rels/slide{i + 1}.xml.rels", top
                       + f'<Relationships xmlns="{pkg}/relationships"><Relationship Id="rId1" '
                       f'Type="{rel}/slideLayout" Target="../slideLayouts/slideLayout1.xml"/>'
                       + (f'<Relationship Id="rId2" Type="{rel}/image" '
                          f'Target="../media/image{img}.{kinds[img - 1]}"/>' if img else "")
                       + "</Relationships>")
        for i, data in enumerate(pics):
            z.writestr(f"ppt/media/image{i + 1}.{kinds[i]}", data, zipfile.ZIP_STORED)


def _xml(text):
    """Text that's safe inside XML."""
    import re
    return html.escape(re.sub("[^\t\n\r\x20-\ud7ff\ue000-\ufffd\U00010000-\U0010ffff]", "",
                              text), quote=True)


def text_table(words):
    """Words on a page as rows of cells, by how they're lined up."""
    lines = []
    for w in sorted(words, key=lambda w: ((w[1] + w[3]) / 2, w[0])):
        mid, h = (w[1] + w[3]) / 2, w[3] - w[1]
        if lines and abs(mid - lines[-1][0]) < h * 0.5:
            lines[-1][1].append(w)
        else:
            lines.append([mid, [w]])
    rows = []
    for _, ws in lines:
        cells = []
        for w in sorted(ws, key=lambda w: w[0]):
            if cells and w[0] - cells[-1][1] < (w[3] - w[1]) * 0.9:
                cells[-1][1] = max(cells[-1][1], w[2])
                cells[-1][2] += " " + w[4]
            else:
                cells.append([w[0], w[2], w[4]])
        rows.append(cells)
    cols = []  # where the columns are, from the lines with more than one cell
    for x0, x1, _ in sorted((c for r in rows if len(r) > 1 for c in r), key=lambda c: c[0]):
        if cols and x0 < cols[-1][1]:
            cols[-1][1] = max(cols[-1][1], x1)
        else:
            cols.append([x0, x1])
    out = []
    for r in rows:
        line = [""] * max(1, len(cols))
        for x0, x1, text in r:
            n = max(range(len(cols)), key=lambda i: min(x1, cols[i][1]) - max(x0, cols[i][0])) \
                if cols and len(r) > 1 else next(
                    (i for i, col in enumerate(cols) if x0 < col[1]), 0)
            line[n] = (line[n] + " " + text).strip()
        out.append(line)
    return out


def page_rows(page):
    """Everything on a page as spreadsheet rows: its tables, and the text around them."""
    words = [w for w in page.get_text("words")]
    parts, boxes = [], []
    try:
        tables = page.find_tables().tables
    except Exception:
        tables = []
    for t in tables:
        rows = [[(x or "").replace("\n", " ").strip() for x in row] for row in t.extract()]
        if rows and max(len(r) for r in rows) > 1:
            box = fitz.Rect(t.bbox)
            boxes.append(box)
            parts.append((box.y0, rows))
    rest = [w for w in words if not any(
        b.contains(fitz.Point((w[0] + w[2]) / 2, (w[1] + w[3]) / 2)) for b in boxes)]
    edges = sorted(b.y0 for b in boxes)
    groups = {}
    for w in rest:
        groups.setdefault(sum(1 for y in edges if y < w[1]), []).append(w)
    for ws in groups.values():
        parts.append((min(w[1] for w in ws), text_table(ws)))
    out = []
    for _, rows in sorted(parts, key=lambda x: x[0]):
        if out:
            out.append([])
        out += rows
    return out


def sheet_cell(text):
    """(value, style) for the styles in pdf_to_excel: numbers become real numbers."""
    import re
    t = text.strip()
    m = re.match(r"^(\()?(-)?\s*(\$)?\s*(\d{1,3}(?:,\d{3})+|\d+)(\.\d+)?\s*(%)?(\))?$", t)
    if not m or bool(m.group(1)) != bool(m.group(7)):
        return None, 0
    whole, part = m.group(4).replace(",", ""), m.group(5) or ""
    if len(whole) > 15 or (len(whole) > 1 and whole[0] == "0"):
        return None, 0  # an account or phone number, or the like
    v = float(whole + part) * (-1 if m.group(1) or m.group(2) else 1)
    if m.group(6):
        return v / 100, 3
    style = 2 if m.group(3) else 4 if "," in t and not part else 1 if "," in t else 0
    return (int(v) if v == int(v) and not part else v), style


def pdf_to_excel(src, dst):
    """A worksheet per page. (Written directly: Excel isn't needed.)"""
    import zipfile
    sheets = []
    with fitz.open(src) as doc:
        for page in doc:
            rows = page_rows(page)
            if any(any(r) for r in rows):
                sheets.append((f"Page {page.number + 1}", rows))
    if not sheets:
        raise ValueError("there's no text in it. If it's a scan, turn on Read scanned pages")
    main = "http://schemas.openxmlformats.org/spreadsheetml/2006/main"
    rel = "http://schemas.openxmlformats.org/officeDocument/2006/relationships"
    pkg = "http://schemas.openxmlformats.org/package/2006"
    top = '<?xml version="1.0" encoding="UTF-8" standalone="yes"?>\n'

    def letter(n):
        out = ""
        n += 1
        while n:
            n, d = divmod(n - 1, 26)
            out = chr(65 + d) + out
        return out
    with zipfile.ZipFile(dst, "w", zipfile.ZIP_DEFLATED) as z:
        kind = "application/vnd.openxmlformats-officedocument.spreadsheetml."
        z.writestr("[Content_Types].xml", top + f'<Types xmlns="{pkg}/content-types">'
                   '<Default Extension="rels" ContentType="application/vnd.openxmlformats-'
                   'package.relationships+xml"/><Default Extension="xml" '
                   'ContentType="application/xml"/><Override PartName="/xl/workbook.xml" '
                   f'ContentType="{kind}sheet.main+xml"/><Override PartName="/xl/styles.xml" '
                   f'ContentType="{kind}styles+xml"/>' + "".join(
                       f'<Override PartName="/xl/worksheets/sheet{n + 1}.xml" '
                       f'ContentType="{kind}worksheet+xml"/>' for n in range(len(sheets)))
                   + "</Types>")
        z.writestr("_rels/.rels", top + f'<Relationships xmlns="{pkg}/relationships">'
                   f'<Relationship Id="rId1" Type="{rel}/officeDocument" '
                   'Target="xl/workbook.xml"/></Relationships>')
        z.writestr("xl/workbook.xml", top + f'<workbook xmlns="{main}" xmlns:r="{rel}"><sheets>'
                   + "".join(f'<sheet name="{_xml(name)}" sheetId="{n + 1}" r:id="rId{n + 1}"/>'
                             for n, (name, _) in enumerate(sheets)) + "</sheets></workbook>")
        z.writestr("xl/_rels/workbook.xml.rels", top
                   + f'<Relationships xmlns="{pkg}/relationships">' + "".join(
                       f'<Relationship Id="rId{n + 1}" Type="{rel}/worksheet" '
                       f'Target="worksheets/sheet{n + 1}.xml"/>' for n in range(len(sheets)))
                   + f'<Relationship Id="rId{len(sheets) + 1}" Type="{rel}/styles" '
                   'Target="styles.xml"/></Relationships>')
        z.writestr("xl/styles.xml", top + f'<styleSheet xmlns="{main}"><numFmts count="1">'
                   '<numFmt numFmtId="164" formatCode="&quot;$&quot;#,##0.00"/></numFmts>'
                   '<fonts count="1"><font><sz val="11"/><name val="Calibri"/></font></fonts>'
                   '<fills count="2"><fill><patternFill patternType="none"/></fill><fill>'
                   '<patternFill patternType="gray125"/></fill></fills><borders count="1">'
                   '<border/></borders><cellStyleXfs count="1"><xf/></cellStyleXfs>'
                   '<cellXfs count="5">' + "".join(
                       f'<xf numFmtId="{n}" fontId="0" fillId="0" borderId="0" xfId="0" '
                       'applyNumberFormat="1"/>' for n in (0, 4, 164, 10, 3))
                   + "</cellXfs></styleSheet>")
        for n, (_, rows) in enumerate(sheets):
            wide = {}
            body = []
            for y, row in enumerate(rows):
                cells = []
                for x, text in enumerate(row):
                    if not text:
                        continue
                    if len([1 for q in row if q]) > 1:  # (a long line of its own doesn't count)
                        wide[x] = max(wide.get(x, 0), len(text))
                    at = f"{letter(x)}{y + 1}"
                    v, style = sheet_cell(text)
                    cells.append(f'<c r="{at}" s="{style}"><v>{v!r}</v></c>' if v is not None
                                 else f'<c r="{at}" t="inlineStr"><is><t xml:space="preserve">'
                                      f"{_xml(text[:32000])}</t></is></c>")
                body.append(f'<row r="{y + 1}">{"".join(cells)}</row>')
            cols = "".join(f'<col min="{x + 1}" max="{x + 1}" width="{min(60, w + 3)}" '
                           'customWidth="1"/>' for x, w in sorted(wide.items()))
            z.writestr(f"xl/worksheets/sheet{n + 1}.xml", top + f'<worksheet xmlns="{main}">'
                       + (f"<cols>{cols}</cols>" if cols else "")
                       + f"<sheetData>{''.join(body)}</sheetData></worksheet>")


_FAMILIES = []


def installed_families():
    """The font families Windows has, in lower case (from the registry: no fonts read)."""
    if not _FAMILIES:
        import re
        import winreg
        found = {"arial"}
        for root in (winreg.HKEY_LOCAL_MACHINE, winreg.HKEY_CURRENT_USER):
            try:
                key = winreg.OpenKey(root, r"SOFTWARE\Microsoft\Windows NT\CurrentVersion\Fonts")
            except OSError:
                continue
            with key:
                for i in range(winreg.QueryInfoKey(key)[1]):
                    name = re.sub(r"\s*\(.*?\)\s*$", "", winreg.EnumValue(key, i)[0])
                    for part in name.split(" & "):
                        found.add(re.sub(r"( (Bold|Italic|Light|Semibold|Semilight|Black|"
                                         r"Regular|Oblique|Condensed))+$", "",
                                         part.strip(), flags=re.I).lower())
        _FAMILIES.append(found)
    return _FAMILIES[0]


def docx_font(name, flags):
    """The font family a Word file should name for a PDF's font: its own family when
    Windows has it ("ABCDEF+TimesNewRomanPS-BoldMT" -> "Times New Roman"), else the
    nearest common one."""
    import re
    fam = re.split(r"[-,]", name.split("+")[-1])[0]
    fam = re.sub(r"(PSMT|MT|PS)$", "", fam)
    fam = re.sub(r"(Bold|Italic|Regular|Oblique)+$", "", fam) or fam
    spaced = re.sub(r"(?<=[a-z])(?=[A-Z])", " ", fam).strip()
    for f in (fam, spaced):
        if f and f.lower() in installed_families():
            return f
    return slide_font(name, flags)


def pdf_to_docx(src, dst):
    """An editable Word file, written directly (Word isn't needed). Each page becomes a
    section of its own size; its words become paragraphs with their font, size, colour,
    bold and italics, set in from the left and spaced as on the page; its pictures go in
    their places (a picture behind the words stays behind them). A page with no words (a
    scan) goes in as a picture of the page."""
    import io
    import zipfile
    import hashlib
    emu = 12700  # in a point
    media, names = [], {}  # [(file name, bytes)], {hash: relationship id}
    body = []
    pic_no = [0]

    def picture(data, ext):
        """The relationship id for a picture (each one stored once)."""
        ext = ext.lower().replace("jpg", "jpeg")
        if ext not in ("png", "jpeg", "gif", "bmp"):
            try:
                from PIL import Image
                im = Image.open(io.BytesIO(data))
                if im.mode not in ("RGB", "RGBA", "L", "LA"):
                    im = im.convert("RGBA" if "A" in im.mode else "RGB")
                buf = io.BytesIO()
                im.save(buf, "PNG")
                data, ext = buf.getvalue(), "png"
            except Exception:
                try:
                    data, ext = fitz.Pixmap(data).tobytes("png"), "png"
                except Exception:
                    return None
        h = hashlib.sha1(data).hexdigest()
        if h not in names:
            media.append((f"image{len(media) + 1}.{ext}", data))
            names[h] = f"rIdP{len(media)}"
        return names[h]

    def graphic(rid, w, h):
        pic_no[0] += 1
        n = pic_no[0]
        return (f'<wp:docPr id="{n}" name="Picture {n}"/><a:graphic><a:graphicData '
                'uri="http://schemas.openxmlformats.org/drawingml/2006/picture"><pic:pic>'
                f'<pic:nvPicPr><pic:cNvPr id="{n}" name="Picture {n}"/><pic:cNvPicPr/>'
                f'</pic:nvPicPr><pic:blipFill><a:blip r:embed="{rid}"/><a:stretch>'
                '<a:fillRect/></a:stretch></pic:blipFill><pic:spPr><a:xfrm><a:off x="0" '
                f'y="0"/><a:ext cx="{w}" cy="{h}"/></a:xfrm><a:prstGeom prst="rect">'
                '<a:avLst/></a:prstGeom></pic:spPr></pic:pic></a:graphicData></a:graphic>')

    def inline(rid, w, h):
        w, h = max(1, round(w * emu)), max(1, round(h * emu))
        return (f'<w:r><w:drawing><wp:inline distT="0" distB="0" distL="0" distR="0">'
                f'<wp:extent cx="{w}" cy="{h}"/><wp:effectExtent l="0" t="0" r="0" b="0"/>'
                + graphic(rid, w, h) + "</wp:inline></w:drawing></w:r>")

    def behind(rid, rect):
        w, h = max(1, round(rect.width * emu)), max(1, round(rect.height * emu))
        return (f'<w:r><w:drawing><wp:anchor distT="0" distB="0" distL="0" distR="0" '
                f'simplePos="0" relativeHeight="{pic_no[0] + 1}" behindDoc="1" locked="0" '
                'layoutInCell="1" allowOverlap="1"><wp:simplePos x="0" y="0"/>'
                f'<wp:positionH relativeFrom="page"><wp:posOffset>{round(rect.x0 * emu)}'
                '</wp:posOffset></wp:positionH><wp:positionV relativeFrom="page">'
                f'<wp:posOffset>{round(rect.y0 * emu)}</wp:posOffset></wp:positionV>'
                f'<wp:extent cx="{w}" cy="{h}"/><wp:effectExtent l="0" t="0" r="0" b="0"/>'
                '<wp:wrapNone/>' + graphic(rid, w, h) + "</wp:anchor></w:drawing></w:r>")

    def run(text, size, font, bold, italic, color, sup):
        import re
        props = (f'<w:rFonts w:ascii="{_xml(font)}" w:hAnsi="{_xml(font)}" '
                 f'w:cs="{_xml(font)}"/>' + ("<w:b/>" if bold else "")
                 + ("<w:i/>" if italic else "")
                 + (f'<w:color w:val="{color:06X}"/>' if color else "")
                 + f'<w:sz w:val="{size}"/><w:szCs w:val="{size}"/>'
                 + ('<w:vertAlign w:val="superscript"/>' if sup else ""))
        return (f"<w:r><w:rPr>{props}</w:rPr>" + "".join(
            "<w:br/>" if part == "\n" else "<w:tab/>" if part == "\t" else
            f'<w:t xml:space="preserve">{_xml(part)}</w:t>'
            for part in re.split(r"(\n|\t)", text) if part) + "</w:r>")

    def para(inner, before=0, ind=0, first=0, align=None, pitch=None, tabs=()):
        ppr = ((("<w:tabs>" + "".join(f'<w:tab w:val="left" w:pos="{round(t * 20)}"/>'
                                      for t in tabs) + "</w:tabs>") if tabs else "")
               + f'<w:spacing w:before="{max(0, round(before * 20))}" w:after="0"'
               + (f' w:line="{round(pitch * 20)}" w:lineRule="exact"/>' if pitch else "/>")
               + (f'<w:ind w:left="{round(ind * 20)}"'
                  + (f' w:firstLine="{round(first * 20)}"' if first > 0 else
                     f' w:hanging="{round(-first * 20)}"' if first < 0 else "") + "/>"
                  if ind or first else "")
               + (f'<w:jc w:val="{align}"/>' if align else ""))
        return f"<w:p><w:pPr>{ppr}</w:pPr>{inner}</w:p>"

    def section(r, m, cols=None, continuous=False):
        """cols: (first column's width, gap, second's width) for two columns."""
        return ("<w:sectPr>" + ('<w:type w:val="continuous"/>' if continuous else "")
                + f'<w:pgSz w:w="{round(r.width * 20)}" w:h="{round(r.height * 20)}"'
                + (' w:orient="landscape"' if r.width > r.height else "") + "/>"
                f'<w:pgMar w:top="{round(m[1] * 20)}" w:right="{round(m[2] * 20)}" '
                f'w:bottom="{round(m[3] * 20)}" w:left="{round(m[0] * 20)}" w:header="0" '
                'w:footer="0" w:gutter="0"/>'
                + (f'<w:cols w:num="2" w:space="{round(cols[1] * 20)}" w:equalWidth="0">'
                   f'<w:col w:w="{round(cols[0] * 20)}" w:space="{round(cols[1] * 20)}"/>'
                   f'<w:col w:w="{round(cols[2] * 20)}"/></w:cols>' if cols else "")
                + "</w:sectPr>")

    def style_of(s, line_spans):
        f, fl = s["font"], s["flags"]
        low = f.lower()
        return (max(2, round(s["size"] * 2)), s.get("_face") or docx_font(f, fl),
                bool(fl & 16) or any(w in low for w in ("bold", "black", "heavy")),
                bool(fl & 2) or "italic" in low or "oblique" in low, s["color"],
                bool(fl & 1) and s["size"] < 0.8 * max(x["size"] for x in line_spans))

    def runs_of(lines, box):
        """[[text, style]] for a block's lines, joined back into flowing text."""
        import re
        runs = []
        row_x1 = 0  # where the line so far ends
        for i, ln in enumerate(lines):
            lb = fitz.Rect(ln["bbox"])
            head = "".join(x["text"] for x in ln["spans"]).lstrip()
            if i and runs:  # how the line joins the one before
                prev = fitz.Rect(lines[i - 1]["bbox"])
                ends = runs[-1][0].rstrip()
                word = (head.split() or [""])[0]
                size = ln["spans"][0]["size"] if ln["spans"] else 10
                if lb.y0 < prev.y0 + prev.height * 0.5:
                    sep = " "  # beside it (a gap in the line)
                elif row_x1 + (len(word) + 1) * size * 0.6 < box.x1 - 2 or re.match(
                        "[\u2022\u25aa\u25cf\u25e6\u2013\u2014*\ufffd\uf0a7\uf0b7]|"
                        "\\d{1,2}[.)] ", head):
                    sep = "\n"  # it stopped short, or a list starts: a line of its own
                elif ends.endswith("-") and ends[-2:-1].isalpha():
                    sep = ""  # a word broken across the lines
                    runs[-1][0] = ends[:-1]
                else:
                    sep = " "
                if sep == "\n":
                    runs[-1][0] = runs[-1][0].rstrip(" ") + sep
                elif sep and not runs[-1][0].endswith((" ", "\n")):
                    runs[-1][0] += sep
            row_x1 = lb.x1 if not (i and lb.y0 < fitz.Rect(lines[i - 1]["bbox"]).y0
                                   + fitz.Rect(lines[i - 1]["bbox"]).height * 0.5) \
                else max(row_x1, lb.x1)
            for s in ln["spans"]:
                if not s["text"]:
                    continue
                if re.search("symbol|wingding|dingbat", s["font"], re.I):
                    # Word's Symbol font has no letter for these: plain Arial, and a list's
                    # dot that has no letter at all becomes one
                    s = dict(s, font="Arial", text=re.sub(
                        "[\ufffd\uf0b7\uf06c]", "\u2022",
                        re.sub("[\uf0a7\uf0d8\uf076]", "\u25aa", s["text"])))
                style = style_of(s, ln["spans"])
                text = s["text"]
                if runs and runs[-1][0].endswith("\n"):
                    text = text.lstrip(" ")
                if runs and runs[-1][1] == style:
                    runs[-1][0] += text
                else:
                    runs.append([text, style])
        if runs:
            runs[-1][0] = runs[-1][0].rstrip()
        return [x for x in runs if x[0]]

    def text_para(e, before, left, width):
        box, lines = e["box"], e["lines"]
        runs = runs_of(lines, box)
        inner = "".join(run(t, *st) for t, st in runs)
        first = fitz.Rect(lines[0]["bbox"]).x0 - box.x0
        ind = max(0, box.x0 - left)
        mid = (box.x0 + box.x1) / 2
        align = None
        if abs(mid - (left + width / 2)) < width * 0.03 and box.x0 - left > width * 0.1:
            align, ind, first = "center", 0, 0
        elif left + width - box.x1 < 6 and box.x0 - left > width * 0.4 and len(lines) < 4:
            align, ind, first = "right", 0, 0
        pitch = None
        if len(lines) > 1:
            ys = [ln["bbox"][1] for ln in lines]
            step = (ys[-1] - ys[0]) / (len(lines) - 1)
            big = max((x["size"] for ln in lines for x in ln["spans"]), default=11)
            if big * 0.95 <= step <= big * 2.5:
                pitch = step
        elif "\n" not in "".join(t for t, _ in runs):
            h = lines[0]["bbox"][3] - lines[0]["bbox"][1]
            big = max((x["size"] for x in lines[0]["spans"]), default=11)
            if big <= h <= big * 1.6:
                pitch = h  # one line: its own height (Word's own is a touch more)
        return para(inner, before=before, ind=ind, first=first if abs(first) > 4 else 0,
                    align=align, pitch=pitch)

    def row_para(row, before, left):
        """Bits on one line (a label and its box, words spread across): one line with
        tab stops where each bit starts."""
        row = sorted(row, key=lambda e: e["box"].x0)
        ind = max(0, row[0]["box"].x0 - left)
        tabs, inner = [], []
        for n, e in enumerate(row):
            runs = runs_of(e["lines"], e["box"])
            if n:
                at = max(0, e["box"].x0 - left)
                tabs.append(at)
                st = runs[0][1] if runs else style_of(e["lines"][0]["spans"][0],
                                                      e["lines"][0]["spans"])
                inner.append(run("\t", *st))
            inner.extend(run(t, *st) for t, st in runs)
        return para("".join(inner), before=before, ind=ind, tabs=tabs)

    def table_xml(e, left, width):
        tab, spans = e["tab"], e["spans"]
        cells = [c for c in tab.cells if c]
        edges = []
        for x in sorted([c[0] for c in cells] + [c[2] for c in cells]):
            if not edges or x - edges[-1] > 2:
                edges.append(x)
        k = min(1, width / max(1, edges[-1] - edges[0]))
        grid = [(b - a) * k for a, b in zip(edges, edges[1:])]

        def col(x):
            return min(range(len(edges)), key=lambda i: abs(edges[i] - x))

        def cell_style(bb):
            inside = [s for s in spans if fitz.Rect(s["bbox"]).intersects(bb)]
            if not inside:
                return (max(2, round(e["size"] * 2)), "Arial", False, False, 0, False)
            return style_of(inside[0], inside)
        rows = []
        texts = tab.extract()
        for i, row in enumerate(tab.rows):
            tcs = []
            for j, bb in enumerate(row.cells):
                if bb is None:
                    continue
                a, b = col(bb[0]), col(bb[2])
                span = max(1, b - a)
                text = (texts[i][j] if i < len(texts) and j < len(texts[i]) else "") or ""
                st = cell_style(fitz.Rect(bb))
                ps = "".join(para(run(t, *st) if t else "") for t in text.split("\n"))
                tcs.append(f'<w:tc><w:tcPr><w:tcW w:w="{round(sum(grid[a:a + span]) * 20)}" '
                           'w:type="dxa"/>' + (f'<w:gridSpan w:val="{span}"/>'
                                               if span > 1 else "")
                           + f'<w:vAlign w:val="center"/></w:tcPr>{ps or para("")}</w:tc>')
            if tcs:
                h = row.bbox[3] - row.bbox[1]
                rows.append(f'<w:tr><w:trPr><w:trHeight w:val="{round(h * 20)}" '
                            'w:hRule="atLeast"/></w:trPr>' + "".join(tcs) + "</w:tr>")
        line = '<w:{} w:val="single" w:sz="4" w:space="0" w:color="808080"/>'
        return ('<w:tbl><w:tblPr><w:tblW w:w="{}" w:type="dxa"/><w:tblInd w:w="{}" '
                'w:type="dxa"/><w:tblBorders>{}</w:tblBorders><w:tblLayout w:type="fixed"/>'
                '<w:tblCellMar><w:left w:w="60" w:type="dxa"/><w:right w:w="60" '
                'w:type="dxa"/></w:tblCellMar></w:tblPr><w:tblGrid>{}</w:tblGrid>{}</w:tbl>'
                ).format(round(sum(grid) * 20), round(max(0, edges[0] - left) * 20),
                         "".join(line.format(x) for x in ("top", "left", "bottom", "right",
                                                         "insideH", "insideV")),
                         "".join(f'<w:gridCol w:w="{round(g * 20)}"/>' for g in grid),
                         "".join(rows))

    def flow(elems, left, width, y):
        """The paragraphs (and tables) for things in one column, top to bottom."""
        out = []
        elems = sorted(elems, key=lambda e: (round(e["box"].y0), e["box"].x0))
        used = set()
        for i, e in enumerate(elems):
            if i in used:
                continue
            used.add(i)
            box = e["box"]
            before = min(72, max(0, box.y0 - y))
            if e["k"] == "p":
                rid = picture(e["image"], e["ext"])
                if rid:
                    k = min(1, width / box.width)
                    ind = max(0, min(box.x0 - left, width - box.width * k))
                    out.append(para(inline(rid, box.width * k, box.height * k),
                                    before=before, ind=ind))
            elif e["k"] == "tbl":
                if before > 2:
                    out.append(para("", before=before - 1, pitch=1))
                out.append(table_xml(e, left, width))
            else:
                row = [e]
                if len(e["lines"]) == 1:  # others on the same line: one line with tabs
                    mid = (box.y0 + box.y1) / 2
                    for j in range(i + 1, len(elems)):
                        f = elems[j]
                        if f["box"].y0 > box.y1 + 2:
                            break
                        fb = f["box"]
                        if j in used or f["k"] != "t" or len(f["lines"]) != 1 or \
                                abs((fb.y0 + fb.y1) / 2 - mid) > max(box.height,
                                                                     fb.height) * 0.5 or \
                                any(fb.x0 < g["box"].x1 and g["box"].x0 < fb.x1
                                    for g in row):
                            continue
                        row.append(f)
                        used.add(j)
                if len(row) > 1:
                    out.append(row_para(row, before, left))
                    box = fitz.Rect(box)
                    for g in row:
                        box |= g["box"]
                else:
                    out.append(text_para(e, before, left, width))
            y = max(y, box.y1) if e["k"] != "p" else box.y1
        if out and out[-1].startswith("<w:tbl>"):
            out.append(para("", pitch=1))  # (a table can't end a column or a page)
        return out, y

    def two_columns(elems, content):
        """(x where the columns part, the things above them, left, right), or None."""
        narrow = [e for e in elems if e["box"].width < content.width * 0.6]
        spans = []
        for a, b in sorted((e["box"].x0, e["box"].x1) for e in narrow):
            if spans and a <= spans[-1][1] + 1:
                spans[-1][1] = max(spans[-1][1], b)
            else:
                spans.append([a, b])
        for (a0, a1), (b0, b1) in zip(spans, spans[1:]):
            g = (a1 + b0) / 2
            if b0 - a1 < 8 or not content.x0 + content.width * 0.25 < g < \
                    content.x0 + content.width * 0.75:
                continue
            lft = [e for e in elems if e["box"].x1 <= g]
            rgt = [e for e in elems if e["box"].x0 >= g]
            cross = [e for e in elems if e["box"].x0 < g < e["box"].x1]
            if not lft or not rgt:
                continue
            tall = [sum(e["box"].height for e in side) for side in (lft, rgt)]
            prose = [any(len(e.get("lines", ())) >= 3 for e in side) for side in (lft, rgt)]
            if min(tall) < content.height * 0.25 or not all(prose):
                continue
            start = min(e["box"].y0 for e in lft + rgt)
            if any(e["box"].y1 > start + 2 for e in cross):
                continue  # something across the page among the columns: not columns
            return g, cross, lft, rgt
        return None

    with fitz.open(src) as doc:
        if doc.needs_pass:
            raise ValueError("it's locked with a password")
        sections = []  # (paragraphs, page rect, margins, columns, continuous)
        for page in doc:
            r = page.rect
            d = page.get_text("dict", flags=fitz.TEXT_PRESERVE_IMAGES
                              | fitz.TEXT_PRESERVE_WHITESPACE)
            elems, pics, all_spans = [], [], []
            for b in _turn_lines(page, d["blocks"]):
                if b["type"] == 1:
                    box = fitz.Rect(b["bbox"]) & r
                    if box.width > 3 and box.height > 3 and b.get("image"):
                        pics.append({"k": "p", "box": box, "image": b["image"],
                                     "ext": b.get("ext", "png")})
                    continue
                lines = [ln for ln in b.get("lines", ())
                         if abs(ln["dir"][0] - 1) < 0.01
                         and "".join(x["text"] for x in ln["spans"]).strip()]
                for ln in lines:
                    all_spans.extend(x for x in ln["spans"] if x["text"].strip())
                if len(lines) > 1 and all(abs(ln["bbox"][1] - lines[0]["bbox"][1]) < (
                        lines[0]["bbox"][3] - lines[0]["bbox"][1]) * 0.5 for ln in lines):
                    lines = [{"bbox": tuple(fitz.Rect(b["bbox"])), "dir": (1, 0), "spans": [
                        x for ln in sorted(lines, key=lambda q: q["bbox"][0])
                        for x in ln["spans"]]}]  # pieces of one line
                if len(lines) == 1:  # one line: split where there's a wide gap
                    bits, ln = [], lines[0]
                    for s in ln["spans"]:
                        if not s["text"]:
                            continue
                        sb = fitz.Rect(s["bbox"])
                        if bits and sb.x0 - bits[-1][-1]["bbox"][2] > max(12, s["size"] * 2):
                            bits.append([])
                        if not bits:
                            bits.append([])
                        bits[-1].append(s)
                    for bit in bits:
                        if not "".join(s["text"] for s in bit).strip():
                            continue
                        bb = fitz.Rect()
                        for s in bit:
                            bb |= fitz.Rect(s["bbox"])
                        bit[0] = dict(bit[0], text=bit[0]["text"].lstrip())
                        bit[-1] = dict(bit[-1], text=bit[-1]["text"].rstrip())
                        elems.append({"k": "t", "box": bb, "lines": [
                            {"bbox": tuple(bb), "dir": (1, 0), "spans": bit}]})
                elif lines:
                    elems.append({"k": "t", "box": fitz.Rect(b["bbox"]), "lines": lines})
            try:  # form fields: their values, or a line to write on, or a tick box
                for wd in page.widgets() or ():
                    wr = wd.rect & r
                    if wr.is_empty:
                        continue
                    v = wd.field_value
                    t = wd.field_type
                    size = min(12, max(7, (wd.text_fontsize or 0) or wr.height * 0.6))
                    face = None
                    if t in (fitz.PDF_WIDGET_TYPE_CHECKBOX, fitz.PDF_WIDGET_TYPE_RADIOBUTTON):
                        on = v not in (None, False, "", "Off")
                        text = ("☒" if on else "☐") if \
                            t == fitz.PDF_WIDGET_TYPE_CHECKBOX else ("◉" if on else "○")
                        face, size = "Segoe UI Symbol", min(14, max(8, wr.height * 0.85))
                    elif t in (fitz.PDF_WIDGET_TYPE_TEXT, fitz.PDF_WIDGET_TYPE_COMBOBOX,
                               fitz.PDF_WIDGET_TYPE_LISTBOX):
                        text = str(v).strip() if v else \
                            "_" * max(3, int(wr.width / (size * 0.556)))
                    else:
                        continue
                    s = {"text": text, "size": size, "font": face or "Arial", "flags": 0,
                         "color": 0, "bbox": tuple(wr), "_face": face}
                    elems.append({"k": "t", "box": wr, "lines": [
                        {"bbox": tuple(wr), "dir": (1, 0), "spans": [s]}]})
            except Exception:
                pass
            try:  # tables drawn with lines: Word tables
                found = page.find_tables().tables if elems else []
            except Exception:
                found = []
            for tab in found:
                tb = fitz.Rect(tab.bbox)
                if tab.row_count < 2 or tab.col_count < 2 or not any(
                        any(c for c in row) for row in tab.extract()):
                    continue
                inside = [e for e in elems if e["k"] == "t" and tb.contains(
                    fitz.Point((e["box"].x0 + e["box"].x1) / 2, (e["box"].y0 + e["box"].y1) / 2))]
                sizes = sorted(s["size"] for s in all_spans
                               if tb.contains(fitz.Rect(s["bbox"]).tl + (1, 1)))
                elems = [e for e in elems if not any(e is x for x in inside)]
                elems.append({"k": "tbl", "box": tb, "tab": tab,
                              "size": sizes[len(sizes) // 2] if sizes else 10,
                              "spans": [s for s in all_spans
                                        if tb.intersects(fitz.Rect(s["bbox"]))]})
            texts = [e for e in elems if e["k"] == "t"]
            if not elems:  # a scan or a drawing: a picture of the page
                pix = page.get_pixmap(dpi=150 if max(r.width, r.height) < 2000 else 72)
                rid = picture(pix.tobytes("jpeg", jpg_quality=85)
                              if not pix.alpha else pix.tobytes("png"), "jpeg"
                              if not pix.alpha else "png")
                k = min(1, (r.height - 14) / r.height)  # (room for the paragraph mark)
                sections.append(([para(inline(rid, r.width * k, r.height * k) if rid else "",
                                       align="center")], r, (0, 0, 0, 0), None, False))
                continue
            content = fitz.Rect()
            for e in elems + pics:
                content |= e["box"]
            # (the bottom margin is kept small: Word's lines can come out a touch taller,
            # and a line or two spilling over would leave a nearly empty page)
            m = [min(72, max(18, content.x0 - 2)), min(72, max(14, content.y0 - 2)),
                 min(72, max(18, r.x1 - content.x1 - 2)), 6]
            left, width = m[0], r.width - m[0] - m[2]
            # a picture under words (a background, or a page with a picture across it)
            back = [p for p in pics
                    if any(p["box"].intersects(t["box"]) and (p["box"] & t["box"]).get_area()
                           > t["box"].get_area() * 0.5 for t in texts)]
            if back and all(p["box"].get_area() > r.get_area() * 0.8 for p in back):
                try:  # a scan with invisible words over it (read by OCR): the words only
                    if all(s.get("type") == 3 for s in page.get_texttrace()):
                        back = []
                        pics = []
                except Exception:
                    pass
            anchors = "".join(behind(rid, p["box"]) for p in back
                              for rid in [picture(p["image"], p["ext"])] if rid)
            elems += [p for p in pics if not any(p is q for q in back)]
            cols = two_columns(elems, content)
            if cols:
                g, above, lft, rgt = cols
                lx1 = max(e["box"].x1 for e in lft)
                rx0 = min(e["box"].x0 for e in rgt)
                gap = max(6, rx0 - lx1)
                lw = max(36, lx1 - left)
                rw = max(36, width - lw - gap)
                out, y = flow(above, left, width, m[1]) if above else ([], m[1])
                if out:
                    sections.append((out, r, m, None, False))
                out_l, _ = flow(lft, left, lw, y)
                out_r, _ = flow(rgt, left + lw + gap, rw, y)
                if out_r:  # the right column starts with a column break
                    out_r[0] = out_r[0].replace("</w:pPr>", '</w:pPr><w:r><w:br '
                                                'w:type="column"/></w:r>', 1) \
                        if out_r[0].startswith("<w:p>") else \
                        para('<w:r><w:br w:type="column"/></w:r>', pitch=1) + out_r[0]
                sections.append((out_l + out_r or [para("")], r, m, (lw, gap, rw),
                                 bool(out)))
            else:
                out, _ = flow(elems, left, width, m[1])
                sections.append((out or [para("")], r, m, None, False))
            if anchors:  # the pictures behind the words ride on the page's first paragraph
                for n, s in enumerate(sections):
                    if s[1] is r:
                        first = s[0]
                        at = next((i for i, x in enumerate(first) if x.startswith("<w:p>")), None)
                        if at is None:
                            first.insert(0, para(anchors))
                        else:
                            first[at] = first[at].replace("</w:pPr>", "</w:pPr>" + anchors, 1)
                        break
        if not sections:
            raise ValueError("it has no pages")

    for i, (out, r, m, cols, cont) in enumerate(sections):
        if i < len(sections) - 1:  # a section ends on its last paragraph
            if not out[-1].startswith("<w:p>"):
                out.append(para("", pitch=1))
            out[-1] = out[-1].replace("</w:pPr>", section(r, m, cols, cont) + "</w:pPr>", 1)
        body.extend(out)
    last = sections[-1]
    last_sect = section(last[1], last[2], last[3], last[4])
    w = "http://schemas.openxmlformats.org/wordprocessingml/2006/main"
    rel = "http://schemas.openxmlformats.org/officeDocument/2006/relationships"
    pkg = "http://schemas.openxmlformats.org/package/2006"
    top = '<?xml version="1.0" encoding="UTF-8" standalone="yes"?>\n'
    kind = "application/vnd.openxmlformats-officedocument.wordprocessingml."
    with zipfile.ZipFile(dst, "w", zipfile.ZIP_DEFLATED) as z:
        z.writestr("[Content_Types].xml", top + f'<Types xmlns="{pkg}/content-types">'
                   '<Default Extension="rels" ContentType="application/vnd.openxmlformats-'
                   'package.relationships+xml"/><Default Extension="xml" '
                   'ContentType="application/xml"/>' + "".join(
                       f'<Default Extension="{e}" ContentType="image/{e}"/>'
                       for e in ("png", "jpeg", "gif", "bmp"))
                   + '<Override PartName="/word/document.xml" '
                   f'ContentType="{kind}document.main+xml"/><Override '
                   f'PartName="/word/styles.xml" ContentType="{kind}styles+xml"/></Types>')
        z.writestr("_rels/.rels", top + f'<Relationships xmlns="{pkg}/relationships">'
                   f'<Relationship Id="rId1" Type="{rel}/officeDocument" '
                   'Target="word/document.xml"/></Relationships>')
        z.writestr("word/_rels/document.xml.rels", top
                   + f'<Relationships xmlns="{pkg}/relationships">'
                   f'<Relationship Id="rIdS" Type="{rel}/styles" Target="styles.xml"/>'
                   + "".join(f'<Relationship Id="rIdP{n + 1}" Type="{rel}/image" '
                             f'Target="media/{name}"/>' for n, (name, _) in enumerate(media))
                   + "</Relationships>")
        z.writestr("word/styles.xml", top + f'<w:styles xmlns:w="{w}"><w:docDefaults>'
                   '<w:rPrDefault><w:rPr><w:rFonts w:ascii="Calibri" w:hAnsi="Calibri" '
                   'w:cs="Calibri"/><w:sz w:val="22"/><w:szCs w:val="22"/><w:lang '
                   'w:val="en-US"/></w:rPr></w:rPrDefault><w:pPrDefault><w:pPr><w:spacing '
                   'w:after="0" w:line="240" w:lineRule="auto"/></w:pPr></w:pPrDefault>'
                   '</w:docDefaults><w:style w:type="paragraph" w:default="1" '
                   'w:styleId="Normal"><w:name w:val="Normal"/><w:qFormat/></w:style>'
                   '</w:styles>')
        for name, data in media:
            z.writestr(f"word/media/{name}", data)
        z.writestr("word/document.xml", top + f'<w:document xmlns:w="{w}" xmlns:r="{rel}" '
                   'xmlns:wp="http://schemas.openxmlformats.org/drawingml/2006/'
                   'wordprocessingDrawing" xmlns:a="http://schemas.openxmlformats.org/'
                   'drawingml/2006/main" xmlns:pic="http://schemas.openxmlformats.org/'
                   'drawingml/2006/picture"><w:body>' + "".join(body)
                   + last_sect + "</w:body></w:document>")


def read_pdf(src):
    """A PDF as flowing text and pictures: [("h1" | "h2" | "p", html) or
    ("img", (bytes, ext))], for web pages and e-books."""
    import re
    out, sizes = [], {}
    with fitz.open(src) as doc:
        pages = [p.get_text("dict", sort=True, flags=fitz.TEXT_PRESERVE_IMAGES
                            | fitz.TEXT_PRESERVE_WHITESPACE) for p in doc]
        for d in pages:
            for b in d["blocks"]:
                for line in b.get("lines", ()):
                    for x in line["spans"]:
                        n = round(x["size"])
                        sizes[n] = sizes.get(n, 0) + len(x["text"].strip())
        body = max(sizes, key=sizes.get) if sizes else 11
        for page, d in zip(doc, pages):
            if not page.get_text().strip():  # a scan or a drawing: the page as a picture
                if d["blocks"] or page.get_drawings():
                    out.append(("img", (page.get_pixmap(dpi=130).tobytes("jpeg"), "jpeg")))
                continue
            for b in d["blocks"]:
                if b["type"] == 1:
                    r = fitz.Rect(b["bbox"])
                    if r.width < 24 or r.height < 24:
                        continue
                    data, ext = b["image"], b["ext"]
                    if ext not in ("png", "jpeg", "jpg", "gif"):
                        try:
                            data, ext = fitz.Pixmap(data).tobytes("png"), "png"
                        except Exception:
                            continue
                    out.append(("img", (data, "jpeg" if ext == "jpg" else ext)))
                    continue
                y = b["bbox"][1] / max(1, page.rect.height)
                plain = "".join(x["text"] for line in b["lines"] for x in line["spans"])
                if (y > 0.92 or y < 0.06) and re.match(r"^\W*(page\s*)?\d+(\s*(of|/)\s*\d+)?"
                                                       r"\W*$", plain, re.I):
                    continue  # a page number
                text, big, heavy = "", 0, True
                for line in b["lines"]:
                    part = ""
                    for x in line["spans"]:
                        t = _xml(x["text"])
                        if x["text"].strip():
                            big = max(big, x["size"])
                            heavy = heavy and bool(x["flags"] & 16)
                            t = f"<b>{t}</b>" if x["flags"] & 16 else t
                            t = f"<i>{t}</i>" if x["flags"] & 2 else t
                        part += t
                    if re.search(r"[a-z]-$", text) and re.match(r"[a-z]", part):
                        text = text[:-1] + part  # a word split over two lines
                    else:
                        text += ("\n" if text else "") + part
                text = re.sub("</b>(\\s*)<b>|</i>(\\s*)<i>",
                              lambda m: m.group(1) or m.group(2) or "", text).strip()
                if not plain.strip():
                    continue
                kind = "p"
                if len(plain) < 160:
                    kind = "h1" if big > body * 1.5 else "h2" if big > body * 1.15 or (
                        heavy and len(plain) < 80) else "p"
                out.append((kind, text))
    if not out:
        raise ValueError("there's nothing in it")
    return out


BOOK_CSS = ("body{font-family:Georgia,serif;line-height:1.55;max-width:44em;margin:2em auto;"
            "padding:0 1.2em}h1,h2{font-family:'Segoe UI',Arial,sans-serif;line-height:1.25}"
            "img{max-width:100%;height:auto}p{margin:0 0 .9em}")


def pdf_to_web(src, dst):
    """One web page with everything in it, pictures too."""
    import base64
    body = []
    for kind, x in read_pdf(src):
        body.append(f'<p><img alt="" src="data:image/{x[1]};base64,'
                    f'{base64.b64encode(x[0]).decode()}"></p>' if kind == "img"
                    else f"<{kind}>{x}</{kind}>")
    with open(dst, "w", encoding="utf-8") as f:
        f.write('<!DOCTYPE html>\n<html><head><meta charset="utf-8"><meta name="viewport" '
                f'content="width=device-width,initial-scale=1"><title>{_xml(stem(src))}</title>'
                f"<style>{BOOK_CSS}</style></head>\n<body>\n" + "\n".join(body)
                + "\n</body></html>\n")


def pdf_to_book(src, dst):
    """An e-book (EPUB 3) whose words flow to fit the reader's screen."""
    import re
    import uuid
    import zipfile
    parts, chapters = read_pdf(src), []
    with fitz.open(src) as doc:
        meta = doc.metadata or {}
    title = (meta.get("title") or "").strip() or stem(src)
    for kind, x in parts:  # a new chapter at each big heading, and every so often anyway
        if not chapters or len(chapters[-1]) > 400 or (
                kind == "h1" and any(k != "h1" for k, _ in chapters[-1])):
            chapters.append([])
        chapters[-1].append((kind, x))
    pics, names = {}, []
    with zipfile.ZipFile(dst, "w") as z:
        z.writestr("mimetype", "application/epub+zip", zipfile.ZIP_STORED)

        def put(name, text):
            z.writestr(name, text, zipfile.ZIP_DEFLATED)
        put("META-INF/container.xml", '<?xml version="1.0"?><container version="1.0" xmlns='
            '"urn:oasis:names:tc:opendocument:xmlns:container"><rootfiles><rootfile '
            'full-path="book/book.opf" media-type="application/oebps-package+xml"/>'
            "</rootfiles></container>")
        page = ('<?xml version="1.0" encoding="utf-8"?>\n<html xmlns="http://www.w3.org/1999/'
                'xhtml" xmlns:epub="http://www.idpf.org/2007/ops"><head><title>%s</title>'
                '<link rel="stylesheet" href="book.css"/></head><body>%s</body></html>')
        for n, ch in enumerate(chapters):
            body = []
            for kind, x in ch:
                if kind == "img":
                    if x[0] not in pics:
                        pics[x[0]] = f"p{len(pics) + 1}.{x[1]}"
                        z.writestr("book/" + pics[x[0]], x[0])
                    body.append(f'<p><img alt="" src="{pics[x[0]]}"/></p>')
                else:
                    body.append(f"<{kind}>{x}</{kind}>")
            head = next((x for k, x in ch if k in ("h1", "h2")), "")
            head = re.sub(r"<[^>]+>", "", head).replace("\n", " ") or f"Part {n + 1}"
            names.append(head)
            put(f"book/c{n + 1}.xhtml", page % (head, "\n".join(body)))
        put("book/book.css", BOOK_CSS.replace("max-width:44em;margin:2em auto;padding:0 1.2em",
                                              "margin:0"))
        put("book/nav.xhtml", page % (_xml(title), '<nav epub:type="toc"><ol>' + "".join(
            f'<li><a href="c{n + 1}.xhtml">{h}</a></li>' for n, h in enumerate(names))
            + "</ol></nav>"))
        import time
        who = (meta.get("author") or "").strip()
        put("book/book.opf", '<?xml version="1.0" encoding="utf-8"?><package version="3.0" '
            'xmlns="http://www.idpf.org/2007/opf" unique-identifier="id"><metadata xmlns:dc='
            f'"http://purl.org/dc/elements/1.1/"><dc:identifier id="id">urn:uuid:{uuid.uuid4()}'
            f"</dc:identifier><dc:title>{_xml(title)}</dc:title><dc:language>en</dc:language>"
            + (f"<dc:creator>{_xml(who)}</dc:creator>" if who else "")
            + f'<meta property="dcterms:modified">{time.strftime("%Y-%m-%dT%H:%M:%SZ")}</meta>'
            '</metadata><manifest><item id="nav" href="nav.xhtml" properties="nav" '
            'media-type="application/xhtml+xml"/><item id="css" href="book.css" '
            'media-type="text/css"/>' + "".join(
                f'<item id="c{n + 1}" href="c{n + 1}.xhtml" '
                'media-type="application/xhtml+xml"/>' for n in range(len(chapters)))
            + "".join(f'<item id="i{n}" href="{f}" media-type="image/{f.split(".")[1]}"/>'
                      for n, f in enumerate(pics.values()))
            + "</manifest><spine>" + "".join(f'<itemref idref="c{n + 1}"/>'
                                             for n in range(len(chapters)))
            + "</spine></package>")


# what "PDF to Word" and "PDF to text" can make: {choice: (label, file ending, hint)}
OFFICE_KINDS = {"DOCX": ("Word", ".docx", "An editable document"),
                "XLSX": ("Excel", ".xlsx", "Tables and numbers"),
                "PPTX": ("PowerPoint", ".pptx", "A slide for each page")}
TEXT_KINDS = {"TXT": ("Text", ".txt", "Just the words"),
              "HTML": ("Web page", ".html", "Opens in a browser"),
              "EPUB": ("E-book", ".epub", "For Kindle and other readers")}


# --------------------------------------------------------------------------
# conversion functions - each returns an open fitz.Document
# --------------------------------------------------------------------------

# Page sizes in points (1/72 inch), portrait. The common printer/scanner list.
_IN, _MM = 72.0, 72.0 / 25.4
PAPER_SIZES = {
    "Letter": (8.5 * _IN, 11 * _IN),
    "Legal": (8.5 * _IN, 14 * _IN),
    "Tabloid": (11 * _IN, 17 * _IN),
    "Executive": (7.25 * _IN, 10.5 * _IN),
    "Statement": (5.5 * _IN, 8.5 * _IN),
    "A3": (297 * _MM, 420 * _MM),
    "A4": (210 * _MM, 297 * _MM),
    "A5": (148 * _MM, 210 * _MM),
    "A6": (105 * _MM, 148 * _MM),
    "B4 (JIS)": (257 * _MM, 364 * _MM),
    "B5 (JIS)": (182 * _MM, 257 * _MM),
    "Envelope #10": (4.125 * _IN, 9.5 * _IN),
    "Envelope DL": (110 * _MM, 220 * _MM),
    "Envelope C5": (162 * _MM, 229 * _MM),
    "Photo 4×6": (4 * _IN, 6 * _IN),
    "Photo 5×7": (5 * _IN, 7 * _IN),
    "Photo 8×10": (8 * _IN, 10 * _IN),
}
# shown in the page-size picker's "More" list: (value, detail); None = heading
PAPER_MORE = [
    (None, "US sizes"),
    ("Tabloid", "11 × 17 in"), ("Executive", "7.25 × 10.5 in"),
    ("Statement", "5.5 × 8.5 in"),
    (None, "International"),
    ("A3", "297 × 420 mm"), ("A5", "148 × 210 mm"), ("A6", "105 × 148 mm"),
    ("B4 (JIS)", "257 × 364 mm"), ("B5 (JIS)", "182 × 257 mm"),
    (None, "Envelopes"),
    ("Envelope #10", "4.125 × 9.5 in"), ("Envelope DL", "110 × 220 mm"),
    ("Envelope C5", "162 × 229 mm"),
    (None, "Photo"),
    ("Photo 4×6", "4 × 6 in"), ("Photo 5×7", "5 × 7 in"), ("Photo 8×10", "8 × 10 in"),
]


def paper_rect(paper):
    """A portrait page rectangle for a size name (Letter if unknown)."""
    w, h = PAPER_SIZES.get(paper, PAPER_SIZES["Letter"])
    return fitz.Rect(0, 0, w, h)


def photo_jpeg(path):
    """A HEIC, AVIF or ordinary WebP photo as a JPEG, for a PDF (which can't hold those; kept
    lossless, four photos made a 130 MB file). None for anything else, or a see-through one."""
    import io
    ext = os.path.splitext(path)[1].lower()
    if ext not in (".heic", ".heif", ".hif", ".avif", ".webp") or _crop_key(path) in CROPS:
        return None
    if ext == ".webp":
        with open(path, "rb") as f:
            if f.read(16)[12:] != b"VP8 ":  # (lossless or see-through: those stay as they are)
                return None
    im = single_picture(path)
    if im is None or im.mode == "RGBA":
        return None
    b = io.BytesIO()
    im.save(b, "JPEG", quality=95)
    return b.getvalue()


def _pillow_to_pdf_bytes(im, as_jpeg):
    import io
    buf = io.BytesIO()
    if as_jpeg:
        im.convert("RGB").save(buf, format="JPEG", quality=95)
        kind = "jpeg"
    else:
        if im.mode not in ("RGB", "RGBA", "L", "LA"):
            im = im.convert("RGBA" if "transparency" in im.info else "RGB")
        im.save(buf, format="PNG")
        kind = "png"
    with fitz.open(stream=buf.getvalue(), filetype=kind) as img:
        return img.convert_to_pdf()


def image_to_pdf_doc(path, paper, jpeg=None):
    """Picture -> PDF. Phone photos are turned upright (EXIF), small pictures are
    never blown up past their real size, and everything is centred."""
    pdf_bytes = None
    jpeg = jpeg or photo_jpeg(path)
    if jpeg:
        with fitz.open(stream=jpeg, filetype="jpeg") as img:
            return place_on_paper(fitz.open("pdf", img.convert_to_pdf()), paper)
    if _crop_key(path) in CROPS:
        pic = single_picture(path)
        if pic is not None:
            pdf_bytes = _pillow_to_pdf_bytes(
                pic, os.path.splitext(path)[1].lower() in (".jpg", ".jpeg", ".jfif", ".heic"))
            return place_on_paper(fitz.open("pdf", pdf_bytes), paper)
    try:
        from PIL import Image, ImageOps
        with Image.open(path) as im:
            orient = im.getexif().get(0x0112, 1) if hasattr(im, "getexif") else 1
            if orient not in (None, 1) and getattr(im, "n_frames", 1) == 1:
                pdf_bytes = _pillow_to_pdf_bytes(ImageOps.exif_transpose(im),
                                                 im.format == "JPEG")
    except Exception:
        pass
    if pdf_bytes is None:
        try:
            with fitz.open(path) as img:  # keeps JPEGs as-is, all TIFF pages
                pdf_bytes = img.convert_to_pdf()
        except Exception:
            # formats MuPDF can't read (ICO, TGA, some WebP...): go through Pillow
            from PIL import Image
            with Image.open(path) as im:
                im.load()
                pdf_bytes = _pillow_to_pdf_bytes(im, False)
    return place_on_paper(fitz.open("pdf", pdf_bytes), paper)


def place_on_paper(src, paper):
    """Centre each page of `src` on a page of the chosen paper size (turned
    landscape for wide pages). Auto keeps each page's own size."""
    if paper in ("Auto", "Fit to image"):
        return src
    out = fitz.open()
    photo = paper.startswith("Photo")
    for page in src:
        r = page.rect
        size = paper_rect(paper)
        if r.width > r.height:  # landscape image -> landscape page
            size = fitz.Rect(0, 0, size.height, size.width)
        new = out.new_page(width=size.width, height=size.height)
        margin = 0 if photo else 36  # photo paper: edge to edge
        box = size + (margin, margin, -margin, -margin)
        # shrink big pictures to fit; leave small ones at their real size
        # (photo paper is always filled)
        scale = min(box.width / r.width, box.height / r.height)
        if not photo:
            scale = min(scale, 1.0)
        w, h = r.width * scale, r.height * scale
        cx, cy = (box.x0 + box.x1) / 2, (box.y0 + box.y1) / 2
        new.show_pdf_page(fitz.Rect(cx - w / 2, cy - h / 2, cx + w / 2, cy + h / 2),
                          src, page.number, keep_proportion=True)
    src.close()
    return out


def html_to_pdf_doc(html_text, paper, base_dir=None):
    import io
    buf = io.BytesIO()
    mediabox = paper_rect(paper)
    where = mediabox + (54, 54, -54, -54)
    archive = fitz.Archive(base_dir) if base_dir else None
    story = fitz.Story(html=html_text, archive=archive)
    writer = fitz.DocumentWriter(buf)
    more = 1
    while more:
        dev = writer.begin_page(mediabox)
        more, _ = story.place(where)
        story.draw(dev)
        writer.end_page()
    writer.close()
    return fitz.open("pdf", buf.getvalue())


def _ui_fonts():
    """(regular, bold) fitz.Font objects with wide Unicode coverage."""
    fonts = []
    for name, fallback in (("segoeui.ttf", "helv"), ("segoeuib.ttf", "hebo")):
        p = os.path.join(os.environ.get("WINDIR", r"C:\Windows"), "Fonts", name)
        try:
            fonts.append(fitz.Font(fontfile=p) if os.path.exists(p) else fitz.Font(fallback))
        except Exception:
            fonts.append(fitz.Font(fallback))
    return fonts


def _wrap_to_width(text, font, size, width):
    """Greedy word wrap by measured width (breaks long words too)."""
    out = []
    for para in str(text).replace("\r", "").split("\n"):
        line = ""
        for word in para.split(" "):
            cand = (line + " " + word) if line else word
            if font.text_length(cand, size) <= width:
                line = cand
                continue
            if line:
                out.append(line)
            line = ""
            while font.text_length(word, size) > width and len(word) > 1:
                cut = len(word) - 1
                while cut > 1 and font.text_length(word[:cut], size) > width:
                    cut -= 1
                out.append(word[:cut])
                word = word[cut:]
            line = word
        out.append(line)
    return out or [""]


def table_to_pdf_doc(path, paper):
    """CSV/TSV -> a real table: fitted columns, wrapped cells, header repeated
    on every page, gridlines; landscape when there are many columns."""
    import csv
    import io
    text = read_text(path)
    if path.lower().endswith(".tsv"):
        delim = "\t"
    else:
        try:
            delim = csv.Sniffer().sniff(text[:20000], delimiters=",;\t|").delimiter
        except csv.Error:
            delim = ","
    rows = [r for r in csv.reader(io.StringIO(text), delimiter=delim)]
    rows = [r for r in rows if any(c.strip() for c in r)] or [[""]]
    ncols = max(len(r) for r in rows)
    rows = [r + [""] * (ncols - len(r)) for r in rows]

    reg, bold = _ui_fonts()
    rect = paper_rect(paper if paper in PAPER_SIZES else "Letter")
    if ncols > 5:  # wide tables read better sideways
        rect = fitz.Rect(0, 0, rect.height, rect.width)
    margin, pad = 36, 4
    avail = rect.width - 2 * margin
    fs = 9 if ncols <= 8 else (8 if ncols <= 14 else 7)
    lead = fs * 1.3

    # natural column widths from the content, capped, then fitted to the page
    nat = []
    for c in range(ncols):
        w = max(reg.text_length(r[c][:200], fs) for r in rows[1:]) if len(rows) > 1 else 0
        w = max(w, bold.text_length(rows[0][c], fs))
        nat.append(min(max(w + 2 * pad, 28), 260))
    total = sum(nat)
    widths = [w * avail / total for w in nat] if total > avail else nat
    table_w = sum(widths)
    x0 = margin + (avail - table_w) / 2  # centred on the page

    def cell_lines(row, font):
        return [_wrap_to_width(row[c], font, fs, widths[c] - 2 * pad) for c in range(ncols)]

    doc = fitz.open()
    grid = (0.80, 0.82, 0.86)
    head_fill = (0.91, 0.93, 0.96)
    header = cell_lines(rows[0], bold)
    head_h = max(len(l) for l in header) * lead + 2 * pad
    page = tw = y = None

    def new_page():
        nonlocal page, tw, y
        if page is not None:
            tw.write_text(page)
        page = doc.new_page(width=rect.width, height=rect.height)
        tw = fitz.TextWriter(page.rect)
        y = margin
        draw_row(header, bold, head_h, head_fill)

    def draw_row(lines, font, h, fill=None):
        nonlocal y
        x = x0
        for c in range(ncols):
            r = fitz.Rect(x, y, x + widths[c], y + h)
            page.draw_rect(r, color=grid, fill=fill, width=0.5)
            ty = y + pad + fs
            for ln in lines[c]:
                tw.append((x + pad, ty), ln, font=font, fontsize=fs)
                ty += lead
            x += widths[c]
        y += h

    new_page()
    for row in rows[1:]:
        lines = cell_lines(row, reg)
        h = max(len(l) for l in lines) * lead + 2 * pad
        if y + h > rect.height - margin:
            new_page()
        draw_row(lines, reg, h)
    tw.write_text(page)
    return doc


def read_text(path):
    with open(path, "rb") as f:
        raw = f.read()
    if raw[:2] in (b"\xff\xfe", b"\xfe\xff"):
        return raw.decode("utf-16", errors="replace")
    for enc in ("utf-8-sig", "cp1252"):
        try:
            return raw.decode(enc)
        except UnicodeDecodeError:
            continue
    return raw.decode("latin-1")


def _mono_font():
    windir = os.environ.get("WINDIR", r"C:\Windows")
    # Lucida Console first: Consolas/Courier New make copied spaces come out
    # as non-breaking spaces in MuPDF-written PDFs
    for name in ("lucon.ttf", "consola.ttf"):
        p = os.path.join(windir, "Fonts", name)
        if os.path.exists(p):
            return fitz.Font(fontfile=p)
    return fitz.Font("cour")


def text_to_pdf_doc(path, paper, fontsize=10):
    """Plain text -> PDF with a monospace font, wrapped and paginated by hand
    (MuPDF's HTML layout drops text with some style combinations)."""
    import textwrap
    font = _mono_font()
    rect = paper_rect(paper)
    margin = 54
    leading = fontsize * 1.25
    cols = max(20, int((rect.width - 2 * margin) / font.text_length("M", fontsize)))
    rows = max(10, int((rect.height - 2 * margin) / leading))

    out_lines = []
    for line in read_text(path).replace("\t", "    ").splitlines() or [""]:
        line = line.rstrip()
        out_lines.extend(textwrap.wrap(line, cols, replace_whitespace=False,
                                       break_on_hyphens=False) or [""])

    doc = fitz.open()
    for start in range(0, max(1, len(out_lines)), rows):
        page = doc.new_page(width=rect.width, height=rect.height)
        tw = fitz.TextWriter(page.rect)
        y = margin + fontsize
        for text in out_lines[start:start + rows]:
            if text:
                tw.append((margin, y), text, font=font, fontsize=fontsize)
            y += leading
        tw.write_text(page)
    doc.subset_fonts()
    return doc


def file_to_pdf_doc(path, paper, office, jpeg=None):
    ext = os.path.splitext(path)[1].lower()
    if ext == ".pdf":
        return fitz.open(path)
    if ext in IMAGE_EXT:
        return image_to_pdf_doc(path, paper, jpeg)
    if ext in TEXT_EXT:
        return text_to_pdf_doc(path, paper)
    if ext in TABLE_EXT:
        return table_to_pdf_doc(path, paper)
    if ext in MUPDF_EXT:
        with fitz.open(path) as src:
            if src.is_reflowable:  # e-books: lay out on the chosen paper size
                r = paper_rect(paper if paper in PAPER_SIZES else "Letter")
                src.layout(width=r.width, height=r.height, fontsize=11)
            pdf = fitz.open("pdf", src.convert_to_pdf())
        if ext in (".svg", ".cbz"):  # drawings and comic pages: centre on the paper
            return place_on_paper(pdf, paper)
        return pdf
    if ext in HTML_EXT:
        return html_to_pdf_doc(read_text(path), paper, os.path.dirname(path))
    if ext in WORD_EXT | EXCEL_EXT | PPT_EXT:
        tmp = os.path.join(tempfile.gettempdir(),
                           f"fpc_{os.getpid()}_{threading.get_ident()}.pdf")
        if ext in WORD_EXT:
            office.word_to_pdf(path, tmp)
        elif ext in EXCEL_EXT:
            office.excel_to_pdf(path, tmp)
        else:
            office.ppt_to_pdf(path, tmp)
        with open(tmp, "rb") as f:
            data = f.read()
        os.remove(tmp)
        return fitz.open("pdf", data)
    raise RuntimeError(f"Unsupported file type: {ext}")


def shrink_images(doc, max_px=1600, quality=75):
    """Re-encode big images as smaller JPEGs. Skips images with transparency."""
    from PIL import Image
    import io
    done = set()
    for page in doc:
        for info in page.get_images(full=True):
            xref, smask = info[0], info[1]
            if xref in done or smask:
                continue
            done.add(xref)
            try:
                old_len = len(doc.xref_stream_raw(xref) or b"")
                pix = fitz.Pixmap(doc, xref)
                if pix.n - pix.alpha >= 4:  # CMYK -> RGB
                    pix = fitz.Pixmap(fitz.csRGB, pix)
                if pix.alpha:
                    continue
                if max(pix.width, pix.height) < 600 and old_len < 100_000:
                    continue
                mode = "L" if pix.n == 1 else "RGB"
                im = Image.frombytes(mode, (pix.width, pix.height), pix.samples)
                im.thumbnail((max_px, max_px), Image.LANCZOS)
                buf = io.BytesIO()
                im.save(buf, format="JPEG", quality=quality, optimize=True)
                if buf.tell() < old_len * 0.9:
                    page.replace_image(xref, stream=buf.getvalue())
            except Exception:
                continue  # leave any odd image untouched


MAX_IMAGE_SIDE = 65000          # JPEG can't go past 65,535 px on a side
MAX_IMAGE_PIXELS = 300_000_000  # ~900 MB of RAM while building; keeps it safe


def pages_to_single_image(doc, dpi, dst, grey=False):
    """Render every page and stack them top-to-bottom into one image, with a
    thin grey gap between pages. Lowers the dpi if the result would be too
    big. Returns the dpi actually used."""
    from PIL import Image

    def layout(d):
        z = d / 72.0
        sizes = [(int(p.rect.width * z + 0.5), int(p.rect.height * z + 0.5)) for p in doc]
        gap = max(6, d // 12)
        return sizes, gap, max(w for w, _ in sizes), \
            sum(h for _, h in sizes) + gap * (len(sizes) - 1)

    max_side = _MAX_SIDE.get(os.path.splitext(dst)[1].lower(), MAX_IMAGE_SIDE)
    used = dpi
    sizes, gap, width, height = layout(used)
    while (height > max_side or width > max_side
           or width * height > MAX_IMAGE_PIXELS) and used > 12:
        scale = min(max_side / max(width, height),
                    (MAX_IMAGE_PIXELS / float(width * height)) ** 0.5)
        used = max(12, int(used * min(scale, 0.98)))
        sizes, gap, width, height = layout(used)

    sheet = Image.new("RGB", (width, height), (229, 231, 235))  # gap colour
    y = 0
    for page in doc:
        pix = page.get_pixmap(dpi=used, alpha=False)
        im = Image.frombytes("RGB", (pix.width, pix.height), pix.samples)
        sheet.paste(im, ((width - pix.width) // 2, y))
        y += pix.height + gap
    sheet.info["dpi"] = (used, used)
    save_image(finish_picture(sheet, 0, grey), dst)
    return used


# picture formats "To images" can write: picker value -> (label, file extension)
IMG_FORMATS = {"PNG": ("PNG", ".png"), "JPG": ("JPG", ".jpg"), "WEBP": ("WebP", ".webp"),
               "TIFF": ("TIFF", ".tif"), "BMP": ("BMP", ".bmp"), "GIF": ("GIF", ".gif"),
               "HEIC": ("HEIC", ".heic"), "AVIF": ("AVIF", ".avif"),
               "SVG": ("SVG", ".svg"),
               "JP2": ("JPEG 2000", ".jp2"), "ICO": ("ICO", ".ico"), "TGA": ("TGA", ".tga")}
IMG_MORE = [("HEIC", "iPhone photos, small files"), ("AVIF", "smallest files, for websites"),
            ("SVG", "drawings, sharp at any size"),
            ("JP2", "archives and scans"), ("ICO", "Windows icons, 256 × 256"),
            ("TGA", "games and 3D")]  # behind "More" on the picker
if ".heic" not in IMAGE_EXT:  # these need pillow-heif
    del IMG_FORMATS["HEIC"]
if ".avif" not in IMAGE_EXT:
    del IMG_FORMATS["AVIF"]
IMG_MORE = [m for m in IMG_MORE if m[0] in IMG_FORMATS]
_MAX_SIDE = {".webp": 16383, ".heic": 16383, ".avif": 16383}  # the others go to ~65000


def save_image(im, dst, quality=None):
    """Save a Pillow image in the format its file extension asks for (quality: for the
    formats that have one, instead of the usual)."""
    from PIL import Image
    ext = os.path.splitext(dst)[1].lower()
    kw = {"dpi": im.info["dpi"]} if "dpi" in im.info else {}
    big = im.width * im.height > 50_000_000  # optimize=True holds a 2nd copy in memory
    if ext in (".jpg", ".jpeg"):
        im.convert("RGB").save(dst, "JPEG", quality=quality or 90, optimize=not big, **kw)
    elif ext == ".webp":
        im.save(dst, "WEBP", quality=quality or 90, method=4)
    elif ext in (".tif", ".tiff"):
        # (in memory first: straight to a file, Pillow closes that file twice, which now and
        # then shut another page's file when several were being saved)
        import io
        b = io.BytesIO()
        im.save(b, "TIFF", compression="tiff_lzw", **kw)
        with open(dst, "wb") as f:
            f.write(b.getbuffer())
    elif ext == ".bmp":
        im.convert("RGB").save(dst, "BMP", **kw)
    elif ext == ".gif":
        # pick the 256 colours the way ffmpeg does it: median cut, then a few
        # k-means passes so skin and skies keep their true shade, then dither
        im, look = im.convert("RGB"), None
        if im.width * im.height > 12000000:  # (from a smaller copy: the passes took minutes on a tall one)
            k = (600000 / (im.width * im.height)) ** .5
            look = im.resize((max(1, round(im.width * k)), max(1, round(im.height * k))), Image.LANCZOS)
            look = look.quantize(256, Image.Quantize.MEDIANCUT, kmeans=3)
        (im.quantize(palette=look, dither=Image.Dither.FLOYDSTEINBERG) if look else
         im.quantize(256, Image.Quantize.MEDIANCUT, kmeans=3,
                     dither=Image.Dither.FLOYDSTEINBERG)).save(dst, "GIF")
    elif ext in (".heic", ".avif", ".jp2", ".tga", ".ico"):
        clear = im.mode in ("RGBA", "LA", "PA") or "transparency" in im.info
        im = im.convert("RGBA" if clear or ext == ".ico" else "RGB")
        if ext == ".ico":  # in the middle of a see-through square
            k = 256 / max(im.size)
            im = im.resize((max(1, round(im.width * k)), max(1, round(im.height * k))),
                           Image.LANCZOS)
            tile = Image.new("RGBA", (256, 256), (0, 0, 0, 0))
            tile.paste(im, ((256 - im.width) // 2, (256 - im.height) // 2))
            tile.save(dst, "ICO", sizes=[(n, n) for n in (16, 24, 32, 48, 64, 128, 256)])
        elif ext == ".jp2":
            im.save(dst, "JPEG2000", quality_mode="rates", quality_layers=[12])
        elif ext == ".tga":
            im.save(dst, "TGA", compression="tga_rle")
        else:
            if ext == ".heic":  # ("fast": half the time, the same size and look)
                im.save(dst, "HEIF", quality=quality or 80, enc_params={"preset": "fast"})
            else:  # (measured: quicker, smaller and closer than the old 80 at normal speed)
                im.save(dst, "AVIF", quality=quality or 75, speed=8)
    else:
        im.save(dst, "PNG", **kw)


_QUALITY = {".jpg": (90, 55, 5), ".webp": (90, 55, 5), ".heic": (80, 35, 5), ".avif": (75, 35, 5)}


def save_under(im, dst, most=0, exact=False):
    """Save a picture as good as it can be in at most `most` bytes (0: any): first lighter,
    then, unless its size is exact, smaller. True if it can't be done (dst is then the
    smallest it gets)."""
    from PIL import Image

    def size(pic, q=None):
        save_image(pic, dst, q)
        return os.path.getsize(dst)
    n = size(im)
    if not most or n <= most:
        return False
    usual, soft, least = _QUALITY.get(os.path.splitext(dst)[1].lower(), (0, 0, 0))
    info = {k: v for k, v in im.info.items() if k in ("dpi", "transparency")}
    z = min(1.0, (most / 0.06 / (im.width * im.height)) ** 0.5) if usual and not exact else 1.0

    def at(z):
        if z >= 1:
            return im
        pic = im.resize((max(1, round(im.width * z)), max(1, round(im.height * z))), Image.LANCZOS)
        pic.info = dict(info)
        if "dpi" in info:  # (it still prints at the same size)
            pic.info["dpi"] = tuple(float(d) * z for d in info["dpi"])
        return pic
    best, ups = None, 0  # (how small, which quality)
    for _ in range(18):
        pic, q = at(z), None
        n = size(pic)
        if n > most and usual:
            q, hi = least if exact else soft, usual
            n = size(pic, q)
            while n <= most and hi - q > 2:
                mid = (q + hi) // 2
                got = size(pic, mid)
                if got <= most:
                    q, n = mid, got
                else:
                    hi = mid
        if n <= most:
            best = z, q
            if exact or z >= 1 or n > most * 0.75 or ups > 2:
                break
            ups += 1  # well under it: there's room for a bigger one
            z = min(1.0, z * min(2, (most / n) ** 0.5 * 0.96))
            continue
        if best or exact or max(pic.size) <= 32:
            break
        z *= min(0.9, (most / n) ** 0.5 * 0.97)
    if best:
        size(at(best[0]), best[1])
    return not best


class Savers:
    """Compresses and writes pictures on several cores at once: nearly all the time an export
    to images takes. Only so many wait at a time, so big scans never fill the memory."""

    def __init__(self):
        from concurrent.futures import ThreadPoolExecutor
        self.pool = ThreadPoolExecutor(min(8, max(1, (os.cpu_count() or 2) - 1)))
        self.room = threading.Condition()
        self.most = max(30_000_000, min(250_000_000, free_memory() // 40))  # (pixels)
        self.busy = 0

    def put(self, im, dst, most=0, exact=False):
        """Save im (and close it). Returns the job: its result() raises what went wrong, and is
        True if it couldn't get under `most` bytes."""
        px = im.width * im.height
        with self.room:
            while self.busy and self.busy + px > self.most:
                self.room.wait()
            self.busy += px

        def work():
            try:
                over = save_under(im, dst, most, exact)
                im.close()
                return over
            finally:
                with self.room:
                    self.busy -= px
                    self.room.notify_all()
        return self.pool.submit(work)

    def close(self):
        self.pool.shutdown()


class Ahead:
    """Opens the next few files while this one's being worked on: Ahead(files, open)[i].
    Pictures only (MuPDF isn't thread-safe), and big ones wait their turn."""

    def __init__(self, files, fn, most=4):
        from concurrent.futures import ThreadPoolExecutor
        self.files, self.fn, self.jobs = files, fn, {}
        self.most = max(1, min(most, (os.cpu_count() or 2) - 1))
        self.pool = ThreadPoolExecutor(self.most)

    def __getitem__(self, i):
        for k in range(i + 1, min(len(self.files), i + self.most)):
            w, h = _picture_size(self.files[k]) or (0, 0)
            if k not in self.jobs and 0 < w * h <= 50_000_000:
                self.jobs[k] = self.pool.submit(self.fn, self.files[k])
        job = self.jobs.pop(i, None)
        return job.result() if job else self.fn(self.files[i])

    def close(self):
        self.pool.shutdown()


def render_page(page, dpi):
    from PIL import Image
    pix = page.get_pixmap(dpi=dpi, alpha=False)
    im = Image.frombytes("RGB", (pix.width, pix.height), pix.samples)
    del pix  # free MuPDF's copy now: at scan resolutions it's gigabytes
    im.info["dpi"] = (dpi, dpi)  # so the file prints at the page's real size
    return im


# DPI choices behind "More" on the Quality picker, for scans and fine detail
DPI_MORE = [
    (None, "High detail"),
    ("1200", "fine print, line art"), ("1600", "detailed scans"),
    ("2400", "archival scans"), ("3200", "film, slides"),
    ("4800", "scanner maximum"), ("6400", "small originals only"),
    (None, "Scanned PDFs"),
    ("scan", "use each page's own resolution"),
]
DPI_MAX = 6400


def dpi_label(v):
    return "Match scan" if v == "scan" else f"{v} dpi"


def free_memory():
    """Bytes of physical memory free right now (a guess of 2 GB if unknown)."""
    class MS(ctypes.Structure):
        _fields_ = [("dwLength", ctypes.c_ulong), ("dwMemoryLoad", ctypes.c_ulong),
                    ("ullTotalPhys", ctypes.c_ulonglong), ("ullAvailPhys", ctypes.c_ulonglong),
                    ("ullTotalPageFile", ctypes.c_ulonglong),
                    ("ullAvailPageFile", ctypes.c_ulonglong),
                    ("ullTotalVirtual", ctypes.c_ulonglong),
                    ("ullAvailVirtual", ctypes.c_ulonglong),
                    ("ullAvailExtendedVirtual", ctypes.c_ulonglong)]
    try:
        m = MS()
        m.dwLength = ctypes.sizeof(MS)
        if ctypes.windll.kernel32.GlobalMemoryStatusEx(ctypes.byref(m)):
            return int(m.ullAvailPhys)
    except Exception:
        pass
    return 2 << 30


def page_scan_dpi(page, fallback=300):
    """The resolution of the biggest picture on a page, i.e. what it was scanned
    at. Pages without pictures (born-digital) get `fallback`."""
    best, area = 0, 0
    try:
        for info in page.get_image_info():
            x0, y0, x1, y1 = info["bbox"]
            bw, bh = abs(x1 - x0), abs(y1 - y0)
            if bw < 36 or bh < 36:
                continue  # logos and specks don't say anything about the scan
            if bw * bh > area:
                area = bw * bh
                best = max(info["width"] / (bw / 72.0), info["height"] / (bh / 72.0))
    except Exception:
        pass
    if not best:
        return fallback
    return int(max(72, min(DPI_MAX, round(best / 10.0) * 10)))


def fit_dpi(rect, dpi, ext):
    """Lower `dpi` if the page image would be bigger than the format allows or
    than this PC's free memory can hold (it exists about 3 times while saving)."""
    max_side = _MAX_SIDE.get(ext, MAX_IMAGE_SIDE)
    max_px = max(20_000_000, free_memory() * 0.6 / 9)  # 3 bytes x ~3 copies
    w, h = rect.width * dpi / 72.0, rect.height * dpi / 72.0
    scale = min(1.0, max_side / max(w, h, 1), (max_px / max(w * h, 1)) ** 0.5)
    return dpi if scale >= 1 else max(36, int(dpi * scale))


_PIC_SIZE_CACHE = {}


CROPS = {}  # pictures to crop: {_crop_key(path): (left, top, right, bottom), each 0..1}


def _crop_key(path):
    return os.path.normcase(os.path.abspath(path))


def crop_box(path, w, h):
    """The part of a w x h picture that's kept, in pixels."""
    l, t, r, b = CROPS.get(_crop_key(path), (0, 0, 1, 1))
    x, y = min(w - 1, round(l * w)), min(h - 1, round(t * h))
    return x, y, max(x + 1, round(r * w)), max(y + 1, round(b * h))


def single_picture_size(path):
    """The size a one-frame picture comes out at (after cropping); else None."""
    size = _picture_size(path)
    if size and _crop_key(path) in CROPS:
        x0, y0, x1, y1 = crop_box(path, *size)
        return x1 - x0, y1 - y0
    return size


def _picture_size(path):
    """(width, height) of a one-frame picture, read from its header only; else None."""
    if os.path.splitext(path)[1].lower() not in IMAGE_EXT:
        return None
    try:
        key = (path, os.path.getmtime(path))
    except OSError:
        return None
    if key not in _PIC_SIZE_CACHE:
        size = None
        try:
            from PIL import Image, ImageOps
            with Image.open(path) as im:
                if getattr(im, "n_frames", 1) == 1:
                    size = im.size
                    o = im.getexif().get(0x0112, 1)
                    if o in (5, 6, 7, 8):  # phone photos stored sideways
                        size = size[::-1]
        except Exception:
            pass
        _PIC_SIZE_CACHE[key] = size
    return _PIC_SIZE_CACHE[key]


def single_picture(path, crop=True):
    """A Pillow image if `path` is a one-frame picture Pillow can read, else None
    (multi-page TIFFs and unusual formats go through the PDF route instead)."""
    if os.path.splitext(path)[1].lower() not in IMAGE_EXT:
        return None
    try:
        from PIL import Image, ImageOps
        im = Image.open(path)
        if getattr(im, "n_frames", 1) != 1:
            im.close()
            return None
        im.load()
        im = ImageOps.exif_transpose(im)  # phone photos: turn upright
        if im.mode not in ("RGB", "RGBA", "L"):
            im = im.convert("RGBA" if "A" in im.getbands() or "transparency" in im.info
                            else "RGB")
        if crop and _crop_key(path) in CROPS:
            info, im = im.info, im.crop(crop_box(path, *im.size))
            im.info = info
        return im
    except Exception:
        return None


# longest side of exported pictures: picker value -> label
IMG_SIZES = {"0": "Original", "2048": "2048 px", "1280": "1280 px", "640": "640 px",
             "exact": "Exact"}
# the most a picture's file may be: picker value -> label
IMG_LIMITS = {"0": "Any size", "5": "5 MB", "2": "2 MB", "own": "Other"}


def typed_number(v, most=20000):
    """What was typed in a size box, or 0 if that's no size."""
    try:
        n = float(str(v or "").strip().replace(",", "."))
    except ValueError:
        return 0
    return min(n, most) if n > 0 else 0


def image_limit(o):
    """The most a picture's file may be, in bytes (0: any). A KB is 1000 here: then it passes
    whichever way a website counts."""
    m = str(o.get("img_max") or "0")
    if m == "own":
        return int(typed_number(o.get("img_own"), 1e6) * (1e6 if o.get("img_unit") == "MB" else 1e3))
    return int(m) * 1_000_000 if m.isdigit() else 0


def exact_size(o):
    """(width, height) as typed, 0 for one left empty; None unless Exact is picked."""
    if str(o.get("img_size")) != "exact":
        return None
    w, h = (int(round(typed_number(o.get(k)))) for k in ("img_w", "img_h"))
    return (w, h) if w or h else None


def exact_px(w, h, want):
    """How big a w x h picture comes out when `want` was typed."""
    if want[0] and want[1]:
        return want
    k = want[0] / w if want[0] else want[1] / h
    return want[0] or max(1, min(20000, round(w * k))), want[1] or max(1, min(20000, round(h * k)))


def middle_box(w, h, ratio):
    """The biggest part of a w x h picture with that shape (width / height), from its middle."""
    kw, kh = (h * ratio, h) if w / h > ratio else (w, w / ratio)
    return (w - kw) / 2, (h - kh) / 2, (w + kw) / 2, (h + kh) / 2


def finish_picture(im, size=0, grey=False, want=None):
    """The Size and Black & white choices. Only an exact size (want) makes a picture bigger."""
    from PIL import Image
    if want:
        px, info = exact_px(*im.size, want), im.info
        im = im.resize(px, Image.LANCZOS, box=middle_box(*im.size, px[0] / px[1]))
        im.info = {k: v for k, v in info.items() if k != "dpi"}
    if size and max(im.size) > size:
        dpi, w = im.info.get("dpi"), im.width
        im = im.copy()
        im.thumbnail((size, size), Image.LANCZOS)
        if dpi:  # it still prints at the same size
            im.info["dpi"] = tuple(float(d) * im.width / w for d in dpi)
    if grey:
        info = im.info
        im = im.convert("LA" if "A" in im.getbands() else "L")
        im.info.update({k: v for k, v in info.items() if k == "dpi"})
    return im


def size_dpi(rect, dpi, size, up=True):
    """A pixel size, when one is picked, decides how big a page is drawn: just big enough
    for it (the dpi picker is hidden then, by design)."""
    if not size:
        return dpi
    want = size * 72.0 / max(rect.width, rect.height, 1)
    return max(12, int(want) + (1 if up else 0))


def page_px(rect, dpi, size=0):
    """The pixels a page really comes out at: drawn at dpi, then made to fit size."""
    r = (fitz.Rect(rect) * fitz.Matrix(dpi / 72.0, dpi / 72.0)).irect
    w, h = r.width, r.height
    if size and max(w, h) > size:
        k = size / float(max(w, h))
        w, h = max(1, round(w * k)), max(1, round(h * k))
    return w, h


# ----- preview: what a file will look like after export --------------------------

METRIC_PAPERS = {"A3", "A4", "A5", "A6", "B4 (JIS)", "B5 (JIS)", "Envelope DL",
                 "Envelope C5"}


def describe_page(rect):
    """'Letter · 8.5 × 11 in' / 'A4 landscape · 297 × 210 mm' / '6.25 × 4 in'."""
    w, h = rect.width, rect.height
    for name, (pw, ph) in PAPER_SIZES.items():
        for a, b, turned in ((pw, ph, False), (ph, pw, True)):
            if abs(w - a) < 2 and abs(h - b) < 2:
                label = name + (" landscape" if turned else "")
                if name in METRIC_PAPERS:
                    return f"{label} · {w / _MM:.0f} × {h / _MM:.0f} mm"
                return f"{label} · {w / _IN:g} × {h / _IN:g} in".replace(".0 ", " ")
    return f"{w / _IN:.2f} × {h / _IN:.2f} in"


class PreviewDoc:
    """Pages of a fitz document; `info(i)` describes page i."""

    def __init__(self, doc, info):
        self.doc, self._info = doc, info
        self.count = doc.page_count

    def render(self, i, max_w, max_h):
        from PIL import Image
        page = self.doc[i]
        z = min(max_w / page.rect.width, max_h / page.rect.height)
        pix = page.get_pixmap(matrix=fitz.Matrix(z, z), alpha=False)
        return Image.frombytes("RGB", (pix.width, pix.height), pix.samples)

    def info(self, i):
        return self._info(self.doc[i])

    def close(self):
        self.doc.close()


class PreviewPicture:
    """One picture shown as itself (picture -> picture keeps its size)."""
    count = 1

    def __init__(self, im, info):
        self.im, self._info = im, info

    def render(self, i, max_w, max_h):
        t = self.im.copy()
        t.thumbnail((max_w, max_h))
        return t.convert("RGB") if t.mode not in ("RGB", "RGBA") else t

    def info(self, i):
        return self._info

    def close(self):
        self.im.close()


class PreviewStack(PreviewDoc):
    """'All pages in one image': pages stacked into one tall picture."""
    MAX_PAGES = 40

    def __init__(self, doc, info):
        super().__init__(doc, lambda p: info)
        self.count = 1

    def render(self, i, max_w, max_h):
        from PIL import Image
        pages = list(self.doc)[:self.MAX_PAGES]
        total_h = sum(p.rect.height for p in pages)
        widest = max(p.rect.width for p in pages)
        gap_pts = 6 * 72 / 150
        z = min(max_w / widest, max_h / (total_h + gap_pts * (len(pages) - 1)))
        shots = [p.get_pixmap(matrix=fitz.Matrix(z, z), alpha=False) for p in pages]
        gap = max(1, round(gap_pts * z))
        sheet = Image.new("RGB", (max(s.width for s in shots),
                                  sum(s.height for s in shots) + gap * (len(shots) - 1)),
                          (229, 231, 235))
        y = 0
        for s in shots:
            sheet.paste(Image.frombytes("RGB", (s.width, s.height), s.samples),
                        ((sheet.width - s.width) // 2, y))
            y += s.height + gap
        return sheet

    def info(self, i):
        return self._info(None)


class NeedsOffice(Exception):
    """Word/Excel/PowerPoint files are previewed only when asked (it takes a while)."""


def save_pdf(doc, path):
    doc.save(path, garbage=3, deflate=True)


# --------------------------------------------------------------------------
# GUI  -  flat light/dark look with a blue accent (no gradients),
#         custom rounded widgets drawn on Tk canvases
# --------------------------------------------------------------------------

import ctypes
import tkinter.font as tkfont
from ctypes import wintypes

# --------------------------------------------------------------------------
# languages: the code is in English; languages.txt has the other words. Text is
# swapped where it's measured or drawn, so widgets keep their English names inside.
# --------------------------------------------------------------------------
LANGUAGES = {"": "Match Windows", "en": "English", "es": "Español", "fr": "Français",
             "de": "Deutsch", "pt": "Português"}
LANG = "en"
_WORDS, _PATTERNS, _SAID = {}, [], {}


def windows_language():
    try:
        n = ctypes.windll.kernel32.GetUserDefaultUILanguage() & 0x3ff
    except Exception:
        return "en"
    return {0x0a: "es", 0x0c: "fr", 0x07: "de", 0x16: "pt"}.get(n, "en")


def set_language(code):
    """Use this language from now on ("" is the one Windows is in)."""
    global LANG
    LANG = code if code in LANGUAGES and code else windows_language()
    _WORDS.clear()
    del _PATTERNS[:]
    _SAID.clear()
    if LANG == "en":
        return
    base = getattr(sys, "_MEIPASS", os.path.dirname(os.path.abspath(__file__)))
    try:
        with open(os.path.join(base, "languages.txt"), encoding="utf-8") as f:
            lines = [x for x in f.read().split("\n") if x.strip() and not x.startswith("# ")]
    except OSError:
        LANG = "en"
        return
    at = lines[0].split("|").index(LANG)
    for line in lines[1:]:
        row = line.split("|")
        if len(row) <= at:
            continue
        if "{}" in row[0]:
            _PATTERNS.append((re.compile("(.+?)".join(
                re.escape(x) for x in row[0].split("{}")), re.S), row[at]))
        else:
            _WORDS[row[0]] = row[at]


def tr(text):
    """Something the app says, in the language that's on."""
    if LANG == "en" or not isinstance(text, str) or len(text) < 2:
        return text
    if text not in _SAID:
        if len(_SAID) > 5000:
            _SAID.clear()
        _SAID[text] = _translate(text)
    return _SAID[text]


def _translate(text):
    if text in _WORDS:
        return _WORDS[text]
    if "\n" in text:
        return "\n".join(tr(x) for x in text.split("\n"))
    if text.isupper() and text.capitalize() in _WORDS:  # the buttons' capitals
        return _WORDS[text.capitalize()].upper().replace("ß", "SS")
    for pat, said in _PATTERNS:
        m = pat.fullmatch(text)
        if m:
            for x in m.groups():
                said = said.replace("{}", x, 1)
            return said
    return text


# ----- smooth text -------------------------------------------------------------
# Windows draws Tk's words with ClearType: thin, with red and blue fringes that look
# rough on the dark theme. Instead the labels and canvas words are drawn by Pillow
# (smooth grey edges, a touch heavier, by design) and shown as pictures.
# The sizes still come from Tk's own measuring, so every layout stays the same.
# Typing boxes (Entry, Text) and menus stay Windows' own.
SMOOTH_TEXT = os.environ.get("PDFCONVERT_GDI_TEXT") != "1"
_TK_FONT = tkfont.Font
_FONT_DIR = os.path.join(os.environ.get("WINDIR", r"C:\Windows"), "Fonts")
_FACE_CACHE, _FONT_INFO, _TEXT_IMGS, _BLANKS = {}, {}, collections.OrderedDict(), {}
_TEXT_KEYS = ("text", "font", "fill", "width", "justify")
# a touch heavier: lifts the half-covered edge pixels (no change to the letters' size)
_HEAVY = bytes(min(255, round(255 * (a / 255) ** 0.78)) for a in range(256))


def _font_file(family, bold, italic):
    fam = family.lower()
    if fam == BADGE.lower() and BADGE != UI:
        base = getattr(sys, "_MEIPASS", os.path.dirname(os.path.abspath(__file__)))
        return os.path.join(base, "fonts", "Archivo-SemiExpanded-ExtraBold.ttf")
    names = {"segoe ui": ("segoeui", "segoeuib", "segoeuii", "segoeuiz"),
             "segoe ui semibold": ("seguisb", "seguisb", "seguisbi", "seguisbi")}.get(fam)
    if not names:
        return None
    path = os.path.join(_FONT_DIR, names[bold + 2 * italic] + ".ttf")
    return path if os.path.isfile(path) else None


def _font_info(w, font):
    """(Tk font, Pillow face or None, ascent, line height, underline) for a font option."""
    key = ((str(font), font.cget("size"), font.cget("weight")) if isinstance(font, _TK_FONT)
           else repr(font))  # (a Font can change size in place)
    got = _FONT_INFO.get(key)
    if got is None:
        f = font if isinstance(font, _TK_FONT) else _TK_FONT(root=w, font=font)
        a = f.actual()
        path = _font_file(a["family"], a["weight"] == "bold", a["slant"] == "italic")
        face = None
        if path:
            size = a["size"]
            px = round(size * float(w.tk.call("tk", "scaling")) if size > 0 else -size)
            try:
                from PIL import ImageFont
                face = _FACE_CACHE.get((path, px)) or ImageFont.truetype(path, px)
                _FACE_CACHE[(path, px)] = face
            except Exception:
                face = None
        got = _FONT_INFO[key] = (f, face, f.metrics("ascent"), f.metrics("linespace"),
                                 bool(a.get("underline")))
    return got


_CMAPS = {}


def _cmap(path):
    """The characters a font file has (or None if it can't be read: then trust it)."""
    if path not in _CMAPS:
        try:
            from fontTools.ttLib import TTFont
            _CMAPS[path] = set(TTFont(path, lazy=True, fontNumber=0)["cmap"].getBestCmap())
        except Exception:
            _CMAPS[path] = None
    return _CMAPS[path]


def _symbol_face(px):
    path = os.path.join(_FONT_DIR, "seguisym.ttf")
    if (path, px) not in _FACE_CACHE:
        if not os.path.isfile(path):  # (checked once per size, not for every word)
            return None
        from PIL import ImageFont
        _FACE_CACHE[(path, px)] = ImageFont.truetype(path, px)
    return _FACE_CACHE[(path, px)]


def _runs(s, have):
    """s cut into [(piece, the font has it)]."""
    if have is None:
        return [(s, True)]
    out = []
    for ch in s:
        ok = ord(ch) in have or ch.isspace()
        if out and out[-1][1] == ok:
            out[-1] = (out[-1][0] + ch, ok)
        else:
            out.append((ch, ok))
    return out


def _wrap_lines(f, text, width):
    measure = lambda s: _TK_FONT.measure(f, s)
    lines = []
    for para in str(text).split("\n"):
        if width <= 0:
            lines.append(para)
            continue
        cur = ""
        for word in para.split(" "):
            test = word if not cur else cur + " " + word
            if cur and measure(test) > width:
                lines.append(cur)
                cur = word
            else:
                cur = test
        lines.append(cur)
    return lines, measure


def _text_photo(w, text, font, fill, width=0, justify="left", bg=None):
    """Words as a Tk picture (see above), or None when Pillow can't draw this font."""
    f, face, ascent, ls, under = _font_info(w, font)
    if face is None or not fill:
        return None
    key = (text, str(f), id(face), fill, width, justify, bg)
    ph = _TEXT_IMGS.get(key)
    if ph is not None:
        _TEXT_IMGS.move_to_end(key)
        return ph
    from PIL import Image, ImageDraw, ImageTk
    lines, measure = _wrap_lines(f, text, int(width or 0))
    widths = [measure(s) for s in lines]
    W, H = max(1, max(widths) + 2), max(1, ls * len(lines))
    mask = Image.new("L", (W, H), 0)
    d = ImageDraw.Draw(mask)
    other = _symbol_face(face.size)
    for i, (s, lw) in enumerate(zip(lines, widths)):
        x = {"center": (W - 2 - lw) / 2, "right": W - 2 - lw}.get(justify, 0)
        # signs the font hasn't got (▾ ✕ …) come from Segoe UI Symbol, as Windows does.
        # (Plain ASCII: every font here has it, so the font's list needn't be read.)
        mixed = other and not s.isascii()
        for run, ok in _runs(s, _cmap(face.path)) if mixed else [(s, True)]:
            fnt = face if ok else other
            d.text((x, i * ls + ascent), run, font=fnt, fill=255, anchor="ls")
            x += fnt.getlength(run)
        x = {"center": (W - 2 - lw) / 2, "right": W - 2 - lw}.get(justify, 0)
        if under and s:
            d.line((x, i * ls + ascent + 2, x + lw, i * ls + ascent + 2), fill=255)
    mask = mask.point(list(_HEAVY))
    r, g, b = (v >> 8 for v in w.winfo_rgb(fill))
    if bg:
        im = Image.new("RGB", (W, H), tuple(v >> 8 for v in w.winfo_rgb(bg)))
        im.paste((r, g, b), (0, 0, W, H), mask)
    else:
        im = Image.new("RGBA", (W, H), (r, g, b, 0))
        im.putalpha(mask)
    ph = _TEXT_IMGS[key] = ImageTk.PhotoImage(im, master=w)
    if len(_TEXT_IMGS) > 4000:
        _TEXT_IMGS.popitem(last=False)
    return ph


class _Label(tk.Label):
    _smooth = None  # its words' settings, while Pillow draws them

    def __init__(self, master=None, cnf={}, **kw):
        for k in ("bd", "padx", "pady"):  # no hidden edge: it lines up with the rest
            kw.setdefault(k, 0)
        kw.update(cnf)
        self._said = kw.get("text")
        if self._said:
            kw["text"] = tr(self._said)
        smooth = SMOOTH_TEXT and not any(k in kw for k in ("image", "textvariable", "bitmap"))
        s = {k: kw.pop(k) for k in ("text", "font", "fg", "foreground", "wraplength",
                                    "justify", "width", "height") if smooth and k in kw}
        super().__init__(master, **kw)
        if smooth:
            self._smooth = {"text": "", "font": "TkDefaultFont", "fg": super().cget("fg"),
                            "wraplength": 0, "justify": "left", "width": 0, "height": 0}
            self._apply(s, {})

    def _apply(self, s, rest):
        m = self._smooth
        if "foreground" in s:
            s["fg"] = s.pop("foreground")
        m.update(s)
        if "background" in rest:
            rest["bg"] = rest.pop("background")
        bg = rest.get("bg") or super().cget("bg")
        f, face, ascent, ls, _ = _font_info(self, m["font"])
        text = str(m["text"])
        ph = _text_photo(self, text, m["font"], m["fg"], m["wraplength"], m["justify"],
                         bg) if text else None
        if ph is None and text:  # a font Pillow can't draw: back to Windows' words
            self._smooth = None
            return super().configure(text=text, font=m["font"], fg=m["fg"],
                                     wraplength=m["wraplength"], justify=m["justify"],
                                     width=m["width"], height=m["height"], **rest)
        w = m["width"] * _TK_FONT.measure(f, "0") if m["width"] else 0
        h = m["height"] * ls if m["height"] else 0
        if not ph:  # no words: an empty picture a line tall, as Tk's own empty label
            ph = _BLANKS.get(ls) or _BLANKS.setdefault(ls, tk.PhotoImage(master=self,
                                                                         width=1, height=ls))
        self._ph = ph
        return super().configure(image=ph, text="", width=w, height=h, **rest)

    def configure(self, cnf=None, **kw):
        if isinstance(cnf, str):  # a question: configure("text")
            return super().configure(cnf)
        if cnf:
            kw.update(cnf)
        if "text" in kw:
            self._said = kw["text"]
            kw["text"] = tr(self._said)
        if self._smooth is None or not kw:
            return super().configure(**kw)
        s = {k: kw.pop(k) for k in ("text", "font", "fg", "foreground", "wraplength",
                                    "justify", "width", "height") if k in kw}
        if not s and "bg" not in kw and "background" not in kw:
            return super().configure(**kw)
        return self._apply(s, kw)

    config = configure

    def cget(self, key):
        m = self._smooth
        if m is not None:
            key = {"foreground": "fg"}.get(key, key)
            if key in m:
                return m[key]
        return super().cget(key)

    __getitem__ = cget

    def __setitem__(self, key, value):
        self.configure(**{key: value})


class _Canvas(tk.Canvas):
    said = None  # {item: its English} on a canvas that isn't redrawn as a whole
    _st = None   # {item: its words' settings} for words Pillow draws

    def cget(self, key):
        """Sizes in pixels, always: the Tk that comes with Python 3.14 answers "10c"."""
        v = super().cget(key)
        return self.winfo_pixels(v) if key in ("width", "height") else v
    __getitem__ = cget

    def create_text(self, *args, **kw):
        text = kw.get("text")
        kw["text"] = tr(text)
        n = self._smooth_text(args, kw) if SMOOTH_TEXT else None
        if n is None:
            n = super().create_text(*args, **kw)
        if self.said is not None:
            self.said[n] = text
        return n

    def _smooth_text(self, args, kw):
        if any(k not in ("text", "font", "fill", "width", "justify", "anchor", "tags",
                         "tag", "state") for k in kw):
            return None
        s = {"text": str(kw.get("text") or ""), "font": kw.get("font", "TkDefaultFont"),
             "fill": kw.get("fill", "black"), "width": kw.get("width", 0) or 0,
             "justify": kw.get("justify", "left")}
        ph = self._st_photo(s)
        if ph is False:
            return None
        opts = {k: kw[k] for k in ("anchor", "tags", "tag", "state") if k in kw}
        n = super().create_image(*args, image=ph or "", **{"anchor": "center", **opts})
        if self._st is None:
            self._st = {}
        s["ph"] = ph
        self._st[n] = s
        return n

    def _st_photo(self, s):
        """The picture for these words; "" for none; False when Pillow can't draw them."""
        if not s["text"].strip():  # blank: still a line tall, so bbox() works as Tk's does
            ls = _font_info(self, s["font"])[3]
            return _BLANKS.get(ls) or _BLANKS.setdefault(ls, tk.PhotoImage(
                master=self, width=1, height=ls))
        ph = _text_photo(self, s["text"], s["font"], s["fill"], int(float(s["width"])),
                         s["justify"])
        if ph is None:
            return "" if not s["fill"] else False
        return ph

    def itemconfigure(self, tag, cnf=None, **kw):
        if isinstance(cnf, str):  # a question: itemconfigure(item, "fill")
            return super().itemconfigure(tag, cnf)
        if cnf:
            kw.update(cnf)
        if "text" in kw:
            if self.said is not None:
                for n in self.find_withtag(tag):
                    self.said[n] = kw["text"]
            kw["text"] = tr(kw["text"])
        st = self._st
        if not st or not kw:
            return super().itemconfigure(tag, **kw)
        ids = self.find_withtag(tag)
        if not any(n in st for n in ids):
            return super().itemconfigure(tag, **kw)
        mine = {k: kw[k] for k in _TEXT_KEYS if k in kw}
        rest = {k: v for k, v in kw.items() if k not in _TEXT_KEYS}
        for n in ids:
            s = st.get(n)
            if s is None:
                super().itemconfigure(n, **kw)
                continue
            if mine:
                s.update(mine)
                s["text"] = str(s["text"])
                ph = self._st_photo(s)
                s["ph"] = ph or ""
                super().itemconfigure(n, image=s["ph"], **rest)
            elif rest:
                super().itemconfigure(n, **rest)

    itemconfig = itemconfigure

    def itemcget(self, tag, option):
        if self._st and option in _TEXT_KEYS:
            for n in self.find_withtag(tag):
                if n in self._st:
                    return self._st[n][option]
        return super().itemcget(tag, option)

    def type(self, tag):
        if self._st:
            ids = self.find_withtag(tag)
            if ids and ids[0] in self._st:
                return "text"
        return super().type(tag)

    def delete(self, *args):
        st = self._st
        if st:
            if "all" in args:
                st.clear()
            else:
                for a in args:
                    for n in self.find_withtag(a):
                        st.pop(n, None)
        return super().delete(*args)


class _Font(tkfont.Font):
    def measure(self, text, displayof=None):
        return super().measure(tr(text), displayof)


def _speaking(fn):
    def call(*args, **kw):
        if "title" in kw:
            kw["title"] = tr(kw["title"])
        return fn(*[tr(a) for a in args], **kw)
    return call


tk.Label, tk.Canvas, tkfont.Font = _Label, _Canvas, _Font
for _n in ("askopenfilename", "askopenfilenames", "askdirectory", "asksaveasfilename"):
    setattr(filedialog, _n, _speaking(getattr(filedialog, _n)))
del _n
show_box = AskPanel = None  # the message and password boxes: the window's own (next/model.py)

THEMES = {
    "dark": dict(  # soft slate, the default (by design)
                 bg="#1d232c", card="#28303b", card2="#333c49", field="#222933", line="#434e5e",
                 edge="#3a4452", track="#39434f", tint="#3a4452", tint_hover="#465261", switch_off="#536072",
                 switch_off_hover="#606e82", text="#f4f6f9", sub="#d5dbe4", muted="#b0bac8", dim="#929eae",
                 soft="#28405f", ring="#3f6596", disc="#33537d", accent="#4d94f8", accent2="#6ba6fa",
                 cyan="#4d94f8", on_accent="#ffffff", red="#ff6b6b", go="#22c55e", go_hover="#4ade80",
                 on_go="#052e16"),
    "black": dict(  # true black, a choice in Settings (by design)
                 bg="#000000", card="#0d0f12", card2="#171a1f", field="#08090b", line="#2a2e36",
                 edge="#20242a", track="#1c2026", tint="#1f2329", tint_hover="#2b3038", switch_off="#353b45",
                 switch_off_hover="#414853", text="#ffffff", sub="#d6dae1", muted="#a6adb9", dim="#838b98",
                 soft="#0f2145", ring="#25488a", disc="#1a3872", accent="#3d8bff", accent2="#5c9dff",
                 cyan="#3d8bff", on_accent="#ffffff", red="#ff6b6b", go="#22c55e", go_hover="#4ade80",
                 on_go="#052e16"),
    "light": dict(bg="#f3f5f9", card="#ffffff", card2="#eef2f8", line="#dce3ed",
                  field="#f8fafd", text="#0f172a", muted="#526075", dim="#748196",
                  sub="#334155",
                  accent="#2563eb", accent2="#1d4ed8", on_accent="#ffffff", cyan="#2563eb",
                  track="#e2e8f0", red="#dc2626",
                  switch_off="#d3d9e2", switch_off_hover="#c5ccd7",
                  tint="#edf1f6", tint_hover="#e0e6ee",
                  soft="#e9f0fe", ring="#c6d9fd", disc="#d4e2fd", edge="#e6ebf3",
                  go="#16a34a", go_hover="#15803d", on_go="#ffffff"),
}


# the colours in Settings: (its blue, red or whatever in light mode, the same in dark mode)
COLORS = {
    "Blue": ("#2563eb", "#4d94f8"), "Cream": ("#96592f", "#d9a372"),
    "Teal": ("#0f766e", "#2bb5a6"), "Green": ("#15803d", "#3fbf72"),
    "Gold": ("#a16207", "#e0ad2f"), "Orange": ("#c2410c", "#f5853f"),
    "Red": ("#c92a2a", "#f06060"), "Pink": ("#be185d", "#ee6ba8"),
    "Graphite": ("#475569", "#94a3b8"),
}


def mix(a, b, t):
    """Colour `a` with `t` (0 to 1) of colour `b` in it."""
    a, b = ([int(c[i:i + 2], 16) for i in (1, 3, 5)] for c in (a, b))
    return "#%02x%02x%02x" % tuple(round(x + (y - x) * t) for x, y in zip(a, b))


def contrast(a, b):
    """How far apart two colours are, 1 to 21 (3 or more is easy to read in bold)."""
    def light(c):
        v = [int(c[i:i + 2], 16) / 255 for i in (1, 3, 5)]
        v = [x / 12.92 if x <= 0.03928 else ((x + 0.055) / 1.055) ** 2.4 for x in v]
        return 0.2126 * v[0] + 0.7152 * v[1] + 0.0722 * v[2]
    a, b = sorted((light(a), light(b)))
    return (b + 0.05) / (a + 0.05)


def theme_colors(dark, color="Blue", black=False):
    """The light or dark look in one of COLORS, or in any "#rrggbb". `black`: dark on true black."""
    black = bool(dark and black)
    base = THEMES["black" if black else "dark" if dark else "light"]
    if color in COLORS:
        a = COLORS[color][bool(dark)]
    elif isinstance(color, str) and re.fullmatch("#[0-9a-fA-F]{6}", color):
        a = color.lower()
    else:
        color = "Blue"
    if color == "Blue":
        return base
    T = dict(base)
    if color == "Cream" and not black:  # warm paper, or coffee in dark mode
        T.update(dict(bg="#1b150f", card="#271f17", card2="#32281e", field="#1f1811",
                      line="#4a3c2d", edge="#403426", track="#3c3024", tint="#3d3125",
                      tint_hover="#4a3c2e", switch_off="#58483a", switch_off_hover="#665445",
                      text="#f7f0e4", sub="#e0d5c4", muted="#b8aa96", dim="#968975")
                 if dark else
                 dict(bg="#f5eedf", card="#fffbf2", card2="#f4ebd9", field="#fdf7ea",
                      line="#e5d9c1", edge="#eadfca", track="#e9dec9", tint="#f2e9d6",
                      tint_hover="#e9dcc3", switch_off="#dccfb6", switch_off_hover="#cfc0a4",
                      text="#2b2117", sub="#4a3d2f", muted="#6e5f4c", dim="#8a7a65"))
    else:
        for _ in range(20):  # somebody's own colour: until it can be seen
            if contrast(a, T["card"]) >= 3.4:
                break
            a = mix(a, "#ffffff" if dark else "#000000", 0.1)
        # (how much of the colour goes into each part: light, dark)
        for k, *t in (("bg", .05, .1), ("card", 0, .13), ("card2", .07, .17),
                      ("field", .04, .1), ("line", .13, .26), ("edge", .12, .2),
                      ("track", .1, .2), ("tint", .08, .2), ("tint_hover", .13, .27),
                      ("switch_off", .13, .3), ("switch_off_hover", .16, .36),
                      ("sub", 0, .1), ("muted", 0, .18), ("dim", 0, .18)):
            v = T[k]
            if dark:  # (slate with a hint of it, or the cards go muddy; true black stays black)
                t = (0, 0 if black and k == "bg" else
                     t[1] * (.4 if k in ("sub", "muted", "dim") else .5 if black else .6))
            if t[0] or dark:  # (plain grey first: the usual look leans blue)
                g = mix("#000000", "#ffffff", sum(
                    int(v[n:n + 2], 16) * w for n, w in ((1, .3), (3, .59), (5, .11))) / 255)
                T[k] = mix(g, a, t[bool(dark)])
    T["accent"] = T["cyan"] = a
    T["accent2"] = mix(a, "#ffffff" if dark else "#000000", 0.16)
    T["on_accent"] = "#ffffff" if contrast(a, "#ffffff") >= 3 else mix(a, "#000000", 0.85)
    for k, t in (("soft", (.1, .17)), ("ring", (.3, .36)), ("disc", (.2, .3))):
        T[k] = mix(T["card"], a, t[bool(dark)])
    return T


VIEW_ACTION = "View PDF"

# in subtitles and notes: **bold**, [[a chip]], [[!a stronger chip]]
NAV = [  # (action, label, title, subtitle)
    ("Convert files to PDF", "To PDF", "Convert to PDF",
     "[[Photos]] [[Word]] [[Excel]] [[PowerPoint]] [[Text]] [[Web pages]] [[E-books]] → "
     "[[!PDF]]"),
    ("PDF to images", "To images", "Convert to images",
     "[[PDF]] [[Photos]] [[HEIC]] [[Word]] [[Text]] → [[!PNG]] [[!JPG]] [[!WebP]] [[!TIFF]] "
     "[[!HEIC]] [[!AVIF]]"),
    ("PDF to Word (.docx)", "PDF to Office", "PDF to Office",
     "[[PDF]] → [[!Word]] [[!Excel]] [[!PowerPoint]]"),
    ("PDF to text", "PDF to text", "PDF to text",
     "[[PDF]] → [[!Text file]] [[!Web page]] [[!E-book]]"),
    ("Merge PDFs", "Merge", "Merge PDFs", "[[PDF]] + [[PDF]] → [[!One PDF]]"),
    ("Split PDF", "Split", "Split a PDF", "[[PDF]] → [[!Single pages]] [[!Page ranges]]"),
    ("Compress PDF", "Compress", "Compress files",
     "[[PDF]] [[Any file]] → [[!Smaller PDF]] [[!ZIP]] [[!7Z]] [[!RAR]] [[!TAR]]"),
    (UNZIP, "Unzip", "Unzip files", "[[ZIP]] [[RAR]] [[7Z]] [[TAR]] [[GZ]] [[ISO]] → "
                                    "[[!Your files]]"),
    (MEDIA_ACTION, "Video & audio", "Video and audio",
     "[[MP4]] [[MOV]] [[MKV]] [[MP3]] [[WAV]] → [[!MP4]] [[!MP3]] [[!WAV]] [[!M4A]] [[!GIF]]"),
    (VIEW_ACTION, "View/Edit PDF", "View or edit a PDF",
     "[[Read]] [[Fill in]] [[Sign]] [[Tidy pages]]"),
]

HELP_ROWS = [  # shown when hovering the "?" in the top-right corner
    ("To PDF", "Pictures, Office files, text, web pages, e-books"),
    ("To images", "Any file to PNG, JPG, WebP, HEIC, AVIF and more"),
    ("PDF to Office", "Word, Excel or PowerPoint, to edit"),
    ("PDF to text", "Just the words, a web page or an e-book"),
    ("Merge", "Several PDFs into one"),
    ("Split", "Single pages, or ranges like 1-3, 5"),
    ("Compress", "A smaller PDF, or a ZIP of any files"),
    ("Unzip", "ZIP, RAR, 7Z and more: look inside, then export"),
    ("Video & audio", "A video to MP4, or just its sound to MP3 and more"),
    ("View/Edit PDF", "Read, fill in, sign and tidy up"),
]

CTL_H = 36          # how tall buttons, pickers and typing boxes are
UI = "Segoe UI"
SEMI = "Segoe UI Semibold"  # headings, buttons, file names: all the bold there is
# sizes: 20 page title, 12 headings, 11 sidebar, 10 everything else, 9 small print
BADGE = "Archivo SemiExpanded ExtraBold"  # bundled, SIL OFL (fonts/Archivo-OFL.txt)


def load_bundled_fonts():
    """Make the bundled Archivo usable by Tk for this process only (not installed).
    Falls back to Segoe UI Bold if it can't be loaded."""
    global BADGE
    base = getattr(sys, "_MEIPASS", os.path.dirname(os.path.abspath(__file__)))
    path = os.path.join(base, "fonts", "Archivo-SemiExpanded-ExtraBold.ttf")
    try:
        if os.path.isfile(path) and ctypes.windll.gdi32.AddFontResourceExW(path, 0x10, 0):
            return  # FR_PRIVATE
    except Exception:
        pass
    BADGE = UI


def windows_dark_mode():
    try:
        import winreg
        k = winreg.OpenKey(winreg.HKEY_CURRENT_USER,
                           r"Software\Microsoft\Windows\CurrentVersion\Themes\Personalize")
        return winreg.QueryValueEx(k, "AppsUseLightTheme")[0] == 0
    except Exception:
        return True


def _hwnd(win):
    win.update_idletasks()
    return ctypes.windll.user32.GetParent(win.winfo_id())


def _colorref(hex_color):
    r, g, b = int(hex_color[1:3], 16), int(hex_color[3:5], 16), int(hex_color[5:7], 16)
    return b << 16 | g << 8 | r


def style_titlebar(win, dark, bg, fg):
    """Make the Windows title bar match the app (Windows 11; harmless on 10)."""
    try:
        hwnd = _hwnd(win)
        for attr, val in ((20, 1 if dark else 0),       # immersive dark mode
                          (35, _colorref(bg)),          # caption colour
                          (36, _colorref(fg)),          # caption text colour
                          (34, _colorref(bg))):         # border colour
            v = ctypes.c_int(val)
            ctypes.windll.dwmapi.DwmSetWindowAttribute(hwnd, attr, ctypes.byref(v), 4)
    except Exception:
        pass
    try:
        backdrop(_hwnd(win), bg)
        calm_resize(win)
    except Exception:
        pass


def calm_resize(win):
    """Tk asks Windows to repaint every widget whenever the window's size changes. They draw
    themselves when their own size changes, so that only made dragging slow and flickery."""
    u = ctypes.windll.user32
    if not hasattr(u, "SetClassLongPtrW"):
        return
    get, put = u.GetClassLongPtrW, u.SetClassLongPtrW
    get.argtypes, get.restype = (wintypes.HWND, ctypes.c_int), ctypes.c_void_p
    put.argtypes, put.restype = (wintypes.HWND, ctypes.c_int, ctypes.c_void_p), ctypes.c_void_p
    for hwnd in (_hwnd(win), win.winfo_id()):  # the two kinds of window Tk makes
        style = get(hwnd, -26) or 0  # GCL_STYLE, without CS_HREDRAW and CS_VREDRAW
        if style & 3:
            put(hwnd, -26, style & ~3)


def backdrop(hwnd, color):
    """What Windows fills new space with when a window grows, until the app has painted it.
    Tk leaves this empty, which shows as black at the edges while dragging."""
    u, g = ctypes.windll.user32, ctypes.windll.gdi32
    setter = getattr(u, "SetClassLongPtrW", None) or u.SetClassLongW
    setter.argtypes, setter.restype = (wintypes.HWND, ctypes.c_int, ctypes.c_void_p), \
        ctypes.c_void_p
    g.CreateSolidBrush.restype = ctypes.c_void_p
    old = setter(hwnd, -10, g.CreateSolidBrush(_colorref(color)))  # GCLP_HBRBACKGROUND
    if old and old > 64:  # (small numbers are Windows' own colours, not brushes)
        g.DeleteObject(ctypes.c_void_p(old))


_SHARED_FONTS = {}


def _font(size=10, bold=False, family=UI):
    """One shared Tk font per look. (A new Font each call got a new name, so the smooth text
    pictures, cached by font, were drawn again on every redraw; nothing changes these in
    place: a font that must change is made with tkfont.Font itself.)"""
    key = (size, bold, family, id(tk._default_root))
    f = _SHARED_FONTS.get(key)
    if f is None:
        f = _SHARED_FONTS[key] = tkfont.Font(family=SEMI if bold else family, size=size)
    return f


# ----- custom widgets ----------------------------------------------------------

class _CanvasWidget(tk.Canvas):
    """Base for themed canvas widgets. `bg_role` is the colour behind it."""

    def __init__(self, master, app, bg_role="card", **kw):
        super().__init__(master, highlightthickness=0, borderwidth=0, **kw)
        self.app, self.bg_role = app, bg_role
        self.hover = False
        self.bind("<Enter>", lambda e: self._set_hover(True))
        self.bind("<Leave>", lambda e: self._set_hover(False))

    def _set_hover(self, on):
        self.hover = on
        self.draw()

    def retheme(self):
        self.draw()

    @property
    def T(self):
        return self.app.T


ROUND = 999  # a Pill's or ToolBtn's radius: fully round ends, whatever its height


class Pill(_CanvasWidget):
    """Rounded button. kind = 'primary' (accent blue) or 'secondary' (outlined)."""

    def __init__(self, master, app, text, command=None, kind="secondary", size=10,
                 padx=16, pady=7, bg_role="card", radius=ROUND, icon=None, badge=False,
                 height=None, lead=False):
        super().__init__(master, app, bg_role, cursor="hand2")
        self.text, self.command, self.kind, self.radius = text, command, kind, radius
        self.padx, self.pady = padx, pady
        # None, "tray", "bolt", "x", "open", or a logo-arrow direction: right / left / up / down
        self.icon = icon
        self.lead = lead  # the icon before the words, not after
        self.badge = badge  # betterdraft-style caps label (Archivo ExtraBold, wide)
        if badge:
            self.text = text.upper()
        self.enabled = True
        self.min_w = 0
        self.fill = None  # 0..1 while it fills up with colour (see start_fill)
        self.font = tkfont.Font(family=BADGE, size=size, weight="normal" if BADGE != UI
                                else "bold") if badge else _font(size, True)
        self.configure(height=height or (self.font.metrics("linespace") + 2 * pady if badge
                                         else CTL_H))
        self.bind("<ButtonRelease-1>", self._click)
        self.draw()

    def _click(self, e):
        if self.enabled and self.command and 0 <= e.x <= self.winfo_width() \
                and 0 <= e.y <= self.winfo_height():
            self.command()

    def set_enabled(self, on):
        self.enabled = on
        self.configure(cursor="hand2" if on else "arrow")
        self.draw()

    # -- progress: goes grey, then the colour sweeps across to the far side
    def start_fill(self):
        self.set_enabled(False)
        self.fill, self._goal, self._drift, self._ending = 0.0, 0.0, 0.0, None
        self.draw()
        self.after(16, self._fill_tick)

    def set_fill(self, f):
        if self.fill is not None:
            self._goal = max(self._goal, min(0.96, f))

    def end_fill(self, ok=True):
        """Sweep to the end, then it's a normal button again (at once if not ok)."""
        if self.fill is None or not ok:
            self.fill = None
            self.set_enabled(True)
        else:
            self._ending = True

    def _fill_tick(self):
        if self.fill is None or not self.winfo_exists():
            return
        if self._ending:
            self.fill = min(1.0, self.fill + max(0.012, (1 - self.fill) * 0.09))
            if self.fill >= 1:
                self.draw()
                self.after(350, lambda: self.end_fill(False))
                return
        else:
            # follows the real progress; in between, it keeps creeping forward slowly
            self._drift += (0.8 - self._drift) * 0.005
            self.fill += (max(self._goal, self._drift) - self.fill) * 0.12
        self.draw()
        self.after(16, self._fill_tick)

    def _round(self):
        """The corners' radius: ROUND (or any big one) makes a full pill."""
        return min(self.radius, int(self["height"]) / 2)

    def _draw_fill(self, w, h, ix, isz, bg):
        """Grey button, with the coloured one uncovered from the left."""
        from PIL import ImageTk
        T = self.T
        looks = []
        for fill, fg in ((T["tint"], T["dim"]), (T["go"], T["on_go"])):
            shapes = [(0, 0, w, h, self._round(), fill)]
            if self.icon:
                shapes += pill_icon(ix, h / 2, isz, self.icon, fg)
            key = ("fill", w, h, bg, tuple(shapes))
            if key not in _SMOOTH_CACHE:
                _SMOOTH_CACHE[key] = smooth_picture(w, h, bg, shapes,
                                                    fine=self.radius == ROUND)
            looks.append(_SMOOTH_CACHE[key])
        cut = round(w * self.fill)
        im = looks[0].copy()
        if cut > 0:
            im.paste(looks[1].crop((0, 0, cut, h)), (0, 0))
        self._img = ImageTk.PhotoImage(im)
        self.create_image(0, 0, anchor="nw", image=self._img)
        return cut

    def restyle(self, text, padx, icon=None):
        if (text, padx, icon or self.icon) != (self.text, self.padx, self.icon):
            self.text, self.padx, self.icon = text, padx, icon or self.icon
            self.draw()

    def stretch(self, w):
        """Make the button (at least) this wide."""
        if w != self.min_w:
            self.min_w = w
            self.draw()

    def draw(self):
        T = self.T
        bg = T[self.bg_role]
        self.configure(bg=bg)
        self.delete("all")
        h = int(self["height"])
        track = 1 if self.badge else 0  # letter-spacing in px
        text = tr(self.text)
        tw = (self.font.measure(text) + track * (len(text) - 1)) if text else 0
        # with text, the arrow sits at about cap height x 0.85 so it doesn't overpower the word
        isz = round(self.font.metrics("ascent") * (
            1.0 if self.icon in ("tray", "bolt", "plus", "x", "open") else 0.62 if self.text else 1.1)) if self.icon else 0
        if self.icon == "plus":
            isz = 20
        gap = 9 if (self.text and self.icon) else 0
        content = tw + gap + isz
        w = max(round(content + 2 * self.padx), self.min_w)  # follows text changes
        if self.icon and not self.text and self.radius == ROUND:  # only an icon: a circle
            w = max(h, self.min_w)
        if int(self["width"]) != w:
            self.configure(width=w)
        if not self.enabled:
            fill, fg = (T[self.bg_role] if self.kind == "link" else T["tint"]), T["dim"]
        elif self.kind == "go":  # the main action: green, stands apart from the blue
            fill, fg = (T["go_hover"] if self.hover else T["go"]), T["on_go"]
        elif self.kind == "primary":
            fill, fg = (T["accent2"] if self.hover else T["accent"]), T["on_accent"]
        elif self.kind == "bright":  # Quick Convert: a lighter blue pill (by design)
            dark = self.app.dark.get()
            fill = mix(T["accent"], "#ffffff", (0.32 if self.hover else 0.2) if dark
                       else (0.0 if self.hover else 0.12))
            fg = mix(T["accent"], "#000000", 0.82) if dark else T["on_accent"]
        elif self.kind == "link":  # quiet: blue words on the card
            fill, fg = (T["tint"] if self.hover else T[self.bg_role]), T["accent"]
        elif self.kind == "inset":  # inside a box
            fill, fg = (T["tint_hover"] if self.hover else T["card"]), T["accent"]
        elif self.kind == "soft":  # the quiet one on the window's own grey: a step stronger
            fill = mix(T["tint_hover"], T["text"], 0.06) if self.hover else T["tint_hover"]
            fg = T["text"]
        else:  # tinted, borderless (same family as the pickers and chips)
            fill, fg = (T["tint_hover"] if self.hover else T["tint"]), T["text"]
        shapes = [(0, 0, w, h, self._round(), fill)]
        x = (w - content) / 2  # text + icon centred together
        ix = x + tw + gap + isz / 2
        if self.lead and self.icon:
            ix, x = x + isz / 2, x + isz + gap
        cut = None
        if self.fill is not None:
            cut = self._draw_fill(w, h, ix, isz, bg)
        else:
            if self.icon == "plus":  # in a soft circle, before the words
                cx, cy, r = x + 10, h / 2, 10
                shapes += [(cx - r, cy - r, cx + r, cy + r, r, mix(fill, "#ffffff", 0.25)),
                           ("line", ((cx - 4.3, cy), (cx + 4.3, cy)), fg, 2),
                           ("line", ((cx, cy - 4.3), (cx, cy + 4.3)), fg, 2)]
                x += isz + gap
            elif self.icon:
                shapes += pill_icon(ix, h / 2, isz, self.icon, fg)
            self._img = smooth_image(w, h, bg, shapes, fine=self.radius == ROUND)
            self.create_image(0, 0, anchor="nw", image=self._img)
        if self.text and track:  # Tk has no letter-spacing: place each letter
            cx = x
            for ch in text:
                if cut is not None:  # letters change colour as the sweep reaches them
                    fg = T["on_go"] if cx + self.font.measure(ch) / 2 < cut else T["dim"]
                self.create_text(cx, h / 2, anchor="w", text=ch, fill=fg, font=self.font)
                cx += self.font.measure(ch) + track
        elif self.text and cut is not None:  # (plain words: the same, letter by letter)
            for i, ch in enumerate(text):
                a, b = self.font.measure(text[:i]), self.font.measure(text[:i + 1])
                self.create_text(x + a, h / 2 - mid_up(self.font), anchor="w", text=ch,
                                 font=self.font,
                                 fill=T["on_go"] if x + (a + b) / 2 < cut else T["dim"])
        elif self.text:
            self.create_text(x, h / 2 - mid_up(self.font), anchor="w", text=self.text,
                             fill=fg, font=self.font)


def mid_up(font):
    """How far to lift a button's words so their capitals sit in its middle, level with the
    icons (Segoe UI's line has more room above the letters than under them)."""
    up = font.metrics("ascent")
    return round(up - 0.35 * up / 1.079 - font.metrics("linespace") / 2)


_SMOOTH_CACHE = {}


def smooth_image(w, h, bg, shapes, fine=False):
    """Anti-aliased rounded rectangles as one PhotoImage (Tk can't anti-alias).
    shapes: (x0, y0, x1, y1, radius, fill) in pixels, drawn in order."""
    key = (w, h, bg, tuple(shapes), fine)
    if key not in _SMOOTH_CACHE:
        from PIL import ImageTk
        im = smooth_picture(w, h, bg, shapes, fine=fine)
        if len(_SMOOTH_CACHE) > 400:
            _SMOOTH_CACHE.clear()
        _SMOOTH_CACHE[key] = ImageTk.PhotoImage(im)
    return _SMOOTH_CACHE[key]


def smooth_picture(w, h, bg, shapes, area=None, fine=False):
    """The same, as a Pillow image. area: draw as finely as for an image this big.
    fine: for round pills, twice as fine and averaged down (no faint ring at the edge, and quick)."""
    from PIL import Image, ImageDraw
    s = 4 if (area or w * h) < 250_000 else 2  # big panels: 2x is plenty and much faster
    if fine:
        s = 8
    im = Image.new("RGB", (w * s, h * s), bg)
    d = ImageDraw.Draw(im)
    for shape in shapes:
        if shape[0] == "poly":  # ("poly", ((x, y), ...), fill)
            d.polygon([(x * s, y * s) for x, y in shape[1]], fill=shape[2])
            continue
        if shape[0] == "line":  # ("line", ((x, y), ...), fill, width): round ends
            pts = [(x * s, y * s) for x, y in shape[1]]
            lw = shape[3] * s
            d.line(pts, fill=shape[2], width=round(lw), joint="curve")
            for x, y in (pts[0], pts[-1]):
                d.ellipse((x - lw / 2, y - lw / 2, x + lw / 2, y + lw / 2), fill=shape[2])
            continue
        x0, y0, x1, y1, r, fill = shape
        d.rounded_rectangle((x0 * s, y0 * s, x1 * s - 1, y1 * s - 1), radius=r * s,
                            fill=fill)
    return im.reduce(s) if fine else im.resize((w, h), Image.LANCZOS)


def pill_icon(cx, cy, size, icon, fill):
    """A Pill's icon as smooth_image shapes: the logo arrow, or an arrow into a tray."""
    if icon == "bolt":
        k = size / 18.0
        return [("poly", tuple((round(cx + x * k, 2), round(cy + y * k, 2)) for x, y in (
            (2, -9), (-6.5, 1.5), (-0.8, 1.5), (-2, 9), (6.5, -2), (0.8, -2))), fill)]
    if icon in ("x", "open"):
        k = size / 18.0
        lines = (((-5, -5), (5, 5)), ((-5, 5), (5, -5))) if icon == "x" else (
            ((-7.5, -2), (-7.5, 7.5), (2, 7.5)),  # an arrow out of a corner
            ((-2, 2), (7, -7)), ((0.5, -7.5), (7.5, -7.5), (7.5, -0.5)))
        return [("line", tuple((round(cx + x * k, 2), round(cy + y * k, 2)) for x, y in pts),
                 fill, round(2.4 * k, 2)) for pts in lines]
    if icon != "tray":
        turn = {"right": lambda x, y: (x, y), "left": lambda x, y: (-x, y),
                "up": lambda x, y: (y, -x), "down": lambda x, y: (-y, x)}[icon]
        return [("line", tuple((cx + a, cy + b) for a, b in (turn(x, y) for x, y in pts)),
                 fill, 1.8) for pts in (((-6, 0), (6, 0)), ((1.5, -4.5), (6, 0), (1.5, 4.5)))]
    k = size / 18.0
    return [("line", tuple((round(cx + x * k, 2), round(cy + y * k, 2)) for x, y in pts),
             fill, round(2.6 * k, 2))
            for pts in (((0, -8), (0, 3)),
                        ((-5, -2), (0, 3), (5, -2)),
                        ((-8, 3.5), (-8, 6.5), (-7.4, 7.5), (-6.5, 8), (6.5, 8), (7.4, 7.5),
                         (8, 6.5), (8, 3.5)))]


def browse_button(box, app, command, bg_role="tint"):
    """A Browse button inside the right end of a folder box."""
    b = Pill(box, app, "Browse", command, kind="inset", size=10, padx=12,
             bg_role=bg_role)
    b.configure(height=CTL_H - 8)
    b.draw()
    b.place(relx=1, x=-4, rely=0.5, anchor="e")
    return b


class PathField(_CanvasWidget):
    """Rounded, tinted folder-path box (same look as the pickers) with a folder
    icon. Empty = placeholder text; long paths keep the folder name in view."""

    H, ICON_X, TEXT_X = CTL_H, 14, 40

    def __init__(self, master, app, variable, placeholder="", on_click_empty=None,
                 icon="folder", keep_end=True):
        super().__init__(master, app, "card", height=self.H, cursor="xterm")
        self.var, self.placeholder = variable, placeholder
        self.icon, self.keep_end = icon, keep_end
        self.suffix = ""  # grey text drawn right after the typed text (e.g. ".pdf")
        self.font = tkfont.Font(family=UI, size=10)
        self.entry = tk.Entry(self, textvariable=variable, relief="flat", borderwidth=0,
                              highlightthickness=0, font=self.font)
        self.entry._kind = "pathfield"  # themed by draw(), not apply_theme
        self.win = self.create_window(self.TEXT_X, self.H / 2, anchor="w", window=self.entry)
        self.focused = False
        self.entry.bind("<FocusIn>", lambda e: self._focus(True))
        self.entry.bind("<FocusOut>", lambda e: self._focus(False))
        self.bind("<Button-1>", lambda e: self.type_here())
        self.bind("<Configure>", lambda e: self.draw())
        variable.trace_add("write", lambda *a: self.after_idle(self._changed))
        self.draw()

    browse = None
    editable = False  # a name to change: a pencil at the end, and the hint in full ink
    hovered = False

    def make_editable(self):
        self.editable = True
        self.bind("<Enter>", lambda e: self._hover(True), add="+")
        self.bind("<Leave>", lambda e: self._hover(False), add="+")
        self.draw()

    def _hover(self, on):
        if self.hovered != on:
            self.hovered = on
            self.draw()

    def add_browse(self, command):
        self.browse = browse_button(self, self.app, command)
        self.draw()

    def type_here(self):
        """Put the cursor in. The entry is hidden while it's empty, and Windows won't
        give the keyboard to something hidden, so show it first."""
        self._focus(True)
        self.update_idletasks()
        self.entry.focus_force()
        self.entry.icursor("end")

    def _focus(self, on):
        self.focused = on
        self.draw()

    def _changed(self):
        if self.winfo_exists():
            if self.keep_end:
                self.entry.xview_moveto(1.0)  # show the end: the folder's own name
            self.draw()

    def set_suffix(self, text):
        if text != self.suffix:
            self.suffix = text
            self.draw()

    def draw(self):
        T = self.T
        bg = T[self.bg_role]
        self.configure(bg=bg)
        self.delete("deco")
        w = max(60, self.winfo_width())
        h = self.H
        fill = T["field"] if self.focused else T["tint"]
        shapes = [(0, 0, w, h, 11, T["accent"] if self.focused else fill),
                  (1, 1, w - 1, h - 1, 10, fill)]
        ix, iy = self.ICON_X, h / 2 - 7
        col = T["accent"] if (self.var.get() or self.focused or self.icon == "folder") else T["dim"]
        if self.icon == "file":  # little page with a folded corner
            shapes += [("poly", ((ix + 2, iy - 1), (ix + 11, iy - 1), (ix + 16, iy + 4),
                                 (ix + 16, iy + 15), (ix + 2, iy + 15)), col),
                       ("poly", ((ix + 11, iy - 1), (ix + 16, iy + 4), (ix + 11, iy + 4)),
                        fill)]
        elif self.icon in ("search", "text"):
            shapes += _icon(self.icon, ix + 9, h / 2, col)
        elif self.icon == "lock":
            cx = ix + 9
            shapes += [("line", ((cx - 4, h / 2), (cx - 4, h / 2 - 4), (cx - 2, h / 2 - 6.5),
                                 (cx + 2, h / 2 - 6.5), (cx + 4, h / 2 - 4), (cx + 4, h / 2)),
                        col, 1.8), (cx - 6.5, h / 2 - 1, cx + 6.5, h / 2 + 8, 2, col)]
        else:  # little folder: tab + body
            shapes += [(ix, iy, ix + 8, iy + 5, 1.5, col),
                       (ix, iy + 2, ix + 18, iy + 14, 2.5, col)]
        if self.editable:  # a pencil, slanting up to the right
            pc = T["accent"] if (self.focused or self.hovered) else T["muted"]
            px, py = w - 24, h / 2
            shapes += [("poly", ((px - 5, py + 4), (px + 3, py - 4), (px + 6, py - 1),
                                 (px - 2, py + 7)), pc),
                       ("poly", ((px - 5, py + 4), (px - 2, py + 7), (px - 7, py + 9)), pc),
                       ("poly", ((px + 4, py - 5), (px + 5.5, py - 6.5), (px + 8.5, py - 3.5),
                                 (px + 7, py - 2)), pc)]
        self._img = smooth_image(w, h, bg, shapes)
        self.create_image(0, 0, anchor="nw", image=self._img, tags="deco")
        self.tag_lower("deco")
        self.entry.configure(bg=fill, fg=T["text"], insertbackground=T["text"],
                             selectbackground=T["accent"], selectforeground=T["on_accent"],
                             disabledbackground=fill, readonlybackground=fill)
        empty = not self.var.get() and not self.focused
        room = max(20, w - self.TEXT_X - 12)
        if self.editable:
            room = max(20, room - 26)
        if self.browse:
            room = max(20, room - int(self.browse["width"]))
            role = "field" if self.focused else "tint"
            if self.browse.bg_role != role:  # (its corners match the box)
                self.browse.bg_role = role
                self.browse.draw()
        suffix = self.suffix
        if suffix.startswith(" ") and not self.var.get() and \
                self.font.measure(self.placeholder + suffix) > room:
            suffix = ""  # (nor over the hint)
        if suffix.startswith(" ") and room - self.font.measure(suffix) < min(
                70, self.font.measure(self.var.get()) + 4):
            suffix = ""  # a long note that would push the name out: leave it off
        sw = self.font.measure(suffix) if suffix else 0
        if suffix:  # entry hugs its text so the suffix can follow it
            ew = min(max(12, self.font.measure(self.var.get()) + 2), max(20, room - sw))
        else:
            ew = room
        self.itemconfigure(self.win, width=ew, state="hidden" if empty else "normal")
        tx = self.TEXT_X
        if empty:
            self.create_text(tx, h / 2, anchor="w", text=self.placeholder,
                             fill=T["text"] if self.editable else T["muted"], font=self.font,
                             tags="deco")
            tx += self.font.measure(self.placeholder)
        else:
            tx += ew
        if suffix:
            self.create_text(min(tx, w - 12 - (26 if self.editable else 0) - sw), h / 2, anchor="w", text=suffix,
                             fill=T["dim"] if empty and not self.editable else T["muted"],
                             font=self.font,
                             tags="deco")


# Name variants for the clickable brand. Each one renames the app and opens it
# on the matching tool: (key, badge, tagline, action, extra settings)
BRANDS = [
    ("pdf", "PDF", "Turn images, text and Office files into PDFs",
     "Convert files to PDF", {}),
    ("png", "PNG", "Turn PDFs, pictures and documents into PNGs", "PDF to images",
     {"img_fmt": "PNG"}),
    ("jpg", "JPG", "Turn PDFs, pictures and documents into JPGs", "PDF to images",
     {"img_fmt": "JPG"}),
    ("docx", "DOC", "Turn PDFs into editable Word documents", "PDF to Word (.docx)", {}),
    ("txt", "TXT", "Pull the text out of PDFs", "PDF to text", {}),
]
BRAND_KEYS = [b[0] for b in BRANDS]
# Settings, "A colour for each app" (app_colors): the switch-app menu gives each name its
# own colour (light, dark) instead of the accent
APP_COLORS = {"pdf": ("#d64534", "#ef7a6a"), "png": ("#1f8f7e", "#4cc3ae"),
              "jpg": ("#c9781c", "#eaa752"), "docx": ("#2b62c9", "#6f9cf0"),
              "txt": ("#5d6573", "#a3abb8")}
ANY_INPUT = ("Convert files to PDF", "PDF to images", UNZIP)  # tools that take any file type

# ----- logo: blue tile with a folded corner, a white page and a bold arrow --------
# Shapes are in a 256 x 256 box (same geometry as logo/make_tile_variants.py,
# "Folded Tile + white page + Bold block arrow").
LOGO_COLORS = {
    False: dict(A="#2563eb", T1="#c9d8fb", W="#ffffff"),   # light mode
    True: dict(A="#3d8bff", T1="#c2d8ff", W="#ffffff"),    # dark mode
}


def _logo_shapes():
    import math
    f, r = 64, 58

    def corner(cx, cy, a0):
        return [(cx + r * math.cos(math.radians(a0 + 90 * i / 16)),
                 cy + r * math.sin(math.radians(a0 + 90 * i / 16))) for i in range(17)]

    tile = (corner(r, r, 180) + [(256 - f, 0), (256, f)]
            + corner(256 - r, 256 - r, 0) + corner(r, 256 - r, 90))
    x0, y0, x1, y1, fold, cy = 46, 38, 186, 224, 44, 150
    return [
        (tile, "A"),
        ([(256 - f, 0), (256 - f, f), (256, f)], "T1"),                    # tile fold
        ([(x0, y0), (x1 - fold, y0), (x1, y0 + fold), (x1, y1), (x0, y1)], "W"),  # page
        ([(x1 - fold, y0), (x1 - fold, y0 + fold), (x1, y0 + fold)], "T1"),  # page fold
        ([(72, cy - 15), (114, cy - 15), (114, cy - 38), (160, cy),          # arrow
          (114, cy + 38), (114, cy + 15), (72, cy + 15)], "A"),
    ]


def draw_logo(size, dark=False, accent=None):
    """The app logo as a transparent RGBA Pillow image, anti-aliased."""
    from PIL import Image, ImageDraw
    ss = 4
    k = size * ss / 256.0
    im = Image.new("RGBA", (size * ss, size * ss), (0, 0, 0, 0))
    d = ImageDraw.Draw(im)
    colors = LOGO_COLORS[bool(dark)]
    if accent:
        colors = dict(A=accent, T1=mix("#ffffff", accent, 0.28), W="#ffffff")
    for pts, c in _logo_shapes():
        d.polygon([(x * k, y * k) for x, y in pts], fill=colors[c])
    return im.resize((size, size), Image.LANCZOS)


_LOGO_CACHE = {}


def logo_photo(size, dark=False, accent=None):
    from PIL import ImageTk
    key = (size, bool(dark), accent)
    if key not in _LOGO_CACHE:
        _LOGO_CACHE[key] = ImageTk.PhotoImage(draw_logo(size, dark, accent))
    return _LOGO_CACHE[key]


MAX_FAVORITES = 5
MAX_RECENT = 8


def _settings_path():
    override = os.environ.get("PDFCONVERT_SETTINGS")
    if override:
        return override
    base = os.environ.get("APPDATA") or os.path.expanduser("~")
    return os.path.join(base, "dropconvert", "settings.json")


_migrated = False


def _migrate_old_settings():
    """Carry settings and signatures over from the old "pdfconvert" folder, once."""
    global _migrated
    if _migrated or os.environ.get("PDFCONVERT_SETTINGS"):
        return
    _migrated = True
    base = os.environ.get("APPDATA") or os.path.expanduser("~")
    new, old = os.path.join(base, "dropconvert"), os.path.join(base, "pdfconvert")
    try:
        if os.path.isdir(old) and not os.path.exists(os.path.join(new, "settings.json")):
            import shutil
            os.makedirs(new, exist_ok=True)
            for n in os.listdir(old):
                s, d = os.path.join(old, n), os.path.join(new, n)
                if os.path.isdir(s):
                    shutil.copytree(s, d, dirs_exist_ok=True)
                elif not os.path.exists(d):
                    shutil.copy2(s, d)
    except Exception:
        pass


def load_settings():
    import json
    _migrate_old_settings()
    try:
        with open(_settings_path(), "r", encoding="utf-8") as f:
            data = json.load(f)
        return data if isinstance(data, dict) else {}
    except Exception:
        return {}


def save_settings(data):
    import json
    try:
        path = _settings_path()
        os.makedirs(os.path.dirname(path), exist_ok=True)
        with open(path, "w", encoding="utf-8") as f:
            json.dump(data, f, indent=2)
    except Exception:
        pass  # favorites just won't persist; never worth crashing over


def _same_path(a, b):
    return os.path.normcase(os.path.normpath(a)) == os.path.normcase(os.path.normpath(b))


_SWITCH_CACHE = {}


def _pill_switch_image(w, h, bg, track, on):
    """Smooth, anti-aliased pill track + white knob (Tk can't anti-alias shapes,
    so draw it 4x larger with Pillow and scale down)."""
    key = (w, h, bg, track, on)
    if key not in _SWITCH_CACHE:
        from PIL import Image, ImageDraw, ImageTk
        s = 4
        im = Image.new("RGB", (w * s, h * s), bg)
        d = ImageDraw.Draw(im)
        d.rounded_rectangle((0, 0, w * s - 1, h * s - 1), radius=h * s // 2, fill=track)
        pad = 3 * s
        k = h * s - 2 * pad
        kx = w * s - pad - k if on else pad
        d.ellipse((kx, pad, kx + k, pad + k), fill="#ffffff")
        _SWITCH_CACHE[key] = ImageTk.PhotoImage(im.resize((w, h), Image.LANCZOS))
    return _SWITCH_CACHE[key]


class Switch(_CanvasWidget):
    """Toggle switch with a bold title and a wrapped description underneath.
    The text wraps to `wrap` pixels; call set_wrap() when the space changes."""

    TRACK_W, TRACK_H, GAP = 50, 28, 14

    def __init__(self, master, app, variable, text, desc="", command=None,
                 bg_role="card", wrap=320):
        super().__init__(master, app, bg_role, cursor="hand2")
        self.var, self.text, self.desc, self.command = variable, text, desc, command
        self.title_font = _font(10)
        self.desc_font = _font(9)
        self.wrap = wrap
        self.configure(width=self.TRACK_W + self.GAP + wrap, height=self.TRACK_H + 4)
        self.bind("<ButtonRelease-1>", self._click)
        self.draw()

    def set_wrap(self, wrap):
        wrap = max(120, int(wrap))
        if wrap != self.wrap:
            self.wrap = wrap
            self.configure(width=self.TRACK_W + self.GAP + wrap)
            self.draw()

    def _click(self, e):
        self.var.set(not self.var.get())
        self.draw()
        if self.command:
            self.command()

    def draw(self):
        T = self.T
        self.configure(bg=T[self.bg_role])
        self.delete("all")
        on = bool(self.var.get())
        tw, th = self.TRACK_W, self.TRACK_H
        y0 = 2
        if on:
            track = T["accent2"] if self.hover else T["accent"]
        else:
            track = T["switch_off_hover"] if self.hover else T["switch_off"]
        self._img = _pill_switch_image(tw, th, T[self.bg_role], track, on)
        self.create_image(0, y0, anchor="nw", image=self._img)
        x = tw + self.GAP
        y = y0 + (th - self.title_font.metrics("linespace")) / 2
        t = self.create_text(x, y, text=self.text, anchor="nw", width=self.wrap,
                             fill=T["text"], font=self.title_font)
        bottom = self.bbox(t)[3]
        if self.desc:
            d = self.create_text(x, bottom, text=self.desc, anchor="nw", width=self.wrap,
                                 fill=T["muted"], font=self.desc_font)
            bottom = self.bbox(d)[3]
        height = max(y0 + th + 2, bottom + 2)
        if int(self["height"]) != height:
            self.configure(height=height)


# ----- PDF viewer ------------------------------------------------------------------

def _icon(kind, cx, cy, col, w=1.8):
    """Small line icons for smooth_image, drawn around (cx, cy) in a ~16 px box."""
    import math

    def arc(r, a0, a1, x=cx, y=cy):
        n = 22
        return tuple((x + r * math.cos(math.radians(a0 + (a1 - a0) * i / n)),
                      y + r * math.sin(math.radians(a0 + (a1 - a0) * i / n)))
                     for i in range(n + 1))
    if kind == "bookmark":  # a ribbon
        return [("line", ((cx - 4.5, cy + 7), (cx - 4.5, cy - 6.5), (cx + 4.5, cy - 6.5),
                          (cx + 4.5, cy + 7), (cx, cy + 3), (cx - 4.5, cy + 7)), col, w)]
    if kind == "lock":
        return [("line", ((cx - 6, cy - 1), (cx + 6, cy - 1), (cx + 6, cy + 7), (cx - 6, cy + 7),
                          (cx - 6, cy - 1)), col, w),
                ("line", ((cx - 3.6, cy - 1),) + arc(3.6, 180, 360, cx, cy - 4)
                 + ((cx + 3.6, cy - 1),), col, w),
                ("line", ((cx, cy + 2), (cx, cy + 4)), col, w)]
    if kind == "note":  # a sticky note with a turned-up corner
        return [("line", ((cx - 6.5, cy - 6.5), (cx + 6.5, cy - 6.5), (cx + 6.5, cy + 2),
                          (cx + 2, cy + 6.5), (cx - 6.5, cy + 6.5), (cx - 6.5, cy - 6.5)), col, w),
                ("line", ((cx + 6.5, cy + 2), (cx + 2, cy + 2), (cx + 2, cy + 6.5)), col, w),
                ("line", ((cx - 3.5, cy - 2.5), (cx + 3.5, cy - 2.5)), col, w * 0.8)]
    if kind == "redact":  # a black bar over lines of text
        return [("line", ((cx - 7, cy - 5), (cx + 5, cy - 5)), col, w * 0.8),
                (cx - 7.5, cy - 2.2, cx + 7.5, cy + 2.6, 1.2, col),
                ("line", ((cx - 7, cy + 5.5), (cx + 3, cy + 5.5)), col, w * 0.8)]
    if kind == "edit":  # an I-beam cursor in a line of text
        return [("line", ((cx - 7, cy + 6.5), (cx - 1.5, cy + 6.5)), col, w * 0.8),
                ("line", ((cx + 3, cy - 7), (cx + 3, cy + 7)), col, w),
                ("line", ((cx + 0.5, cy - 7), (cx + 5.5, cy - 7)), col, w),
                ("line", ((cx + 0.5, cy + 7), (cx + 5.5, cy + 7)), col, w),
                ("line", ((cx - 7, cy - 1), (cx - 1.5, cy - 1)), col, w * 0.8)]
    if kind == "scan":  # corners of a frame round lines of text
        out = [("line", ((cx + sx * 7.5, cy + sy * 3.5), (cx + sx * 7.5, cy + sy * 7.5),
                         (cx + sx * 3.5, cy + sy * 7.5)), col, w)
               for sx in (-1, 1) for sy in (-1, 1)]
        return out + [("line", ((cx - 3.5, cy - 2), (cx + 3.5, cy - 2)), col, w * 0.8),
                      ("line", ((cx - 3.5, cy + 2), (cx + 2, cy + 2)), col, w * 0.8)]
    if kind in ("insert", "replace", "extract"):  # a page, with +, a swap, or an arrow out
        page = [("line", ((cx - 2, cy - 7.5), (cx - 7, cy - 7.5), (cx - 7, cy + 7.5),
                          (cx + 3, cy + 7.5), (cx + 3, cy + 3)), col, w)]
        if kind == "insert":
            return page + [("line", ((cx + 4, cy - 6.5), (cx + 4, cy - 0.5)), col, w),
                           ("line", ((cx + 1, cy - 3.5), (cx + 7, cy - 3.5)), col, w)]
        if kind == "replace":
            return page + [("line", ((cx + 0.5, cy - 5), (cx + 6.5, cy - 5)), col, w),
                           ("line", ((cx + 4.5, cy - 7.2), (cx + 6.8, cy - 5), (cx + 4.5, cy - 2.8)), col, w),
                           ("line", ((cx + 7, cy - 0.5), (cx + 1, cy - 0.5)), col, w * 0.9)]
        return page + [("line", ((cx - 1, cy - 2.5), (cx + 7, cy - 2.5)), col, w),
                       ("line", ((cx + 4.2, cy - 5.3), (cx + 7, cy - 2.5), (cx + 4.2, cy + 0.3)), col, w)]
    if kind in ("blank", "duplicate", "numbers"):
        page = [("line", ((cx - 6, cy - 7.5), (cx + 2, cy - 7.5), (cx + 6, cy - 3.5),
                          (cx + 6, cy + 7.5), (cx - 6, cy + 7.5), (cx - 6, cy - 7.5)), col, w)]
        if kind == "blank":  # just an empty page with its corner folded (the owner's 3)
            return [("line", ((cx - 7, cy - 8.5), (cx + 2, cy - 8.5), (cx + 7, cy - 3.5),
                              (cx + 7, cy + 8.5), (cx - 7, cy + 8.5), (cx - 7, cy - 8.5)), col, w),
                    ("line", ((cx + 1.5, cy - 8), (cx + 1.5, cy - 3), (cx + 6.5, cy - 3)), col, w * 0.72)]
        if kind == "numbers":  # a page with a short line and a number mark at its foot
            return page + [("line", ((cx - 3, cy - 3), (cx + 3, cy - 3)), col, w * 0.8),
                           ("line", ((cx - 3, cy), (cx + 3, cy)), col, w * 0.8),
                           ("line", ((cx - 1.5, cy + 3), (cx - 2, cy + 6)), col, w * 0.7),
                           ("line", ((cx + 1.5, cy + 3), (cx + 1, cy + 6)), col, w * 0.7),
                           ("line", ((cx - 3, cy + 4), (cx + 3, cy + 4)), col, w * 0.7)]
        return [("line", ((cx - 3, cy - 7.5), (cx + 7, cy - 7.5), (cx + 7, cy + 4.5)), col, w),
                ("line", ((cx - 7, cy - 4.5), (cx + 3.5, cy - 4.5), (cx + 3.5, cy + 7.5),
                          (cx - 7, cy + 7.5), (cx - 7, cy - 4.5)), col, w)]  # two pages
    if kind == "crop":
        return [("line", ((cx - 4, cy - 7.5), (cx - 4, cy + 4), (cx + 7.5, cy + 4)), col, w),
                ("line", ((cx - 7.5, cy - 4), (cx + 4, cy - 4), (cx + 4, cy + 7.5)), col, w)]
    if kind == "folder":
        return [("line", ((cx - 7, cy + 6), (cx - 7, cy - 6), (cx - 2, cy - 6), (cx, cy - 3.5),
                          (cx + 7, cy - 3.5), (cx + 7, cy + 6), (cx - 7, cy + 6)), col, w)]
    if kind == "power":
        return [("line", arc(6, -60, 240, cx, cy + 1), col, w),
                ("line", ((cx, cy - 7), (cx, cy)), col, w)]
    if kind == "two":  # two pages next to each other, an open book
        return [("line", ((cx - 9, cy - 7), (cx + 9, cy - 7), (cx + 9, cy + 7), (cx - 9, cy + 7), (cx - 9, cy - 7)), col, w),
                ("line", ((cx, cy - 7), (cx, cy + 7)), col, w)]
    if kind == "moon":  # dark pages: a crescent, its outer edge and the bite out of it
        a = [(cx + 7.5 * math.cos(math.radians(t)), cy + 7.5 * math.sin(math.radians(t))) for t in range(5, 266, 9)]
        b = [(cx + 3.2 + 6.2 * math.cos(math.radians(t)), cy - 3.2 + 6.2 * math.sin(math.radians(t))) for t in range(222, 48, -9)]
        return [("line", tuple(a + b + a[:1]), col, w)]
    if kind in ("full", "unfull"):  # four corners, outwards or inwards
        a, b = (8, 3) if kind == "full" else (3, 8)
        return [("line", ((cx + sx * b, cy + sy * a), (cx + sx * a, cy + sy * a), (cx + sx * a, cy + sy * b)), col, w)
                for sx in (-1, 1) for sy in (-1, 1)]
    if kind == "plus":
        return [("line", ((cx - 5, cy), (cx + 5, cy)), col, w),
                ("line", ((cx, cy - 5), (cx, cy + 5)), col, w)]
    if kind == "minus":
        return [("line", ((cx - 5, cy), (cx + 5, cy)), col, w)]
    if kind == "search":
        return [("line", arc(5, 0, 360, cx - 1.5, cy - 1.5), col, w),
                ("line", ((cx + 2.3, cy + 2.3), (cx + 6.5, cy + 6.5)), col, w)]
    if kind == "rotate":  # clockwise, open at the top right
        return [("line", arc(6, -20, -310), col, w),
                ("poly", ((cx + 7.5, cy - 7), (cx + 7.5, cy - 0.5), (cx + 1.5, cy - 1.5)), col)]
    if kind == "redo":  # undo, mirrored
        return [(sh[0], tuple((2 * cx - x, y) for x, y in sh[1])) + tuple(sh[2:])
                for sh in _icon("undo", cx, cy, col, w)]
    if kind == "undo":
        return [("line", ((cx - 5, cy - 2),) + arc(4.2, -90, 90, cx + 2.5, cy + 2.2)
                 + ((cx - 3, cy + 6.4),), col, w),
                ("poly", ((cx - 7.5, cy - 2), (cx - 2, cy - 6.5), (cx - 2, cy + 2.5)), col)]
    if kind == "trash":
        return [("line", ((cx - 6, cy - 4), (cx + 6, cy - 4)), col, w),
                ("line", ((cx - 2, cy - 4), (cx - 1.5, cy - 6.5), (cx + 1.5, cy - 6.5),
                          (cx + 2, cy - 4)), col, w),
                ("line", ((cx - 4.5, cy - 3.5), (cx - 3.7, cy + 6.5), (cx + 3.7, cy + 6.5),
                          (cx + 4.5, cy - 3.5)), col, w)]
    if kind == "text":
        return [("line", ((cx - 5.5, cy - 3.5), (cx - 5.5, cy - 6), (cx + 5.5, cy - 6),
                          (cx + 5.5, cy - 3.5)), col, w),
                ("line", ((cx, cy - 6), (cx, cy + 6)), col, w),
                ("line", ((cx - 2.5, cy + 6), (cx + 2.5, cy + 6)), col, w)]
    if kind == "print":
        return [("line", ((cx - 3.8, cy - 2.6), (cx - 3.8, cy - 7), (cx + 3.8, cy - 7),
                          (cx + 3.8, cy - 2.6)), col, w),
                ("line", ((cx - 4, cy + 3.4), (cx - 7, cy + 3.4), (cx - 7, cy - 2.6),
                          (cx + 7, cy - 2.6), (cx + 7, cy + 3.4), (cx + 4, cy + 3.4)), col, w),
                ("line", ((cx - 3.8, cy + 1), (cx + 3.8, cy + 1), (cx + 3.8, cy + 7),
                          (cx - 3.8, cy + 7), (cx - 3.8, cy + 1)), col, w)]
    if kind in ("drop", "eye", "info"):
        k = w / 1.8
        if kind == "drop":  # an arrow into a tray
            return [("line", ((cx, cy - 8 * k), (cx, cy + 2 * k)), col, w),
                    ("line", ((cx - 4.5 * k, cy - 2.4 * k), (cx, cy + 2 * k),
                              (cx + 4.5 * k, cy - 2.4 * k)), col, w),
                    ("line", ((cx - 8 * k, cy + 2 * k), (cx - 8 * k, cy + 7 * k),
                              (cx + 8 * k, cy + 7 * k), (cx + 8 * k, cy + 2 * k)), col, w)]
        if kind == "eye":
            lid = [(cx + 9 * k * u, cy - 5.5 * k * (1 - u * u))
                   for u in [n / 10 for n in range(-10, 11)]]
            low = [(x, 2 * cy - y) for x, y in reversed(lid)]
            return [("line", tuple(lid + low), col, w), ("line", arc(2.2 * k, 0, 360), col, w)]
        return [("line", ((cx, cy - 0.5), (cx, cy + 4.2)), col, w + 0.2),
                ("line", ((cx, cy - 4.2), (cx, cy - 4)), col, w + 0.6)]
    if kind == "tick":
        return [("line", ((cx - 6, cy + 0.5), (cx - 1.8, cy + 4.8), (cx + 6, cy - 4.8)),
                 col, w + 0.3)]
    if kind == "draw":  # a pencil
        return [("line", ((cx - 5.5, cy + 5.5), (cx - 4.6, cy + 2), (cx + 3.4, cy - 6),
                          (cx + 6, cy - 3.4), (cx - 2, cy + 4.6), (cx - 5.5, cy + 5.5)), col, w - 0.2),
                ("line", ((cx + 1.4, cy - 4), (cx + 4, cy - 1.4)), col, w - 0.4)]
    if kind == "marker":  # a highlighter over its line
        return [("poly", ((cx - 3.8, cy + 1.2), (cx + 3.2, cy - 7), (cx + 6.6, cy - 4),
                          (cx - 0.4, cy + 4.2)), col),
                ("poly", ((cx - 4.8, cy + 2.4), (cx - 1.6, cy + 5), (cx - 6.4, cy + 5)), col),
                ("line", ((cx - 6, cy + 7.2), (cx + 6, cy + 7.2)), col, w)]
    if kind == "sign":  # a pen stroke on a line
        return [("line", ((cx - 6.5, cy + 2.5), (cx - 4.2, cy - 2.5), (cx - 2.4, cy - 5.6),
                          (cx - 1.2, cy - 5.2), (cx - 1.8, cy - 2), (cx - 3, cy + 2.2),
                          (cx - 2, cy + 2.6), (cx, cy - 1.2), (cx + 1, cy - 1),
                          (cx + 0.8, cy + 1.6), (cx + 2, cy + 2), (cx + 3.6, cy + 0.4),
                          (cx + 4.6, cy + 1.6), (cx + 6.5, cy + 1.2)), col, w - 0.2),
                ("line", ((cx - 6.5, cy + 6.4), (cx + 6.5, cy + 6.4)), col, w - 0.4)]
    if kind == "up":
        return [("line", ((cx - 4.5, cy + 2.2), (cx, cy - 2.3), (cx + 4.5, cy + 2.2)), col, w)]
    return [("line", ((cx - 4.5, cy - 2.2), (cx, cy + 2.3), (cx + 4.5, cy - 2.2)), col, w)]


# the sidebar's icons: lines on a 24 x 24 grid, and circles (x, y, radius)
NAV_ICONS = {
    "Convert files to PDF": (  # a page
        ((14, 3), (7, 3), (5.6, 3.6), (5, 5), (5, 19), (5.6, 20.4), (7, 21), (17, 21),
         (18.4, 20.4), (19, 19), (19, 8), (14, 3), (14, 8), (19, 8)),
        ((9, 13), (15, 13)), ((9, 17), (13, 17))),
    "PDF to images": (  # a picture
        ((7, 4), (17, 4), (19.1, 4.9), (20, 7), (20, 17), (19.1, 19.1), (17, 20), (7, 20),
         (4.9, 19.1), (4, 17), (4, 7), (4.9, 4.9), (7, 4)), (9, 9.5, 1.5),
        ((5, 18), (10, 13), (14, 17), (16, 15), (19.6, 18.4))),
    "PDF to Word (.docx)": (((4, 7), (20, 7)), ((4, 12), (20, 12)), ((4, 17), (13, 17))),
    "PDF to text": (((5, 7.5), (5, 5), (19, 5), (19, 7.5)), ((12, 5), (12, 19)),
                    ((9, 19), (15, 19))),
    "Merge PDFs": (  # two sheets
        ((6, 4), (13, 4), (14.4, 4.6), (15, 6), (15, 13), (14.4, 14.4), (13, 15), (6, 15),
         (4.600, 14.4), (4, 13), (4, 6), (4.600, 4.600), (6, 4)),
        ((19, 9), (19, 17), (18.4, 18.4), (17, 19), (9, 19))),
    "Split PDF": ((6, 7, 2.5), (6, 17, 2.5), ((8.2, 8.5), (19.5, 17)),  # scissors
                  ((8.2, 15.5), (19.5, 7))),
    "Compress PDF": (((9, 4), (9, 9), (4, 9)), ((15, 4), (15, 9), (20, 9)),
                     ((9, 20), (9, 15), (4, 15)), ((15, 20), (15, 15), (20, 15))),
    UNZIP: (  # a box
        ((5, 4), (19, 4), (20, 5), (20, 8), (19, 9), (5, 9), (4, 8), (4, 5), (5, 4)),
        ((6, 9), (6, 18), (6.6, 19.4), (8, 20), (16, 20), (17.4, 19.4), (18, 18), (18, 9)),
        ((10, 13), (14, 13))),
    MEDIA_ACTION: (  # a film frame with a play sign
        ((6, 5), (18, 5), (19.4, 5.6), (20, 7), (20, 17), (19.4, 18.4), (18, 19), (6, 19),
         (4.6, 18.4), (4, 17), (4, 7), (4.6, 5.6), (6, 5)),
        ((10, 9), (15.5, 12), (10, 15), (10, 9))),
    VIEW_ACTION: (  # an eye
        tuple((3 + n * 0.9, 12 - 6 * (1 - ((n - 10) / 10) ** 2)) for n in range(21))
        + tuple((21 - n * 0.9, 12 + 6 * (1 - ((n - 10) / 10) ** 2)) for n in range(21)),
        (12, 12, 2.5)),
}


def nav_icon(action, cx, cy, col, w=1.6):
    import math
    out, k = [], 21 / 24
    for part in NAV_ICONS[action]:
        if not isinstance(part[0], tuple):
            x, y, r = part
            part = [(x + r * math.cos(a * math.pi / 10), y + r * math.sin(a * math.pi / 10))
                    for a in range(21)]
        out.append(("line", tuple((cx + (x - 12) * k, cy + (y - 12) * k) for x, y in part),
                    col, w))
    return out


def rich_text(cv, x, y, width, text, T, size=10, one_line=False, tags="rich", chip_bg="tint",
              fg="sub", chip_fg="text"):
    """Draw words with **bold** parts and [[chips]] on a canvas, wrapped to width.
    Returns the y just below. (Keeps its images on the canvas, in _rich_imgs.)"""
    import re
    text = tr(text)
    fonts = {"": _font(size), "b": _font(size, True), "c": _font(size - 1)}
    lh, cx, cy = fonts[""].metrics("linespace") + 5, x, y
    pieces, gap = [], False
    for m in re.finditer(r"\s+|\[\[(!?)(.+?)\]\]|\*\*(.+?)\*\*|[^\s\[*]+|.", text):
        if m.group().isspace():
            gap = True
            continue
        if m.group(2):
            pieces.append(("!" if m.group(1) else "c", m.group(2), gap))
        elif m.group(3):
            for n, w in enumerate(m.group(3).split()):
                pieces.append(("b", w, gap or n > 0))
        else:
            pieces.append(("", m.group(), gap))
        gap = False
    space = fonts[""].measure(" ")
    cv._rich_cut = False
    for kind, s, gap in pieces:
        chip = kind in ("c", "!")
        f = fonts["c" if chip else kind]
        w = f.measure(s) + (16 if chip else 0)
        if gap and cx > x:
            cx += 6 if chip else space + 1
        if cx + w > x + width and cx > x:
            if one_line:
                cv._rich_cut = True
                break
            cx, cy = x, cy + lh + (4 if chip else 0)
        mid = cy + lh / 2
        if chip:
            h = f.metrics("linespace") + 6
            # (grey, so it doesn't look like a button)
            col = T["tint_hover"] if kind == "!" else T[chip_bg]
            ink = T["text"] if kind == "!" else T[chip_fg]            # corners must match what's behind: the caller says, in cv._rich_bg
            im = smooth_image(int(w), h, cv._rich_bg, [(0, 0, int(w), h, 7, col)])
            cv._rich_imgs.append(im)
            cv.create_image(cx, mid, anchor="w", image=im, tags=tags)
            cv.create_text(cx + w / 2, mid, text=s, font=f, tags=tags,
                           fill=ink)
        else:
            cv.create_text(cx, mid, anchor="w", text=s, font=f, tags=tags,
                           fill=T["text"] if kind == "b" else T[fg])
        cx += w
    cv._rich_end = cx - x  # how wide the last line came out
    return cy + lh


class Note(_CanvasWidget):
    """A hint, in a soft box with an icon (see rich_text for the markup)."""

    def __init__(self, master, app, text, icon="info", wrap=400, bg_role="card", soft=False,
                 height=None):
        self.text, self.icon, self.wrap = text, icon, wrap
        self.fix_h = height  # beside a picker: no taller than it (by design)
        self.soft = soft  # a soft blue box with a thin edge and no icon (the options' tips)
        super().__init__(master, app, bg_role)
        self.draw()

    def set_wrap(self, wrap):
        wrap = max(140, int(wrap))
        if wrap != self.wrap:
            self.wrap = wrap
            self.draw()

    def _set_hover(self, on):
        pass

    def draw(self):
        T, w = self.T, self.wrap
        bg = T[self.bg_role]
        self.delete("all")
        if self.soft:
            self._rich_imgs, self._rich_bg = [], T["soft"]
            h = int(rich_text(self, 12, 8, w - 24, self.text, T, size=9,  # (smaller: owner)
                              chip_bg="card") + 8)
            if self.fix_h and h - 8 <= self.fix_h:  # one line: the picker's height, centred
                self.move("all", 0, (self.fix_h - h) / 2)
                h = self.fix_h
            box = self.bbox("all")  # the box ends where the words end (by design)
            if box:
                w = min(w, box[2] + 13)
            self._img = smooth_image(w, h, bg, [(0, 0, w, h, 10, T["ring"]),
                                                (1, 1, w - 1, h - 1, 9, T["soft"])])
            self.create_image(0, 0, anchor="nw", image=self._img, tags="bg")
            self.tag_lower("bg")
            self.configure(bg=bg, width=w, height=h)
            return
        self._rich_imgs, self._rich_bg = [], T["tint"]
        bottom = rich_text(self, 42, 9, w - 56, self.text, T, chip_bg="card")
        h = int(bottom + 9)
        self._img = smooth_image(w, h, bg, [(0, 0, w, h, 10, T["tint"]),
                                            (12, 10, 32, 30, 10, T["accent"])]
                                 + _icon(self.icon, 22, 20, T["on_accent"], 1.6))
        self.create_image(0, 0, anchor="nw", image=self._img, tags="bg")
        self.tag_lower("bg")
        self.configure(bg=bg, width=w, height=h)


INKS = ("#111111", "#1d4ed8", "#dc2626")  # typing and ticks


def _signature_dir():
    return os.path.join(os.path.dirname(os.path.abspath(_settings_path())), "signatures")


def saved_signatures():
    """The signatures kept on this PC, newest first."""
    d = _signature_dir()
    try:
        names = [f for f in os.listdir(d) if f.startswith("sig-") and f.endswith(".png")]
    except OSError:
        return []
    return [os.path.join(d, f) for f in sorted(names, reverse=True)][:3]


def keep_signature(png):
    import time
    try:
        os.makedirs(_signature_dir(), exist_ok=True)
        for old in saved_signatures():
            with open(old, "rb") as f:
                if f.read() == png:
                    return
        with open(os.path.join(_signature_dir(), f"sig-{int(time.time() * 1000)}.png"),
                  "wb") as f:
            f.write(png)
        for old in saved_signatures_all()[3:]:
            os.remove(old)
    except OSError:
        pass


def saved_signatures_all():
    d = _signature_dir()
    return [os.path.join(d, f) for f in sorted(os.listdir(d), reverse=True)
            if f.startswith("sig-") and f.endswith(".png")]


def _ink_picture(mask, color):
    """A see-through picture: `mask` (a grey image) says where the ink is."""
    from PIL import Image
    im = Image.new("RGBA", mask.size, color)
    im.putalpha(mask)
    box = mask.getbbox()
    return im.crop(box) if box else None


def drawn_signature(strokes, color, size, zoom=4, width=3.0):
    """Pen strokes [[(x, y), ...]] as a mask picture, smoothed into curves."""
    from PIL import Image, ImageDraw
    mask = Image.new("L", (size[0] * zoom, size[1] * zoom), 0)
    d = ImageDraw.Draw(mask)
    r = width * zoom / 2

    def dot(x, y):
        d.ellipse((x * zoom - r, y * zoom - r, x * zoom + r, y * zoom + r), fill=255)
    for pts in strokes:
        p = [pts[0]] + list(pts) + [pts[-1]]
        dot(*pts[0])
        for a, b, c, e in zip(p, p[1:], p[2:], p[3:]):  # Catmull-Rom through the points
            n = max(2, int((abs(c[0] - b[0]) + abs(c[1] - b[1])) * zoom / 2))
            for k in range(n + 1):
                u = k / n
                dot(*(0.5 * (2 * b[j] + (c[j] - a[j]) * u
                             + (2 * a[j] - 5 * b[j] + 4 * c[j] - e[j]) * u * u
                             + (3 * b[j] - a[j] - 3 * c[j] + e[j]) * u ** 3) for j in (0, 1)))
    return mask


def typed_signature(text, font_path, height=150):
    from PIL import Image, ImageDraw, ImageFont
    f = ImageFont.truetype(font_path, height)
    x0, y0, x1, y1 = f.getbbox(text)
    mask = Image.new("L", (x1 - x0 + 40, y1 - y0 + 40), 0)
    ImageDraw.Draw(mask).text((20 - x0, 20 - y0), text, font=f, fill=255)
    return mask


def photo_signature(path):
    """A photo or scan of a signature, with its paper made see-through."""
    from PIL import Image, ImageOps
    im = Image.open(path)
    im = ImageOps.exif_transpose(im)
    im.thumbnail((1400, 1400))
    if im.mode in ("RGBA", "LA", "P") and im.convert("RGBA").getchannel("A").getextrema()[0] < 250:
        im = im.convert("RGBA")  # already see-through
    else:
        grey = ImageOps.autocontrast(im.convert("L"), cutoff=1)
        alpha = grey.point([max(0, min(255, int((190 - v) * 2.2))) for v in range(256)])
        im = im.convert("RGBA")
        im.putalpha(alpha)
    box = im.getchannel("A").getbbox()
    return im.crop(box) if box else None


def script_fonts():
    """Handwriting fonts that come with Windows or Office, best first."""
    d = os.path.join(os.environ.get("WINDIR", r"C:\Windows"), "Fonts")
    return [p for p in (os.path.join(d, f) for f in (
        "segoesc.ttf", "Inkfree.ttf", "BRUSHSCI.TTF", "FRSCRIPT.TTF", "LHANDW.TTF"))
        if os.path.isfile(p)]


def remove_signature(path):
    try:
        os.remove(path)
    except OSError:
        pass


# --------------------------------------------------------------------------
# printing
# --------------------------------------------------------------------------

def printers():
    """(the names of this PC's printers, usual one first; the usual one or None)"""
    import win32print
    names = [p[2] for p in win32print.EnumPrinters(
        win32print.PRINTER_ENUM_LOCAL | win32print.PRINTER_ENUM_CONNECTIONS, None, 1)]
    try:
        usual = win32print.GetDefaultPrinter()
    except Exception:
        usual = None
    names.sort(key=lambda n: (n != usual, n.lower() == "fax", n.lower()))
    return names, usual if usual in names else None


def printer_can(name):
    """(colour, both sides, its own copies) for a printer; hopeful if it won't say."""
    import win32print
    h = None
    try:
        h = win32print.OpenPrinter(name)
        port = win32print.GetPrinter(h, 2)["pPortName"]

        def ask(what):
            return win32print.DeviceCapabilities(name, port, what)
        return ask(32) == 1, ask(7) == 1, ask(18) > 1
    except Exception:
        return True, True, False
    finally:
        if h:
            win32print.ClosePrinter(h)


PRINT_DPI = 300


def print_pdf(doc, pages, o, title, out=None, on_page=None):
    """Print pages (0-based) of an open PDF. `o`: printer, copies, color, both (sides),
    fit, and devmode (from the printer's own settings box, or None)."""
    import win32con, win32gui, win32print
    from PIL import Image, ImageWin
    h = win32print.OpenPrinter(o["printer"])
    try:
        dm = o.get("devmode") or win32print.GetPrinter(h, 2)["pDevMode"]
        color, both, copies = printer_can(o["printer"])
        if dm is not None:
            dm.Fields |= win32con.DM_COLOR | win32con.DM_COPIES | win32con.DM_ORIENTATION
            dm.Orientation = 1  # (wide pages are turned to suit)
            dm.Color = 2 if o["color"] and color else 1
            dm.Copies = o["copies"] if copies else 1
            if copies:
                dm.Fields |= win32con.DM_COLLATE
                dm.Collate = 1
            if both:
                dm.Fields |= win32con.DM_DUPLEX
                dm.Duplex = 2 if o["both"] else 1
            win32print.DocumentProperties(0, h, o["printer"], dm, dm,
                                          win32con.DM_IN_BUFFER | win32con.DM_OUT_BUFFER)
    finally:
        win32print.ClosePrinter(h)
    dc = win32gui.CreateDC("WINSPOOL", o["printer"], dm)
    try:
        def cap(n):
            return win32print.GetDeviceCaps(dc, n)
        pw, ph, dx, dy = cap(8), cap(10), cap(88), cap(90)  # what it can reach, its dpi
        fw, fh, ox, oy = cap(110), cap(111), cap(112), cap(113)  # the whole sheet
        win32print.StartDoc(dc, (title, out, None, 0))
        try:
            order = list(pages) * (1 if copies and dm is not None else o["copies"])
            for n, i in enumerate(order):
                page = doc[i]
                w, hh = page.rect.width / 72, page.rect.height / 72  # inches on paper
                turn = (w > hh) != (pw / dx > ph / dy) and abs(w - hh) > 0.02
                if turn:
                    w, hh = hh, w
                k = min(pw / dx / w, ph / dy / hh) if o["fit"] else 1
                w, hh = w * k, hh * k
                at = min(PRINT_DPI, dx) / 72 * k
                at = min(at, 9000 / max(page.rect.width, page.rect.height))
                pix = page.get_pixmap(matrix=fitz.Matrix(at, at), alpha=False)
                im = Image.frombytes("RGB", (pix.width, pix.height), pix.samples)
                pix = page = None
                if turn:
                    im = im.transpose(Image.ROTATE_90)
                if not o["color"]:
                    im = im.convert("L").convert("RGB")
                if o["fit"]:
                    x, y = (pw - w * dx) / 2, (ph - hh * dy) / 2
                else:
                    x, y = (fw - w * dx) / 2 - ox, (fh - hh * dy) / 2 - oy
                win32print.StartPage(dc)
                ImageWin.Dib(im).draw(dc, (round(x), round(y), round(x + w * dx),
                                           round(y + hh * dy)))
                win32print.EndPage(dc)
                if on_page:
                    on_page(n + 1, len(order))
            win32print.EndDoc(dc)
        except BaseException:
            try:
                win32print.AbortDoc(dc)
            except Exception:
                pass
            raise
    finally:
        win32gui.DeleteDC(dc)


class QuickPage:
    """Quick Convert: what a file is, and what it can become."""

    # -- 2: what should it become?
    @staticmethod
    def kind(path):
        ext = os.path.splitext(path)[1][1:].upper()
        return {"JPEG": "JPG", "JPE": "JPG", "JFIF": "JPG", "TIFF": "TIF", "HEIF": "HEIC",
                "HIF": "HEIC", "HTM": "HTML", "MARKDOWN": "MD"}.get(ext, ext)

    @classmethod
    def targets(cls, path):
        """[(what it's called, letters on the tile, the tool, picture format)]"""
        pics = [(IMG_FORMATS[k][0], IMG_FORMATS[k][1][1:].upper(), "PDF to images", k)
                for k in ("JPG", "PNG", "WEBP", "TIFF", "HEIC", "AVIF", "GIF", "ICO")
                if k in IMG_FORMATS]
        ext = os.path.splitext(path)[1].lower()
        if ext == ".pdf":
            out = [(v[0], k, "PDF to Word (.docx)", k) for k, v in OFFICE_KINDS.items()] \
                + pics[:4] + [("SVG", "SVG", "PDF to images", "SVG")] \
                + [(v[0], k, "PDF to text", k) for k, v in TEXT_KINDS.items()]
        elif ext in IMAGE_EXT:
            out = [("PDF", "PDF", "Convert files to PDF", "")] + pics
        elif ext in MEDIA_EXT:  # a video becomes another video or just its sound
            out = [(v[0], k, MEDIA_ACTION, k) for k, v in MEDIA_KINDS.items()
                   if ext in VIDEO_EXT or k not in VIDEO_KINDS]
        else:
            out = [("PDF", "PDF", "Convert files to PDF", "")] + pics[:4]
        return [t for t in out if t[1] != cls.kind(path)]


def ago(t):
    """'just now', '5 min ago', '3 hours ago', 'yesterday', '12 Oct'."""
    import time
    s = time.time() - t
    if s < 60:
        return "just now"
    if s < 3600:
        return f"{int(s // 60)} min ago"
    if s < 86400:
        n = int(s // 3600)
        return f"{n} hour{'s' if n > 1 else ''} ago"
    if s < 2 * 86400:
        return "yesterday"
    d = time.localtime(t)
    return f"{d.tm_mday} {time.strftime('%b', d)}"


_OCR_PS = r"""
$ErrorActionPreference = 'Stop'
Add-Type -AssemblyName System.Runtime.WindowsRuntime
$null = [Windows.Media.Ocr.OcrEngine, Windows.Foundation, ContentType = WindowsRuntime]
$null = [Windows.Graphics.Imaging.BitmapDecoder, Windows.Foundation, ContentType = WindowsRuntime]
$null = [Windows.Storage.StorageFile, Windows.Storage, ContentType = WindowsRuntime]
$as = [System.WindowsRuntimeSystemExtensions].GetMethods() | Where-Object {
  $_.Name -eq 'AsTask' -and $_.GetParameters().Count -eq 1 -and
  $_.GetParameters()[0].ParameterType.Name -eq 'IAsyncOperation`1' } | Select-Object -First 1
function Wait-Op($op, [Type]$t) { $k = $as.MakeGenericMethod($t).Invoke($null, @($op)); $k.Wait() | Out-Null; $k.Result }
$tag, $rest = $args
if ($tag -eq 'list') { ([Windows.Media.Ocr.OcrEngine]::AvailableRecognizerLanguages | % { $_.LanguageTag }) -join ' '; exit 0 }
$eng = $null
if ($tag -ne 'auto') {
  $null = [Windows.Globalization.Language, Windows.Globalization, ContentType = WindowsRuntime]
  $eng = [Windows.Media.Ocr.OcrEngine]::TryCreateFromLanguage((New-Object Windows.Globalization.Language $tag)) }
if ($eng -eq $null) { $eng = [Windows.Media.Ocr.OcrEngine]::TryCreateFromUserProfileLanguages() }
if ($eng -eq $null) {  # (Windows itself is in a language it can't read: any it can)
  $any = [Windows.Media.Ocr.OcrEngine]::AvailableRecognizerLanguages | Select-Object -First 1
  if ($any) { $eng = [Windows.Media.Ocr.OcrEngine]::TryCreateFromLanguage($any) } }
if ($eng -eq $null) { throw 'no-language' }
$out = @()
foreach ($p in $rest) {
  try {
  $f = Wait-Op ([Windows.Storage.StorageFile]::GetFileFromPathAsync($p)) ([Windows.Storage.StorageFile])
  $s = Wait-Op ($f.OpenAsync([Windows.Storage.FileAccessMode]::Read)) ([Windows.Storage.Streams.IRandomAccessStream])
  $d = Wait-Op ([Windows.Graphics.Imaging.BitmapDecoder]::CreateAsync($s)) ([Windows.Graphics.Imaging.BitmapDecoder])
  $b = Wait-Op ($d.GetSoftwareBitmapAsync()) ([Windows.Graphics.Imaging.SoftwareBitmap])
  $r = Wait-Op ($eng.RecognizeAsync($b)) ([Windows.Media.Ocr.OcrResult])
  $ws = New-Object System.Collections.ArrayList
  $n = 0
  foreach ($ln in $r.Lines) { foreach ($w in $ln.Words) {
    $q = $w.BoundingRect
    $null = $ws.Add(@($w.Text, [double]$q.X, [double]$q.Y, [double]$q.Width, [double]$q.Height, $n)) }; $n++ }
  $s.Dispose()
  $a = 0; if ($r.TextAngle -ne $null) { $a = [double]$r.TextAngle }
  $out += ,@{ a = $a; w = $ws }
  } catch { $out += ,@{ a = 0; w = @() } }
}
[Console]::OutputEncoding = [Text.Encoding]::UTF8
ConvertTo-Json -InputObject $out -Depth 5 -Compress
"""


_MEDIA_PS = r"""
$ErrorActionPreference = 'Stop'
Add-Type -AssemblyName System.Runtime.WindowsRuntime
$null = [Windows.Storage.StorageFile, Windows.Storage, ContentType = WindowsRuntime]
$null = [Windows.Media.Transcoding.MediaTranscoder, Windows.Media.Transcoding, ContentType = WindowsRuntime]
$null = [Windows.Media.MediaProperties.MediaEncodingProfile, Windows.Media.MediaProperties, ContentType = WindowsRuntime]
$ms = [System.WindowsRuntimeSystemExtensions].GetMethods()
$op1 = $ms | Where-Object { $_.Name -eq 'AsTask' -and $_.GetParameters().Count -eq 1 -and
  $_.GetParameters()[0].ParameterType.Name -eq 'IAsyncOperation`1' } | Select-Object -First 1
$actP = $ms | Where-Object { $_.Name -eq 'AsTask' -and $_.GetParameters().Count -eq 1 -and
  $_.GetParameters()[0].ParameterType.Name -eq 'IAsyncActionWithProgress`1' } | Select-Object -First 1
function Wait-Op($op, [Type]$t) { $k = $op1.MakeGenericMethod($t).Invoke($null, @($op)); $k.Wait() | Out-Null; $k.Result }
$src, $dir, $name, $kind, $hw, $mute = $args
$P = [Windows.Media.MediaProperties.MediaEncodingProfile]
$hi = [Windows.Media.MediaProperties.AudioEncodingQuality]::High
$auto = [Windows.Media.MediaProperties.VideoEncodingQuality]::Auto
$prof = switch ($kind) {
  'mp4' { $P::CreateMp4($auto) } 'wmv' { $P::CreateWmv($auto) }
  'mp3' { $P::CreateMp3($hi) } 'm4a' { $P::CreateM4a($hi) } 'wma' { $P::CreateWma($hi) }
  'wav' { $P::CreateWav($hi) } 'flac' { $P::CreateFlac($hi) } }
if ($mute -eq '1') { $prof.Audio = $null }
$in = Wait-Op ([Windows.Storage.StorageFile]::GetFileFromPathAsync($src)) ([Windows.Storage.StorageFile])
$folder = Wait-Op ([Windows.Storage.StorageFolder]::GetFolderFromPathAsync($dir)) ([Windows.Storage.StorageFolder])
$out = Wait-Op ($folder.CreateFileAsync($name, [Windows.Storage.CreationCollisionOption]::ReplaceExisting)) ([Windows.Storage.StorageFile])
$t = New-Object Windows.Media.Transcoding.MediaTranscoder
$t.HardwareAccelerationEnabled = ($hw -eq '1')
$prep = Wait-Op ($t.PrepareFileTranscodeAsync($in, $out, $prof)) ([Windows.Media.Transcoding.PrepareTranscodeResult])
if (-not $prep.CanTranscode) { throw ('cant:' + $prep.FailureReason) }
$k = $actP.MakeGenericMethod([double]).Invoke($null, @($prep.TranscodeAsync())); $k.Wait() | Out-Null
'ok'
"""


def _run_watched(cmd, grows=None, stuck=45):
    """Run a Windows helper without a window, for as long as it's doing something: (exit code,
    output, errors). None if it froze: no work, no reading or writing and no growth of the
    file `grows` for `stuck` seconds (it's stopped then). A long video may take hours."""
    import subprocess

    class IO(ctypes.Structure):
        _fields_ = [(n, ctypes.c_ulonglong) for n in ("r", "w", "o", "rb", "wb", "ob")]

    def done():
        """(processor seconds, bytes read and written, the file's size) so far"""
        t, io = [ctypes.c_ulonglong() for _ in range(4)], IO()
        k, h = ctypes.windll.kernel32, ctypes.c_void_p(int(p._handle))
        k.GetProcessTimes(h, *[ctypes.byref(x) for x in t])
        k.GetProcessIoCounters(h, ctypes.byref(io))
        try:
            size = os.path.getsize(grows) if grows else 0
        except OSError:
            size = 0
        return (t[2].value + t[3].value) / 1e7, io.rb + io.wb, size

    p = subprocess.Popen(cmd, stdout=subprocess.PIPE, stderr=subprocess.PIPE,
                         creationflags=0x08000000)
    last, quiet = done(), 0
    while True:
        try:
            out, err = p.communicate(timeout=1)
            return p.returncode, out, err
        except subprocess.TimeoutExpired:
            now = done()
            if now[0] - last[0] > 0.1 or now[1] - last[1] > 65536 or now[2] != last[2]:
                last, quiet = now, 0
            else:
                quiet += 1  # (counted in looks, not by the clock: the PC may have been asleep)
            if quiet >= stuck:
                p.kill()
                p.communicate()
                return None


def windows_media(src, dst, kind, mute=False):
    """Turn a video or a sound into another kind with Windows' own media converter
    (Media Foundation: Windows 10 and 11, nothing to download). The graphics card is
    tried first (fast); some files only work without it, so then once more without."""
    import tempfile
    script = os.path.join(tempfile.gettempdir(), "dropconvert-media.ps1")
    with open(script, "w", encoding="utf-8-sig") as f:
        f.write(_MEDIA_PS)
    folder, name = os.path.split(os.path.abspath(dst))
    said = ""
    for hw in ("1", "0"):
        run = _run_watched(["powershell", "-NoProfile", "-NonInteractive", "-ExecutionPolicy",
                            "Bypass", "-File", script, os.path.abspath(src), folder, name,
                            kind, hw, "1" if mute else "0"], grows=dst)
        code, out, err = run or (1, b"", b"")  # (Windows' converter froze: once more, then)
        out = out.decode("utf-8", "replace")
        if not code and "ok" in out and os.path.isfile(dst) and os.path.getsize(dst) > 0:
            return dst
        said = err.decode("utf-8", "replace") + out
        try:
            os.remove(dst)  # (nothing half-made left behind)
        except OSError:
            pass
    if "cant:" in said or "0xC00D" in said.upper():
        raise RuntimeError("Windows can't read this kind of video or sound.")
    raise RuntimeError("Windows couldn't convert this file.")


def media_facts(src):
    """What's in a video or sound: {"v": codec, "a": codec, "w", "h", "fps", "kbps", "line"}."""
    import re
    run = _run_watched([ffmpeg_path(), "-hide_banner", "-nostdin", "-i", src])
    said = run[2].decode("utf-8", "replace") if run else ""
    said = said.split("Input #0", 1)[-1]
    d = {"v": "", "a": "", "w": 0, "h": 0, "fps": 30.0, "kbps": 0, "line": ""}
    m = re.search(r"Duration:.*bitrate: (\d+) kb/s", said)
    d["kbps"] = int(m[1]) if m else 0
    for line in said.splitlines():
        m = re.match(r"\s*Stream #0:\d+.*?: (Video|Audio): (\w+)", line)
        if not m or "attached pic" in line:
            continue
        if m[1] == "Audio":
            d["a"] = d["a"] or m[2]
        elif not d["v"]:
            size, fps = re.search(r", (\d+)x(\d+)", line), re.search(r"([\d.]+) fps", line)
            d.update(v=m[2], line=line, w=int(size[1]) if size else 0,
                     h=int(size[2]) if size else 0,
                     fps=min(120.0, float(fps[1])) if fps and float(fps[1]) else 30.0)
    return d


def ffmpeg_tries(src, kind, mute=False):
    """The ways to make it, best first: lists of FFmpeg's options. What already fits is
    repacked as it is (instant, nothing lost); the graphics card does the rest if it can.
    mute: a video without its sound."""
    d = media_facts(src)
    old = os.path.splitext(src)[1].lower() in (".avi", ".mpg", ".mpeg", ".ts", ".mts", ".m2ts",
                                               ".wmv", ".asf")  # (their clocks don't repack well)
    sound = {"mp3": ["-c:a", "libmp3lame", "-b:a", "192k"], "m4a": ["-c:a", "aac", "-b:a", "192k"],
             "wav": ["-c:a", "pcm_s16le"], "flac": ["-c:a", "flac"],
             "ogg": ["-c:a", "libvorbis", "-q:a", "6"]}
    if kind in sound:
        if not d["a"]:
            return []
        same = {"mp3": "mp3", "m4a": "aac", "flac": "flac", "ogg": "vorbis"}.get(kind) == d["a"]
        return ([["-vn", "-c:a", "copy"]] if same and not old else []) + [["-vn"] + sound[kind]]
    if not d["v"] or not d["w"]:
        return []
    if "arib-std-b67" in d["line"] or "smpte2084" in d["line"]:
        return []  # (HDR: Windows knows how to bring the colours down)
    plain = "yuv420p(" in d["line"] or "yuv420p," in d["line"] or "yuvj420p" in d["line"]
    if kind == "webm":
        fits, a_fits = d["v"] in ("vp8", "vp9", "av1"), ("opus", "vorbis")
        aac = ["-c:a", "libopus", "-b:a", "128k"]
        ways = [["-c:v", "libvpx-vp9", "-crf", "31", "-b:v", "0", "-deadline", "good", "-cpu-used",
                 "5", "-row-mt", "1", "-tile-columns", "2", "-threads", str(min(16, os.cpu_count() or 2)),
                 "-pix_fmt", "yuv420p"]]
    else:
        fits = d["v"] == "h264" and plain or \
            kind == "mkv" and d["v"] in ("h264", "hevc", "vp8", "vp9", "av1")
        a_fits = ("aac", "mp3") if kind == "mp4" else \
            ("aac", "mp3", "opus", "vorbis", "flac", "ac3", "eac3")
        aac = ["-c:a", "aac", "-b:a", "192k"]
        # about what Windows gives a video of this size, and never far over the original
        rate = d["w"] * d["h"] * d["fps"] * .125 / 1000
        if d["kbps"]:
            rate = min(rate, d["kbps"] * 1.5)
        rate = max(600, min(40000, round(rate)))
        ways = [["-c:v", "h264_nvenc", "-preset", "p5", "-rc", "vbr", "-cq", "21", "-b:v", "0",
                 "-maxrate", f"{rate}k", "-bufsize", f"{rate * 2}k", "-pix_fmt", "yuv420p"],
                ["-c:v", "h264_mf", "-hw_encoding", "1", "-b:v", f"{rate}k", "-pix_fmt", "nv12"],
                ["-c:v", "h264_mf", "-b:v", f"{rate}k", "-pix_fmt", "nv12"]]
    even = ["-vf", "scale=trunc(iw/2)*2:trunc(ih/2)*2"]
    ears = ["-an"] if mute else ["-c:a", "copy"] if d["a"] in a_fits and not old else aac
    out = [w + even + ears for w in ways]
    if fits and not old:
        out.insert(0, ["-c:v", "copy"] + ears)
    more = ["-movflags", "+faststart"] if kind == "mp4" else []
    return [["-map", "0:V:0", "-map", "0:a:0?", "-sn", "-dn"] + w + more for w in out]


def convert_media(src, dst, kind, mute=False):
    """Turn a video or a sound into another kind: FFmpeg first, then Windows' own converter
    (the only one that makes WMV and WMA). mute: a video without its sound."""
    mute = mute and kind in ("mp4", "mkv", "webm", "wmv")
    ff, src = ffmpeg_path(), os.path.abspath(src)
    ways = ffmpeg_tries(src, kind, mute) if ff and kind not in ("wmv", "wma") else []
    # (Windows does it before the plain processor has to: that's the slowest and least sharp)
    late = ways[-1:] if kind == "mp4" and ways else []
    for w in ways[:-1] if late else ways:
        if _ffmpeg(ff, src, dst, w):
            return dst
    if kind in ("mkv", "webm", "ogg"):
        raise RuntimeError("Windows can't read this kind of video or sound.")
    try:
        return windows_media(src, dst, kind, mute)
    except RuntimeError:
        if late and _ffmpeg(ff, src, dst, late[0]):
            return dst
        if not ff or kind not in ("wmv", "wma"):
            raise
        import shutil
        tmp = tempfile.mkdtemp(prefix="dropconvert_")
        try:  # (one Windows can't open: FFmpeg opens it, Windows makes the rest)
            mid = os.path.join(tmp, "a.mp4" if kind == "wmv" else "a.wav")
            for w in ffmpeg_tries(src, "mp4" if kind == "wmv" else "wav", mute):
                if _ffmpeg(ff, src, mid, w):
                    return windows_media(mid, dst, kind, mute)
        finally:
            shutil.rmtree(tmp, ignore_errors=True)
        raise


def _ffmpeg(ff, src, dst, how):
    run = _run_watched([ff, "-hide_banner", "-nostdin", "-loglevel", "error", "-y", "-i", src]
                       + how + [os.path.abspath(dst)], grows=dst)
    if run and not run[0] and os.path.isfile(dst) and os.path.getsize(dst) > 0:
        return True
    _unlink(dst)
    return False


class _MF:
    """Windows' own video reader (Media Foundation), spoken to directly: pictures out of any
    video Windows can play, much faster than asking for them one at a time."""

    @staticmethod
    def guid(text):
        import uuid
        return (ctypes.c_byte * 16).from_buffer_copy(uuid.UUID(text).bytes_le)

    @staticmethod
    def call(ptr, n, *args, types=()):
        """Function n of a COM object; raises when Windows says no."""
        table = ctypes.cast(ctypes.cast(ptr, ctypes.POINTER(ctypes.c_void_p))[0],
                            ctypes.POINTER(ctypes.c_void_p))
        hr = ctypes.WINFUNCTYPE(ctypes.c_long, ctypes.c_void_p, *types)(table[n])(ptr, *args)
        if hr < 0:
            raise OSError("0x%08X" % (hr & 0xFFFFFFFF))
        return hr

    @staticmethod
    def drop(ptr):
        if ptr:
            table = ctypes.cast(ctypes.cast(ptr, ctypes.POINTER(ctypes.c_void_p))[0],
                                ctypes.POINTER(ctypes.c_void_p))
            ctypes.WINFUNCTYPE(ctypes.c_ulong, ctypes.c_void_p)(table[2])(ptr)


def video_frames(src, start, length, fps, side):
    """Pictures from a video: (list of pictures no bigger than `side`, the video's seconds)."""
    from PIL import Image
    P, V, U = ctypes.POINTER, ctypes.c_void_p, ctypes.c_uint32
    call, guid, drop = _MF.call, _MF.guid, _MF.drop
    mf, rw = ctypes.WinDLL("mfplat"), ctypes.WinDLL("mfreadwrite")
    ole = ctypes.WinDLL("ole32")
    mine = ole.CoInitializeEx(None, 0) >= 0
    VIDEO, WHOLE = 0xFFFFFFFC, 0xFFFFFFFF
    attr, reader, kind, now, native = V(), V(), V(), V(), V()
    out = []
    if mf.MFStartup(U(0x20070), U(1)) < 0:
        raise RuntimeError("Windows couldn't open its video reader.")
    try:
        try:
            mf.MFCreateAttributes(ctypes.byref(attr), U(1))
            call(attr, 21, guid("fb394f3d-ccf1-42ee-bbb3-f9b845d5681d"), 1, types=(V, U))
            hr = rw.MFCreateSourceReaderFromURL(ctypes.c_wchar_p(os.path.abspath(src)), attr,
                                                ctypes.byref(reader))
            if hr < 0:
                raise OSError("0x%08X" % (hr & 0xFFFFFFFF))
            call(reader, 4, 0xFFFFFFFE, 0, types=(U, U))  # (only the picture, not the sound)
            call(reader, 4, VIDEO, 1, types=(U, U))
            turn = U(0)
            call(reader, 5, VIDEO, 0, ctypes.byref(native), types=(U, U, V))
            try:  # (phones film sideways and say how to turn it)
                call(native, 7, guid("c380465d-2271-428c-9b83-ecea3b4a85c1"), ctypes.byref(turn),
                     types=(V, V))
            except OSError:
                pass
            mf.MFCreateMediaType(ctypes.byref(kind))
            call(kind, 24, guid("48eba18e-f8c9-4687-bf11-0a74c9f96a8f"),
                 guid("73646976-0000-0010-8000-00aa00389b71"), types=(V, V))
            call(kind, 24, guid("f7e34c9a-42e8-4714-b74b-cb29d72c35e5"),
                 guid("00000016-0000-0010-8000-00aa00389b71"), types=(V, V))
            call(reader, 7, VIDEO, None, kind, types=(U, V, V))
        except OSError:
            raise RuntimeError("Windows can't read this kind of video or sound.")

        var = (ctypes.c_ubyte * 24)()
        total = 0.0
        try:
            call(reader, 12, WHOLE, guid("6c990d33-bb8e-477a-8598-0d5d96fcd88a"), var,
                 types=(U, V, V))
            total = int.from_bytes(bytes(var[8:16]), "little") / 1e7
        except OSError:
            pass
        if total and start >= total:
            raise ValueError("the video is only %s long. Pick an earlier start" % clock(total))
        if start > 0:
            var = (ctypes.c_ubyte * 24)()
            var[0] = 20  # (VT_I8)
            for k, b in enumerate(int(start * 1e7).to_bytes(8, "little")):
                var[8 + k] = b
            try:
                call(reader, 8, (ctypes.c_byte * 16)(), var, types=(V, V))
            except OSError:
                pass  # (some can't jump: read up to there)

        def shape():
            """How the pictures lie in memory: (width, height, bottom row first, the part to show)."""
            drop(now)
            now.value = None
            call(reader, 6, VIDEO, ctypes.byref(now), types=(U, V))
            size, stride, area = ctypes.c_uint64(), U(0), (ctypes.c_ubyte * 16)()
            call(now, 8, guid("1652c33d-d6b2-4012-b834-72030849a37d"), ctypes.byref(size),
                 types=(V, V))
            w, h = size.value >> 32, size.value & 0xFFFFFFFF
            try:
                call(now, 7, guid("644b4e48-1e02-4516-b0eb-c01ca9d49ac6"), ctypes.byref(stride),
                     types=(V, V))
            except OSError:
                pass
            box, aspect = (0, 0, w, h), 1.0
            try:
                call(now, 15, guid("d7388766-18fe-48c6-a177-ee894867c8c4"), area, 16, None,
                     types=(V, V, U, V))
                x, y = area[2] | area[3] << 8, area[6] | area[7] << 8
                aw, ah = (int.from_bytes(bytes(area[i:i + 4]), "little") for i in (8, 12))
                if aw and ah and x + aw <= w and y + ah <= h:
                    box = (x, y, x + aw, y + ah)
            except OSError:
                pass
            try:
                call(now, 8, guid("c6376a1e-8d0a-4027-be45-6d9a0ad39bb6"), ctypes.byref(size),
                     types=(V, V))
                aspect = (size.value >> 32) / max(1, size.value & 0xFFFFFFFF)
            except OSError:
                pass
            return w, h, ctypes.c_int32(stride.value).value < 0, box, aspect

        look = shape()
        want, last = 0, None  # (the next picture's number, and the newest one read)
        count = max(1, round(length * fps))
        first = None

        def fitted(data):
            w, h, upside, box, aspect = look
            row = len(data) // h
            im = Image.frombuffer("RGB", (w, h), data, "raw", "BGRX", row, -1 if upside else 1)
            im = im.crop(box)
            bw, bh = im.width * (aspect if .2 < aspect < 5 else 1), im.height
            k = min(1.0, side / max(bw, bh))
            im = im.resize((max(1, round(bw * k)), max(1, round(bh * k))), Image.LANCZOS)
            how = {90: Image.ROTATE_270, 180: Image.ROTATE_180, 270: Image.ROTATE_90}
            return im.transpose(how[turn.value]) if turn.value in how else im

        while want < count:
            sample, flags, at = V(), U(0), ctypes.c_int64(0)
            try:
                call(reader, 9, VIDEO, 0, None, ctypes.byref(flags), ctypes.byref(at),
                     ctypes.byref(sample), types=(U, U, V, V, V, V))
            except OSError:
                if out or last is not None:
                    break  # (cut short: keep what there is)
                raise RuntimeError("Windows can't read this kind of video or sound.")
            try:
                if flags.value & 0x20:
                    look = shape()  # (the picture's size changed on the way)
                if sample:
                    t = at.value / 1e7
                    if t < start - .5 / fps:
                        continue
                    first = t if first is None else first
                    due = want
                    while due < count and first + due / fps <= t + 1e-4:
                        due += 1
                    if due > want:
                        buf, ptr, n = V(), V(), U(0)
                        call(sample, 41, ctypes.byref(buf), types=(V,))
                        try:
                            call(buf, 3, ctypes.byref(ptr), None, ctypes.byref(n), types=(V, V, V))
                            data = ctypes.string_at(ptr, n.value)
                            call(buf, 4)
                        finally:
                            drop(buf)
                        last = fitted(data)
                        while want < due:
                            out.append(last)
                            want += 1
                if flags.value & 2:
                    break  # (the end)
            finally:
                drop(sample)
    finally:
        for p in (native, now, kind, reader, attr):
            drop(p)
        mf.MFShutdown()
        if mine:
            ole.CoUninitialize()
    if not out:
        raise RuntimeError("Windows can't read this kind of video or sound.")
    return out, total


def clock(seconds):
    s = int(seconds)
    return "%d:%02d:%02d" % (s // 3600, s // 60 % 60, s % 60) if s >= 3600 else "%d:%02d" % (s // 60, s % 60)


def clock_secs(text):
    """"1:05", "0:07.5" or "65" in seconds; None when it isn't a time."""
    parts = str(text or "0").strip().replace(",", ".").split(":")
    try:
        nums = [float(p or 0) for p in parts]
    except ValueError:
        return None
    if len(nums) > 3 or any(not 0 <= n < 1e6 for n in nums):
        return None
    total = 0.0
    for n in nums:
        total = total * 60 + n
    return total


def video_gif(src, dst, start="0:00", length="5", side="480"):
    """A short, moving, repeating GIF from a video. Length 0: all of it (up to 30 seconds)."""
    at = clock_secs(start)
    if at is None:
        raise ValueError("the start isn't a time. Type it like 0:05")
    length = float(length or 5)
    at, length = (at, min(30.0, max(.5, length))) if length else (0.0, 30.0)
    fps = 10 if length > 10.5 else 12.5  # (a long one would get very big)
    ims, _ = video_frames(src, at, length, fps, int(side or 480))
    return save_gif(ims, dst, round(100 / fps))


def save_gif(ims, dst, hundredths, still=7, slowly=10):
    """Pictures as a moving GIF that looks good without being huge, like the web page's (web/gif.js):
    255 colours fitted to the whole clip, a new set for a scene they don't suit, and each picture
    holds only what really changed. The noise in a video isn't a change, unless it keeps pointing
    the same way: then it's a slow one."""
    from PIL import Image, ImageChops, ImageFile, ImageStat
    size = w, h = ims[0].size
    eye = (.3, .5, .2, 0)  # (how much red, green and blue differences are seen)
    flat = Image.new("RGB", size, (128, 128, 128))
    over = lambda im, n: im.convert("L", eye).point([255 * (v >= n) for v in range(256)])
    safe = [v if v < 255 else 0 for v in range(256)]

    def colours(some):
        k = min(1.0, 200 / max(w, h))
        small = max(1, round(w * k)), max(1, round(h * k))
        sheet = Image.new("RGB", (small[0] * len(some), small[1]))
        for i, im in enumerate(some):
            sheet.paste(im.resize(small, Image.NEAREST), (i * small[0], 0))
        q = sheet.quantize(255, Image.Quantize.MAXCOVERAGE, kmeans=2)
        rgb = q.getpalette()[:765]
        rgb += rgb[:3] * (256 - len(rgb) // 3)
        q.putpalette(rgb)
        return q, bytes(rgb)

    def off(im, look):  # how far these colours are from the picture's own
        some = im.resize((max(1, w // 4), max(1, h // 4)), Image.NEAREST)
        near = some.quantize(palette=look[0], dither=Image.Dither.NONE).convert("RGB")
        r, g, b = (v * v for v in ImageStat.Stat(ImageChops.difference(some, near)).rms)
        return (.3 * r + .5 * g + .2 * b) ** .5

    first = look = colours(ims[::max(1, len(ims) // 12)][:14])
    seen = shown = None
    was, since = 1e9, 99
    two = lambda *v: b"".join(int(x).to_bytes(2, "little") for x in v)
    with open(dst, "wb") as f:
        f.write(b"GIF89a" + two(w, h) + b"\xf7\0\0" + first[1]
                + b"!\xff\x0bNETSCAPE2.0\x03\x01\0\0\0")
        for im in ims:
            im = im.convert("RGB")
            far, since = off(im, look), since + 1
            if far > 4 and (since > 4 or far > was * 1.3):
                own, since = colours([im]), 0
                near = off(im, own)
                if near < far * .84:
                    look, far = own, near
            was = far
            if seen is None:
                seen, drift = im.copy(), flat.copy()
                new = Image.new("L", size, 255)
            else:
                fast = over(ImageChops.difference(im, seen), still)
                drift = Image.blend(drift, ImageChops.subtract(im, seen, .25, 128), .25)
                slow = over(ImageChops.difference(drift, flat), slowly)
                eased = ImageChops.add(seen, drift.point([v // 4 for v in range(256)] * 3), 1, -32)
                seen.paste(eased, mask=slow)
                seen.paste(im, mask=fast)
                new = ImageChops.lighter(fast, slow)
                drift.paste(flat, mask=new)
            q = seen.quantize(palette=look[0], dither=Image.Dither.FLOYDSTEINBERG)
            # (mixing dots of two colours makes a third, but a stray green one on grey is only a speck)
            stray = over(ImageChops.difference(q.convert("RGB"), seen), 9)
            q.paste(seen.quantize(palette=look[0], dither=Image.Dither.NONE), mask=stray)
            rgb = q.convert("RGB")
            if shown is None:
                shown = rgb
            else:
                same = ImageChops.difference(rgb, shown).convert("L", (1, 1, 1, 0))
                new = ImageChops.darker(new, same.point([255 * (v > 0) for v in range(256)]))
                shown.paste(rgb, mask=new)
            x0, y0, x1, y1 = new.getbbox() or (0, 0, 1, 1)  # (only the part that changed)
            part = Image.new("L", size, 255)
            part.paste(Image.frombytes("L", size, q.tobytes()).point(safe), mask=new)
            part = part.crop((x0, y0, x1, y1))
            f.write(b"!\xf9\x04\x05" + two(hundredths) + b"\xff\0," + two(x0, y0, *part.size)
                    + (b"\0" if look is first else b"\x87" + look[1]) + b"\x08")
            part.encoderconfig = (8, False)
            ImageFile._save(part, f, [("gif", (0, 0) + part.size, 0, "L")])
            f.write(b"\0")
        f.write(b";")
    return dst


def _ocr_script():
    f = os.path.join(tempfile.gettempdir(), "dropconvert-ocr-%d-%d.ps1"
                     % (os.getpid(), threading.get_ident()))
    with open(f, "w", encoding="utf-8-sig") as fh:
        fh.write(_OCR_PS)
    return f


_OCR_LANGS = []


def ocr_languages():
    """The languages Windows can read on this PC (["en-US", "fr-FR"]); asked once."""
    import subprocess
    if not _OCR_LANGS:
        script = _ocr_script()
        try:
            run = subprocess.run(["powershell", "-NoProfile", "-NonInteractive",
                                  "-ExecutionPolicy", "Bypass", "-File", script, "list"],
                                 capture_output=True, timeout=60, creationflags=0x08000000)
            _OCR_LANGS.extend(run.stdout.decode("utf-8", "replace").split() or [""])
        except (OSError, subprocess.SubprocessError):
            _OCR_LANGS.append("")
        finally:
            _unlink(script)
    return [x for x in _OCR_LANGS if x]


# small words that give a language away
_SMALL_WORDS = {
    "en": "the and of to is that for with are this was have from your not",
    "fr": "le les des est une pour dans que qui sur avec pas ont aux vous",
    "de": "der die und das ist nicht ein eine mit den von auf für sich dem",
    "es": "el los las una para con por del que se su más pero está como",
    "pt": "os as uma para com não do da em que por mais dos ao foi",
    "it": "il gli della che per una con non di sono dei nel alla più anche",
    "nl": "de het een van en niet dat met voor zijn op aan ook wordt bij",
    "pl": "nie jest się na do że oraz przez dla które od jak są tego",
    "sv": "och att det som en på är av för med den till inte har",
    "da": "og det at en den til er som på de med han af for ikke",
    "tr": "ve bir bu için ile olarak daha çok gibi olan değil kadar",
    "ro": "și este în cu pentru care nu mai din pe sunt fost către"}
_SMALL_WORDS = {k: set(v.split()) for k, v in _SMALL_WORDS.items()}
LANG_NAMES = {"en": "English", "fr": "French", "de": "German", "es": "Spanish",
              "pt": "Portuguese", "it": "Italian", "nl": "Dutch", "pl": "Polish",
              "sv": "Swedish", "da": "Danish", "tr": "Turkish", "ro": "Romanian"}


def guess_language(words):
    """The language of some words ("fr"), from the small ones; "" when it isn't clear."""
    said = [w.strip(".,;:!?()\"'").lower() for w in words]
    hits = sorted(((sum(w in small for w in said), k) for k, small in _SMALL_WORDS.items()),
                  reverse=True)
    (n, best), (m, _) = hits[:2]
    return best if n >= 3 and n >= m * 1.35 + 1 else ""


# accented letters a language doesn't have: misread ones that it does
_NOT_THERE = {"pt": ("äåöüèòù", "ãáõúéóú"), "es": ("äåöèòàù", "ááóéóáú"), "it": ("äåöüë", "ààòùè"),
              "fr": ("öüäåòã", "èùàâôâ"), "de": ("åøãõ", "äöäö"), "nl": ("åãõ", "äää")}
_NOT_THERE = {k: str.maketrans(a + a.upper(), b + b.upper()) for k, (a, b) in _NOT_THERE.items()}


def _mend_word(t, lang):
    """What can only be a misread letter: an accent the language doesn't have ("Näo" in
    Portuguese), and a figure in the middle of a word ("relat6rio")."""
    if lang in _NOT_THERE and not t.isascii():
        t = t.translate(_NOT_THERE[lang])
    if len(t) > 4 and t[:2].islower():  # (a big O or S that's really a small one: "secOnd")
        t = "".join(ch.lower() if ch in "COSVWXZ" and t[i - 1].islower() and
                    (i + 1 == len(t) or not t[i + 1].isupper()) else ch for i, ch in enumerate(t))
    if len(t) < 4 or t.isalpha() or not any(ch.isdigit() for ch in t):
        return "Il" if t == "II" and lang == "it" else t
    six = "ó" if lang in ("pt", "es", "it", "pl") else "o"
    swap = {"0": "o", "6": six, "1": "l", "5": "s"}
    out = list(t)
    for i in range(1, len(t) - 1):
        if t[i] in swap and t[i - 1].isalpha() and t[i - 1].islower() \
                and t[i + 1].isalpha() and t[i + 1].islower():
            out[i] = swap[t[i]]
    return "".join(out)


def scan_hint(lang):
    """What to add in Windows to read this language better; "" if it's there already."""
    have = {x.split("-")[0].lower() for x in ocr_languages()}
    return LANG_NAMES[lang] if lang in LANG_NAMES and have and lang not in have else ""


def windows_ocr(pngs, lang=""):
    """The words on each picture, read by Windows' own text recognition (Windows 10 and
    11, nothing to download): [([(text, x, y, w, h, line), ...], tilt) per picture], in
    pixels and degrees. A few at a time, side by side; a picture that can't be read gives
    no words."""
    import json
    import subprocess
    from concurrent.futures import ThreadPoolExecutor
    script = _ocr_script()

    def read(some):
        run = subprocess.run(["powershell", "-NoProfile", "-NonInteractive",
                              "-ExecutionPolicy", "Bypass", "-File", script, lang or "auto"] + list(some),
                             capture_output=True, timeout=600, creationflags=0x08000000)
        out = run.stdout.decode("utf-8", "replace").strip()
        if run.returncode or not out:
            if "no-language" in run.stderr.decode("utf-8", "replace"):
                raise RuntimeError("Windows has no text recognition for your language. "
                                   "Add a language in Windows Settings > Time & language.")
            raise RuntimeError("Windows' text recognition didn't work here.")
        return [([(str(w[0]), w[1], w[2], w[3], w[4], w[5]) for w in (page.get("w") or [])
                  if isinstance(w, list) and len(w) == 6], page.get("a") or 0)
                for page in json.loads(out)]
    pngs = [os.path.abspath(p) for p in pngs]
    lots = [pngs[k:k + 6] for k in range(0, len(pngs), 6)]
    try:
        with ThreadPoolExecutor(max(1, min(4, (os.cpu_count() or 2) // 2))) as pool:
            return [page for lot in pool.map(read, lots) for page in lot]
    finally:
        _unlink(script)


def _caseless(t):
    """Letters of an alphabet without capitals."""
    return t.isalpha() and t.upper() == t.lower()


def _packed(t):
    """Chinese or Japanese: written without spaces between the words."""
    return bool(t) and all("\u3040" <= ch <= "\u30ff" or "\u3400" <= ch <= "\u9fff"
                           or "\u3000" <= ch <= "\u303f" or "\uff00" <= ch <= "\uffef" for ch in t)


def _word_sense(words):
    """How much of what was read looks like real words: (letters in them, share of all).
    A page read sideways or upside down gives specks, and words of odd capitals."""
    good = every = 0
    for w in words:
        t = w[0].strip(".,;:!?()'\"-\u2019\u201c\u201d")
        every += max(1, len(w[0]))
        if t and _caseless(t):  # (Chinese, Japanese, Arabic...: no capitals, short words)
            good += 2 * len(t)
            every += len(t)
        elif len(t) >= 3 and (t.isalpha() and (t[1:].islower() or t.isupper())
                              or t.replace(",", "").replace(".", "").isdigit()):
            good += len(t)
    return good, good / max(1, every)


def _clean_scan(im):
    """A scan made easy to read: shadows and grey paper turned white, faint words dark."""
    from PIL import Image, ImageChops, ImageFilter, ImageOps
    im = im.convert("L")
    small = im.resize((max(1, im.width // 16), max(1, im.height // 16)), Image.BILINEAR)
    paper = small.filter(ImageFilter.MaxFilter(5)).filter(ImageFilter.GaussianBlur(4))
    ink = ImageChops.subtract(paper.resize(im.size, Image.BILINEAR), im)
    return ImageOps.autocontrast(ImageOps.invert(ink), cutoff=(0.2, 0))


def _dry_scan(im):
    """The same scan with its stains, folds, shadows and coloured pen lifted off: only thin,
    dark, colourless strokes are left. (Coloured print goes too, so this is a second look.)"""
    from PIL import Image, ImageChops, ImageFilter, ImageOps
    if im.mode == "L":
        top = im
    else:
        r, g, b = im.convert("RGB").split()
        top = ImageChops.lighter(ImageChops.lighter(r, g), b)
        low = ImageChops.darker(ImageChops.darker(r, g), b)
        colour = ImageChops.subtract(top, low).point(
            [min(255, int(max(0, v - 24) * 1.2)) for v in range(256)])
        top = ImageChops.add(top, colour)
    # what's left when every stroke thinner than a cup's ring is painted over is the paper
    k = max(1, round(max(im.size) / 1100))
    small = top.resize((max(1, im.width // k), max(1, im.height // k)), Image.BOX)
    paper = small.filter(ImageFilter.MaxFilter(9)).filter(ImageFilter.MinFilter(9))
    paper = paper.filter(ImageFilter.GaussianBlur(1.5)).resize(im.size, Image.BILINEAR)
    return ImageOps.autocontrast(ImageOps.invert(ImageChops.subtract(paper, top)), cutoff=(0.3, 0))


def _spotless(im):
    """Clean, even paper without colour: one look is enough."""
    from PIL import Image, ImageChops, ImageFilter
    small = im.convert("RGB").resize((max(1, im.width // 12), max(1, im.height // 12)), Image.BOX)
    r, g, b = small.split()
    top = ImageChops.lighter(ImageChops.lighter(r, g), b)
    colour = ImageChops.subtract(top, ImageChops.darker(ImageChops.darker(r, g), b)).histogram()
    paper = top.filter(ImageFilter.MaxFilter(5)).histogram()
    all_ = sum(paper)
    uneven, seen = 0, 0
    for v in range(255, -1, -1):  # (how much darker the paper gets, but for its darkest 2%)
        seen += paper[v]
        if seen >= .98 * all_:
            break
        uneven += 1
    first = next((255 - v for v in range(255, -1, -1) if paper[v]), 0)
    return uneven - first < 14 and sum(colour[40:]) < .0008 * all_


def _odd_word(t):
    """Something no one would write: specks, lone letters, capitals or signs inside a word."""
    t = t.strip(".,;:!?()[]'\"-/\u2013\u2019\u201c\u201d\u00ab\u00bb")
    if not t:
        return True
    if t.isdigit() or _caseless(t):
        return False
    if len(t) == 1:
        return t not in "aAIiOoYyEeUuÀàÉéÓó&%$€£+="
    parts = [p for p in re.split(r"[-/'\u2019&@._+]", t) if p]
    plain = [p.isalpha() and (p[1:].islower() or p.isupper() or len(p) == 1) or
             re.fullmatch(r"[$€£]?\d[\d.,:]*(%|st|nd|rd|th|[a-zA-Z]{0,2})", p) or
             re.fullmatch(r"[A-Z]{1,5}\d+[A-Z]?", p) for p in parts]
    return not parts or not all(plain)


def _best_words(one, two):
    """Two readings of the same page made into one: the better of them, with the other's words
    where it has something odd, a word cut short, or nothing. Words: (text, x, y, w, h, line)."""
    score = [(lambda s: s[0] * s[1])(_word_sense(w)) for w in (one, two)]
    if score[1] > score[0]:
        one, two = two, one
    if not one or not two:
        return one or two
    one = [tuple(w) for w in one]

    def meet(a, b):
        """How much of the narrower word's width they share (0 when on other lines)."""
        if min(a[2] + a[4], b[2] + b[4]) - max(a[2], b[2]) < .45 * min(a[4], b[4]):
            return 0
        return (min(a[1] + a[3], b[1] + b[3]) - max(a[1], b[1])) / max(1, min(a[3], b[3]))
    near = {}  # (only look at words around the same height)
    size = max(20, sorted(w[4] for w in one)[len(one) // 2] * 2)
    for j, b in enumerate(two):
        for r in range(int(b[2] // size), int((b[2] + b[4]) // size) + 1):
            near.setdefault(r, []).append(j)
    gone, put, used = set(), {}, set()
    bare = lambda t: t.strip(".,;:!?()'\"-")
    for i, a in enumerate(one):
        if i in gone:
            continue
        js = sorted({j for r in range(int(a[2] // size), int((a[2] + a[4]) // size) + 1)
                     for j in near.get(r, ()) if meet(a, two[j]) > .3}, key=lambda j: two[j][1])
        if not js:
            continue
        used.update(js)
        mine = [m for m in range(max(0, i - 3), min(len(one), i + 4))
                if m not in gone and any(meet(one[m], two[j]) > .3 for j in js)]
        old, new = [one[m][0] for m in mine], [two[j][0] for j in js]
        odd = sum(map(_odd_word, old)) - sum(map(_odd_word, new))
        cut = len(mine) == len(js) == 1 and not _odd_word(new[0]) and \
            len(bare(old[0])) < len(bare(new[0])) and bare(old[0]).lower() in bare(new[0]).lower()
        if odd > 0 or cut:
            gone.update(mine)
            put[min(mine)] = [two[j][:5] + (one[min(mine)][5],) for j in js]
    out = []
    for i, a in enumerate(one):
        out += put.get(i, []) if i in put else [] if i in gone else [a]
    # words only the other reading saw: on a line that's there already, or lines of their own
    # (a note in pen, that the second look lifts off)
    own = {}
    for j, b in enumerate(two):
        if j in used or _odd_word(b[0]) or len(bare(b[0])) < 2 or any(meet(a, b) > .1 for a in out):
            continue
        at = [(min(abs(a[1] - b[1] - b[3]), abs(b[1] - a[1] - a[3])), n) for n, a in enumerate(out)
              if min(a[2] + a[4], b[2] + b[4]) - max(a[2], b[2]) > .5 * min(a[4], b[4])]
        if at and min(at)[0] < 3 * b[4]:
            n = min(at)[1]
            out.insert(n + (out[n][1] < b[1]), tuple(b[:5]) + (out[n][5],))
        elif not at:
            own.setdefault(b[5], []).append(tuple(b[:5]))
    for k, (_, ws) in enumerate(sorted(own.items())):
        if len(ws) < 2 or sum(len(bare(w[0])) for w in ws) < 6:
            continue  # (a speck that happens to look like a word)
        y = sum(w[2] + w[4] / 2 for w in ws) / len(ws)
        above = [n for n, a in enumerate(out) if a[2] + a[4] / 2 < y]
        n = max(above) + 1 if above else 0
        line = (out[n - 1][5] if n else out[0][5] - 1) + (k + 1) / 1000
        out[n:n] = [w + (line,) for w in ws]
    return out


def read_pictures(ims, folder):
    """Read pictures of pages whichever way up they are. For each: (words, turn, tilt),
    where `turn` is how far (0, 90, 180, 270, clockwise) the picture must be turned to
    stand upright, and the words' places are on the picture turned that way."""
    from PIL import Image
    how = {90: Image.ROTATE_270, 180: Image.ROTATE_180, 270: Image.ROTATE_90}
    files = []

    def save(im, k, tag):
        f = os.path.join(folder, "p%d_%s.png" % (k, tag))
        im.save(f, compress_level=1)
        files.append(f)
        return f
    clean = [_clean_scan(im) for im in ims]
    best = [(w, 0, a) for w, a in windows_ocr([save(c, k, "0") for k, c in enumerate(clean)])]
    tries = []  # little of it makes sense: the other ways up, and the picture as it was
    for k, (words, _, _) in enumerate(best):
        good, share = _word_sense(words)
        if share < 0.6 or good < 40:
            tries += [(k, t, save(clean[k].transpose(how[t]), k, str(t))) for t in how]
            tries.append((k, 0, save(ims[k].convert("L"), k, "raw")))
    if tries:
        for (k, t, _), (words, a) in zip(tries, windows_ocr([f for _, _, f in tries])):
            # (another way up must be clearly better, or a page of codes would be turned)
            now, then = _word_sense(words), _word_sense(best[k][0])
            if now[0] * now[1] > then[0] * then[1] * (1.5 if t else 1.1) + 2:
                best[k] = (words, t, a)
    # once more with stains, folds and pen lifted off, where anything looks odd
    marks = [k for k, (words, _, _) in enumerate(best)
             if not words or not _spotless(ims[k]) or any(_odd_word(w[0]) for w in words)]
    if marks:
        def wash(k):
            im, t = _dry_scan(ims[k]), best[k][1]
            return save(im.transpose(how[t]) if t else im, k, "dry")
        from concurrent.futures import ThreadPoolExecutor
        with ThreadPoolExecutor(max(1, min(4, (os.cpu_count() or 2) // 2))) as pool:
            dry = list(pool.map(wash, marks))
        for k, (words, a) in zip(marks, windows_ocr(dry)):
            both = _best_words(best[k][0], words)
            best[k] = (both, best[k][1], best[k][2] if best[k][0] else a)
    # the page's own language, when Windows can read that here too
    have = ocr_languages() if len(best) and any(b[0] for b in best) or tries else []
    langs, again = [], []
    for k, (words, t, _) in enumerate(best):
        lang = guess_language([w[0] for w in words])
        langs.append(lang)
        tag = next((h for h in have if lang and h.lower().split("-")[0] == lang), "")
        if tag and len(have) > 1:
            again.append((k, t, tag, .9))
        elif len(have) > 1 and _word_sense(words)[1] < 0.6:  # not one it knows: try each
            again += [(k, 0, h, 1.1) for h in have]
    for tag in dict.fromkeys(x[2] for x in again):
        some = [x for x in again if x[2] == tag]
        pngs = [save(clean[k].transpose(how[t]) if t else clean[k], k, tag + str(t))
                for k, t, _, _ in some]
        for (k, t, _, least), (words, a) in zip(some, windows_ocr(pngs, tag)):
            now, then = _word_sense(words), _word_sense(best[k][0])
            if now[0] * now[1] > then[0] * then[1] * least:
                best[k] = (words, t, a)
    for f in files:
        _unlink(f)
    return [([(_mend_word(w[0], lang), *w[1:]) for w in words], t, a)
            for (words, t, a), lang in zip(best, langs)]


def needs_reading(page):
    """A page that's only a picture of words: a scan, or one with no more than a stamp
    or a page number of real text on it."""
    n = len("".join(page.get_text("text").split()))
    if n > 60:
        return False
    area = abs(page.rect.get_area()) or 1
    covered = 0
    for info in page.get_image_info():
        covered = max(covered, abs((fitz.Rect(info["bbox"]) & page.cropbox).get_area()) / area)
    if n:
        return covered > 0.5
    return covered > 0.02 or bool(page.get_drawings())


def scan_picture(page):
    """A page drawn for reading: (picture, pixels per point)."""
    from PIL import Image
    s = min(300 / 72, 4000 / max(page.rect.width, page.rect.height, 1))
    p = page.get_pixmap(matrix=fitz.Matrix(s, s), colorspace=fitz.csRGB, alpha=False)
    return Image.frombytes("RGB", (p.width, p.height), p.samples), s  # (in colour: pen and stains)


_SCAN_FONTS = {}


def _scan_font(text):
    """The font for words read from a scan: the PDF's own Helvetica, or one of Windows' that
    has the letters (Greek, Russian, Chinese...)."""
    try:
        text.encode("cp1252")
        return {"fontname": "helv"}, fitz.Font("helv")
    except UnicodeEncodeError:
        pass
    folder = os.path.join(os.environ.get("WINDIR", r"C:\Windows"), "Fonts")
    for name in ("arial.ttf", "segoeui.ttf", "msyh.ttc", "YuGothM.ttc", "malgun.ttf", "Nirmala.ttf",
                 "LeelawUI.ttf", "seguisym.ttf"):
        f = os.path.join(folder, name)
        if f not in _SCAN_FONTS:
            try:
                _SCAN_FONTS[f] = fitz.Font(fontfile=f) if os.path.isfile(f) else None
            except Exception:
                _SCAN_FONTS[f] = None
        font = _SCAN_FONTS[f]
        if font and all(font.has_glyph(ord(ch)) for ch in text if not ch.isspace()):
            return {"fontname": "scan" + os.path.splitext(name)[0].lower(), "fontfile": f}, font
    return {"fontname": "helv"}, fitz.Font("helv")


def put_words(page, words, turn, size, s, tilt=0):
    """The words read from a scan, unseen, where they are on the page, so they can be
    found and copied. `size`: the picture's, before turning. Returns how many."""
    W, H = size
    back, n = page.derotation_matrix, 0
    # (Windows gives the places as on the page made level: tilt them back round the middle)
    c, d = math.cos(math.radians(tilt)), math.sin(math.radians(tilt))
    mx, my = (W / 2, H / 2) if turn in (0, 180) else (H / 2, W / 2)
    for text, x, y, w, h, _ in words:
        gx, gy = x + w / 2 - mx, y + h / 2 - my
        x, y = gx * c - gy * d + mx - w / 2, gx * d + gy * c + my - h / 2
        u, v = x, y + h * 0.82  # where the word starts, on its line
        px, py = {0: (u, v), 90: (v, H - u), 180: (W - u, H - v), 270: (W - v, u)}[turn]
        kw, font = _scan_font(text)
        big = max(2.0, min(h / s * 1.25, w / s / (font.text_length(text, 1) or 1)))
        try:
            page.insert_text(fitz.Point(px / s, py / s) * back, text, fontsize=big,
                             render_mode=3, rotate=(page.rotation + turn) % 360, **kw)
            n += 1
        except Exception:
            pass
    return n


def _typed_page(doc, at, words, turn, size, s):
    """A new page in the PDF with the words from a scan typed on it: each line level and
    in one size, so they come out as normal text."""
    W, H = size if turn in (0, 180) else size[::-1]
    page = doc.new_page(at, width=W / s, height=H / s)
    lines = {}
    for text, x, y, w, h, n in words:  # (their places are level already)
        lines.setdefault(n, []).append((x, y + h / 2, w, h, text))
    rows = []
    for n in sorted(lines):
        ws = sorted(lines[n])
        tall = max(w[3] for w in ws)
        bits = [[ws[0]]]
        for a, b in zip(ws, ws[1:]):  # a wide gap: another column
            (bits.append([b]) if b[0] - a[0] - a[2] > tall * 1.6 else bits[-1].append(b))
        rows += bits
    made = []
    for ws in rows:
        text = ""
        for w in ws:
            text += ("" if not text or _packed(text[-1]) and _packed(w[4][:1]) else " ") + w[4]
        kw, font = _scan_font(text)
        wide = ws[-1][0] + ws[-1][2] - ws[0][0]
        big = min(wide / s / (font.text_length(text, 1) or 1), max(w[3] for w in ws) / s * 1.5)
        mid = sorted(w[1] for w in ws)[len(ws) // 2]
        made.append([ws[0][0] / s, mid / s, max(4.0, big), text, kw, len(text)])
    usual = sorted(m[2] for m in made for _ in range(m[5]))
    usual = round(usual[len(usual) // 2] * 2) / 2 if usual else 11
    for x, y, big, text, kw, _ in made:
        big = usual if abs(big - usual) < usual * 0.18 else round(big)
        page.insert_text((x, y + big * 0.35), text, fontsize=big, **kw)
    return page


def typed_copy(src, folder, progress=None):
    """A PDF whose scanned pages have been read and typed out, for turning into text or
    Office files: (path, pages read, pages that couldn't be). Just `src` if it has none."""
    doc = fitz.open(src)
    try:
        todo = [p.number for p in doc if needs_reading(p)] if not doc.needs_pass else []
        if not todo:
            return src, 0, 0
        read = 0
        for k in range(0, len(todo), 12):  # (a few at a time: big pictures)
            some = todo[k:k + 12]
            pics = [scan_picture(doc[o]) for o in some]
            for o, (im, s), (words, turn, tilt) in zip(
                    some, pics, read_pictures([im for im, _ in pics], folder)):
                good, share = _word_sense(words)
                if good >= 8 and share > 0.35:  # (else: a photo, it stays a picture)
                    _typed_page(doc, o, words, turn, im.size, s)
                    doc.delete_page(o + 1)
                    read += 1
            if progress:
                progress(min(1.0, (k + len(some)) / len(todo)))
        if not read:
            return src, 0, len(todo)
        out = os.path.join(folder, os.path.basename(src))
        doc.save(out)
        return out, read, len(todo) - read
    finally:
        doc.close()


class Viewer:
    """The PDF editor's own steps, borrowed one by one by Doc in next/docs.py (never made here).

    The file is read into memory (so it's never locked) and the original isn't
    touched: `pages` is the order of the original page numbers and `turn` the extra
    rotation of each. Saving builds a new PDF from those, so undo is just an older copy.
    """
    PEN_W = 2.2  # the Draw pen's line, in points

    def dirty(self):
        return bool(self.doc) and self._state() != self.saved_state

    def _state(self):
        marks = [{k: x for k, x in m.items() if k != "v"} for m in self.marks]
        return (list(self.pages), dict(self.turn), marks, dict(self.fills), self.new_pw,
                self.data_rev, dict(self.numbers or {}))

    @staticmethod
    def _short(s, n, keep_end=False):
        if len(s) <= n:
            return s
        return "…" + s[-n + 1:] if keep_end else s[:n - 1] + "…"

    # -- opening
    def _recent(self):
        seen = self.app.settings.get("recent_pdfs")
        return [r for r in (seen if isinstance(seen, list) else [])
                if isinstance(r, dict) and isinstance(r.get("path"), str)
                and os.path.isfile(r["path"])][:5]

    def _remember(self):
        """Keep this file (and the page reached) in the recent list."""
        if not self.path or not self.doc or self.path in self.app.origins or \
                os.path.splitext(self.path)[1].lower() in IMAGE_EXT:
            return  # (a file out of a zip is only there for now, and a photo isn't a PDF yet)
        rest = [r for r in self._recent() if not _same_path(r["path"], self.path)]
        self.app.settings["recent_pdfs"] = [{"path": self.path,
                                             "page": self.pages[self.cur]}] + rest[:4]
        save_settings(self.app.settings)

    # -- drawing pages
    def _picture(self, o, scale):
        """One page as a Pillow image."""
        from PIL import Image, ImageOps
        doc = self.doc
        fills, cuts = self._page_fills(o), self._cuts(o)
        if fills or cuts:  # filled-in fields, changed lines: draw it as it would be saved
            doc = fitz.open(stream=self.data, filetype="pdf")
            if self.password is not None:
                doc.authenticate(self.password)
            page = self._fill_page(doc, o, fills) if fills else doc[o]
            if cuts:
                page.set_rotation(0)
                self._cut_words(page, cuts)
            page.set_rotation(self._rot(o))
            pix = page.get_pixmap(matrix=fitz.Matrix(scale, scale), alpha=False)
            page = None
            doc.close()
        else:
            pix = doc[o].get_pixmap(matrix=fitz.Matrix(scale, scale), alpha=False)
        im = Image.frombytes("RGB", (pix.width, pix.height), pix.samples)
        if self.dark_pages:  # white paper -> near-black, black ink -> soft white
            im = ImageOps.invert(im).point([26 + round(v * 0.82) for v in range(256)] * 3)
        return im

    def _draw_number(self, im, i):
        """The page number as it will be saved, drawn on the picture."""
        from PIL import ImageDraw, ImageFont
        s, size = self.scale, 10
        text = self._number_text(i, len(self.pages))
        tw = fitz.get_text_length(text, "helv", size)
        w, h = self.size[self.pages[i]]
        x, y = self._number_spot(w, h, tw, size)
        try:
            f = ImageFont.truetype("arial.ttf", max(6, round(size * s)))
        except OSError:
            f = ImageFont.load_default()
        im = im.copy()
        d = ImageDraw.Draw(im)
        dark = self.dark_pages
        back, edge, col = ((40, 40, 40), (80, 80, 80), (225, 225, 225)) if dark else \
            ((255, 255, 255), (210, 210, 210), (51, 51, 51))
        gray = im.convert("L")
        if dark:
            from PIL import ImageOps
            gray = ImageOps.invert(gray)
        if self._busy_spot(gray, x, y, tw, size, s):  # (as on the saved copy)
            d.rounded_rectangle(((x - 8) * s, (y - size - 3) * s, (x + tw + 8) * s,
                                 (y + 5) * s), radius=8 * s, fill=back, outline=edge,
                                width=max(1, round(0.6 * s)))
        d.text((x * s, y * s), text, fill=col, font=f, anchor="ls")
        return im

    # -- changing pages
    def _push(self):
        self._remember_step(self._snap())

    def _snap(self):
        return (list(self.pages), dict(self.turn), set(self.sel), self.cur,
                list(self.marks), dict(self.fills))

    def _remember_step(self, snap):
        self.hist.append(snap)
        del self.hist[:-100]
        self.fwd = []  # (a new change: what was undone can't be redone any more)

    # -- saving
    def write(self, dst):
        """Write the pages as they're shown now to dst (kept locked if it was)."""
        tmp = dst + ".saving"
        try:
            doc = self._compose()
            if self.new_pw:  # a new password (AES-256), the same to open and to change it
                doc.save(tmp, garbage=3, deflate=True, encryption=fitz.PDF_ENCRYPT_AES_256,
                         user_pw=self.new_pw, owner_pw=self.new_pw)
            else:
                keep = self.password is not None and self.new_pw is None
                doc.save(tmp, garbage=3, deflate=True,
                         encryption=fitz.PDF_ENCRYPT_KEEP if keep else fitz.PDF_ENCRYPT_NONE)
            doc.close()
            os.replace(tmp, dst)
        except Exception:
            if os.path.exists(tmp):
                try:
                    os.remove(tmp)
                except OSError:
                    pass
            raise

    def _compose(self):
        """The pages as they're shown now, with every change, as a new document."""
        doc = fitz.open(stream=self.data, filetype="pdf")
        if self.password is not None:
            doc.authenticate(self.password)
        if True:
            for o in self.pages:
                fills, marks = self._page_fills(o), [m for m in self.marks if m["o"] == o]
                if fills or marks or o in self.turn:
                    page = self._fill_page(doc, o, fills)
                    page.set_rotation(0)
                    if marks:
                        try:
                            page.wrap_contents()  # (in case the page moved its origin)
                        except Exception:
                            pass
                    for m in sorted(marks, key=lambda m: m["k"] not in ("redact", "edit")):
                        self._put(page, m)  # (blacking out and text changes go first)
                    page.set_rotation(self._rot(o))
                    page = None
            if self.pages != list(range(doc.page_count)):
                doc.select(list(self.pages))
            if self.numbers:
                for k, page in enumerate(doc):
                    self._stamp_number(page, k, doc.page_count)
        return doc

    NUM_WHERE = ("Bottom middle", "Bottom right", "Top right")
    NUM_STYLE = ("1", "Page 1 of 9")

    def _number_text(self, k, n):
        return (f"Page {k + 1} of {n}" if self.numbers.get("style") == "Page 1 of 9"
                else str(k + 1))

    def _number_spot(self, w, h, text_w, size=10):
        """Where a page number's text starts (its baseline), on a page shown w x h."""
        where, m = self.numbers.get("where", "Bottom middle"), 26
        x = (w - text_w) / 2 if where == "Bottom middle" else w - m - text_w
        y = m + size if where == "Top right" else h - m
        return x, y

    def _stamp_number(self, page, k, n):
        """The number, upright as the page is shown (whatever its turn)."""
        text, size = self._number_text(k, n), 10
        tw = fitz.get_text_length(text, "helv", size)
        x, y = self._number_spot(page.rect.width, page.rect.height, tw, size)
        try:
            page.wrap_contents()  # (so the page's own drawing can't move or hide it)
        except Exception:
            pass
        # a plain page gets just the number; a busy spot (a picture, a coloured band)
        # gets a small white pill under it, so it still shows (by design)
        from PIL import Image
        z = 0.5
        pix = page.get_pixmap(matrix=fitz.Matrix(z, z), colorspace=fitz.csGRAY)
        im = Image.frombytes("L", (pix.width, pix.height), pix.samples)
        if self._busy_spot(im, x, y, tw, size, z):
            back = fitz.Rect(x - 8, y - size - 3, x + tw + 8, y + 5) * page.derotation_matrix
            page.draw_rect(back, color=(0.82, 0.82, 0.82), fill=(1, 1, 1), width=0.6,
                           radius=0.5)
        at = fitz.Point(x, y) * page.derotation_matrix
        page.insert_text(at, text, fontsize=size, fontname="helv", color=(0.2, 0.2, 0.2),
                         rotate=page.rotation)

    @staticmethod
    def _busy_spot(gray, x, y, tw, size, z):
        """Whether the page behind a page number is busy (not plain white paper)."""
        box = (int((x - 10) * z), int((y - size - 5) * z), int((x + tw + 10) * z) + 1,
               int((y + 7) * z) + 1)
        px = list(gray.crop(box).getdata())
        return bool(px) and sum(v < 235 for v in px) > len(px) * 0.04

    # -- selecting text, following links
    def _page_words(self, o):
        """[(rect, word, line id)] in reading order, turned the way the page is shown."""
        if o not in self._words:
            if self.busy():
                return []
            p = self.doc[o]
            m = p.rotation_matrix
            self._words[o] = [((fitz.Rect(w[:4]) * m).normalize(), w[4], (w[5], w[6]))
                              for w in p.get_text("words")]
        return self._words[o]

    def _page_links(self, o):
        if o not in self._links:
            if self.busy():
                return []
            p = self.doc[o]
            m = p.rotation_matrix
            self._links[o] = [((fitz.Rect(k["from"]) * m).normalize(), k)
                              for k in p.get_links()]
        return self._links[o]

    # -- fill and sign ---------------------------------------------------------------
    # Everything added is a dict in self.marks, never changed in place (so undo can keep
    # old ones): k = "text", "tick", "mark" (highlight) or "sign"; o = the page; r = where,
    # in unturned page points; rot = how the page was turned then, so it stays upright.
    def _rot(self, o):
        return (self.base_rot[o] + self.turn.get(o, 0)) % 360

    def _turned(self, o):
        """Unturned page points -> points on the page as it's shown."""
        w, h = self.size[o]
        return {0: fitz.Matrix(1, 0, 0, 1, 0, 0), 90: fitz.Matrix(0, 1, -1, 0, w, 0),
                180: fitz.Matrix(-1, 0, 0, -1, w, h),
                270: fitz.Matrix(0, -1, 1, 0, 0, h)}.get(self._rot(o), fitz.Matrix(1, 1))

    def _shown(self, m):
        return (fitz.Rect(m["r"]) * self._turned(m["o"])).normalize()

    def _unshown(self, o, r):
        return tuple((fitz.Rect(r) * ~self._turned(o)).normalize())

    @staticmethod
    def _axes(rot):
        """The directions "right" and "down" of upright text, in unturned points."""
        return {0: ((1, 0), (0, 1)), 90: ((0, -1), (1, 0)), 180: ((-1, 0), (0, -1)),
                270: ((0, 1), (-1, 0))}[rot]

    @classmethod
    def _frame(cls, r, rot):
        """(top-left corner, right, down, width, height) of a box for upright things."""
        x0, y0, x1, y1 = r
        tl = {0: (x0, y0), 90: (x0, y1), 180: (x1, y1), 270: (x1, y0)}[rot]
        w, h = (x1 - x0, y1 - y0) if rot in (0, 180) else (y1 - y0, x1 - x0)
        return (tl,) + cls._axes(rot) + (w, h)

    @classmethod
    def _box(cls, tl, rot, w, h):
        (rx, ry), (dx, dy) = cls._axes(rot)
        x, y = tl[0] + rx * w + dx * h, tl[1] + ry * w + dy * h
        return (min(tl[0], x), min(tl[1], y), max(tl[0], x), max(tl[1], y))

    def _new(self, **m):
        self._mark_no += 1
        m["v"] = self._mark_no
        return m

    @staticmethod
    def _text_font(text):
        """Helvetica is built into every PDF; other alphabets need a real font."""
        try:
            text.encode("latin-1")
            return None
        except UnicodeEncodeError:
            pass
        need = {ord(c) for c in text if not c.isspace()}
        best, most = None, -1
        for path, f in Viewer._windows_fonts():  # the one with every letter, else the most
            try:
                n = sum(1 for c in need if f.has_glyph(c))
            except Exception:
                continue
            if n == len(need):
                return path
            if n > most:
                best, most = path, n
        return best

    @classmethod
    def _windows_fonts(cls):
        """Windows' own fonts for other alphabets, signs and emoji, loaded once."""
        if cls._FALLBACKS is None:
            cls._FALLBACKS = []
            d = os.path.join(os.environ.get("WINDIR", r"C:\Windows"), "Fonts")
            for n in ("arial.ttf", "segoeui.ttf", "YuGothR.ttc", "msyh.ttc", "malgun.ttf",
                      "meiryo.ttc", "msgothic.ttc", "Nirmala.ttc", "Nirmala.ttf", "seguisym.ttf",
                      "seguiemj.ttf"):
                path = os.path.join(d, n)
                if os.path.isfile(path):
                    try:
                        cls._FALLBACKS.append((path, fitz.Font(fontfile=path)))
                    except Exception:
                        pass
        return cls._FALLBACKS

    @classmethod
    def _text_lines(cls, text, size, bw=None):
        """The lines of a text, wrapped to bw if its box was given a width."""
        if not bw:
            return text.split("\n")
        path = cls._text_font(text)
        return _wrap_to_width(text, fitz.Font(fontfile=path) if path else fitz.Font("helv"),
                              size, bw)

    @classmethod
    def _text_size(cls, text, size, bw=None, bh=None):
        """How big a text's box is. bw, bh: the size it was dragged to, if it was."""
        path, lines = cls._text_font(text), cls._text_lines(text, size, bw)
        if bw:
            return bw, max(bh or 0, len(lines) * size * 1.2)
        if path:
            f = fitz.Font(fontfile=path)
            w = max(f.text_length(x, fontsize=size) for x in lines)
        else:
            w = max(fitz.get_text_length(x, "helv", size) for x in lines)
        return max(4, w), len(lines) * size * 1.2

    @classmethod
    def _put(cls, page, m):
        """Draw one added thing on a page (which must be unturned: rotation 0)."""
        rgb = tuple(int(m["color"][i:i + 2], 16) / 255 for i in (1, 3, 5)) \
            if "color" in m else (0, 0, 0)
        if m["k"] == "mark":
            add = {"under": page.add_underline_annot, "strike": page.add_strikeout_annot
                   }.get(m.get("style"), page.add_highlight_annot)
            a = add(quads=[fitz.Rect(r).quad for r in m["rects"]])
            a.set_colors(stroke=rgb)
            a.update()
            return
        if m["k"] == "ink":  # a pen line: its points sit inside its box, 0 to 1
            x0, y0, x1, y1 = m["r"]
            pts = [fitz.Point(x0 + u * (x1 - x0), y0 + v * (y1 - y0)) for u, v in m["pts"]]
            w = m.get("w", 2.2)
            page.draw_polyline(pts, color=rgb, width=w, lineCap=1, lineJoin=1,
                               closePath=bool(m.get("closed")))
            if m.get("arrow") and len(pts) > 1:  # the head, at the end it was drawn to
                import math
                a, b = pts[-2], pts[-1]
                ang, n = math.atan2(b.y - a.y, b.x - a.x), max(7.0, w * 3.6)
                head = [fitz.Point(b.x - n * math.cos(ang + t), b.y - n * math.sin(ang + t))
                        for t in (0.45, -0.45)]
                page.draw_polyline([head[0], b, head[1]], color=rgb, width=w, lineCap=1,
                                   lineJoin=1)
            return
        if m["k"] == "redact":  # black, and what's under it is gone from the saved file
            page.add_redact_annot(fitz.Rect(m["r"]), fill=(0, 0, 0))
            page.apply_redactions()
            return
        if m["k"] == "edit":  # the line's old words out (nothing else), the new ones in
            cls._cut_words(page, (m["cut"],))
            if m["text"]:
                f = cls._edit_font(m)
                if len(f) > 1:  # (insert_text takes no font buffer: add the font first)
                    page.insert_font(**f)
                page.insert_text(m["at"], m["text"], fontsize=m["size"], color=rgb,
                                 fontname=f["fontname"])
            return
        if m["k"] == "note":  # a real sticky note, the kind every PDF reader opens
            # (kept inside the page, in its unturned size: the icon is about 20 wide)
            pr = fitz.Rect(0, 0, page.cropbox.width, page.cropbox.height)
            at = fitz.Point(min(max(m["r"][0], pr.x0), pr.x1 - 20),
                            min(max(m["r"][1], pr.y0), pr.y1 - 20))
            a = page.add_text_annot(at, m["text"], icon="Note")
            a.set_colors(stroke=(1, 0.84, 0.25))
            a.update()
            return
        tl, (rx, ry), (dx, dy), w, h = cls._frame(m["r"], m["rot"])
        if m["k"] == "text":
            path, size = cls._text_font(m["text"]), m["size"]
            kw = dict(fontname="ArialMark", fontfile=path) if path else dict(fontname="helv")
            for n, line in enumerate(cls._text_lines(m["text"], size, m.get("bw"))):
                d = size * (0.95 + 1.2 * n)
                if line:
                    page.insert_text((tl[0] + dx * d, tl[1] + dy * d), line, fontsize=size,
                                     color=rgb, rotate=m["rot"], **kw)
        elif m["k"] == "tick":
            pts = [fitz.Point(tl[0] + rx * w * u + dx * h * v, tl[1] + ry * w * u + dy * h * v)
                   for u, v in ((0.08, 0.55), (0.38, 0.85), (0.92, 0.12))]
            page.draw_polyline(pts, color=rgb, width=max(1.2, h * 0.14), lineCap=1, lineJoin=1)
        elif m["k"] == "sign":
            png = m["png"]
            if m["rot"]:
                import io
                from PIL import Image
                buf = io.BytesIO()
                Image.open(io.BytesIO(png)).rotate(m["rot"], expand=True).save(buf, "PNG")
                png = buf.getvalue()
            page.insert_image(fitz.Rect(m["r"]), stream=png, keep_proportion=False)

    def _mark_pic(self, m, s):
        """(picture, x, y) of one added thing, see-through, at scale s."""
        o = m["o"]
        key = (m["v"], s, self._rot(o))
        if key not in self._mark_pics:
            if self.busy():
                return None
            from PIL import Image
            w, h = self.size[o]
            if self._rot(o) in (90, 270):
                w, h = h, w
            with fitz.open() as doc:
                page = doc.new_page(width=w, height=h)
                self._put(page, m)
                page.set_rotation(self._rot(o))
                clip = fitz.Rect(self._shown(m)) + (-4, -4, 4, 4)
                pix = page.get_pixmap(matrix=fitz.Matrix(s, s), clip=clip, alpha=True)
                im = Image.frombytes("RGBa", (pix.width, pix.height), pix.samples)
                if len(self._mark_pics) > 200:
                    self._mark_pics.clear()
                self._mark_pics[key] = (im.convert("RGBA"), pix.x, pix.y)
                page = None
        return self._mark_pics[key]

    def _dress(self, o, im, s):
        """A page picture with everything that's been added to the page."""
        marks = [m for m in self.marks if m["o"] == o]
        if not marks:
            return im
        from PIL import Image, ImageChops, ImageOps
        im = im.copy()
        for m in marks:
            if m["k"] == "mark":
                for r in m["rects"]:
                    r = (fitz.Rect(r) * self._turned(o)).normalize() * s
                    box = (max(0, int(r.x0)), max(0, int(r.y0)),
                           min(im.width, int(r.x1) + 1), min(im.height, int(r.y1) + 1))
                    if m.get("style") and box[2] > box[0]:  # underline or strike out
                        from PIL import ImageDraw
                        t = max(1.0, r.height * 0.07)
                        y = r.y1 - r.height * 0.1 if m["style"] == "under" else \
                            r.y0 + r.height * 0.55
                        col = m["color"] if not self.dark_pages else mix(m["color"], "#ffffff", 0.7)
                        ImageDraw.Draw(im).rectangle((r.x0, y - t / 2, r.x1, y + t / 2), fill=col)
                        continue
                    if box[2] > box[0] and box[3] > box[1]:
                        part = im.crop(box)
                        flat = Image.new("RGB", part.size, m["color"])
                        im.paste(Image.blend(part, flat, 0.4) if self.dark_pages
                                 else ImageChops.multiply(part, flat), box)
                continue
            got = self._mark_pic(m, s)
            if got is None:
                self._later("wait", 400, self._redo)
                continue
            pic, x, y = got
            rgb = pic.convert("RGB")
            if self.dark_pages:
                rgb = ImageOps.invert(rgb).point(
                    [26 + round(v * 0.82) for v in range(256)] * 3)
            im.paste(rgb, (x, y), pic.getchannel("A"))
        return im

    def _boxy(self, m):
        """A text that's upright as shown, so its box can be sized and lined up."""
        return m["k"] == "text" and m["rot"] == self._rot(m["o"])

    # -- lining text up with the text around it
    def _page_lines(self, o):
        """[(x0, baseline, x1)] of the page's own level lines of text, as shown."""
        if o not in self._lines:
            if self.busy():
                return []
            p, out = self.doc[o], []
            m = p.rotation_matrix
            for b in p.get_text("dict", flags=0)["blocks"]:
                for ln in b.get("lines", ()):
                    spans = [s for s in ln["spans"] if s["text"].strip()]
                    if not spans:
                        continue
                    x, y = spans[0]["origin"]
                    a = fitz.Point(x, y) * m
                    d = fitz.Point(x + ln["dir"][0], y + ln["dir"][1]) * m - a
                    if d.x < 0.99:  # (only text that reads left to right as shown)
                        continue
                    u = fitz.Rect(spans[0]["bbox"])
                    for s in spans[1:]:
                        u |= fitz.Rect(s["bbox"])
                    u = (u * m).normalize()
                    out.append((a.x, a.y, u.x1))
            # the next line down (and up) of evenly spaced text counts as a line too
            more = []
            for x0, y, x1 in out:
                over = [y - k[1] for k in out if abs(k[0] - x0) < 3 and 4 < y - k[1] < 40]
                under = any(abs(k[0] - x0) < 3 and 4 < k[1] - y < 40 for k in out)
                if over and not under:
                    more.append((x0, y + min(over), x0))
            self._lines[o] = out + more
        return self._lines[o]

    def _add_ink(self, i, pts, tidy=True, shape=None):
        """A pen line (points as shown). Kept as points inside its box, 0 to 1, so it moves
        and resizes like the other things added."""
        o = self.pages[i]
        if not self._can_edit() or len(pts) < 2:  # (a click without a drag draws nothing)
            self._paint(i)
            return
        closed = shape == "box"
        if shape:  # line, arrow or box: exactly as dragged
            pass
        elif tidy:
            pts, closed = self._tidy(pts, [r for r, _, _ in self._page_words(o)])
        else:
            pts = self._smooth(pts)
        if len(pts) == 1:
            pts = pts * 2
        inv = ~self._turned(o)
        pts = [tuple(fitz.Point(x, y) * inv) for x, y in pts]
        pad = self.PEN_W / 2 + 1 + (8 if shape == "arrow" else 0)
        xs, ys = [p[0] for p in pts], [p[1] for p in pts]
        r = (min(xs) - pad, min(ys) - pad, max(xs) + pad, max(ys) + pad)
        w, h = r[2] - r[0], r[3] - r[1]
        rel = [(round((x - r[0]) / w, 4), round((y - r[1]) / h, 4)) for x, y in pts]
        extra = {"arrow": True} if shape == "arrow" else {}
        self._add(k="ink", o=o, rot=self._rot(o), color=self.ink, r=r, pts=rel,
                  w=self.PEN_W, closed=closed, **extra)

    @staticmethod
    def _smooth(pts):
        """Takes the shake out of a hand-drawn line, keeping its shape."""
        if len(pts) < 5:
            return list(pts)
        out = [pts[0]]
        for k in range(1, len(pts) - 1):
            a, b, c = pts[k - 1], pts[k], pts[k + 1]
            out.append(((a[0] + 2 * b[0] + c[0]) / 4, (a[1] + 2 * b[1] + c[1]) / 4))
        return out + [pts[-1]]

    @classmethod
    def _tidy(cls, pts, words):
        """Snap: a loop becomes a neat oval (round the words inside it), a straight-ish
        line becomes straight (under the words above it), a scribbled tick a clean one.
        Anything else stays as drawn. Points and word boxes as shown; -> (points, closed)."""
        import math
        if len(pts) < 3:
            return list(pts), False
        xs, ys = [p[0] for p in pts], [p[1] for p in pts]
        x0, y0, x1, y1 = min(xs), min(ys), max(xs), max(ys)
        w, h, big = x1 - x0, y1 - y0, max(x1 - x0, y1 - y0)
        length = sum(math.dist(pts[k], pts[k + 1]) for k in range(len(pts) - 1))
        chord = math.dist(pts[0], pts[-1])

        def oval(cx, cy, rx, ry):
            return [(cx + rx * math.cos(a * math.pi / 32), cy + ry * math.sin(a * math.pi / 32))
                    for a in range(65)]
        # a loop: round the words inside it, or just a neat oval
        if big >= 10 and chord <= 0.3 * big and length >= 1.8 * big:
            def inside(px, py):
                hit = False
                for k in range(len(pts)):
                    (ax, ay), (bx, by) = pts[k], pts[k - 1]
                    if (ay > py) != (by > py) and px < ax + (py - ay) * (bx - ax) / (by - ay):
                        hit = not hit
                return hit
            got = [r for r in words  # the whole word in the loop, not just its middle
                   if inside(r.x0 + 0.15 * r.width, (r.y0 + r.y1) / 2)
                   and inside(r.x1 - 0.15 * r.width, (r.y0 + r.y1) / 2)]
            if got:
                u = fitz.Rect(got[0])
                for r in got[1:]:
                    u |= r
                hw, hh = u.width / 2, u.height / 2
                return oval((u.x0 + u.x1) / 2, (u.y0 + u.y1) / 2,
                            hw + max(5, hh * 0.8), hh + max(4, hh * 0.6)), True
            return oval((x0 + x1) / 2, (y0 + y1) / 2, w / 2, h / 2), True
        # a straight line
        if chord >= 12:
            (ax, ay), (bx, by) = pts[0], pts[-1]
            off = max(abs((by - ay) * px - (bx - ax) * py + bx * ay - by * ax) / chord
                      for px, py in pts)
            if off <= max(3, 0.1 * chord):
                if abs(by - ay) <= 0.25 * abs(bx - ax):  # across: under the words above it
                    ly = sum(ys) / len(ys)
                    near = [r for r in words if r.x1 > x0 + 0.3 * r.width
                            and r.x0 < x1 - 0.3 * r.width and ly - 16 <= r.y1 <= ly + 5]
                    if near:
                        top = min(near, key=lambda r: abs(ly - r.y1))
                        row = [r for r in near if abs(r.y1 - top.y1) < 3]
                        y = max(r.y1 for r in row) + 1.5
                        return [(min(r.x0 for r in row), y), (max(r.x1 for r in row), y)], False
                    return [(x0, ly), (x1, ly)], False
                return [pts[0], pts[-1]], False
        # a tick: down to a low point, then a longer stroke up and to the right
        if big <= 60 and len(pts) >= 4:
            k = max(range(len(pts)), key=lambda n: pts[n][1])
            if 0 < k < len(pts) - 1:
                first = math.dist(pts[0], pts[k])
                second = math.dist(pts[k], pts[-1])
                if pts[-1][0] > pts[k][0] and pts[-1][1] < pts[k][1] - 0.5 * h \
                        and second > 1.2 * first and pts[k][0] >= pts[0][0] - 2:
                    return [(x0 + w * u, y0 + h * v)
                            for u, v in ((0.0, 0.5), (0.35, 1.0), (1.0, 0.0))], False
        return cls._smooth(pts), False

    # -- changing a line of the PDF's own text -------------------------------------------
    @staticmethod
    def _base_font(span):
        """The built-in PDF font nearest to a span's own."""
        name = span.get("font", "").lower()
        bold = bool(span.get("flags", 0) & 16) or "bold" in name
        if "courier" in name or "mono" in name:
            return "cobo" if bold else "cour"
        if "sans" not in name and any(w in name for w in (
                "times", "serif", "roman", "georgia", "garamond", "cambria", "book")):
            return "tibo" if bold else "tiro"
        return "hebo" if bold else "helv"

    def _cuts(self, o):
        return tuple(tuple(m["cut"]) for m in self.marks if m["o"] == o and m["k"] == "edit")

    @staticmethod
    def _cut_words(page, cuts):
        """Takes the words out of these boxes, and nothing else: the background, pictures
        and lines stay as they are (so no white patch)."""
        for r in cuts:
            page.add_redact_annot(fitz.Rect(r))  # (no fill colour)
        try:
            page.apply_redactions(images=fitz.PDF_REDACT_IMAGE_NONE,
                                  graphics=fitz.PDF_REDACT_LINE_ART_NONE)
        except (TypeError, AttributeError):  # (an older PyMuPDF)
            page.apply_redactions(images=fitz.PDF_REDACT_IMAGE_NONE)

    @staticmethod
    def _edit_font(m):
        """insert_text's font arguments for a changed line."""
        import zlib
        if m.get("fontbuf"):
            return dict(fontname="PCE%04x" % (zlib.crc32(m["fontbuf"]) & 0xffff),
                        fontbuffer=m["fontbuf"])
        if m.get("fontfile"):
            return dict(fontname="PCW%04x" % (zlib.crc32(m["fontfile"].encode()) & 0xffff),
                        fontfile=m["fontfile"])
        return dict(fontname=m["font"])

    @classmethod
    def _windows_font(cls, name, bold, italic):
        """The installed Windows font file with this family name, if there is one."""
        if cls._WIN_FONTS is None:
            cls._WIN_FONTS = {}
            try:
                import winreg
                k = winreg.OpenKey(winreg.HKEY_LOCAL_MACHINE,
                                   r"SOFTWARE\Microsoft\Windows NT\CurrentVersion\Fonts")
                n = 0
                while True:
                    try:
                        label, file, _ = winreg.EnumValue(k, n)
                    except OSError:
                        break
                    n += 1
                    label = label.split(" (")[0].split(" & ")[0]
                    key = "".join(ch for ch in label.lower() if ch.isalnum())
                    path = file if os.path.isabs(file) else os.path.join(
                        os.environ.get("WINDIR", r"C:\Windows"), "Fonts", file)
                    cls._WIN_FONTS[key] = path
            except OSError:
                pass
        fam = name.split("+")[-1]
        for cut in ("-", ",", "_"):
            fam = fam.split(cut)[0]
        fam = "".join(ch for ch in fam.lower() if ch.isalnum())
        for t in ("bolditalic", "boldoblique", "bold", "italic", "oblique", "regular", "mt",
                  "psmt", "ps"):
            if fam.endswith(t) and len(fam) > len(t) + 2:
                fam = fam[:-len(t)]
        style = ("bolditalic" if bold and italic else "bold" if bold else
                 "italic" if italic else "")
        for key in (fam + style, fam + ("regular" if not style else style), fam):
            path = cls._WIN_FONTS.get(key)
            if path and os.path.isfile(path):
                return path
        return None

    def _font_for(self, o, span, text):
        """The best font for new words in a line: the PDF's own (when it has every letter
        needed), the same font installed in Windows, or the nearest built-in one."""
        need = {ord(c) for c in text if not c.isspace()}

        def covers(buf):
            """Every letter is there with its shape: a PDF often keeps a cut-down copy of a
            font that still lists all the letters but has only the shapes it uses."""
            try:
                f = fitz.Font(fontbuffer=buf)
                if not all(f.has_glyph(c) for c in need):
                    return False
            except Exception:
                return False
            try:
                import io
                from fontTools.ttLib import TTFont
                tt = TTFont(io.BytesIO(buf), lazy=True, fontNumber=0)
                cmap = tt.getBestCmap() or {}
                if "glyf" in tt:
                    glyf = tt["glyf"]
                    return all(c in cmap and glyf[cmap[c]].numberOfContours != 0
                               for c in need)
                if "CFF " in tt:
                    cs = tt["CFF "].cff.topDictIndex[0].CharStrings
                    for c in need:
                        g = cs[cmap[c]] if c in cmap else None
                        if g is None:
                            return False
                        g.decompile()
                        if not any(isinstance(t, str) and t.endswith("lineto")
                                   or t in ("rrcurveto", "hhcurveto", "vvcurveto",
                                            "hvcurveto", "vhcurveto", "rcurveline",
                                            "rlinecurve", "flex", "hflex", "hflex1",
                                            "flex1")
                                   for t in g.program if isinstance(t, str)):
                            return False
                return True
            except Exception:
                return True  # (not a font fontTools reads: trust MuPDF's answer)

        def key(n):
            return "".join(ch for ch in n.split("+")[-1].lower() if ch.isalnum())
        name = span.get("font", "")
        flags = span.get("flags", 0)
        bold = bool(flags & 16) or "bold" in name.lower()
        italic = bool(flags & 2) or "italic" in name.lower() or "oblique" in name.lower()
        try:  # the PDF's own copies of this font, the fullest first
            bufs = [self.doc.extract_font(f[0])[3] for f in self.doc[o].get_fonts()
                    if key(f[3]) == key(name) and f[1] in ("ttf", "otf", "cff")]
            for buf in sorted((b for b in bufs if b), key=len, reverse=True):
                if covers(buf):
                    return {"fontbuf": buf}
        except Exception:
            pass
        path = self._windows_font(name, bold, italic)
        if path:
            try:
                with open(path, "rb") as fh:
                    if covers(fh.read()):
                        return {"fontfile": path}
            except Exception:
                pass
        path = self._text_font(text)  # (other alphabets: Arial)
        return {"fontfile": path} if path else {}

    @staticmethod
    def _edit_width(m, text):
        if m.get("fontbuf"):
            f = fitz.Font(fontbuffer=m["fontbuf"])
        elif m.get("fontfile"):
            f = fitz.Font(fontfile=m["fontfile"])
        else:
            f = fitz.Font(m["font"])
        return f.text_length(text, fontsize=m["size"]) if text else 0

    def _edit_at(self, m, text):
        """Where the new words start: a centred line keeps its middle."""
        x, y = m["at"]
        if m.get("mid") is not None:
            x = m["mid"] - self._edit_width(m, text) / 2
        return (x, y)

    def _edit_box(self, m, text):
        """Where a changed line shows: the old line and the new words."""
        cut = fitz.Rect(m["cut"])
        w = self._edit_width(m, text)
        x, y = m["at"]
        r = cut | fitz.Rect(x, y - m["size"], x + w, y + m["size"] * 0.3)
        return tuple(r + (-1, -1, 1, 1))

    def _scan_read(self, jobs, found, rev, tmp):
        import shutil
        shutil.rmtree(tmp, ignore_errors=True)
        if isinstance(found, Exception):
            self.say("Windows couldn't read the scan.")
            show_box(self.app, "Couldn't read the text on this scan", error_words(found),
                     "error")
            return
        if (self.tab, self.data_rev) != rev or not self.doc:
            return  # (another PDF, or it changed, meanwhile)
        doc = fitz.open(stream=self.data, filetype="pdf")
        if self.password is not None:
            doc.authenticate(self.password)
        n = 0
        blank = 0
        for (o, im, s), (words, turn, tilt) in zip(jobs, found):
            here = put_words(doc[o], words, turn, im.size, s, tilt)
            n, blank = n + here, blank + (not here)
        if not n:
            doc.close()
            self.say("No words found on the scan. In another alphabet? Add its language in "
                     "Windows' language settings, then try again.")
            return
        try:
            doc.subset_fonts()  # (Arial, when a letter needed it: only what's used)
        except Exception:
            pass
        self._new_data(doc)
        self.say(f"Read {n} words. Find and copy now work on the scan.")
        add = scan_hint(guess_language([w[0] for words, *_ in found for w in words]))
        if add:  # (read with another language's reader: nearly right)
            self.say(f"Read {n} words. For every accent right, add {add} in Windows' "
                     "language settings.")

    def _new_data(self, doc):
        """The file itself changed (pages put in, a scan read): carry on with it."""
        data = doc.tobytes(garbage=1, encryption=fitz.PDF_ENCRYPT_KEEP
                           if self.password is not None else fitz.PDF_ENCRYPT_NONE)
        doc.close()
        new = fitz.open(stream=data, filetype="pdf")
        if self.password is not None:
            new.authenticate(self.password)
        old, self.doc, self.data = self.doc, new, data
        if old:
            old.close()
        for o in range(new.page_count):
            p = new[o]
            if o not in self.base_rot:
                self.base_rot[o] = p.rotation
            p.set_rotation((self.base_rot[o] + self.turn.get(o, 0)) % 360)
            self.size[o] = (max(1.0, p.rect.width), max(1.0, p.rect.height))
        self.data_rev += 1
        for d in (self.cache, self.th_cache, self._words, self._links, self._lines):
            d.clear()
        self._fld = {}
        self._changed()

    def _take_pages(self, other):
        """Puts another PDF's pages into this file; returns their numbers here."""
        doc = fitz.open(stream=self.data, filetype="pdf")
        if self.password is not None:
            doc.authenticate(self.password)
        first = doc.page_count
        doc.insert_pdf(other)
        new = list(range(first, doc.page_count))
        other.close()
        self._new_data(doc)
        return new

    def _copy_pages(self, os_, change=None):
        """Copies of these pages of the file, added to it (change(page, o) can alter each
        copy first); returns the copies' numbers."""
        src = fitz.open(stream=self.data, filetype="pdf")
        if self.password is not None:
            src.authenticate(self.password)
        src.select(list(os_))
        if change:
            for page, o in zip(src, os_):
                change(page, o)
        return self._take_pages(src)

    def blank_page(self):
        """An empty page after this one, the same size and turn."""
        if not self._can_edit():
            return
        self._push()
        o = self.pages[self.cur]
        doc = fitz.open(stream=self.data, filetype="pdf")
        if self.password is not None:
            doc.authenticate(self.password)
        src = doc[o]
        w, h, rot = src.cropbox.width, src.cropbox.height, src.rotation
        src = None  # (a new page makes MuPDF let go of the others)
        page = doc.new_page(-1, width=w, height=h)
        page.set_rotation(rot)
        n = doc.page_count - 1
        page = None
        self._new_data(doc)
        self.turn[n] = self.turn.get(o, 0)
        at = self.cur + 1
        self.pages[at:at] = [n]
        self.sel, self.cur, self.sel_from = {at}, at, at
        self._changed()
        self.goto(at)
        self.say("Blank page put in. Undo takes it out.")

    def duplicate_pages(self):
        """The chosen pages again, right after them, with what's been added to them."""
        if not self._can_edit():
            return
        slots = sorted(self.sel)
        self._push()
        olds = [self.pages[k] for k in slots]
        new = self._copy_pages(olds)
        for o, n in zip(olds, new):
            if o in self.turn:
                self.turn[n] = self.turn[o]
            for m in [m for m in self.marks if m["o"] == o]:
                c = dict(m, o=n)
                self._mark_no += 1
                c["v"] = self._mark_no
                self.marks.append(c)
        at = slots[-1] + 1
        self.pages[at:at] = new
        self.sel, self.cur, self.sel_from = set(range(at, at + len(new))), at, at
        self._changed()
        self.goto(at)
        self.say(("Page" if len(new) == 1 else f"{len(new)} pages") +
                 " copied. Undo takes the copy out.")

    def _crop(self, slots, box_for):
        """box_for(o): the part of page o to keep, unturned, or None to leave it."""
        boxes = {}
        for k in slots:
            r = box_for(self.pages[k])
            if r is not None and r.width > 20 and r.height > 20:
                boxes[k] = r
        if not boxes:
            return 0
        self._push()

        def change(page, o):
            r = boxes_by_o[o]
            cb = page.cropbox
            page.set_cropbox(fitz.Rect(r.x0 + cb.x0, r.y0 + cb.y0, r.x1 + cb.x0, r.y1 + cb.y0)
                             & cb)
        boxes_by_o = {self.pages[k]: r for k, r in boxes.items()}
        olds = list(boxes_by_o)
        new = dict(zip(olds, self._copy_pages(olds, change)))
        for k in boxes:
            o = self.pages[k]
            if o in self.turn:
                self.turn[new[o]] = self.turn[o]
            self.pages[k] = new[o]
        self._changed()
        self.goto(self.cur)
        return len(boxes)

    def _content_box(self, o):
        """Where a page has anything on it, unturned, with a little margin."""
        from PIL import Image, ImageOps
        page = self.doc[o]
        rot = page.rotation
        page.set_rotation(0)
        try:
            pix = page.get_pixmap(matrix=fitz.Matrix(0.6, 0.6), colorspace=fitz.csGRAY,
                                  alpha=False, annots=False)
        finally:
            page.set_rotation(rot)
        im = Image.frombytes("L", (pix.width, pix.height), pix.samples)
        box = ImageOps.invert(im).point(lambda v: 255 if v > 14 else 0).getbbox()
        if not box:
            return None
        w, h = pix.width / 0.6, pix.height / 0.6
        pad = 12
        r = fitz.Rect(box[0] / 0.6 - pad, box[1] / 0.6 - pad, box[2] / 0.6 + pad,
                      box[3] / 0.6 + pad) & fitz.Rect(0, 0, w, h)
        return None if r.width > w - 8 and r.height > h - 8 else r  # (nothing to trim)

    # -- form fields
    def _fields(self, o):
        """The parts of a page's form that can be filled in."""
        if not self.is_form:
            return []
        if o not in self._fld:
            if self.busy():
                return []
            out, page = [], self.doc[o]
            kinds = {2: "check", 3: "list", 4: "list", 5: "radio", 6: "sign", 7: "text"}
            try:
                for w in page.widgets():
                    kind = kinds.get(w.field_type)
                    if not kind or (w.field_flags or 0) & 1:  # (1 = read-only)
                        continue
                    f = dict(xref=w.xref, kind=kind, name=w.field_name, o=o,
                             rect=fitz.Rect(w.rect), size=w.text_fontsize or 0,
                             multi=kind == "text" and bool((w.field_flags or 0) & 4096),
                             hidden=kind == "text" and bool((w.field_flags or 0) & 8192),
                             most=w.text_maxlen or 0)
                    if kind in ("check", "radio"):
                        f["on"] = self._on_name(self.doc, w.xref)
                        f["value"] = self.doc.xref_get_key(w.xref, "AS")[1] not in (
                            "/Off", "null")
                    else:
                        f["value"] = str(w.field_value or "")
                    if kind == "list":
                        f["choices"] = [str(c[1] if isinstance(c, (list, tuple)) else c)
                                        for c in w.choice_values or []]
                    out.append(f)
            except Exception:
                pass
            self._fld[o] = out
        return self._fld[o]

    @staticmethod
    def _on_name(doc, xref):
        """What a tick box calls itself when it's ticked."""
        kind, val = doc.xref_get_key(xref, "AP/N")
        if kind == "xref":
            val = doc.xref_object(int(val.split()[0]), compressed=True)
        names = re.findall(r"/([^\s/<>\[\]()]+)\s+\d+ 0 R", val or "")
        return next((n for n in names if n != "Off"), "Yes")

    def _field_value(self, f):
        return self.fills.get((f["o"], f["xref"]), f["value"])

    def _page_fills(self, o):
        return tuple(sorted((x, v) for (p, x), v in self.fills.items() if p == o))

    def _fill_page(self, doc, o, fills):
        """Put the typed-in values into page o of doc, and return the page."""
        kinds = {f["xref"]: f for f in self._fields(o)}
        boxes = [(x, v) for x, v in fills if kinds.get(x, {}).get("kind") in ("check", "radio")]
        for x, v in sorted(boxes, key=lambda b: b[1]):  # the one that's on goes last
            name = kinds[x]["on"] if v else "Off"
            doc.xref_set_key(x, "AS", "/" + name)
            parent = doc.xref_get_key(x, "Parent")
            has_name = doc.xref_get_key(x, "T")[0] != "null"
            at = x if has_name or parent[0] != "xref" else int(parent[1].split()[0])
            if v or (kinds[x]["kind"] == "check" and at == x):
                doc.xref_set_key(at, "V", "/" + name)
        page, rest = doc[o], {x: v for x, v in fills if (x, v) not in boxes}
        if rest:
            for w in page.widgets():
                if w.xref in rest:
                    w.field_value = rest[w.xref]
                    w.update()
        return page


# ----- main window ---------------------------------------------------------------

class App:
    """The tools' own steps, borrowed one by one by the App in next/model.py (never made here)."""

    # ----- zip files --------------------------------------------------------------
    def home_of(self, path):
        """The folder a file belongs to: for one out of a zip, where the zip is."""
        a = self.origins.get(path)
        return os.path.dirname(a[0] if a else path)

    def _open_archive(self, path, password=None):
        """Unpack an archive in the background; its files are then listed as tabs."""
        if any(a == path for a, _ in self.origins.values()) and any(
                f in self.origins and self.origins[f][0] == path
                for f in self.listbox.get(0, "end")):
            return  # already here
        if self._unzip_root is None:
            self._unzip_root = tempfile.mkdtemp(prefix="dropconvert-unzip-")
        if path in self.listbox.opening:
            return
        self._unzipping += 1
        self.listbox.opening.append(path)
        self._refresh_list_hint()
        self.listbox.spin()
        self._set_status("Opening…")

        def work():
            folder, files, err = None, [], None
            try:
                self._fetch(path)  # (when it's a zip inside a zip)
                folder = tempfile.mkdtemp(dir=self._unzip_root)
                try:
                    inside = peek_zip(path)
                except Exception:
                    inside = None  # unpack() says what's wrong with it
                if inside is not None:  # unpacked one by one, when they're needed
                    for rel, entry in inside:
                        self.lazy[os.path.join(folder, rel)] = (path, entry)
                        files.append(rel)
                else:
                    files = unpack(path, folder, password)
                    for rel in files:
                        copy_zone(path, os.path.join(folder, rel))
            except NeedsPassword:
                err = "password"
            except Exception as e:
                err = str(e) or type(e).__name__
            self.msgs.put(("unzipped", (path, folder, files, err, password)))
        threading.Thread(target=work, daemon=True).start()

    def _unzipped(self, path, folder, files, err, password):
        self._unzipping -= 1
        if path in self.listbox.opening:
            self.listbox.opening.remove(path)
        self.listbox.draw()
        self._refresh_list_hint()
        name = os.path.basename(path)
        if err == "password":
            self._set_status()
            AskPanel(self, f"{name} is locked",
                     "**That didn't work.** Try again." if password
                     else "Type its **password** to open it.",
                     lambda pw: self._open_archive(path, pw))
            return
        if err:
            self._set_status()
            show_box(self, f"Couldn't open {name}", error_words(err), "error")
            return
        a, kept = self.action.get(), 0
        ok_ext = MEDIA_EXT if a == MEDIA_ACTION else \
            TO_PDF_EXT | {".pdf"} if a in ANY_INPUT else {".pdf"}
        for rel in files:
            if a == UNZIP or os.path.splitext(rel)[1].lower() in ok_ext:
                f = os.path.join(folder, rel)
                self.origins[f] = (path, rel)
                self.listbox.insert("end", f)
                kept += 1
        if not kept:
            self.say(f"{name} is empty." if not files else
                     f"Nothing in {name} works with this tool.")
        elif kept < len(files):
            self.say(f"Skipped {len(files) - kept} file(s) in {name} that this tool can't use.")
        self._refresh_list_hint()

    def _extract(self, f, dst, zips=None):
        """Take one file out of its zip. `zips` keeps the zips open between files."""
        import zipfile
        path, entry = self.lazy[f]
        z = (zips or {}).get(path) or zipfile.ZipFile(path)
        if zips is not None:
            zips[path] = z
        try:
            os.makedirs(os.path.dirname(dst), exist_ok=True)
            part = unique_path(dst + ".part")
            try:
                with z.open(entry) as src:
                    _pour(src, part, os.path.dirname(dst))
                os.replace(part, dst)
            except BaseException:
                if os.path.exists(part):
                    os.remove(part)
                raise
        finally:
            if zips is None:
                z.close()
        copy_zone(path, dst)

    def _fetch(self, f, zips=None):
        """Make sure a listed file is really on the disk, not still in its zip."""
        if f in self.lazy:
            with self._fetch_lock:
                if not os.path.exists(f):
                    self._extract(f, f, zips)

    def _fetch_then(self, f, then):
        """True if `f` is still in its zip: gets it out in the background, then calls
        then(). (False: nothing to wait for.)"""
        if f not in self.lazy or f in self._fetch_err or os.path.exists(f):
            return False
        if f not in self._fetching:
            self._fetching.add(f)

            def work():
                err = None
                try:
                    self._fetch(f)
                except Exception as e:
                    err = str(e) or type(e).__name__
                self.msgs.put(("fetched", (f, err, then)))
            threading.Thread(target=work, daemon=True).start()
        return True

    def _fetched(self, f, err, then):
        self._fetching.discard(f)
        if err:
            self._fetch_err[f] = err
        then()

    def _clean_unzipped(self):
        import shutil
        if self._unzip_root:
            shutil.rmtree(self._unzip_root, ignore_errors=True)
            self._unzip_root = None

    def _clean_old_unzipped(self):
        """Clear up after a run that was cut short, once it's over a day old."""
        import shutil, time

        def work():
            base = tempfile.gettempdir()
            for n in os.listdir(base):
                p = os.path.join(base, n)
                try:
                    if n.startswith(("dropconvert-unzip-", "pdfconvert-unzip-")) and \
                            time.time() - os.path.getmtime(p) > 86400:
                        shutil.rmtree(p, ignore_errors=True)
                except OSError:
                    pass
        threading.Thread(target=work, daemon=True).start()

    def _remember_choices(self):
        """Keep the tool and its choices (what a profile holds) for the next start,
        so a profile that was on is on again."""
        last = self._profile_snapshot("")
        for k in ("name", "out_name", "unzip_own"):  # (unzip_own is its own setting)
            last.pop(k, None)
        if last.get("action") not in ACTIONS:  # the viewer: keep the tool from before
            last.pop("action", None)
        self.settings["last"] = {**self.settings.get("last", {}), **last}
        save_settings(self.settings)

    def _restore_choices(self):
        last = self.settings.get("last")
        if not isinstance(last, dict):
            return
        for k, v in last.items():
            if k not in self.PROFILE_VARS or k in ("unzip_own",):
                continue
            if k == "action" and v not in ACTIONS:
                continue
            if k == "out_dir" and v and not os.path.isdir(v):  # that folder is gone
                continue
            try:
                getattr(self, k).set(v)
            except Exception:
                pass
        self._on_action()
        self._render_favs()

    # ----- updates ----------------------------------------------------------------
    def _check_updates(self, force=False):
        """At most once a day, ask GitHub for the newest release. Silent when
        offline, when switched off, or before the app is published."""
        fake = os.environ.get("PDFCONVERT_FAKE_UPDATE")  # for trying the look
        if fake:
            self._show_update({"version": fake, "title": "", "date": "2027-01-12",
                               "notes": "- Name your exports\n- Resizable preview panel\n"
                                        "- Up to 6400 dpi for scans",
                               "url": None, "size": None})
            return
        if not UPDATE_REPO or not self.settings.get("check_updates", True):
            return
        import time
        cached = self.settings.get("update_info")
        if not force and time.time() - self.settings.get("update_checked", 0) < UPDATE_EVERY:
            if isinstance(cached, dict):
                self._show_update(cached)
            return

        def work():
            try:
                info = fetch_latest_release(UPDATE_REPO)
            except Exception:
                info = None  # offline or GitHub unreachable: try again next time
            self.msgs.put(("update", info))
        threading.Thread(target=work, daemon=True).start()

    def _got_update(self, info):
        import time
        self.settings["update_checked"] = time.time()
        if info:
            self.settings["update_info"] = info
        save_settings(self.settings)
        if info:
            self._show_update(info)

    # ----- layout ------------------------------------------------------------

    PRINTABLE = ("Convert files to PDF", "Merge PDFs", "Split PDF")

    # ----- profiles: a named set of everything for one kind of conversion -------
    PROFILE_VARS = ("action", "paper", "combine", "img_fmt", "img_layout", "dpi",
                    "split_mode", "ranges", "shrink_images", "out_dir", "img_size", "img_grey",
                    "office_fmt", "text_fmt", "zip_fmt", "unzip_own", "media_fmt",
                    "gif_from", "gif_len", "gif_size", "no_sound",
                    "img_w", "img_h", "img_max", "img_own", "img_unit")
    PROFILE_NEW = {"img_w": "", "img_h": "", "img_max": "0", "img_own": "", "img_unit": "KB",
                   "img_size": "0", "img_grey": False, "office_fmt": "DOCX",
                   "text_fmt": "TXT", "zip_fmt": "PDF", "media_fmt": "MP4",
                   "gif_from": "0:00", "gif_len": "5", "gif_size": "480", "no_sound": False,
                   "unzip_own": True}  # not in older profiles
    MAX_PROFILES = 12

    def _profiles(self):
        return [p for p in self.settings.get("profiles", [])
                if isinstance(p, dict) and p.get("name") and p.get("action") in ACTIONS]

    def _profile_snapshot(self, name):
        p = {"name": name}
        for k in self.PROFILE_VARS:
            p[k] = getattr(self, k).get()
        p["out_name"] = "" if self._name_auto else self.out_name.get()
        return p

    def _profile_matches(self, p):
        return all(p.get(k, self.PROFILE_NEW.get(k)) == getattr(self, k).get()
                   for k in self.PROFILE_VARS)

    def _profile_summary(self, p):
        a = p.get("action")
        label = next((lab for act, lab, _, _ in NAV if act == a), a)
        bits = [label]
        if a == "Convert files to PDF":
            bits += [p.get("paper", ""), "combined" if p.get("combine") else "one PDF each"]
        elif a == "PDF to images":
            bits += [IMG_FORMATS.get(p.get("img_fmt"), ("PNG",))[0],
                     dpi_label(str(p.get("dpi", "300"))),
                     "all in one" if p.get("img_layout") == "single" else "per page"]
        elif a == "PDF to Word (.docx)":
            bits.append(OFFICE_KINDS.get(p.get("office_fmt"), ("Word",))[0])
        elif a == "PDF to text":
            bits.append(TEXT_KINDS.get(p.get("text_fmt"), ("Text",))[0])
        elif a == "Compress PDF":
            bits.append(ZIP_KINDS.get(p.get("zip_fmt"), ZIP_KINDS["PDF"])[0])
        elif a == MEDIA_ACTION:
            bits.append(MEDIA_KINDS.get(p.get("media_fmt"), MEDIA_KINDS["MP4"])[0])
        elif a == "Split PDF":
            bits.append("every page" if p.get("split_mode") == "every"
                        else f"ranges {p.get('ranges', '')}")
        folder = p.get("out_dir") or ""
        bits.append(os.path.basename(folder.rstrip("\\/")) or folder if folder
                    else "next to originals")
        return " · ".join(b for b in bits if b)

    # ----- export name ----------------------------------------------------------

    def _default_name(self):
        """(name, suffix, placeholder) for what the next export will be called."""
        a = self.action.get()
        files = list(self.listbox.get(0, "end")) if hasattr(self, "listbox") else []
        n = len(files)
        f0 = files[0] if files else None
        many = "each file's name"
        if a == "Merge PDFs":
            return "Merged", ".pdf", ""
        if self._zipping():
            return self._zip_name(files), ZIP_KINDS[self.zip_fmt.get()][1], ""
        if a == "Convert files to PDF":
            if n > 1 and self.combine.get():
                return "Combined", ".pdf", ""
            return (stem(f0) if n == 1 else ""), ".pdf", (many if n > 1 else "file name")
        if a == UNZIP and not self.unzip_own.get():
            return "", "", "each file's name"
        if a == UNZIP:
            zips = {self.origins[f][0] for f in files if f in self.origins}
            return (archive_stem(zips.pop()), "  (folder)", "") if len(zips) == 1 else \
                ("", "", "each zip's name" if zips else "folder name")
        ext = {"PDF to Word (.docx)": OFFICE_KINDS[self.office_fmt.get()][1],
               "PDF to text": TEXT_KINDS[self.text_fmt.get()][1],
               MEDIA_ACTION: MEDIA_KINDS[self.media_fmt.get()][1]}.get(a, ".pdf")
        if a == "PDF to images":
            ext = IMG_FORMATS.get(self.img_fmt.get(), IMG_FORMATS["PNG"])[1]
        default, suffix = (stem(f0) if f0 else ""), ext
        if a == "Split PDF":
            suffix = " - page 1.pdf, …"
        elif a == "Compress PDF" and f0:
            default = stem(f0) + " (compressed)"
        elif a == "PDF to images" and f0 and not single_picture_size(f0):
            pages = 2
            if f0.lower().endswith(".pdf"):
                try:
                    with fitz.open(f0) as d:
                        pages = d.page_count
                except Exception:
                    pass
            if pages > 1 and self.img_layout.get() == "single":
                default += " - all pages"
            elif pages > 1:
                default, suffix = default + " - images", "  (folder)"
        if n > 1:
            return "", suffix, many
        return default, suffix, ("" if f0 else "file name")

    def _zipping(self):
        """Compress is making a ZIP or the like, of any kind of file."""
        return self.action.get() == "Compress PDF" and self.zip_fmt.get() != "PDF"

    def _any_file(self):
        return self.action.get() in ANY_INPUT + (MEDIA_ACTION,) or self._zipping()

    def _zip_name(self, files):
        if len(files) == 1:
            return stem(files[0])
        tops = {os.path.relpath(f, self.zip_base[f]).split(os.sep)[0] if f in self.zip_base
                else "" for f in files}
        return tops.pop() if len(tops) == 1 and "" not in tops else "Archive"

    def _zip_names(self, files):
        """[(file, its name in the archive)]: the folders that were dropped are kept."""
        out, used = [], set()
        for f in files:
            name = os.path.relpath(f, self.zip_base[f]) if f in self.zip_base else \
                os.path.basename(f)
            base, ext = os.path.splitext(name)
            n = 1
            while name.lower() in used:
                name, n = f"{base} ({n}){ext}", n + 1
            used.add(name.lower())
            out.append((f, name))
        return out

    def _add_any(self, paths):
        """Everything that's dropped, folders and all, for a ZIP."""
        have, new = set(self.listbox.get(0, "end")), []
        for p in map(os.path.normpath, paths):
            found = [p] if os.path.isfile(p) else [
                os.path.join(d, n) for d, _, names in os.walk(p) for n in sorted(names)]
            for f in found:
                if f != p:
                    self.zip_base[f] = os.path.dirname(p)
                if f not in have:
                    have.add(f)
                    new.append(f)
        if len(new) > 2000 and not show_box(
                self, f"Add {len(new):,} files?",
                "That's a lot at once. Adding them may take a minute.", "ask",
                [("Cancel", None, "secondary"), ("Add them all", True, "primary")]):
            return
        self.listbox.files += new
        self.listbox._changed()
        self._refresh_list_hint()

    def _update_out_name(self):
        if not hasattr(self, "name_field"):
            return
        name, suffix, ph = self._default_name()
        typed = self.out_name.get().strip()
        n = self.listbox.size()
        if not self._name_auto and typed and n > 1 and self.action.get() not in (
                "Merge PDFs", UNZIP) and not (self.action.get() == "Convert files to PDF"
                                        and self.combine.get()):
            suffix = " 1, 2, …" + (suffix if suffix.startswith(".") else "")
        if suffix.startswith(".") and typed.lower().endswith(suffix.lower()):
            suffix = ""  # they typed the extension themselves; it's only added once
        self.name_field.placeholder = ph
        self.name_field.set_suffix(suffix)
        if self._name_auto and self.out_name.get() != name:
            self._name_setting = True
            self.out_name.set(name)
            self._name_setting = False
        self.name_field.draw()

    # ----- preview / main column splitter ---------------------------------------

    def _pics_only(self):
        """Only pictures listed (no PDF or document): dpi and Black & white don't apply."""
        files = list(getattr(self.listbox, "files", [])) if hasattr(self, "listbox") else []
        return bool(files) and all(single_picture_size(f) for f in files)

    def _sizing_on(self):
        """Whether Exact and No bigger than are on offer: not for a drawing or an icon, nor
        for pages that all go into one image."""
        return self.img_fmt.get() not in ("SVG", "ICO") and (
            self.img_layout.get() != "single" or self._pics_only())

    def _img_opts(self):
        """The size choices as they count now: what isn't on offer is off."""
        o = {k: getattr(self, k).get() for k in ("img_size", "img_w", "img_h", "img_max",
                                                 "img_own", "img_unit")}
        if not self._sizing_on():
            o.update(img_max="0", img_size="0" if o["img_size"] == "exact" else o["img_size"])
        return o

    def _side(self):
        v = str(self.img_size.get() or 0)
        return int(v) if v.isdigit() else 0

    def _dpi_used(self):
        """Whether the dpi picker does anything: a PDF or document is listed (or nothing
        yet), and no pixel size is picked."""
        return self._img_opts()["img_size"] == "0" and not self._pics_only()

    def _size_note(self):
        """What to know about the exact size that's typed."""
        o = self._img_opts()
        if o["img_size"] != "exact":
            return ""
        want, pics = exact_size(o), [single_picture_size(f) for f in self.listbox.files]
        if want:
            for w, h in filter(None, pics):
                px = exact_px(w, h, want)
                box = middle_box(w, h, px[0] / px[1])
                if px[0] > (box[2] - box[0]) * 1.05:
                    return "That's bigger than the picture, so it may look soft."
            if want[0] and want[1]:
                if any(p and abs(p[0] / p[1] * want[1] / want[0] - 1) > .004 for p in pics):
                    return "The middle is kept. Use Crop to keep another part."
                if None in pics:
                    return "Pages with another shape lose their edges. Fill in one box to keep all of them."
        return "Leave one empty to keep the picture's shape."

    def _grey(self):
        """Black & white, when it's on offer (not for pictures only, by design)."""
        return self.img_grey.get() and not self._pics_only()

    def _update_dpi_px(self):
        """'→ 2550 × 3300 px' beside the Quality picker, for the selected file
        (or a Letter page when nothing is picked), so dpi isn't just a number."""
        lbl = getattr(self, "dpi_px", None)
        if lbl is None or not lbl.winfo_exists() or self.action.get() != "PDF to images" \
                or not hasattr(self, "listbox"):
            return
        if getattr(self, "_dpi_shown", None) is not None and \
                (self._dpi_used(), self._pics_only()) != self._dpi_shown:  # (Quality
            # or Black & white comes or goes)
            self._dpi_shown = None
            self.after_idle(self._on_action)
            return
        want = exact_size(self._img_opts())
        scan = self.dpi.get() == "scan" and not self._side() and not want
        dpi = 300 if self.dpi.get() == "scan" else max(36, min(DPI_MAX, int(self.dpi.get() or 300)))
        ext = IMG_FORMATS.get(self.img_fmt.get(), IMG_FORMATS["PNG"])[1]
        f = self._preview_file()
        rect, what = fitz.Rect(0, 0, 612, 792), "Letter page"
        scan_dpi = None
        if f and single_picture_size(f):
            w, h = single_picture_size(f)
            n = self._side()
            if ext == ".svg":
                lbl.configure(text="")
            elif want:
                lbl.configure(text="%d × %d → %d × %d px" % (w, h, *exact_px(w, h, want)))
            elif n and max(w, h) > n:
                k = n / max(w, h)
                lbl.configure(text=f"{w} × {h} → {round(w * k)} × {round(h * k)} px")
            else:
                lbl.configure(text=f"Keeps {w} × {h} px")
            return
        if f and f.lower().endswith(".pdf"):
            try:
                key = (f, os.path.getmtime(f))
                if getattr(self, "_dpi_px_key", None) != key:
                    with fitz.open(f) as doc:
                        pg = doc[0]
                        self._dpi_px_info = (fitz.Rect(pg.rect), page_scan_dpi(pg, 0))
                    self._dpi_px_key = key
                rect, scan_dpi = self._dpi_px_info
                what = "Page 1"
            except Exception:
                pass
        elif f:
            what = "Letter page"  # documents are laid out on their own pages first
        if ext == ".svg":  # (it's drawn fresh at any size)
            lbl.configure(text="")
            return
        if want:
            lbl.configure(text="→ %d × %d px" % tuple(exact_px(rect.width, rect.height, want)))
            return
        want = dpi
        if scan:
            if scan_dpi:
                want = scan_dpi
                what = f"Scanned at {scan_dpi} dpi"
            else:
                what = "Not a scan, 300 dpi"
        size = self._side()
        want = size_dpi(rect, want, size)
        used = fit_dpi(rect, want, ext)
        px = "%d × %d px" % page_px(rect, used, size)
        # one short line: the preview panel has the full page details
        if used < want:
            lbl.configure(text=f"→ {px} (fits at {used} dpi)")
        elif scan:
            lbl.configure(text=f"{want} dpi → {px}")
        else:
            lbl.configure(text=f"→ {px}")

    def _pv_office_cache_keys(self):
        return {p for p, _ in self._pv_office}

    def _preview_pdf(self, f, mtime, paper):
        """The PDF this file becomes (Office files only once they've been previewed)."""
        ext = os.path.splitext(f)[1].lower()
        if ext in WORD_EXT | EXCEL_EXT | PPT_EXT:
            data = self._pv_office.get((f, mtime))
            if data is None:
                app = ("Word" if ext in WORD_EXT else
                       "Excel" if ext in EXCEL_EXT else "PowerPoint")
                busy = self._pv_office_busy == f
                raise NeedsOffice(f"Opening it in {app}…" if busy else
                                  f"Preview needs {app}\n"
                                  "It takes a few seconds")
            return fitz.open("pdf", data)
        return file_to_pdf_doc(f, paper, None)

    def _make_preview(self, f, mtime):
        a = self.action.get()
        if a == "PDF to images":
            fmt = self.img_fmt.get() if self.img_fmt.get() in IMG_FORMATS else "PNG"
            label = IMG_FORMATS[fmt][0]
            pic = single_picture(f)
            size, exact = self._side(), exact_size(self._img_opts())
            if pic is not None:
                was, pic = pic.size, finish_picture(pic, size, want=exact)
                if exact and pic.size != was:
                    return PreviewPicture(pic, f"{pic.width} × {pic.height} px {label}")
                return PreviewPicture(pic, f"{pic.width} × {pic.height} px, saved as {label}"
                                      + (" at the same size" if pic.size == was else
                                         f" (made smaller from {was[0]} × {was[1]})"))
            scan = self.dpi.get() == "scan" and not size  # (a pixel size decides)
            dpi = 300 if self.dpi.get() == "scan" else max(36, min(DPI_MAX, int(self.dpi.get() or 300)))
            doc = self._preview_pdf(f, mtime, "Auto")
            ext = IMG_FORMATS[fmt][1]

            def px(page):
                if fmt == "SVG":
                    return "SVG, sharp at any size"
                if exact:
                    return "%d × %d px %s" % (*exact_px(page.rect.width, page.rect.height, exact), label)
                want = page_scan_dpi(page, 300) if scan else dpi
                want = size_dpi(page.rect, want, size)
                d = fit_dpi(page.rect, want, ext)
                note = (f" (lowered from {want} to fit)" if d < want else
                        " (scan's own)" if scan else "")
                w, h = page_px(page.rect, d, size)
                return (f"{w} × {h} px {label}" + ("" if size else f" at {d} dpi") + note)
            if self.img_layout.get() == "single" and doc.page_count > 1:
                if fmt == "TIFF":
                    return PreviewDoc(doc, lambda p: px(p) + ", one page of a "
                                                         "multi-page TIFF")
                n = doc.page_count
                if scan:
                    dpi = max(page_scan_dpi(p, 300) for p in doc)
                dpi = min(size_dpi(p.rect, dpi, size, False) for p in doc)
                w = round(max(p.rect.width for p in doc) * dpi / 72)
                h = round(sum(p.rect.height for p in doc) * dpi / 72)
                more = (f" (showing the first {PreviewStack.MAX_PAGES})"
                        if n > PreviewStack.MAX_PAGES else "")
                return PreviewStack(doc, f"{n} pages stacked into one {label}, about "
                                         f"{w} × {h} px{more}. Very long ones are "
                                         "scaled down so they still open.")
            return PreviewDoc(doc, px)
        if a == UNZIP or self._zipping():
            pic = single_picture(f, crop=False)
            if pic is not None:
                return PreviewPicture(pic, f"{pic.width} × {pic.height} px")
            if f.lower().endswith(".pdf"):
                return PreviewDoc(fitz.open(f), lambda p: describe_page(p.rect))
            ext = os.path.splitext(f)[1].lower()
            if ext not in TO_PDF_EXT:
                raise NeedsOffice("A zip inside the zip\nDouble-click it to open it"
                                  if is_archive(f) and a == UNZIP else
                                  f"No preview for {ext or 'this kind of'} files\n"
                                  "It still exports fine")
            return PreviewDoc(self._preview_pdf(f, mtime, "Auto"),
                              lambda p: describe_page(p.rect))
        if a == "Convert files to PDF":
            doc = self._preview_pdf(f, mtime, self.paper.get())
            return PreviewDoc(doc, lambda p: "PDF page: " + describe_page(p.rect))
        if not f.lower().endswith(".pdf"):
            raise ValueError("this tool only works on PDFs")
        return PreviewDoc(fitz.open(f), lambda p: describe_page(p.rect))

    def _preview_office(self):
        """Make an Office file's PDF in the background, then preview it."""
        f = self._preview_file()
        if not f or self._pv_office_busy or not os.path.exists(f):
            return
        mtime = os.path.getmtime(f)
        ext = os.path.splitext(f)[1].lower()
        self._pv_office_busy = f
        self._pv_key = None
        self._refresh_preview()

        def work():
            tmp = os.path.join(tempfile.gettempdir(),
                               f"fpc_preview_{os.getpid()}_{threading.get_ident()}.pdf")
            data, err = None, None
            try:
                import pythoncom
                pythoncom.CoInitialize()
            except ImportError:
                pythoncom = None
            office = Office()
            try:
                if ext in WORD_EXT:
                    office.word_to_pdf(f, tmp)
                elif ext in EXCEL_EXT:
                    office.excel_to_pdf(f, tmp)
                else:
                    office.ppt_to_pdf(f, tmp)
                with open(tmp, "rb") as fh:
                    data = fh.read()
            except Exception as e:
                err = str(e)
            finally:
                office.quit()
                try:
                    os.remove(tmp)
                except OSError:
                    pass
                if pythoncom:
                    pythoncom.CoUninitialize()
            self.msgs.put(("office_preview", (f, mtime, data, err)))

        threading.Thread(target=work, daemon=True).start()

    # ----- file list -----------------------------------------------------------

    def open_files(self, paths):
        """Files dropped on the window, or given when the app was started."""
        if self.quick_page:
            return self.quick_page.take(paths)
        if self.action.get() == VIEW_ACTION and any(is_archive(p) for p in paths):
            self.action.set(UNZIP)  # a zip: show what's in it
            self._on_action()
        if paths and all(os.path.splitext(p)[1].lower() in MEDIA_EXT for p in paths):
            return self.add_paths(paths)  # (goes to Video & audio)
        pdfs = [p for p in paths if p.lower().endswith(".pdf") and os.path.isfile(p)]
        pdf = pdfs[0] if pdfs else None
        if pdf and self.action.get() == VIEW_ACTION:
            for p in pdfs + [pdf]:  # each in its own tab; then the first one alone
                self.viewer.open(p)
        elif self.action.get() == VIEW_ACTION:
            show_box(self, "The viewer opens PDFs",
                     "To turn other files into a PDF, pick To PDF on the left.")
        else:
            self.add_paths(paths)

    def add_paths(self, paths):
        a = self.action.get()
        def other(p):  # a file that isn't a PDF, or a folder with no PDFs in it
            if os.path.isdir(p):
                return not any(n.lower().endswith(".pdf") for n in files_in(p))
            return os.path.isfile(p) and not is_archive(p) and \
                os.path.splitext(p)[1].lower() != ".pdf"
        if a == "Compress PDF" and not self._zipping() and any(map(other, paths)):
            self.zip_fmt.set("ZIP")  # (a smaller PDF is only for PDFs: a ZIP takes anything)
            self._zip_picked()
            self.say("Switched to ZIP: Smaller PDF only works on PDFs.")
        if self._zipping():
            return self._add_any(paths)
        def media(p):
            return os.path.splitext(p)[1].lower() in MEDIA_EXT
        files = [p for p in paths if os.path.isfile(p)]
        if a != MEDIA_ACTION and files and all(map(media, files)) and \
                all(map(media, self.listbox.get(0, "end"))):
            self.action.set(MEDIA_ACTION)  # videos and sounds: their own tool
            self._on_action()
            a = MEDIA_ACTION
        ok_ext = MEDIA_EXT if a == MEDIA_ACTION else \
            TO_PDF_EXT | {".pdf"} if a in ANY_INPUT else {".pdf"}
        existing = set(self.listbox.get(0, "end"))
        skipped = 0
        empty = True  # (only folders, with nothing in them for this tool)
        for p in paths:
            p = os.path.normpath(p)
            if os.path.isdir(p):
                found, others = [], 0
                for q in files_in(p):
                    if is_archive(q) if a == UNZIP else \
                            os.path.splitext(q)[1].lower() in ok_ext:
                        found.append(q)
                    else:
                        others += not unseen(q)
                empty = empty and not found
                if a == UNZIP:
                    skipped += others
                    for q in found:
                        self._open_archive(q)
                    continue
                new = [q for q in found if q not in existing]
                if len(new) > 2000 and not show_box(
                        self, f"Add {len(new):,} files?",
                        "That's a lot at once. Adding them may take a minute.", "ask",
                        [("Cancel", None, "secondary"), ("Add them all", True, "primary")]):
                    continue
                skipped += others
                existing.update(new)
                self.listbox.files += new
                self.listbox._changed()
                continue
            empty = False
            if is_archive(p) and os.path.isfile(p):
                self._open_archive(p)
                continue
            if os.path.splitext(p)[1].lower() not in ok_ext or (
                    a == UNZIP and p not in self.origins):
                skipped += 1
                continue
            if p not in existing:
                self.listbox.insert("end", p)
                existing.add(p)
        if skipped:
            self.say(f"Skipped {skipped} file(s) that this tool can't use.")
        self._refresh_list_hint()
        if empty and paths:
            self._set_status("Nothing in that folder for this tool")
        elif skipped:  # (the log only shows on trouble now: say it in the chip)
            self._set_status("Videos go in Video & audio" if a != MEDIA_ACTION
                             and any(map(media, paths)) else
                             f"Skipped {skipped} file{'s' if skipped != 1 else ''} "
                             "this tool can't use")

    def move(self, d):
        sel = list(self.listbox.curselection())
        if not sel:
            return
        items = list(self.listbox.get(0, "end"))
        order = sel if d < 0 else list(reversed(sel))
        for i in order:
            j = i + d
            if 0 <= j < len(items) and j not in sel:
                items[i], items[j] = items[j], items[i]
                sel[sel.index(i)] = j
        self.listbox.delete(0, "end")
        for it in items:
            self.listbox.insert("end", it)
        for i in sel:
            self.listbox.selection_set(i)
        self._schedule_preview()

    # ----- recent exports ------------------------------------------------------
    def _recent(self):
        """[(path, when)] newest first, leaving out what's been moved or deleted."""
        return [(r["path"], r.get("at", 0)) for r in self.settings.get("recent", [])
                if isinstance(r, dict) and isinstance(r.get("path"), str)
                and os.path.exists(r["path"])]

    def _remember(self, paths):
        import time
        paths = [os.path.abspath(p) for p in paths if os.path.exists(p)]
        if len(paths) > 3:  # a big batch: its folders are enough
            paths = list(dict.fromkeys(p if os.path.isdir(p) else os.path.dirname(p)
                                       for p in paths))
        if not paths:
            return
        old = [r for r in self.settings.get("recent", []) if isinstance(r, dict)]
        new = [{"path": p, "at": int(time.time())} for p in reversed(paths)]
        gone = {_crop_key(p) for p in paths}
        self.settings["recent"] = (new + [r for r in old if _crop_key(
            str(r.get("path", ""))) not in gone])[:MAX_RECENT]
        save_settings(self.settings)
        self._render_favs()

    # ----- running -------------------------------------------------------------
    def start(self):
        files = list(self.listbox.get(0, "end"))
        if not files:
            show_box(self, "Add some files first",
                     "Drop them in, or click the box to pick them.")
            return
        a = self.action.get()
        if not self._any_file():
            bad = [f for f in files if not f.lower().endswith(".pdf")]
            if bad:
                show_box(self, "This only works on PDF files",
                         "\n".join(os.path.basename(b) for b in bad[:5]), "error")
                return
        if a == MEDIA_ACTION:
            bad = [f for f in files if os.path.splitext(f)[1].lower() not in MEDIA_EXT]
            if bad:
                show_box(self, tr("Video & audio only works on videos and sounds:").rstrip(":"),
                         "\n".join(os.path.basename(b) for b in bad[:5]), "error")
                return
        if a == "Merge PDFs" and len(files) < 2:
            show_box(self, "Add at least two PDFs", "Merging needs two or more.")
            return
        if a == "PDF to images":
            o = self._img_opts()
            if o["img_size"] == "exact" and not exact_size(o) or \
                    o["img_max"] == "own" and image_limit(o) < 1000:
                show_box(self, "Type a size first", "Fill in the empty box under the options.")
                return
        out_dir = self.out_dir.get().strip()
        if out_dir and not os.path.isdir(out_dir):
            show_box(self, "That folder isn't there",
                     "The Save to folder was moved or deleted. Pick another one.", "error")
            return
        if self.converting or self.go.fill is not None:
            return
        self.converting = True
        self.go.start_fill()
        self.open_btn.set_enabled(False)
        self._set_status("Exporting…")
        self.status._fg = "muted"
        self.status.configure(fg=self.T["muted"])
        self.log.configure(state="normal")
        self.log.delete("1.0", "end")
        self.log.configure(state="disabled")
        if self.log_used:  # (a fresh run: hidden again until something goes wrong)
            self.log_used = False
            self.after_idle(self._layout)
        opts = dict(paper=self.paper.get(), combine=self.combine.get(),
                    img_fmt=self.img_fmt.get(), dpi=self.dpi.get(),
                    img_layout=self.img_layout.get(), office_fmt=self.office_fmt.get(),
                    text_fmt=self.text_fmt.get(), media_fmt=self.media_fmt.get(),
                    gif_from=self.gif_from.get(), gif_len=self.gif_len.get(),
                    gif_size=self.gif_size.get(), no_sound=self.no_sound.get(),
                    img_grey=self._grey(), **self._img_opts(),
                    split_mode=self.split_mode.get(), ranges=self.ranges.get(),
                    unzip_own=self.unzip_own.get(),
                    read_scans=self.read_scans.get() if hasattr(self, "read_scans") else False,
                    shrink=self.shrink_images.get(), zip_fmt=self.zip_fmt.get(),
                    name="" if self._name_auto else self.out_name.get())
        self._launch(a, files, out_dir, opts)

    def _launch(self, a, files, out_dir, opts):
        self.made, self.last_fail, self.over = [], "", []
        self.worker = threading.Thread(target=self._run, args=(a, files, out_dir, opts),
                                       daemon=True)
        self.worker.start()
        self._pv_key = None
        self._refresh_preview()  # shows "paused while converting"

    def _out(self, out_dir, src, name):
        folder = out_dir or self.home_of(src)
        self.last_folder = folder
        dst = unique_path(os.path.join(folder, name))
        self.made.append(dst)
        return dst

    def _run(self, action, files, out_dir, o):
        try:
            import pythoncom
            pythoncom.CoInitialize()
        except ImportError:
            pythoncom = None
        office = Office()
        ok = fail = 0
        custom = clean_name(o.get("name", ""))
        zips_open = {}

        def named(f, i, default):
            """The output's base name: the typed name (numbered when there are
            several files), or the usual default."""
            if not custom:
                return default
            return custom if len(files) == 1 else f"{custom} {i + 1}"

        try:
            total = len(files)

            def step(i):
                self.msgs.put(("progress", 100 * (i + 1) / total))

            def scan_read(i, f, tmp):
                """The PDF itself, or a copy with its scanned pages read and typed out."""
                if not o.get("read_scans"):  # (off unless asked for: by design)
                    return f
                try:
                    got, n, miss = typed_copy(f, tmp, lambda k: self.msgs.put(
                        ("progress", 100 * (i + 0.9 * k) / total)))
                except Exception as e:  # (the rest of the file still counts)
                    self.say(f"Note    Couldn't read the scanned pages: {error_words(e)}")
                    return f
                if n:
                    self.say(f"Read    {n} scanned page{'s' if n != 1 else ''} in "
                             f"{os.path.basename(f)}")
                return got

            if action != UNZIP:
                for f in files:  # the tools need them out of their zips
                    try:
                        self._fetch(f, zips_open)
                    except Exception as e:
                        self.say(f"Couldn't take {os.path.basename(f)} out of its zip: {error_words(e)}")

            if action == "Convert files to PDF":
                combined = fitz.open() if (o["combine"] and total > 1) else None
                ahead = Ahead(files, photo_jpeg)
                for i, f in enumerate(files):
                    try:
                        doc = file_to_pdf_doc(f, o["paper"], office, ahead[i])
                        if combined is not None:
                            combined.insert_pdf(doc)
                            self.say(f"Added   {os.path.basename(f)}  ({doc.page_count} pages)")
                        else:
                            dst = self._out(out_dir, f, named(f, i, stem(f)) + ".pdf")
                            save_pdf(doc, dst)
                            self.say(f"Saved   {dst}")
                        doc.close()
                        ok += 1
                    except Exception as e:
                        fail += 1
                        self.say(f"FAILED  {os.path.basename(f)}: {error_words(e)}")
                    step(i)
                ahead.close()
                if combined is not None and combined.page_count:
                    dst = self._out(out_dir, files[0], (custom or "Combined") + ".pdf")
                    save_pdf(combined, dst)
                    self.say(f"Saved   {dst}  ({combined.page_count} pages)")

            elif action == UNZIP:
                import shutil
                homes = {}  # {zip: the folder its files go in}
                own = o.get("unzip_own", True)  # (or loose, in Save to)
                zips = list(dict.fromkeys(self.origins[f][0] for f in files
                                          if f in self.origins))
                inside = {z: [self.origins[f][1] for f in files if f in self.origins
                              and self.origins[f][0] == z] for z in zips}
                for i, f in enumerate(files):
                    try:
                        if f not in self.origins:
                            raise ValueError("it isn't from a zip")
                        z, rel = self.origins[f]
                        if z not in homes:
                            base = archive_stem(z)
                            if custom:
                                base = custom if len(zips) == 1 else \
                                    f"{custom} {zips.index(z) + 1}"
                            # (a zip inside a zip goes where the outer one is)
                            at, seen = z, 0
                            while at in self.origins and seen < 20:
                                at, seen = self.origins[at][0], seen + 1
                            homes[z] = out_dir or os.path.dirname(at)
                            if own:
                                homes[z] = unique_path(os.path.join(homes[z], base))
                            self.made.append(homes[z])
                            self.say(f"Saving to {homes[z]}")
                        # Photos.zip with everything in a Photos folder: one's enough
                        top = archive_stem(z).lower() + os.sep
                        if own and all(r.lower().startswith(top) for r in inside[z]):
                            rel = rel[len(top):]
                        dst = unique_path(os.path.join(homes[z], rel))
                        os.makedirs(os.path.dirname(dst), exist_ok=True)
                        if f in self.lazy and not os.path.exists(f):
                            self._extract(f, dst, zips_open)  # straight to its place
                        else:
                            shutil.copy2(f, dst)
                            copy_zone(z, dst)
                        self.last_folder = homes[z]
                        ok += 1
                    except Exception as e:
                        fail += 1
                        self.say(f"FAILED  {os.path.basename(f)}: {error_words(e)}")
                    step(i)

            elif action == "PDF to Word (.docx)":
                for i, f in enumerate(files):
                    try:
                        kind = o.get("office_fmt")
                        kind = kind if kind in OFFICE_KINDS else "DOCX"
                        dst = self._out(out_dir, f, named(f, i, stem(f))
                                        + OFFICE_KINDS[kind][1])
                        with tempfile.TemporaryDirectory(prefix="dropconvert-scan-") as tmp:
                            {"DOCX": pdf_to_docx, "XLSX": pdf_to_excel,
                             "PPTX": pdf_to_pptx}[kind](scan_read(i, f, tmp), dst)
                        self.say(f"Saved   {dst}")
                        ok += 1
                    except Exception as e:
                        fail += 1
                        self.say(f"FAILED  {os.path.basename(f)}: {error_words(e)}")
                    step(i)

            elif action == "PDF to images":
                # any file: PDFs, pictures, Word/Excel/PowerPoint, text, web pages
                side = str(o.get("img_size") or 0)
                size, want_px, most = int(side) if side.isdigit() else 0, exact_size(o), image_limit(o)
                match_scan = o["dpi"] == "scan" and not size and not want_px
                dpi = 300 if match_scan else max(36, min(DPI_MAX, int(o["dpi"] or 300)))
                fmt = o["img_fmt"] if o["img_fmt"] in IMG_FORMATS else "PNG"
                ext = IMG_FORMATS[fmt][1]
                grey = bool(o.get("img_grey"))
                lowered = []

                def finish(im):
                    return finish_picture(im, size, grey, want_px)

                def page_dpi(page):
                    want = page_scan_dpi(page, 300) if match_scan else dpi
                    want = size_dpi(page.rect, want, size)
                    if want_px:  # (drawn just big enough for it)
                        w, h = exact_px(page.rect.width, page.rect.height, want_px)
                        want = max(12, int(72 * max(w / page.rect.width, h / page.rect.height)) + 1)
                    got = fit_dpi(page.rect, want, ext)
                    if got < want:
                        lowered.append((page.number + 1, want, got))
                    return got

                def note_lowered(name):
                    if lowered:
                        pg, want, got = lowered[0]
                        more = f" (and {len(lowered) - 1} more pages)" if len(lowered) > 1 else ""
                        self.say(f"Note    {name} page {pg}: {want} dpi is too big for "
                                 f"{fmt} or this PC's memory, used {got} dpi{more}")
                    del lowered[:]
                savers, pics, ahead = Savers(), [], Ahead(files, single_picture)
                for i, f in enumerate(files):
                    try:
                        if fmt == "SVG":
                            doc = fitz.open(f) if f.lower().endswith(".pdf") else \
                                file_to_pdf_doc(f, "Auto", office)
                            n, dst = doc.page_count, None
                            if n > 1:
                                sub = unique_path(os.path.join(out_dir or self.home_of(f), named(
                                    f, i, stem(f) + " - images")))
                                os.makedirs(sub)
                                self.last_folder = sub
                                self.made.append(sub)
                            for page in doc:
                                dst = os.path.join(sub, f"page {str(page.number + 1).zfill(len(str(n)))}.svg") if n > 1 else \
                                    self._out(out_dir, f, named(f, i, stem(f)) + ".svg")
                                with open(dst, "w", encoding="utf-8") as fh:
                                    fh.write(page.get_svg_image())
                            doc.close()
                            self.say(f"Saved   {dst if n == 1 else f'{n} images to {sub}'}")
                            ok += 1
                            step(i)
                            continue
                        pic = ahead[i]
                        if pic is not None:  # picture -> picture, keeps its own size
                            dst = self._out(out_dir, f, named(f, i, stem(f)) + ext)
                            open(dst, "wb").close()  # (the name is taken: the next can't have it)
                            pics.append((f, dst, savers.put(finish(pic), dst, most, bool(want_px))))
                            continue
                        if f.lower().endswith(".pdf"):
                            doc = fitz.open(f)
                        else:
                            doc = file_to_pdf_doc(f, "Auto", office)
                        n = doc.page_count
                        if n == 1:
                            dst = self._out(out_dir, f, named(f, i, stem(f)) + ext)
                            if save_under(finish(render_page(doc[0], page_dpi(doc[0]))), dst, most,
                                          bool(want_px)):
                                self.over.append(os.path.basename(dst))
                            self.say(f"Saved   {dst}")
                        elif o.get("img_layout") == "single" and fmt == "TIFF":
                            # one multi-page .tif, like a scanner or fax makes; written a
                            # page at a time so big scans never all sit in memory at once
                            from PIL import TiffImagePlugin
                            dst = self._out(out_dir, f, named(f, i, stem(f) + " - all pages") + ext)
                            with TiffImagePlugin.AppendingTiffWriter(dst, True) as tf:
                                for p in doc:
                                    im = finish(render_page(p, page_dpi(p)))
                                    im.save(tf, "TIFF", compression="tiff_lzw",
                                            dpi=(im.width * 72.0 / p.rect.width,) * 2)
                                    im.close()
                                    tf.newFrame()
                            self.say(f"Saved   {dst}  ({n} pages in one multi-page TIFF)")
                        elif o.get("img_layout") == "single":
                            dst = self._out(out_dir, f, named(f, i, stem(f) + " - all pages") + ext)
                            want = max(page_scan_dpi(p, 300) for p in doc) if match_scan \
                                else dpi
                            want = min(size_dpi(p.rect, want, size, False) for p in doc)
                            used = pages_to_single_image(doc, want, dst, grey)
                            self.say(f"Saved   {dst}  ({n} pages)")
                            if used < want:
                                self.say(f"Note    Too big for one image at {want} dpi, "
                                         f"used {used} dpi instead")
                        else:
                            folder = out_dir or self.home_of(f)
                            sub = unique_path(os.path.join(folder, named(f, i, stem(f) + " - images")))
                            os.makedirs(sub)
                            self.last_folder = sub
                            self.made.append(sub)
                            width, jobs = len(str(n)), []

                            def one_done(_, i=i, n=n, k=[0]):
                                k[0] += 1
                                self.msgs.put(("progress", 100 * (i + k[0] / n) / total))
                            for page in doc:
                                name = f"page {str(page.number + 1).zfill(width)}{ext}"
                                im = finish(render_page(page, page_dpi(page)))
                                jobs.append(savers.put(im, os.path.join(sub, name), most, bool(want_px)))
                                jobs[-1].add_done_callback(one_done)
                            for k, job in enumerate(jobs):
                                if job.result():
                                    self.over.append(f"{os.path.basename(sub)}, page {k + 1}")
                            self.say(f"Saved   {n} images to {sub}")
                        note_lowered(os.path.basename(f))
                        doc.close()
                        ok += 1
                    except Exception as e:
                        fail += 1
                        self.say(f"FAILED  {os.path.basename(f)}: {error_words(e)}")
                    step(i)
                for k, (f, dst, job) in enumerate(pics):
                    try:
                        if job.result():
                            self.over.append(os.path.basename(dst))
                        self.say(f"Saved   {dst}")
                        ok += 1
                    except Exception as e:
                        fail += 1
                        _unlink(dst)
                        self.made.remove(dst)
                        self.say(f"FAILED  {os.path.basename(f)}: {error_words(e)}")
                    step(total - len(pics) + k)
                savers.close()
                ahead.close()

            elif action == "PDF to text":
                for i, f in enumerate(files):
                    try:
                        kind = o.get("text_fmt")
                        if kind in ("HTML", "EPUB"):
                            dst = self._out(out_dir, f, named(f, i, stem(f))
                                            + TEXT_KINDS[kind][1])
                            with tempfile.TemporaryDirectory(prefix="dropconvert-scan-") as tmp:
                                (pdf_to_web if kind == "HTML" else pdf_to_book)(
                                    scan_read(i, f, tmp), dst)
                            self.say(f"Saved   {dst}")
                            ok += 1
                            step(i)
                            continue
                        with tempfile.TemporaryDirectory(prefix="dropconvert-scan-") as tmp:
                            doc = fitz.open(scan_read(i, f, tmp))
                            parts = [page.get_text() for page in doc]
                            blank = not "".join(parts).strip() and not o.get("read_scans") \
                                and any(needs_reading(p) for p in doc)
                            doc.close()
                        if blank:  # (better than an empty file)
                            raise ValueError("it's a scan, so there's no text to take out. "
                                             "Turn on Read scanned pages to read it")
                        dst = self._out(out_dir, f, named(f, i, stem(f)) + ".txt")
                        with open(dst, "w", encoding="utf-8") as fh:
                            fh.write("\n\f".join(parts))
                        if not "".join(parts).strip():
                            self.say(f"Note    {os.path.basename(f)} has no text layer "
                                     "(probably a scan)")
                        self.say(f"Saved   {dst}")
                        ok += 1
                    except Exception as e:
                        fail += 1
                        self.say(f"FAILED  {os.path.basename(f)}: {error_words(e)}")
                    step(i)

            elif action == MEDIA_ACTION:
                for i, f in enumerate(files):
                    try:
                        k = o.get("media_fmt") or "MP4"
                        _, ending, kind = MEDIA_KINDS[k]
                        if k in VIDEO_KINDS and os.path.splitext(f)[1].lower() in AUDIO_EXT:
                            fail += 1
                            self.say(f"FAILED  {os.path.basename(f)}: "
                                     + tr("A sound can't become a video."))
                            step(i)
                            continue
                        dst = self._out(out_dir, f, named(f, i, stem(f)) + ending)
                        if k == "GIF":
                            video_gif(f, dst, o.get("gif_from") or "0:00", o.get("gif_len") or "5",
                                      o.get("gif_size") or "480")
                        else:
                            convert_media(f, dst, kind, o.get("no_sound"))
                        self.say(f"Saved   {dst}")
                        ok += 1
                    except Exception as e:
                        if self.made and not os.path.exists(self.made[-1]):
                            self.made.pop()
                        fail += 1
                        self.say(f"FAILED  {os.path.basename(f)}: {error_words(e)}")
                    step(i)

            elif action == "Merge PDFs":
                merged = fitz.open()
                for i, f in enumerate(files):
                    try:
                        with fitz.open(f) as doc:
                            merged.insert_pdf(doc)
                        self.say(f"Added   {os.path.basename(f)}")
                        ok += 1
                    except Exception as e:
                        fail += 1
                        self.say(f"FAILED  {os.path.basename(f)}: {error_words(e)}")
                    step(i)
                if merged.page_count:
                    dst = self._out(out_dir, files[0], (custom or "Merged") + ".pdf")
                    save_pdf(merged, dst)
                    self.say(f"Saved   {dst}  ({merged.page_count} pages)")

            elif action == "Split PDF":
                for i, f in enumerate(files):
                    try:
                        doc = fitz.open(f)
                        n = doc.page_count
                        if o["split_mode"] == "every":
                            ranges = [(p, p) for p in range(n)]
                        else:
                            ranges = parse_ranges(o["ranges"], n)
                        for a, b in ranges:
                            part = fitz.open()
                            part.insert_pdf(doc, from_page=a, to_page=b)
                            label = f"page {a + 1}" if a == b else f"pages {a + 1}-{b + 1}"
                            dst = self._out(out_dir, f, f"{named(f, i, stem(f))} - {label}.pdf")
                            save_pdf(part, dst)
                            part.close()
                        self.say(f"Split   {os.path.basename(f)} into {len(ranges)} files")
                        doc.close()
                        ok += 1
                    except Exception as e:
                        fail += 1
                        self.say(f"FAILED  {os.path.basename(f)}: {error_words(e)}")
                    step(i)

            elif action == "Compress PDF" and o.get("zip_fmt", "PDF") != "PDF":
                kind, good = o["zip_fmt"], []
                for f in files:
                    try:
                        with open(f, "rb") as fh:
                            fh.read(1)
                        good.append(f)
                    except OSError as e:
                        fail += 1
                        self.say(f"FAILED  {os.path.basename(f)}: {error_words(e)}")
                if good:
                    home = out_dir or self.zip_base.get(good[0]) or self.home_of(good[0])
                    dst = self._out(home, good[0], (custom or self._zip_name(files))
                                    + ZIP_KINDS[kind][1])
                    before = sum(map(os.path.getsize, good))
                    try:
                        pack(kind, self._zip_names(good), dst, step)
                        ok += len(good)
                        self.say(f"Saved   {dst}  {human_size(before)} -> "
                                 f"{human_size(os.path.getsize(dst))}")
                    except Exception as e:
                        self.made.clear()
                        fail += len(good)
                        self.say(f"FAILED  {os.path.basename(dst)}: {error_words(e)}")

            elif action == "Compress PDF":
                for i, f in enumerate(files):
                    try:
                        before = os.path.getsize(f)
                        doc = fitz.open(f)
                        if o["shrink"]:
                            shrink_images(doc)
                        dst = self._out(out_dir, f, named(f, i, stem(f) + " (compressed)") + ".pdf")
                        doc.save(dst, garbage=4, deflate=True, deflate_images=True,
                                 deflate_fonts=True, clean=True)
                        doc.close()
                        after = os.path.getsize(dst)
                        pct = 100 * (1 - after / before) if before else 0
                        self.say(f"Saved   {dst}  {human_size(before)} -> "
                                 f"{human_size(after)}  ({pct:.0f}% smaller)")
                        ok += 1
                    except Exception as e:
                        fail += 1
                        self.say(f"FAILED  {os.path.basename(f)}: {error_words(e)}")
                    step(i)

            summary = f"Done. {ok} succeeded" + (f", {fail} failed." if fail else ".")
            self.say(summary)
            self.msgs.put(("done", (summary, bool(fail))))
        except Exception:
            self.say(traceback.format_exc())
            self.msgs.put(("done", ("Something went wrong - see the log.", True)))
        finally:
            office.quit()
            for z in zips_open.values():
                z.close()
            if pythoncom:
                pythoncom.CoUninitialize()


# ----- installing and removing --------------------------------------------------

UNINSTALL_KEY = r"Software\Microsoft\Windows\CurrentVersion\Uninstall\dropconvert"
CLASSES_KEY = r"Software\Classes"
PDF_PROGID, FILE_PROGID = "dropconvert.pdf", "dropconvert.file"


def saved_words(made, chosen=True):
    """"Saved to Downloads", "Saved next to the originals": where an export went, short
    enough for the chip beside Export (the names are in the log)."""
    made = [m for m in made if m]
    if not chosen:
        return tr("Saved next to the originals" if len(made) != 1
                  else "Saved next to the original")
    homes = {os.path.normcase(os.path.dirname(os.path.abspath(m))) for m in made}
    if not made or len(homes) > 1:
        return tr("Saved")
    return tr("Saved to") + " " + nice_path(os.path.dirname(made[0]), most=2)


def nice_path(path, most=3):
    """A folder as people say it: "AppData › Local › Programs › dropconvert"."""
    path = os.path.abspath(path)
    home = os.path.expanduser("~")
    if path.lower().startswith(home.lower() + os.sep):
        path = path[len(home) + 1:]
    parts = [x.rstrip(":") + (" drive" if x.endswith(":") else "")
             for x in path.split(os.sep) if x]
    if len(parts) > most + 1:
        parts = parts[:1] + ["…"] + parts[-(most - 1):]
    return " › ".join(parts)


def error_words(e):
    """An error in plain words: no codes, and no C:\\\\Users\\\\… paths."""
    if isinstance(e, OSError) and (e.errno or getattr(e, "winerror", None)):
        n, w = e.errno, getattr(e, "winerror", None)
        if w in (32, 33):
            return "a file there is open in another program"
        if n == 13 or w == 5:
            return "Windows won't allow changes there, or a file is in use"
        if n == 28 or w == 112:
            return "the drive is full"
        if n == 2 or w in (2, 3):
            return "the file or folder is gone"
        return (e.strerror or "something went wrong").rstrip(".")
    name = type(e).__name__
    if name == "EmptyFileError":  # (MuPDF's: they'd show the file's whole path)
        return "the file is empty"
    if name == "FileDataError" or str(e).startswith(("Failed to open file", "code=")):
        return "it may be damaged"
    if name == "UnidentifiedImageError":  # (Pillow's, the same)
        return "it may be damaged, or it isn't really a picture"
    info = getattr(e, "excepinfo", None)  # (from Word, Windows' shortcuts and so on)
    if isinstance(info, tuple) and len(info) > 2 and info[2]:
        e = info[2]
        if "error trying to open the file" in e or "file is corrupt" in e.lower():
            return "it may be damaged"  # (Word's own words are a page long)
    return str(e).strip().replace("\\\\", "\\") or "something went wrong"


def install_dir():
    """Just for this person, so Windows never asks for an administrator."""
    base = os.environ.get("LOCALAPPDATA") or os.path.expanduser(r"~\AppData\Local")
    return os.path.join(base, "Programs", "dropconvert")


def shortcut_path(where):
    """The shortcut's place: where = "Programs" (the Start menu) or "Desktop"."""
    import win32com.client
    folder = win32com.client.Dispatch("WScript.Shell").SpecialFolders(where)
    return os.path.join(folder, "dropconvert.lnk")


def make_shortcut(where, exe):
    import win32com.client
    link = win32com.client.Dispatch("WScript.Shell").CreateShortcut(shortcut_path(where))
    link.TargetPath, link.WorkingDirectory = exe, os.path.dirname(exe)
    link.IconLocation, link.Description = exe + ",0", "Convert, view and sign PDFs"
    link.Save()


def _reg_set(key, **values):
    """Write text and numbers under HKEY_CURRENT_USER; `_` is the key's default."""
    import winreg
    with winreg.CreateKey(winreg.HKEY_CURRENT_USER, key) as k:
        for name, v in values.items():
            winreg.SetValueEx(k, "" if name == "_" else name, 0,
                              winreg.REG_DWORD if isinstance(v, int) else winreg.REG_SZ, v)


def _reg_drop(key):
    """Remove a key and what's in it."""
    import winreg
    try:
        with winreg.OpenKey(winreg.HKEY_CURRENT_USER, key) as k:
            subs = [winreg.EnumKey(k, i) for i in range(winreg.QueryInfoKey(k)[0])]
        for s in subs:
            _reg_drop(key + "\\" + s)
        winreg.DeleteKey(winreg.HKEY_CURRENT_USER, key)
    except OSError:
        pass


def _open_with(on, exe=""):
    """Put the app in (or take it out of) Windows' "Open with" list, for the
    common kinds of file (OPEN_EXT). Only the list: what opens a file by itself stays as it was."""
    import winreg
    app = CLASSES_KEY + r"\Applications\dropconvert.exe"  # (made by Windows if it was browsed for)
    progs = ((PDF_PROGID, "PDF document", ""), (FILE_PROGID, "File", "--convert "))
    _reg_drop(app)
    if on:
        for prog, kind, how in progs:  # a PDF opens in the viewer, the rest in their tool
            prog = CLASSES_KEY + "\\" + prog
            _reg_set(prog, _=kind)
            _reg_set(prog + r"\DefaultIcon", _=exe + ",0")
            _reg_set(prog + r"\Application", ApplicationName=BRAND, ApplicationIcon=exe + ",0")
            _reg_set(prog + r"\shell\open\command", _=f'"{exe}" {how}"%1"')
        _reg_set(app, FriendlyAppName=BRAND)
        _reg_set(app + r"\shell\open\command", _=f'"{exe}" "%1"')
    else:
        for prog, _, _ in progs:
            _reg_drop(CLASSES_KEY + "\\" + prog)
    for ext in OPEN_EXT:
        prog, key = PDF_PROGID if ext == ".pdf" else FILE_PROGID, CLASSES_KEY + rf"\{ext}\OpenWithProgids"
        if on:
            _reg_set(key, **{prog: ""})
            continue
        try:
            with winreg.OpenKey(winreg.HKEY_CURRENT_USER, key, 0, winreg.KEY_SET_VALUE) as k:
                winreg.DeleteValue(k, prog)
        except OSError:
            pass
    ctypes.windll.shell32.SHChangeNotify(0x08000000, 0, None, None)


# the files that get "Convert with DropConvert" when right-clicked: only the ones people
# really convert (by design); the app itself opens many more
MENU_EXT = sorted({
    ".pdf", ".doc", ".docx", ".rtf", ".odt", ".xls", ".xlsx", ".csv", ".ppt", ".pptx",
    ".txt", ".html", ".htm", ".epub",
    ".png", ".jpg", ".jpeg", ".jfif", ".webp", ".heic", ".heif", ".avif", ".bmp", ".gif",
    ".tif", ".tiff", ".svg",
    ".zip", ".rar", ".7z", ".tar", ".gz", ".tgz",
    ".mp4", ".mov", ".mkv", ".avi", ".wmv", ".webm", ".m4v",
    ".mp3", ".m4a", ".wav", ".flac", ".wma", ".aac", ".ogg"})
# the few that get it in "Open with" too (by design: no zips, sounds, videos or plain text)
OPEN_EXT = [".pdf", ".doc", ".docx", ".xls", ".xlsx", ".ppt", ".pptx",
            ".jpg", ".jpeg", ".png", ".webp", ".heic"]
MENU_WAS = {".md", ".docm", ".dot", ".dotx", ".wpd", ".wps", ".xlsb", ".xlsm", ".xltx", ".ods",
            ".pps", ".ppsx", ".potx", ".pptm", ".odp", ".ico", ".tga", ".jp2", ".psd"}


def _menu_key(ext):
    return CLASSES_KEY + rf"\SystemFileAssociations\{ext}\shell\dropconvert"


def right_click_on():
    import winreg
    try:
        winreg.CloseKey(winreg.OpenKey(winreg.HKEY_CURRENT_USER, _menu_key(".pdf")))
        return True
    except OSError:
        return False


def set_right_click(on, exe=""):
    """Add (or remove) "Convert with DropConvert" in Explorer's right-click menu, with the
    file types to pick from beside it."""
    for ext in MENU_WAS:  # (kinds an earlier version put it on)
        _reg_drop(_menu_key(ext))
    for ext in MENU_EXT:
        key = _menu_key(ext)
        _reg_drop(key)
        _reg_drop(key + "-extract")
        _reg_drop(key + "-extract-to")
        if on and ext in ARCHIVE_EXT:  # nothing to choose: it opens in Unzip
            _reg_set(key, _="Open with DropConvert", Icon=exe + ",0")
            _reg_set(key + r"\command", _=f'"{exe}" --convert "%1"')
            _reg_set(key + "-extract", _=tr("Extract here"), Icon=exe + ",0")
            _reg_set(key + r"-extract\command", _=f'"{exe}" --extract "%1"')
            _reg_set(key + "-extract-to", _=tr("Extract to…"), Icon=exe + ",0")
            _reg_set(key + r"-extract-to\command", _=f'"{exe}" --extract-to "%1"')
        elif on:
            _reg_set(key, MUIVerb=tr("Convert with DropConvert"), Icon=exe + ",0", SubCommands="",
                     Version=MENU_VERSION)
            types = QuickPage.targets("x" + ext)
            for n, (name, to, _, _) in enumerate(types):
                k = key + rf"\shell\{n + 1:02}"
                _reg_set(k, MUIVerb=tr(name))
                _reg_set(k + r"\command", _=f'"{exe}" --to {to} "%1"')
            k = key + rf"\shell\{len(types) + 1:02}"
            _reg_set(k, MUIVerb="More options…", CommandFlags=0x20)  # 0x20: line above it
            _reg_set(k + r"\command", _=f'"{exe}" --convert "%1"')
    ctypes.windll.shell32.SHChangeNotify(0x08000000, 0, None, None)


MENU_VERSION = 7  # (goes up when its choices change)


def renew_right_click(exe):
    """Bring a right-click menu that's on up to date with this version of the app."""
    import winreg
    try:
        with winreg.OpenKey(winreg.HKEY_CURRENT_USER, _menu_key(".pdf")) as k:
            try:
                had = winreg.QueryValueEx(k, "Version")[0]
            except OSError:
                had = 0
        if had != MENU_VERSION:
            try:  # (the copy it opens now stays the one it opens)
                now = winreg.QueryValue(winreg.HKEY_CURRENT_USER,
                                        _menu_key(".pdf") + r"\shell\01\command").split('"')[1]
                exe = now if os.path.isfile(now) else exe
            except (OSError, IndexError):
                pass
            set_right_click(True, exe)
            if had < 7:  # (from then on the installer adds it to "Open with" too)
                _open_with(True, exe)
    except OSError:
        pass  # it's switched off


def _hand_over_dir():
    return os.path.join(tempfile.gettempdir(), "dropconvert-open")


def hand_over(files, to=""):
    """Give files to the dropconvert that's already open (Windows starts one per file)."""
    import json
    import time
    folder = _hand_over_dir()
    os.makedirs(folder, exist_ok=True)
    p = os.path.join(folder, f"{time.time_ns()}-{os.getpid()}.json")
    with open(p + ".part", "w", encoding="utf-8") as f:
        json.dump([[x, to] for x in files] or [["", "show"]], f)  # none: just come forward
    os.replace(p + ".part", p)
    try:  # let that window come to the front
        ctypes.windll.user32.AllowSetForegroundWindow(-1)
    except Exception:
        pass


def handed_over():
    """What hand_over left, oldest first: [(file, what to make it)]. Forgets ones over a minute old."""
    import json
    import time
    out, folder = [], _hand_over_dir()
    try:
        names = sorted(n for n in os.listdir(folder) if n.endswith(".json"))
    except OSError:
        return out
    for n in names:
        p = os.path.join(folder, n)
        try:
            fresh = time.time() - os.path.getmtime(p) < 60
            with open(p, encoding="utf-8") as f:
                files = json.load(f)
            os.remove(p)
            if fresh:
                out += [(str(x), str(to)) for x, to in files]
        except (OSError, ValueError, TypeError):
            pass
    return out


def _put_folder(pack, folder, progress, patience=0):
    """The app's files, unpacked by this setup into its temp folder `pack`, put in place. All
    of it is copied first and swapped in at the end, so what's there keeps working if the
    copying is stopped or the app is open (then the swap is tried again for `patience`
    seconds, without copying anything twice). Returns how many bytes."""
    import shutil
    import time
    files = [os.path.join(d, n) for d, _, names in os.walk(pack) for n in names]
    files = [f for f in files if os.path.dirname(f) != pack or
             os.path.basename(f).lower() not in ("app.bin", "app.bin.manifest")]
    total = max(1, sum(os.path.getsize(f) for f in files))
    new, now, old = [os.path.join(folder, n) for n in ("_new", "_internal", "_old")]
    exe, done = os.path.join(folder, "dropconvert.exe"), 0
    for d in (new, old):
        shutil.rmtree(d, ignore_errors=True)
    _unlink(exe + ".old")
    try:
        for f in files:
            dst = os.path.join(new, os.path.relpath(f, pack))
            os.makedirs(os.path.dirname(dst), exist_ok=True)
            shutil.copyfile(f, dst)
            done += os.path.getsize(f)
            progress(0.9 * done / total)
        shutil.copyfile(os.path.join(pack, "app.bin"), exe + ".part")
        end = time.time() + patience
        while True:
            try:
                if os.path.isfile(exe):
                    with open(exe, "r+b"):  # refused while the app is open: then nothing is moved
                        pass
                if os.path.isdir(now):
                    os.rename(now, old)
                try:
                    if os.path.isfile(exe):
                        os.replace(exe, exe + ".old")
                    os.replace(exe + ".part", exe)
                    os.rename(new, now)
                except OSError:  # both back as they were: never a new exe with the old files
                    if os.path.isfile(exe + ".old"):
                        if not os.path.isfile(exe + ".part") and os.path.isfile(exe):
                            os.replace(exe, exe + ".part")
                        os.replace(exe + ".old", exe)
                    if os.path.isdir(old) and not os.path.isdir(now):
                        os.rename(old, now)
                    raise
                break
            except OSError:
                if time.time() >= end:
                    raise
                time.sleep(.25)
    except OSError:
        _unlink(exe + ".part")
        shutil.rmtree(new, ignore_errors=True)
        raise
    shutil.rmtree(old, ignore_errors=True)
    _unlink(exe + ".old")
    return total


def apply_update():
    """The setup started by the app itself: wait for it to close, renew it, open it again."""
    exe = os.path.join(folder := install_dir(), "dropconvert.exe")
    try:
        size = _put_folder(sys._MEIPASS, folder, lambda f: None, patience=120)
    except OSError:  # (no room, or a file held on to: the version that was there opens again)
        os.environ["PYINSTALLER_RESET_ENVIRONMENT"] = "1"
        return os.startfile(exe)
    try:  # (only if it was installed the usual way)
        import winreg
        winreg.CloseKey(winreg.OpenKey(winreg.HKEY_CURRENT_USER, UNINSTALL_KEY))
        _reg_set(UNINSTALL_KEY, DisplayVersion=APP_VERSION, EstimatedSize=size // 1024)
    except OSError:
        pass
    os.environ["PYINSTALLER_RESET_ENVIRONMENT"] = "1"
    os.startfile(exe)


def installed_version():
    """The version that's installed here, like "0.1.1", or "" if there's none (or not all of it)."""
    exe = os.path.join(install_dir(), "dropconvert.exe")
    whole = os.path.isfile(os.path.join(getattr(sys, "_MEIPASS", ""), "app.bin"))
    if whole and not os.path.isdir(os.path.join(install_dir(), "_internal")):
        return ""
    dll, no = ctypes.windll.version, ctypes.c_uint32()
    size = dll.GetFileVersionInfoSizeW(exe, ctypes.byref(no))
    data = ctypes.create_string_buffer(size or 1)
    at, n = ctypes.c_void_p(), ctypes.c_uint32()
    if not size or not dll.GetFileVersionInfoW(exe, 0, size, data) or \
            not dll.VerQueryValueW(data, "\\", ctypes.byref(at), ctypes.byref(n)):
        return ""
    high, low = (ctypes.c_uint32 * 4).from_address(at.value)[2:4]
    return f"{high >> 16}.{high & 0xFFFF}.{low >> 16}"


def same_build():
    """Whether what's installed is exactly what this setup carries, not another build of the same version."""
    pack = getattr(sys, "_MEIPASS", "")
    if not os.path.isfile(os.path.join(pack, "app.bin")):
        return True
    pairs = [("app.bin", os.path.join(install_dir(), "dropconvert.exe"))]
    for d, _, names in os.walk(os.path.join(pack, "ui")):
        pairs += [(os.path.relpath(os.path.join(d, n), pack), None) for n in names]
    pairs += [("languages.txt", None)] if os.path.isfile(os.path.join(pack, "languages.txt")) else []
    import filecmp
    try:
        return all(filecmp.cmp(os.path.join(pack, a), b or os.path.join(install_dir(), "_internal", a),
                               shallow=False) for a, b in pairs)
    except OSError:
        return False


def install_app(start_menu=True, desktop=True, open_with=True, menu=True, progress=lambda f: None):
    """Put the app in place and tell Windows about it. Returns its exe."""
    src, folder = sys.executable, install_dir()
    exe = os.path.join(folder, "dropconvert.exe")
    os.makedirs(folder, exist_ok=True)
    total, done = max(1, os.path.getsize(src)), 0
    pack = getattr(sys, "_MEIPASS", "")
    whole = os.path.isfile(os.path.join(pack, "app.bin"))  # (else: a one-file copy of itself)
    if whole:
        total = _put_folder(pack, folder, progress)
    else:
        try:
            with open(src, "rb") as a, open(exe + ".part", "wb") as b:
                while True:
                    chunk = a.read(1 << 20)
                    if not chunk:
                        break
                    b.write(chunk)
                    done += len(chunk)
                    progress(0.9 * done / total)
            os.replace(exe + ".part", exe)  # refused while the app is open
        except OSError:
            _unlink(exe + ".part")
            raise
    for where, on in (("Programs", start_menu), ("Desktop", desktop)):
        if on:
            make_shortcut(where, exe)
        else:
            _unlink(shortcut_path(where))
    _open_with(open_with, exe)
    set_right_click(menu, exe)
    _reg_set(UNINSTALL_KEY, DisplayName=BRAND, DisplayVersion=APP_VERSION,
             Publisher="DropConvert (free and open source)", DisplayIcon=exe + ",0",
             InstallLocation=folder, UninstallString=f'"{exe}" --uninstall',
             EstimatedSize=total // 1024, NoModify=1, NoRepair=1)
    progress(1.0)
    return exe


def _unlink(path):
    try:
        os.remove(path)
    except OSError:
        pass


def _rmdir(folder):
    """Remove a folder only if it's empty."""
    try:
        os.rmdir(folder)
    except OSError:
        pass


def uninstall_app(settings_too=False):
    """Undo install_app. The exe itself goes once this process has closed."""
    import subprocess
    for where in ("Programs", "Desktop"):
        _unlink(shortcut_path(where))
    _open_with(False)
    set_right_click(False)
    _reg_drop(UNINSTALL_KEY)
    if settings_too:
        for p in (saved_signatures_all() if os.path.isdir(_signature_dir()) else []):
            _unlink(p)
        _rmdir(_signature_dir())
        _unlink(_settings_path())
        _rmdir(os.path.dirname(os.path.abspath(_settings_path())))
    folder = install_dir()
    import shutil  # (what the page engine kept for itself: nothing of the person's)
    shutil.rmtree(os.path.join(os.environ.get("LOCALAPPDATA") or os.path.expanduser("~"),
                               "dropconvert", "page"), ignore_errors=True)
    exe = os.path.join(folder, "dropconvert.exe")
    if os.path.isfile(exe):
        script = os.path.join(tempfile.gettempdir(), f"dropconvert-remove-{os.getpid()}.cmd")
        with open(script, "w", encoding="utf-8", newline="") as fh:
            fh.write("@echo off\r\nchcp 65001 >nul\r\nset n=0\r\n"
                     ":again\r\nset /a n+=1\r\nif %n% gtr 60 goto done\r\n"
                     "ping -n 2 127.0.0.1 >nul\r\n"
                     f'del /f /q "{exe}" >nul 2>&1\r\n'
                     f'if exist "{exe}" goto again\r\n'
                     f'rmdir /s /q "{os.path.join(folder, "_internal")}" >nul 2>&1\r\n'
                     f'rmdir "{folder}" >nul 2>&1\r\n'
                     ':done\r\ndel "%~f0"\r\n')
        subprocess.Popen(["cmd", "/c", script], cwd=tempfile.gettempdir(),
                         creationflags=0x08000000)  # no window
    else:
        _rmdir(folder)


class SetupWindow(tk.Tk):
    """The installer, or with remove=True the window that takes the app off again."""

    W = 440

    def __init__(self, remove=False):
        load_bundled_fonts()
        set_language(load_settings().get("language", ""))
        super().__init__()
        # pictures of words belong to one Tk: a second window in one run can't reuse them
        _TEXT_IMGS.clear(); _BLANKS.clear(); _FONT_INFO.clear(); _SHARED_FONTS.clear()
        self.withdraw()
        _SMOOTH_CACHE.clear()
        _LOGO_CACHE.clear()
        _SWITCH_CACHE.clear()
        try:
            self.tk.call("tk", "scaling", self.winfo_fpixels("1i") / 72.0)
        except Exception:
            pass
        dark = windows_dark_mode()
        T = self.T = THEMES["dark" if dark else "light"]
        self.remove, self.busy, self.exe, self.trouble = remove, False, None, None
        self.title(tr("Remove DropConvert?" if remove else "Install DropConvert"))
        self.configure(bg=T["bg"])
        self.resizable(False, False)
        self.iconphoto(True, logo_photo(64, dark), logo_photo(32, dark))
        self.protocol("WM_DELETE_WINDOW", self._close)
        box = self.box = tk.Frame(self, bg=T["bg"], padx=30, pady=26)
        box.pack()
        tk.Frame(box, bg=T["bg"], width=self.W, height=1).pack()
        head = tk.Frame(box, bg=T["bg"])
        head.pack(fill="x", pady=(0, 22))
        tk.Label(head, image=logo_photo(52, dark), bg=T["bg"]).pack(side="left",
                                                                    padx=(0, 14))
        side = tk.Frame(head, bg=T["bg"])
        side.pack(side="left")
        self.head = tk.Label(side, bg=T["bg"], fg=T["text"], font=(SEMI, 17),
                             text="Remove DropConvert?" if remove else "Install DropConvert")
        self.head.pack(anchor="w")
        self.sub = tk.Label(side, bg=T["bg"], fg=T["muted"], font=(UI, 10),
                            text="Your PDFs and other files stay." if remove else
                            f"Version {APP_VERSION}   ·   Free and open source")
        self.sub.pack(anchor="w")
        self.mid = tk.Frame(box, bg=T["bg"])
        self.mid.pack(fill="x")
        old = os.path.isfile(os.path.join(install_dir(), "dropconvert.exe"))
        # what's there already: an older one is only renewed, and there's nothing to do for the same
        has = "" if remove else installed_version()
        mine, theirs = version_tuple(APP_VERSION), version_tuple(has)
        done = bool(has) and (theirs > mine or theirs == mine and same_build())
        renew = bool(has) and not done
        if renew:
            self.title(tr("Update DropConvert"))
            self.head.configure(text="Update DropConvert")
            self.sub.configure(text=f"You have {has}. This is {APP_VERSION}." if theirs != mine else
                               f"You have another build of version {has}.")
        elif done:
            self.title(tr("DropConvert"))
            self.head.configure(text="Already installed")
            self.sub.configure(text=f"You have version {has}, the same as this setup."
                               if theirs == mine else
                               f"You have version {has}, newer than this setup.")
        rows = [("settings", True, "Remove my settings too", "And my saved signatures.")] \
            if remove else [
                ("start", True, "Start menu", "Search for DropConvert to open it."),
                ("desktop", True, "Desktop icon", ""),
                ("menu", True, "Right-click menu", "Right-click a file to convert it."),
                ("with", True, "Open with", "Adds it to Windows' “Open with” list.")]
        self.on = {}
        for key, on, text, desc in rows:
            self.on[key] = tk.BooleanVar(value=self._as_it_is(key) if renew else on)
            if renew or done:
                continue  # (an update keeps what was chosen)
            Switch(self.mid, self, self.on[key], text, desc, bg_role="bg",
                   wrap=self.W - 80).pack(anchor="w", pady=(0, 14))
        self.note = tk.Label(box, bg=T["bg"], fg=T["accent"], font=(SEMI, 10),
                             anchor="w", justify="left", wraplength=self.W, text="")
        self.note.pack(fill="x")
        foot = tk.Frame(box, bg=T["bg"])
        foot.pack(fill="x", pady=(10, 0))
        self.go = Pill(foot, self, "Remove" if remove else "Update" if old else "Install",
                       self._go, kind="soft" if remove else "go", size=12, padx=24,
                       height=46, radius=ROUND, bg_role="bg", lead=True,
                       icon=None if remove else "tray")
        self.go.pack(side="right")
        self.no = Pill(foot, self, "Keep it" if remove else "Cancel", self._close,
                       kind="primary" if remove else "soft", size=12, padx=24,
                       height=46, radius=ROUND, bg_role="bg", lead=True,
                       icon=None if remove else "x")
        self.no.pack(side="right", padx=(0, 10))
        if done:
            self._ready(os.path.join(install_dir(), "dropconvert.exe"))
        self.update_idletasks()
        w, h = self.winfo_reqwidth(), self.winfo_reqheight()
        self.geometry(f"+{(self.winfo_screenwidth() - w) // 2}"
                      f"+{(self.winfo_screenheight() - h) // 3}")
        self.deiconify()
        style_titlebar(self, dark, T["bg"], T["text"])
        self.lift()

    @staticmethod
    def _as_it_is(key):
        """Whether the installed app has this now: its shortcuts, right-click menu, "Open with"."""
        if key == "menu":
            return right_click_on()
        if key == "with":
            import winreg
            try:
                winreg.CloseKey(winreg.OpenKey(winreg.HKEY_CURRENT_USER,
                                               CLASSES_KEY + "\\" + FILE_PROGID))
                return True
            except OSError:
                return False
        return os.path.isfile(shortcut_path("Programs" if key == "start" else "Desktop"))

    def _close(self):
        if not self.busy:
            self.destroy()

    def _others_open(self):
        return _pids("dropconvert.exe") - {os.getpid(), os.getppid()}

    def _go(self):
        if self.busy or self.exe:
            return
        if self._others_open():
            self.note.configure(text="DropConvert is open. Close it, then try again.")
            return
        self.note.configure(text="")
        if self.trouble:
            self.trouble.destroy()
            self.trouble = None
        if self.remove:
            return self._remove()
        self.busy = True
        self.no.set_enabled(False)
        self.go.start_fill()
        opts = [self.on[k].get() for k in ("start", "desktop", "with", "menu")]
        self.out = queue.Queue()

        def work():
            com = None
            try:
                import pythoncom as com
                com.CoInitialize()
                exe = install_app(*opts, progress=lambda f: self.out.put(("at", f)))
                self.out.put(("done", exe))
            except Exception as e:
                self.out.put(("failed", e))
            finally:
                if com:
                    com.CoUninitialize()
        threading.Thread(target=work, daemon=True).start()
        self._poll()

    def _poll(self):
        while not self.out.empty():
            what, v = self.out.get()
            if what == "at":
                self.go.set_fill(v)
            elif what == "done":
                self.go.end_fill()
                self.after(1300, lambda: self._installed(v))
                return
            else:
                self.busy = False
                self.go.end_fill(False)
                self.no.set_enabled(True)
                full = getattr(v, "errno", None) == 28
                if full:
                    self.note.configure(text="There isn't enough room on this drive.")
                else:
                    self._trouble("It couldn't be installed.", v)
                return
        self.after(60, self._poll)

    def _trouble(self, what, e):
        """What went wrong, with the folder it went wrong in as a tag."""
        where = getattr(e, "filename2", None) or getattr(e, "filename", None) \
            or install_dir()
        folder = os.path.dirname(where) if os.path.splitext(where)[1] else where
        why = error_words(e).strip().rstrip(".")
        why = why[:1].upper() + why[1:]
        self.trouble = Note(self.box, self, f"**{what}** {why}. [[{nice_path(folder)}]]",
                            wrap=self.W, bg_role="bg")
        self.trouble.pack(anchor="w", pady=(4, 6), before=self.note)

    def _finished(self, head, sub):
        self.busy = False
        self.mid.destroy()
        self.head.configure(text=head)
        self.sub.configure(text=sub)

    def _installed(self, exe):
        self._finished("DropConvert is ready", "You can delete the setup file now.")
        self.no.set_enabled(True)
        self._ready(exe)

    def _ready(self, exe):
        """It's there: Close, or open it."""
        self.exe = exe
        self.no.icon = self.go.icon = None  # (plain words here: by design)
        self.no.restyle("Close", self.no.padx)
        self.go.end_fill(False)
        self.go.restyle("Open DropConvert", self.go.padx)
        self.go.command = self._open

    def _open(self):
        # (a one-file exe must not inherit this one's unpacked copy of itself)
        os.environ["PYINSTALLER_RESET_ENVIRONMENT"] = "1"
        os.startfile(self.exe)
        self.destroy()

    def _remove(self):
        try:
            uninstall_app(self.on["settings"].get())
        except Exception as e:
            self._trouble("It couldn't be removed.", e)
            return
        self._finished("DropConvert was removed", "Thanks for trying it.")
        self.go.pack_forget()
        self.no.icon = None
        self.no.restyle("Close", self.no.padx)


class ExtractWindow(tk.Tk):
    """"Extract here" and "Extract to" in the right-click menu: unpacks an archive and opens
    the folder. "Here" only shows itself when that takes a moment, or something's wrong."""

    W, BAR = 440, 6

    def __init__(self, path, ask=False):
        load_bundled_fonts()
        s = load_settings()
        set_language(s.get("language", ""))
        super().__init__()
        _TEXT_IMGS.clear(); _BLANKS.clear(); _FONT_INFO.clear(); _SHARED_FONTS.clear()
        self.withdraw()
        _SMOOTH_CACHE.clear()
        _SWITCH_CACHE.clear()
        _LOGO_CACHE.clear()
        try:
            self.tk.call("tk", "scaling", self.winfo_fpixels("1i") / 72.0)
        except Exception:
            pass
        look = s.get("theme")
        dark = self.is_dark = look == "dark" if look in ("light", "dark") else \
            windows_dark_mode()
        T = self.T = theme_colors(dark, s.get("color"), s.get("dark_style") == "black")
        self.path, self.home, self.out, self.gone = path, None, queue.Queue(), False
        self.shown = self.working = False
        self.to = {}  # what was chosen: dest, name, loose
        self.title(WINDOW_TITLE)
        self.configure(bg=T["bg"])
        self.resizable(False, False)
        self.iconphoto(True, logo_photo(64, dark), logo_photo(32, dark))
        self.protocol("WM_DELETE_WINDOW", self.close)
        self.bind("<Escape>", lambda e: self.close())
        box = self.box = tk.Frame(self, bg=T["bg"], padx=24, pady=20)
        box.pack()
        tk.Frame(box, bg=T["bg"], width=self.W, height=1).pack()
        self.head = tk.Label(box, bg=T["bg"], fg=T["text"], font=(SEMI, 13),
                             text=Viewer._short(os.path.basename(path), 40))
        self.head.pack(anchor="w")
        self.note = tk.Label(box, bg=T["bg"], fg=T["sub"], font=(UI, 10), justify="left",
                             wraplength=self.W, text="Extracting…")
        self.note.pack(anchor="w", pady=(4, 14))
        self.mid = tk.Frame(box, bg=T["bg"])
        self.mid.pack(fill="x")
        self.choose() if ask else self.start()

    def _clear(self):
        for w in self.mid.winfo_children():
            w.destroy()

    def show(self):
        self.update_idletasks()
        if not self.shown:
            self.shown = True
            w, h = self.winfo_reqwidth(), self.winfo_reqheight()
            self.geometry(f"+{(self.winfo_screenwidth() - w) // 2}"
                          f"+{(self.winfo_screenheight() - h) // 3}")
            self.deiconify()
            style_titlebar(self, self.is_dark, self.T["bg"], self.T["text"])
        self.lift()

    def choose(self):
        """Where to extract it to, and whether it gets a folder of its own."""
        T = self.T
        self.note.configure(text="Choose where to extract it.")

        def label(text):
            tk.Label(self.mid, bg=T["bg"], fg=T["text"], font=(SEMI, 10), text=text).pack(
                anchor="w", pady=(0, 6))

        def field(master, var, **kw):
            f = PathField(master, self, var, **kw)
            f.bg_role = "bg"
            f.draw()
            return f
        label("Save to")
        row = tk.Frame(self.mid, bg=T["bg"])
        row.pack(fill="x", pady=(0, 16))
        self.dest = tk.StringVar(value=os.path.dirname(os.path.abspath(self.path)))
        f = field(row, self.dest)
        f.add_browse(self._browse)
        f.pack(side="left", fill="x", expand=True)
        self.own = tk.BooleanVar(value=True)
        Switch(self.mid, self, self.own, "Create a folder for these files", "", self._own,
               bg_role="bg", wrap=self.W - 80).pack(anchor="w", pady=(0, 10))
        self.name = tk.StringVar(value=archive_stem(self.path))
        self.name_field = field(self.mid, self.name, placeholder="Folder name",
                                keep_end=False)
        self.name_field.make_editable()
        self.name_field.pack(fill="x")
        self.warn = tk.Label(self.mid, bg=T["bg"], fg=T["sub"], font=(UI, 9), text="")
        self.warn.pack(anchor="w", pady=(6, 10))
        self._row(("Extract", self._chosen, "primary"), ("Cancel", self.close, "secondary"))
        self.bind("<Return>", lambda e: self._chosen())
        self.show()
        self.focus_force()

    def _own(self):
        if self.own.get():
            self.name_field.pack(fill="x", before=self.warn)
        else:
            self.name_field.pack_forget()
        self.warn.configure(text="" if self.own.get() else
                            "The files go in loose, next to what's already there.")

    def _browse(self):
        d = filedialog.askdirectory(parent=self, title="Choose output folder",
                                    initialdir=self.dest.get())
        if d:
            self.dest.set(os.path.normpath(d))

    def _chosen(self):
        d = self.dest.get().strip().strip('"')
        if not os.path.isdir(d):
            self.warn.configure(text="The 'Save to' folder does not exist.")
            return
        self.unbind("<Return>")
        self.to = dict(dest=os.path.abspath(d), name=self.name.get(),
                       loose=not self.own.get())
        self.start()

    def start(self, password=None):
        self._clear()
        self.working = True
        self.note.configure(text="Extracting…")
        self.bar = tk.Label(self.mid, bg=self.T["bg"], bd=0)
        self.bar.pack(anchor="w", pady=(0, 14))
        self.step = 0
        self._row(("Cancel", self.close, "secondary"))

        def work():
            try:
                home = extract_here(self.path, password, stop=lambda: self.gone, **self.to)
                self.out.put(("done", home))
            except NeedsPassword:
                self.out.put(("locked", bool(password)))
            except Exception as e:
                self.out.put(("failed", e))
        threading.Thread(target=work, daemon=True).start()
        self.soon = self.after(400, lambda: self.working and not self.gone and self.show())
        self._poll()

    def _row(self, *buttons):
        row = tk.Frame(self.mid, bg=self.T["bg"])
        row.pack(fill="x")
        for text, do, kind in buttons:
            Pill(row, self, text, do, kind=kind, size=10, pady=8, bg_role="bg").pack(
                side="right", padx=(8, 0))

    def _poll(self):
        try:
            what, v = self.out.get_nowait()
        except queue.Empty:
            if not self.gone:
                W, B, w = self.W, self.BAR, self.W // 3
                at = self.step % 60 / 60 * (W + w) - w
                self.bar.configure(image=smooth_image(W, B, self.T["bg"], [
                    (0, 0, W, B, B / 2, self.T["line"]),
                    (max(0, min(at, W - B)), 0, max(B, min(W, at + w)), B, B / 2, self.T["accent"])]))
                self.step += 1
            self.after(30, self._poll)
            return
        self.working = False
        self.after_cancel(self.soon)
        if self.gone:
            self.destroy()
        elif what == "done":
            self.home = v
            self.destroy()
        elif what == "locked":
            self._ask(v)
        else:
            self._clear()
            why = error_words(v).strip().rstrip(".")
            self.note.configure(text=tr("It couldn't be extracted.") + " "
                                + why[:1].upper() + why[1:] + ".")
            self._row(("Close", self.close, "primary"))
            self.show()

    def _ask(self, again):
        self._clear()
        self.note.configure(text="That didn't work. Try again." if again else
                            "Type its password to open it.")
        self.pw = tk.StringVar()
        f = PathField(self.mid, self, self.pw, placeholder="Password", icon="lock",
                      keep_end=False)
        f.bg_role = "bg"
        f.pack(fill="x", pady=(0, 14))
        self.entry = f.entry
        self.entry.configure(show="•")

        def ok(e=None):
            if self.entry.get():
                self.start(self.entry.get())
        self.ok = ok
        self.entry.bind("<Return>", ok)
        self._row(("Extract", ok, "primary"), ("Cancel", self.close, "secondary"))
        self.show()
        f.type_here()

    def close(self):
        """Out of sight; what's half unpacked is tidied away first."""
        self.gone = True
        self.withdraw()
        if not self.working:
            self.destroy()
