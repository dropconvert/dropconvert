"""The app without its screen: the tools, their choices, the file list, exports, previews and
settings. It borrows the old App's own code (dropconvert.py), so files come out the same; what
used to be widgets is now `state()`, a plain dict the page draws.

Everything here runs on one thread (`Engine`), so MuPDF is never used twice at once. An export
runs on its own thread, and previews and the viewer wait for it, as before.
"""
import base64
import io
import os
import queue
import sys
import threading
import time
import traceback

import dropconvert as core

VIEW = core.VIEW_ACTION


class Var:
    """What's left of a Tk variable."""

    def __init__(self, value=None, changed=None):
        self.v, self.changed = value, changed

    def get(self):
        return self.v

    def set(self, v):
        if v != self.v:
            self.v = v
            if self.changed:
                self.changed()


class Files:
    """The file list, answering to what the old one did."""

    def __init__(self):
        self.files, self.opening, self.sel = [], [], []

    def get(self, a=0, b=None):
        return tuple(self.files) if b is not None else self.files[a]

    def size(self):
        return len(self.files)

    def insert(self, at, f):
        self.files.append(f)
        if len(self.files) == 1 or not self.sel:
            self.sel = [f]

    def delete(self, a, b=None):
        gone = self.files[a:] if b is not None else [self.files[a]]
        at = self.files.index(gone[0]) if gone else 0
        self.files = [] if b is not None else self.files[:a] + self.files[a + 1:]
        self.sel = [f for f in self.sel if f in self.files]
        if not self.sel and self.files:
            self.sel = [self.files[min(at, len(self.files) - 1)]]

    def curselection(self):
        return [i for i, f in enumerate(self.files) if f in self.sel]

    def selection_set(self, i):
        self.sel.append(self.files[i])

    def _changed(self):
        self.sel = [f for f in self.sel if f in self.files] or self.files[:1]

    def draw(self, *a):
        pass
    spin = draw


class Nothing:
    """Stands in for a widget: takes any call and does nothing."""
    placeholder = suffix = ""

    def __getattr__(self, name):
        return lambda *a, **k: None

    def set_suffix(self, s):
        self.suffix = s


class Status(dict):
    """How it's going: a kind (idle, busy, ok, note, bad) and a few words."""
    _fg = None

    def configure(self, **k):
        pass


class Msgs(queue.Queue):
    """What the worker threads report, handed straight to the engine's thread."""

    def __init__(self, engine):
        super().__init__()
        self.engine = engine

    def put(self, item, *a):
        self.engine.post(lambda: self.engine.app.heard(*item))


class Engine(threading.Thread):
    """The one thread the model lives on. The page's calls arrive in order and are answered."""

    def __init__(self, send):
        super().__init__(daemon=True)
        self.jobs, self.send, self.app = queue.Queue(), send, None
        self.sent, self.dirty = {}, False

    def post(self, fn):
        self.jobs.put(fn)

    def later(self, ms, fn):
        t = threading.Timer(ms / 1000, lambda: self.post(fn))
        t.daemon = True
        t.start()
        return t

    def run(self):
        while True:
            fn = self.jobs.get()
            if fn is None:
                return
            try:
                fn()
            except Exception:
                traceback.print_exc()
                self.send({"ev": "trouble", "text": traceback.format_exc()})
            if self.jobs.empty() and self.app:
                self.push()

    def push(self):
        """Tell the page what changed since last time."""
        now = self.app.state()
        diff = {k: v for k, v in now.items() if k not in self.sent or self.sent[k] != v}
        if diff:
            self.sent = now
            self.send({"ev": "state", "s": diff})


def picture_url(im, photo=None):
    """A Pillow picture as something a page can show."""
    b = io.BytesIO()
    if im.mode not in ("RGB", "RGBA", "L"):
        im = im.convert("RGBA" if "A" in im.mode or "transparency" in im.info else "RGB")
    if photo and im.mode != "RGBA":
        im.convert("RGB").save(b, "JPEG", quality=92, subsampling=0)
        kind = "jpeg"
    else:
        im.save(b, "PNG", compress_level=1)
        kind = "png"
    return "data:image/%s;base64,%s" % (kind, base64.b64encode(b.getvalue()).decode())


class App:
    """The old App, minus the window."""
    PROFILE_VARS, PROFILE_NEW = core.App.PROFILE_VARS, core.App.PROFILE_NEW
    ask_no = 0
    VIEW_SET = tuple("view_" + k for k in (
        "dark_pages", "zoom", "snap", "ink", "highlight", "text_size", "draw", "mark", "two"))
    MAX_PROFILES, PRINTABLE = core.App.MAX_PROFILES, core.App.PRINTABLE

    def __init__(self, engine, ui):
        self.engine, self.ui = engine, ui  # ui: the few things only the window can do
        self.msgs = Msgs(engine)
        self.settings = core.load_settings()
        core.set_language(self.settings.get("language", ""))
        self.dark = Var(self.wants_dark())
        self.T = core.theme_colors(self.dark.get(), self.settings.get("color"),
                                   self.settings.get("dark_style") == "black")
        s = self.settings
        self.listbox = Files()
        self.from_outside = []  # (photos opened with the app, from Explorer)
        self.worker = self.printing = None
        self.converting, self.progress = False, 0.0
        self.last_folder, self.made, self.last_fail, self.over = None, [], "", []
        self.log_lines, self.log_used, self._log_tool = [], False, None
        self.status = Status(kind="idle", text="")
        self.origins, self.lazy, self.zip_base = {}, {}, {}
        self._unzip_root, self._unzipping = None, 0
        self._fetch_lock, self._fetching, self._fetch_err = threading.Lock(), set(), {}
        self.name_field, self.quick_page = Nothing(), None
        self.quick_queue, self.quick_done, self.quick = [], 0, None
        self.quick_folder, self.quick_target = "", None
        self._name_auto, self._name_setting, self.print_after = True, False, False
        self.unzip_own = Var(s.get("unzip_own", True) is not False, self._own_changed)
        self.read_scans = Var(s.get("read_scans") is True)  # (off unless asked for)
        touch = self._touched
        self.action = Var(core.ACTIONS[0])
        for name, v in dict(paper="Letter", combine=True, img_fmt="PNG", img_layout="pages",
                            office_fmt="DOCX", text_fmt="TXT", media_fmt="MP4", img_size="0",
                            gif_from="0:00", gif_len="5", gif_size="480", no_sound=False,
                            img_w="", img_h="", img_max="0", img_own="", img_unit="KB",
                            img_grey=False, dpi="300", split_mode="every", ranges="1-3, 4-",
                            shrink_images=True, zip_fmt="PDF", out_dir="", out_name="").items():
            setattr(self, name, Var(v, touch))
        saved = "Auto" if s.get("paper") == "Fit to image" else s.get("paper")
        if saved in core.PAPER_SIZES or saved == "Auto":
            self.paper.v = saved
        saved = str(s.get("dpi", ""))
        if saved == "scan" or saved.isdigit() and 36 <= int(saved) <= core.DPI_MAX:
            self.dpi.v = saved
        self.favorites = [p for p in s.get("favorites", []) if isinstance(p, str)][:core.MAX_FAVORITES]
        self._pv_src = self._pv_key = self._pv_office_busy = None
        self._pv_page, self._pv_msg, self._pv_office = 0, None, {}
        self._sizes, self._px_key, self._px_text = {}, None, ""
        self.update_info, self.update_note, self.asks = None, "", {}
        self.update_check = ""  # what "Check now" says: busy, newest, found or failed
        self.viewer = None  # (made by main, once it's needed)
        try:
            self._restore_choices()
        except Exception:
            traceback.print_exc()
        self._clean_old_unzipped()
        self._on_action()

    # ------------------------------------------------ borrowed from the old App, unchanged
    for _n in ("home_of _open_archive _extract _fetch _fetch_then _fetched _clean_unzipped "
               "_clean_old_unzipped _remember_choices _restore_choices _profiles "
               "_profile_snapshot _any_file _profile_matches _profile_summary _default_name _zipping "
               "_zip_name _zip_names _add_any _update_out_name _pics_only _dpi_used _grey "
               "_sizing_on _img_opts _side _size_note "
               "_pv_office_cache_keys _preview_pdf _make_preview _preview_office open_files "
               "add_paths move _recent start _launch _out _run").split():
        locals()[_n] = core.App.__dict__[_n]
    del _n

    # ------------------------------------------------ what its widgets used to do
    def after(self, ms, fn):
        return self.engine.later(ms, fn)

    def after_idle(self, fn):
        self.engine.post(fn)

    def after_cancel(self, job):
        job.cancel()

    def _nothing(self, *a, **k):
        pass
    _render_favs = _layout = _close_profiles = _refresh_profile_btn = _hide_tip = _nothing
    update_idletasks = _hint_words = _nothing

    def wants_dark(self):
        look = self.settings.get("theme")
        return look == "dark" or look != "light" and core.windows_dark_mode()

    @property
    def go(self):
        """The Export button, as far as the borrowed code asks about it."""
        app = self

        class Go:
            fill = None

            def start_fill(self):
                app.progress = 0.0

            def set_fill(self, f):
                app.progress = max(app.progress, min(1.0, f))

            def end_fill(self, ok=True):
                app.progress = 1.0 if ok else 0.0
        return Go()

    open_btn = status_w = Nothing()

    @property
    def log(self):
        app = self

        class Log:
            def configure(self, **k):
                pass

            def delete(self, *a):
                app.log_lines = []
        return Log()

    def _set_status(self, text=None):
        if text is None:
            if not self._unzipping:
                self.status = Status(kind="idle", text="")
            return
        ok = text.startswith("✓")
        self.status = Status(kind="ok" if ok else "busy" if text.endswith("…") else "note",
                             text=text.lstrip("✓ "))

    def say(self, text):
        self.msgs.put(("log", text))

    def _own_changed(self):
        self.settings["unzip_own"] = self.unzip_own.get()
        core.save_settings(self.settings)
        if not self.unzip_own.get():
            self._name_auto = True
        self._touched()

    def _touched(self):
        """A choice changed: what the export is called may too."""
        if getattr(self, "_name_auto", None) is not None and not self._name_setting:
            self._update_out_name()

    def _zip_picked(self):
        self._on_action()

    def _refresh_list_hint(self):
        self.converting or self._set_status()
        self._update_out_name()

    def _schedule_preview(self, delay=0):
        self._pv_key = None

    def _refresh_preview(self):
        self._pv_key = None

    def _on_action(self):
        a = self.action.get()
        if self.log_used and not self.converting and a != self._log_tool:
            self.log_used = False
        self._log_tool = a
        if not self.converting:
            self._set_status()
        if self.zip_fmt.get() not in core.zip_kinds():
            self.zip_fmt.v = "PDF"
        self._update_out_name()

    def box(self, title, body="", kind="info", buttons=None, detail=None):
        """A message box on the page. With one button it doesn't wait for an answer."""
        buttons = buttons or [("OK", True, "primary")]
        n, hold = self._new_ask()
        self.engine.send({"ev": "box", "id": n, "title": title, "body": body, "kind": kind,
                          "detail": detail or "", "buttons": [
                              [w, i, style] for i, (w, _, style) in enumerate(buttons)]})
        if len(buttons) == 1:
            return True
        self.engine.push()
        i = hold.get()
        return None if i is None else buttons[i][1]

    def _new_ask(self):
        self.ask_no += 1  # (a small number: a page rounds very long ones)
        n = self.ask_no
        self.asks[n] = queue.Queue()
        return n, self.asks[n]

    def answer(self, n, v):
        """From the window's thread: what was picked in a box that's being waited for."""
        q = self.asks.pop(n, None)
        if q:
            q.put(v)

    def ask_password(self, title, text, done):
        n, hold = self._new_ask()
        self.engine.send({"ev": "password", "id": n, "title": title, "text": text})

        def wait():
            pw = hold.get()
            if pw:
                self.engine.post(lambda: done(pw))
        threading.Thread(target=wait, daemon=True).start()

    def _unzipped(self, path, folder, files, err, password):
        core.App.__dict__["_unzipped"](self, path, folder, files, err, password)

    # ------------------------------------------------ news from the other threads
    def heard(self, kind, val):
        if kind == "log":
            if val.startswith("FAILED"):
                self.last_fail = val.split(": ", 1)[-1]
                self.log_used = True
            self.log_lines = (self.log_lines + [val])[-400:]
        elif kind == "progress":
            self.progress = max(self.progress, val / 100)
        elif kind == "fetched":
            self._fetched(*val)
        elif kind == "unzipped":
            self._unzipped(*val)
        elif kind == "office_preview":
            f, mtime, data, err = val
            self._pv_office_busy = None
            if data:
                self._pv_office[(f, mtime)] = data
            self._pv_key = None
            if err:
                self._pv_error = (f, err)
        elif kind == "update":
            self._got_update(val)
        elif kind == "update_checked":
            if val:
                self._got_update(val)
            self.update_check = "failed" if not val else "found" if self.update_info else "newest"
        elif kind == "update_dl":
            self.update_note = "Downloading…  %d%%" % round(val * 100)
        elif kind == "update_failed":
            self.update_note = "Couldn't download the update. Try again later."
        elif kind == "update_ready":
            self.update_note = "Restarting with the new version…"
            core.swap_in_update(val)
            self.after(300, self.ui["quit"])
        elif kind == "printing":
            self.engine.send({"ev": "printing", "text": val})
        elif kind == "printed":
            self.printing.join(5)
            self.printing, self.converting = None, False
            self.engine.send({"ev": "printed", "printer": val[0],
                              "err": core.error_words(val[1]) if val[1] else ""})
        elif kind == "done":
            self._done(*val)

    def _done(self, summary, problem):
        self._pv_key = None
        self.converting = False
        if self.worker:
            self.worker.join(5)
        self._remember(self.made)
        quick, self.quick = self.quick, None
        self.progress = 0.0
        if problem:
            self.log_used = True
        made = [m for m in self.made if m]
        if not problem and made:
            summary = core.saved_words(made, bool(quick["folder"] if quick else self.out_dir.get()))
        self.status = Status(kind="bad" if problem else "ok", text=summary)
        lead = core.tr("Saved to") + " "
        if not problem and made and summary.startswith(lead):  # the folder: whole, and its own name
            full = core.nice_path(os.path.dirname(made[0]), most=99)
            self.status["home"] = [lead.strip(), full, full.split(" › ")[-1]]
        if quick:
            self.quick_state(quick, problem)
        elif problem:
            bad = [x[6:].strip() for x in self.log_lines if x.startswith("FAILED")]
            more = "\n…and %d more, listed under Export." % (len(bad) - 4) if len(bad) > 5 else ""
            self.box(summary, "\n".join(bad[:4 if more else 5]) + more or self.last_fail, "error")
        elif self.over and not quick:
            o = self._img_opts()
            most = "%s %s" % (str(o["img_own"]).strip(), o["img_unit"]) if o["img_max"] == "own" else o["img_max"] + " MB"
            some = "\n…and %d more." % (len(self.over) - 4) if len(self.over) > 5 else ""
            self.box("Couldn't get under " + most, "\n".join(self.over[:4 if some else 5]) + some, "info",
                     detail="Saved as small as it goes.")
        self.engine.send({"ev": "exported", "ok": not problem, "quick": bool(quick)})
        then, self.print_after = self.print_after, False
        if then and not quick and not problem:
            pdfs = [p for p in made if p.lower().endswith(".pdf") and os.path.isfile(p)]
            if pdfs:
                self.engine.send({"ev": "print_made", "path": pdfs[0], "more": len(pdfs) - 1})
        self.after(300, self._next_quick)

    def _remember(self, paths):
        paths = [os.path.abspath(p) for p in paths if p and os.path.exists(p)]
        if paths:
            core.App.__dict__["_remember"](self, paths)

    # ------------------------------------------------ what the page asks for
    def do_tool(self, action):
        if action == VIEW or action in core.ACTIONS:
            self.action.set(action)
            self._on_action()

    def do_opt(self, key, value):
        if key not in ("paper combine img_fmt img_layout office_fmt text_fmt media_fmt img_size "
                       "img_grey dpi split_mode ranges shrink_images zip_fmt unzip_own read_scans "
                       "gif_from gif_len gif_size no_sound img_w img_h img_max img_own "
                       "img_unit").split():
            return
        getattr(self, key).set(value)
        if key in ("paper", "dpi", "read_scans"):
            self.settings[key] = value
            core.save_settings(self.settings)
        self._on_action()

    def do_add(self, paths):
        paths = [p for p in paths if os.path.exists(p)]
        if paths:
            before = len(self.listbox.files)
            self.open_files(paths)
            if len(self.listbox.files) > before:
                self.listbox.sel = [self.listbox.files[before]]

    def do_browse(self):
        a = self.action.get()
        zips = ";".join("*" + e for e in sorted(core.ARCHIVE_EXT))
        if a == core.UNZIP:
            kinds = [("Zip files", zips)]
        elif self._zipping():
            kinds = []
        elif a == core.MEDIA_ACTION:
            kinds = [("Videos and sounds", ";".join("*" + e for e in sorted(core.MEDIA_EXT)))]
        elif a in core.ANY_INPUT:
            kinds = [("Supported files", ";".join("*" + e for e in sorted(
                core.TO_PDF_EXT | {".pdf"} | core.ARCHIVE_EXT)))]
        else:
            kinds = [("PDF files", "*.pdf"), ("Zip files", zips)]
        self.ui["pick_files"]("Add files", kinds + [("All files", "*.*")], self.do_add)

    def do_select(self, paths):
        self.listbox.sel = [f for f in self.listbox.files if f in paths] or self.listbox.sel

    def do_remove(self, paths=None):
        gone = set(paths if paths is not None else self.listbox.sel)
        for i in reversed([i for i, f in enumerate(self.listbox.files) if f in gone]):
            self.listbox.delete(i)
        self._refresh_list_hint()

    def do_clear(self):
        self.listbox.delete(0, "end")
        self._refresh_list_hint()

    def do_order(self, paths):
        if sorted(paths) == sorted(self.listbox.files):
            self.listbox.files = list(paths)
            self._update_out_name()

    def do_move(self, d):
        self.move(d)

    def do_open_inside(self, f):
        """A zip inside the zip, double-clicked."""
        if f in self.listbox.files and core.is_archive(f):
            self._open_archive(f)

    def do_name(self, text):
        self._name_auto = not text.strip()
        self._name_setting = True
        self.out_name.set(text)
        self._name_setting = False
        self._update_out_name()

    def do_folder(self, path=None):
        if path is None:
            return self.ui["pick_folder"]("Choose where to save", self.out_dir.get(),
                                          lambda p: self.do_folder(p))
        path = os.path.normpath(path) if path else ""
        if path and not os.path.isdir(path):
            return self.box("That folder isn't there", "It was moved or deleted.", "error")
        self.out_dir.set(path)

    def do_favorite(self, path=None, on=True):
        if path is None:
            return self.ui["pick_folder"]("Pick a favorite folder", self.out_dir.get(), lambda p:
                                          (self.do_favorite(p), self.do_folder(p)))
        path = os.path.normpath(path)
        self.favorites = [p for p in self.favorites if os.path.normcase(p) != os.path.normcase(path)]
        if on:
            if len(self.favorites) >= core.MAX_FAVORITES:
                return self.box("That's the most favorites",
                                "Take one out first: up to %d folders." % core.MAX_FAVORITES)
            self.favorites.append(path)
        elif self.out_dir.get() and os.path.normcase(self.out_dir.get()) == os.path.normcase(path):
            self.out_dir.set("")
        self.settings["favorites"] = self.favorites
        core.save_settings(self.settings)

    def _open_target(self):
        last = self.last_folder
        for d in (last, self.out_dir.get().strip()):
            if d and os.path.isdir(d):
                return d
        return self.home_of(self.listbox.files[0]) if self.listbox.files else None

    def do_open_folder(self):
        d = self._open_target()
        if d and os.path.isdir(d):
            self.ui["show"](self.made[0] if self.made and os.path.exists(self.made[0]) and
                            os.path.dirname(self.made[0]) == d else d)

    def do_open_recent(self, path):
        if not os.path.exists(path):
            return self.box("It isn't there any more", "It was moved, renamed or deleted.")
        if path.lower().endswith(".pdf"):
            self.do_tool(VIEW)
            return {"view": path}
        if os.path.isdir(path):
            return self.ui["show"](path)
        return {"peek": path}  # (a card in the window, not another app: by design)

    def do_open_outside(self, path):
        """Only when asked for: the file in the app Windows has for it."""
        if os.path.exists(path):
            try:
                os.startfile(path)
            except OSError as e:
                self.box("Couldn't open it", core.error_words(e), "error")

    def do_peek(self, path, page, w, h):
        """A page (or the picture) of a finished file, for the card that shows it."""
        ext = os.path.splitext(path)[1].lower()
        try:
            out = {"size": core.human_size(os.path.getsize(path))}
        except OSError:
            return {"msg": "It isn't there any more", "sub": "It was moved, renamed or deleted."}
        media, office = ext in core.MEDIA_EXT, ext in core.WORD_EXT | core.EXCEL_EXT | core.PPT_EXT
        if media or office or ext not in core.TO_PDF_EXT:
            return dict(out, msg="It's saved and ready", icon="media" if media else "",
                        sub="This kind of file opens in its own app.")
        if self.converting or self.worker is not None and self.worker.is_alive():
            return dict(out, msg="Exporting…", sub="The preview is back when it's done", wait=True)
        src = None
        try:
            im = core.single_picture(path, crop=False)
            src = core.PreviewPicture(im, "%d × %d px" % im.size) if im is not None else \
                core.PreviewDoc(core.file_to_pdf_doc(path, "Letter", None), lambda p: "")
            page = max(0, min(int(page), src.count - 1))
            im = src.render(page, max(60, w), max(60, h))
            return dict(out, img=picture_url(im, True), w=im.width, h=im.height, page=page,
                        count=src.count, info=src.info(page))
        except Exception as e:
            return dict(out, msg="Can't preview this file", sub=core.error_words(e))
        finally:
            if src:
                src.close()

    def do_show_recent(self, path):
        self.ui["show"](path)

    def do_forget_recent(self, path):
        self.settings["recent"] = [r for r in self.settings.get("recent", [])
                                   if isinstance(r, dict) and r.get("path") != path]
        core.save_settings(self.settings)

    def do_export(self, then_print=False):
        self.print_after = then_print
        self._pv_drop()
        self.start()
        if not self.converting:
            self.print_after = False

    # ----- profiles
    def do_profile_save(self, name):
        name = name.strip()[:40]
        if name:
            old = [q for q in self._profiles() if q["name"].lower() != name.lower()]
            self.settings["profiles"] = ([self._profile_snapshot(name)] + old)[:self.MAX_PROFILES]
            core.save_settings(self.settings)

    def do_profile_load(self, name):
        p = next((p for p in self._profiles() if p["name"] == name), None)
        if not p:
            return
        p = {**self.PROFILE_NEW, **p}
        self._name_setting = True
        for k in self.PROFILE_VARS:
            if k in p and not (k == "out_dir" and p[k] and not os.path.isdir(p[k])):
                getattr(self, k).set(p[k])
        typed = p.get("out_name", "")
        self._name_auto = not typed
        self.out_name.set(typed)
        self._name_setting = False
        self._on_action()
        self._set_status("Profile “%s” loaded" % name)

    def do_profile_delete(self, name):
        self.settings["profiles"] = [q for q in self._profiles() if q["name"] != name]
        core.save_settings(self.settings)

    # ----- settings
    def do_set(self, key, value):
        s = self.settings
        if key == "theme":
            s["theme"] = value
        elif key == "dark":
            s["theme"] = "dark" if value else "light"
        elif key == "color":
            s["color"] = value
        elif key == "dark_style":
            s["dark_style"] = value
        elif key == "language":
            s["language"] = value
            core.set_language(value)
        elif key in ("app_colors", "tray", "check_updates", "preview", "split", "tray_told") + self.VIEW_SET:
            s[key] = value
            if key == "tray":
                self.ui["tray"](value)
            elif key == "check_updates" and value:
                self.check_updates()
            elif key == "check_updates":
                self.update_info = None
        elif key == "right_click":
            core.set_right_click(value, sys.executable)
        core.save_settings(s)
        if key in ("theme", "dark", "color", "dark_style"):
            self.retheme()

    def do_page_error(self, text):
        """Something went wrong on the page itself: into the console, where the tests look."""
        print("PAGE", text, file=sys.stderr)

    def retheme(self):
        self.dark.set(self.wants_dark())
        self.T = core.theme_colors(self.dark.get(), self.settings.get("color"),
                                   self.settings.get("dark_style") == "black")
        self.ui["theme"](self.T, self.dark.get())

    def do_brand(self, key):
        b = next((b for b in core.BRANDS if b[0] == key), None)
        if b:
            self.settings["brand"] = key
            core.save_settings(self.settings)
            for k, v in b[4].items():
                getattr(self, k).set(v)
            self.do_tool(b[3])

    def do_brand_star(self, key):
        favs = [k for k in self.settings.get("fav_brands", []) if k in core.BRAND_KEYS]
        self.settings["fav_brands"] = [k for k in favs if k != key] if key in favs else favs + [key]
        core.save_settings(self.settings)

    # ----- updates
    def check_updates(self, force=False):
        core.App.__dict__["_check_updates"](self, force)

    def do_update_check(self):
        """"Check now": asks GitHub at once, also with the daily check off or after Later."""
        if self.update_check == "busy":
            return
        self.update_check = "busy"
        self.settings.pop("update_snooze", None)

        def work():
            try:
                info = core.fetch_latest_release(core.UPDATE_REPO)
            except Exception:
                info = None  # offline, or GitHub can't be reached
            self.msgs.put(("update_checked", info))
        threading.Thread(target=work, daemon=True).start()

    def _got_update(self, info):
        core.App.__dict__["_got_update"](self, info)

    def _show_update(self, info):
        newer = core.version_tuple(info.get("version")) > core.version_tuple(core.APP_VERSION)
        z = self.settings.get("update_snooze") or {}
        if newer and not (z.get("version") == info.get("version") and time.time() < z.get("until", 0)):
            self.update_info = info

    def do_update_later(self):
        self.settings["update_snooze"] = {"version": (self.update_info or {}).get("version"),
                                          "until": time.time() + 3 * 86400}
        core.save_settings(self.settings)
        self.update_info = None

    def do_update_now(self):
        info = self.update_info or {}
        if not info.get("url"):
            self.update_note = "Get the new installer from the GitHub page."
        elif not getattr(sys, "frozen", False):
            self.update_note = "Running from source: get the new version from GitHub instead."
        elif self.converting:
            self.update_note = "Finish the current export first."
        elif self.viewer and self.viewer.any_dirty():
            self.update_note = "Save your changes in View/Edit PDF first."
        else:
            self.update_note = "Downloading…"

            def work():
                try:
                    p = core.download_update(info, lambda f: self.msgs.put(("update_dl", f)))
                    self.msgs.put(("update_ready", p))
                except Exception as e:
                    self.msgs.put(("update_failed", str(e)))
            threading.Thread(target=work, daemon=True).start()

    # ------------------------------------------------ the preview
    def _preview_file(self):
        fs = self.listbox.files
        return next((f for f in fs if f in self.listbox.sel), fs[0] if fs else None)

    def _set_preview(self, src=None, msg=None, key=None):
        if self._pv_src and self._pv_src is not src:
            try:
                self._pv_src.close()
            except Exception:
                pass
        self._pv_src, self._pv_msg, self._pv_key = src, msg, key

    def _pv_drop(self):
        self._set_preview()

    def do_preview(self, page, w, h):
        """One page of what the picked file will become, about w x h."""
        f = self._preview_file()
        if not f:
            return {"msg": "Nothing to preview yet", "sub": "Add a file to see how it will come out"}
        if self.converting or self.worker is not None and self.worker.is_alive():
            return {"msg": "Exporting…", "sub": "The preview is back when it's done", "wait": True}
        ext = os.path.splitext(f)[1].lower()
        out = {"name": os.path.basename(f), "file": f}
        if ext in core.MEDIA_EXT:
            return dict(out, msg="No preview for videos" if ext in core.VIDEO_EXT else
                        "No preview for sounds", sub="Click Export to convert it", icon="media")
        if (ext in core.TO_PDF_EXT or ext == ".pdf") and self._fetch_then(
                f, lambda: self.engine.send({"ev": "preview"})):
            return dict(out, msg="Opening…", sub="")
        if f in self._fetch_err:
            return dict(out, msg="Couldn't take it out of the zip", sub=self._fetch_err[f])
        try:
            mtime = 0 if f in self.lazy and not os.path.exists(f) else os.path.getmtime(f)
        except OSError:
            return dict(out, msg="File not found", sub="It was moved or deleted")
        key = (f, mtime, self.action.get(), self.paper.get(), self.img_fmt.get(),
               self.img_layout.get(), self.dpi.get(), *self._img_opts().values(), self._grey(),
               self.zip_fmt.get(), core.CROPS.get(core._crop_key(f)), f in self._pv_office_cache_keys())
        if key != self._pv_key:
            try:
                src = self._make_preview(f, mtime)
                src.grey = self.action.get() == "PDF to images" and self._grey()
                want = core.exact_size(self._img_opts()) if self.action.get() == "PDF to images" else None
                src.shape = want and want[0] and want[1] and want[0] / want[1]
                self._set_preview(src=src, key=key)
            except core.NeedsOffice as e:
                m, _, sub = str(e).partition("\n")
                err = getattr(self, "_pv_error", None)
                if err and err[0] == f:
                    self._pv_error = None
                    m, sub = "Couldn't make the preview", core.error_words(err[1])
                    return dict(out, msg=m, sub=sub)
                return dict(out, msg=m, sub=sub, office="Preview needs" in m)
            except Exception as e:
                return dict(out, msg="Can't preview this file", sub=core.error_words(e))
        src = self._pv_src
        page = max(0, min(int(page), src.count - 1))
        im = src.render(page, max(60, w), max(60, h))
        if getattr(src, "shape", None) and not isinstance(src, core.PreviewPicture):  # (a page: what's kept)
            im = im.crop([round(v) for v in core.middle_box(*im.size, src.shape)])
        if getattr(src, "grey", False):
            im = im.convert("L")
        crop = self.action.get() in ("Convert files to PDF", "PDF to images") and core._picture_size(f)
        return dict(out, img=picture_url(im, isinstance(src, core.PreviewPicture) or bool(crop)),
                    w=im.width, h=im.height, page=page, count=src.count, info=src.info(page),
                    crop=bool(crop), cropped=core._crop_key(f) in core.CROPS,
                    paper=not isinstance(src, core.PreviewPicture))

    # ----- a video that becomes a GIF: small pictures from all along it, and the part that's picked
    def do_film(self, f):
        """Seven small pictures side by side, and how long the video is (answered with "film")."""
        self._film_job("film", f)

    def do_film_part(self, f, start, length):
        """The part from start (seconds) as it will play, or just its first picture (length 0)."""
        self._film_job("part", f, float(start), float(length))

    def _film_job(self, what, *args):
        """Videos are read on a thread of their own; of each kind only the newest wish is kept."""
        jobs = self.__dict__.setdefault("_film_jobs", {})
        jobs[what] = args
        if not self.__dict__.get("_film_on"):
            self._film_on = True
            threading.Thread(target=self._film_run, args=(jobs,), daemon=True).start()

    def _film_run(self, jobs):
        while True:
            what = next(iter(list(jobs)), None)
            if what is None:
                def rest():  # (on the engine's thread, so a new wish can't slip in between)
                    self._film_on = False
                    if jobs:
                        self._film_job(*[(k, *v) for k, v in jobs.items()][0])
                return self.engine.post(rest)
            args = jobs.pop(what)
            try:
                m = self._film(*args) if what == "film" else self._film_part(*args)
            except Exception as e:
                m = {"ev": "film", "f": args[0], "bad": core.error_words(e)}
            self.engine.post(lambda m=m: self.engine.send(m))

    def _film(self, f):
        from PIL import Image
        n, size = 7, 104
        ims, secs = core.video_frames(f, 0, .1, 10, 2 * size)
        sheet = Image.new("RGB", (n * size, size))
        for i in range(n):
            try:
                im = core.video_frames(f, (i + .5) / n * secs, .1, 10, 2 * size)[0][0] if secs else ims[0]
            except Exception:
                im = ims[0]
            k = size / min(im.size)
            im = im.resize((max(size, round(im.width * k)), max(size, round(im.height * k))))
            x, y = (im.width - size) // 2, (im.height - size) // 2
            sheet.paste(im.crop((x, y, x + size, y + size)), (i * size, 0))
        return {"ev": "film", "f": f, "secs": round(secs, 2), "img": picture_url(sheet, True)}

    def _film_part(self, f, start, length):
        fps = 10 if length <= 5.5 else 6 if length <= 10.5 else 4
        ims, _ = core.video_frames(f, start, length or .1, fps, 420)
        return {"ev": "film_part", "f": f, "from": start, "len": length, "fps": fps,
                "w": ims[0].width, "h": ims[0].height,
                "imgs": [picture_url(im, True) for im in (ims if length else ims[:1])]}

    def do_preview_office(self):
        self._preview_office()

    def do_crop_open(self, w, h):
        f = self._preview_file()
        im = core.single_picture(f, crop=False)
        full = im.size
        im.thumbnail((w, h))
        want = core.exact_size(self._img_opts()) if self.action.get() == "PDF to images" else None
        own, box = want if want and want[0] and want[1] else None, core.CROPS.get(core._crop_key(f)) or [0, 0, 1, 1]
        if own:  # (an exact size: the frame has its shape)
            w, h = (box[2] - box[0]) * full[0], (box[3] - box[1]) * full[1]
            m = core.middle_box(w, h, own[0] / own[1])
            box = [box[0] + m[0] / full[0], box[1] + m[1] / full[1], box[0] + m[2] / full[0], box[1] + m[3] / full[1]]
        return {"img": picture_url(im, True), "w": im.width, "h": im.height, "full": full, "own": own,
                "box": box, "file": f,
                "name": os.path.basename(f)}

    def do_crop(self, f, box):
        if box and (box[0] > .001 or box[1] > .001 or box[2] < .999 or box[3] < .999):
            core.CROPS[core._crop_key(f)] = tuple(box)
        else:
            core.CROPS.pop(core._crop_key(f), None)
        self._pv_key = None

    # ------------------------------------------------ Quick Convert
    def do_quick_open(self, file=None):
        """Quick Convert, with the file that's listed when it's just the one."""
        note = ""
        fs = self.listbox.files
        if file is None and not self.quick_queue:
            if self.action.get() == VIEW and self.viewer and self.viewer.path:
                file = self.viewer.path
            elif len(fs) == 1:
                file = fs[0]
            elif fs:
                note = "One file at a time here. Your files are still in the tools on the left."
        self.quick_page = {"file": None, "target": None, "folder": self.quick_folder, "name": "",
                           "note": note, "saved": None, "busy": False, "taken": file in fs and file,
                           "seen": []}
        if file:
            self.do_quick_take([file])
            if self.quick_target in self._targets():
                self.quick_page["target"] = self.quick_target

    def _targets(self):
        q = self.quick_page
        return core.QuickPage.targets(q["file"]) if q and q["file"] else []

    def do_quick_take(self, paths):
        q = self.quick_page
        if q and not q["busy"] and paths and all(map(os.path.isdir, paths)):
            q["note"] = "Quick Convert takes one file, not a folder. The tools on the left take folders."
            return
        paths = [os.path.normpath(p) for p in paths if os.path.isfile(p) or p in self.lazy]
        if not q or q["busy"] or not paths:
            return
        p = paths[0]
        ext = os.path.splitext(p)[1].lower()
        if core.is_archive(p):
            self.do_quick_close(False)
            self.do_tool(core.UNZIP)
            return self.do_add(paths)
        if ext != ".pdf" and ext not in core.TO_PDF_EXT | core.MEDIA_EXT:
            q["note"] = "Quick Convert can't open %s files." % (ext or "this kind of")
            return
        q.update(file=p, target=None, name=core.stem(p), saved=None, busy=False,
                 note="Took the first file: it's one at a time here." if len(paths) > 1 else "")
        if p not in q["seen"]:
            q["seen"].append(p)

    def do_quick_browse(self):
        ends = sorted(core.TO_PDF_EXT | core.MEDIA_EXT | {".pdf"})
        self.ui["pick_files"]("Choose a file", [("Files it can convert", ";".join("*" + e for e in ends)),
                                                ("All files", "*.*")], self.do_quick_take)

    def do_quick_pick(self, letters):
        q = self.quick_page
        t = next((t for t in self._targets() if t[1] == letters), None)
        if q and t and not q["busy"]:
            q["target"], q["saved"], q["note"] = t, None, ""
            if t and t[2] == core.MEDIA_ACTION and t[3] == "GIF":
                q["note"] = "The first 5 seconds. Video & audio has more choices."

    def do_quick_set(self, key, value=None):
        q = self.quick_page
        if key == "name":
            q["name"] = value
        elif key == "folder" and value is None:
            self.ui["pick_folder"]("Choose where to save", q["folder"],
                                   lambda p: self.do_quick_set("folder", p))
        elif key == "folder":
            q["folder"] = self.quick_folder = os.path.normpath(value) if value else ""
        elif key == "again":
            q.update(file=None, target=None, saved=None, note="")

    def do_quick_go(self):
        q = self.quick_page
        if not q or not q["file"] or not q["target"] or q["busy"]:
            return
        if self.converting or self.printing:
            q["note"] = "Something else is still exporting."
            return
        if not os.path.isfile(q["file"]) and q["file"] not in self.lazy:
            q.update(file=None, target=None, note="That file was moved or deleted.")
            return
        if q["folder"] and not os.path.isdir(q["folder"]):
            q["note"] = "The Save to folder isn't there any more."
            return
        fmt = q["target"][3]
        q.update(note="", busy=True)
        self.converting, self.quick, self.progress = True, q, 0.0
        self._pv_drop()
        self._launch(q["target"][2], [q["file"]], q["folder"], dict(
            paper=self.paper.get(), combine=False, img_fmt=fmt or "PNG", dpi="300", office_fmt=fmt,
            text_fmt=fmt, media_fmt=fmt, img_layout="pages", split_mode="every", ranges="",
            shrink=False, name="" if q["name"].strip() == core.stem(q["file"]) else q["name"]))

    def quick_state(self, q, problem):
        made = [p for p in self.made if os.path.exists(p)]
        q["busy"] = False
        if problem or not made:
            q["note"] = self.last_fail or "It didn't work."
            if q is not self.quick_page:
                self.box("That file couldn't be converted", self.last_fail, "error")
        else:
            q["saved"] = made[0]
            self.quick_done += 1

    def do_quick_close(self, keep=True):
        """Back to the tools: the file goes with them, unless it's another tool's kind."""
        q, self.quick_page = self.quick_page, None
        if not q:
            return
        if q["target"]:
            self.quick_target = q["target"]
            var = {"PDF to images": self.img_fmt, "PDF to text": self.text_fmt,
                   "PDF to Word (.docx)": self.office_fmt}.get(q["target"][2])
            if var is not None:
                var.set(q["target"][3])
        if keep and self.action.get() != VIEW:
            media = self.action.get() == core.MEDIA_ACTION
            if q["taken"] and q["file"] and q["taken"] != q["file"] and \
                    q["taken"] in self.listbox.files:
                self.listbox.delete(self.listbox.files.index(q["taken"]))
            for f in q["seen"][-1:] if q["file"] else []:
                if (os.path.splitext(f)[1].lower() in core.MEDIA_EXT) == media and \
                        f not in self.listbox.files and (os.path.exists(f) or f in self.lazy):
                    self.listbox.insert("end", f)
        self._refresh_list_hint()

    def quick_these(self, files):
        """[(file, what to make it)] from the right-click menu: one after another."""
        self.quick_queue += [x for x in files if os.path.isfile(x[0])]
        self._next_quick()

    def _next_quick(self):
        if not self.quick_queue or self.converting or self.printing:
            return
        f, to = self.quick_queue.pop(0)
        self.do_quick_open(f)
        t = next((t for t in self._targets() if t[1] == to), None)
        if t:
            self.quick_page["target"] = t
            self.do_quick_go()

    def convert_these(self, paths):
        """Files from Explorer's right-click menu: list them in a tool that takes them."""
        paths = [p for p in paths if os.path.exists(p)]
        if not paths:
            return
        if self.quick_page:
            self.do_quick_close(False)
        a, ext = self.action.get(), lambda p: os.path.splitext(p)[1].lower()
        if all(ext(p) in core.MEDIA_EXT for p in paths):
            want = core.MEDIA_ACTION
            if any(ext(f) not in core.MEDIA_EXT for f in self.listbox.files):
                self.do_quick_open(paths[0])
                return
        elif any(core.is_archive(p) for p in paths):
            want = core.UNZIP
        elif all(ext(p) == ".pdf" for p in paths):
            want = a if a in ("Convert files to PDF", "PDF to images") or (
                a not in (core.UNZIP, core.MEDIA_ACTION, VIEW) and self.listbox.files) else "PDF to images"
        else:
            want = a if a in ("Convert files to PDF", "PDF to images") else "Convert files to PDF"
        if want != a:
            self.do_tool(want)
        self.do_add(paths)
        self.given(paths)

    def given(self, paths):
        """Opened with DropConvert on purpose, from Explorer: a photo among them is ready in
        View/Edit PDF too, if that's picked next (the owner's ask). A file added here isn't."""
        self.from_outside = [p for p in map(os.path.normpath, paths)
                             if os.path.splitext(p)[1].lower() in core.IMAGE_EXT]

    def tray_take(self, paths):
        """Files dropped on the tray's panel: one goes to Quick Convert, more to the tools."""
        paths = [p for p in paths if os.path.exists(p)]
        if len(paths) == 1 and os.path.isfile(paths[0]) and not core.is_archive(paths[0]):
            self.do_quick_open(paths[0])
        elif paths:
            self.convert_these(paths)

    # ------------------------------------------------ everything the page needs to draw
    def _file(self, f):
        if f not in self._sizes:
            try:
                n = self.lazy[f][1].file_size if f in self.lazy and not os.path.exists(f) \
                    else os.path.getsize(f)
                self._sizes[f] = core.human_size(n)
            except Exception:
                self._sizes[f] = ""
        z = self.origins.get(f)
        where = os.path.basename(z[0]) if z else os.path.basename(os.path.dirname(f)) or os.path.dirname(f)
        return {"path": f, "name": os.path.basename(f), "ext": (os.path.splitext(f)[1][1:] or "file").upper(),
                "size": self._sizes[f], "in": where, "zip": bool(z), "archive": core.is_archive(f)}

    def _px_line(self):
        """"→ 2550 × 3300 px": what the quality comes to for the picked file."""
        if self.action.get() != "PDF to images" or self.converting:
            return self._px_text if self.converting else ""
        f = self._preview_file()
        key = (f, self.dpi.get(), *self._img_opts().values(), self.img_fmt.get(), core.CROPS.get(core._crop_key(f or "")))
        if key != self._px_key:
            said = []
            fake = type("L", (), {"winfo_exists": lambda s: True,
                                  "configure": lambda s, text="": said.append(text)})()
            self.dpi_px, self._dpi_shown = fake, None
            try:
                core.App.__dict__["_update_dpi_px"](self)
            except Exception:
                traceback.print_exc()
            self._px_key, self._px_text = key, said[-1] if said else ""
        return self._px_text

    def state(self):
        a, s = self.action.get(), self.settings
        n = len(self.listbox.files)
        kinds = core.zip_kinds()
        q = self.quick_page
        profiles = self._profiles()
        cur = next((p["name"] for p in profiles if self._profile_matches(p)), None)
        typed = not self._name_auto and self.out_name.get().strip()
        return {
            "action": a, "files": [self._file(f) for f in self.listbox.files],
            "sel": [f for f in self.listbox.files if f in self.listbox.sel],
            "given": [f for f in self.listbox.files if f in self.from_outside],
            "opening": [os.path.basename(p) for p in self.listbox.opening],
            "anyFile": a in core.ANY_INPUT + (core.MEDIA_ACTION,) or self._zipping(),
            "opts": {k: getattr(self, k).get() for k in (
                "paper combine img_fmt img_layout office_fmt text_fmt media_fmt img_size img_grey "
                "dpi split_mode ranges shrink_images zip_fmt unzip_own read_scans "
                "gif_from gif_len gif_size no_sound img_w img_h img_max img_own img_unit").split()} | (
                    {"img_size": self._img_opts()["img_size"]}),
            "sizing": self._sizing_on(), "sizeNote": self._size_note() if a == "PDF to images" else "",
            "zipKinds": kinds, "picsOnly": self._pics_only(), "dpiUsed": self._dpi_used(),
            "pxLine": self._px_line(),
            "name": {"text": self.out_name.get(), "typed": bool(typed), "suffix": self.name_field.suffix,
                     "hint": self.name_field.placeholder},
            "folder": self.out_dir.get(), "favorites": self.favorites,
            "folderOk": not self.out_dir.get() or os.path.isdir(self.out_dir.get()),
            "canOpen": bool(self._open_target()), "converting": self.converting,
            "progress": round(self.progress, 3),
            "status": dict(self.status), "log": self.log_lines if self.log_used else [],
            "canPrint": a in self.PRINTABLE or a == "Compress PDF" and not self._zipping(),
            "recent": [{"path": p, "name": os.path.basename(p) or p, "when": core.ago(t),
                        "in": os.path.basename(os.path.dirname(p)), "dir": os.path.isdir(p),
                        "ext": os.path.splitext(p)[1][1:].upper()[:5]}
                       for p, t in self._recent()],
            "profiles": [{"name": p["name"], "tool": p.get("action", ""),
                          "about": self._profile_summary(p).split(" · ", 1)[-1]} for p in profiles],
            "profile": cur, "quick": q and {
                "file": q["file"] and dict(self._file(q["file"]), kind=core.QuickPage.kind(q["file"])),
                "targets": [t[:2] for t in self._targets()], "target": q["target"] and list(q["target"][:2]),
                "folder": q["folder"], "name": q["name"], "note": q["note"], "busy": q["busy"],
                "saved": q["saved"], "savedName": q["saved"] and os.path.basename(q["saved"]),
                "savedWords": q["saved"] and core.saved_words([q["saved"]], bool(q["folder"]))},
            "update": self.update_info and {k: self.update_info.get(k) for k in (
                "version", "title", "date", "notes", "size")}, "updateNote": self.update_note, "updateCheck": self.update_check,
            "set": {"theme": s.get("theme") if s.get("theme") in ("light", "dark") else "",
                    "dark_style": "black" if s.get("dark_style") == "black" else "slate",
                    "color": s.get("color") or "Blue", "language": s.get("language", ""),
                    "tray": s.get("tray", True) is not False, "app_colors": bool(s.get("app_colors")),
                    "check_updates": s.get("check_updates", True) is not False,
                    "right_click": getattr(sys, "frozen", False) and core.right_click_on(),
                    "installed": bool(getattr(sys, "frozen", False)),
                    "preview": s.get("preview", True) is not False, "split": s.get("split") or 0,
                    "fav_brands": [k for k in s.get("fav_brands", []) if k in core.BRAND_KEYS],
                    "brand": s.get("brand", "pdf"), **{k: s.get(k) for k in self.VIEW_SET}},
            "dark": self.dark.get(), "T": self.T,
        }

    def fixed(self):
        """What never changes while it's open (or only with the language)."""
        def pairs(d, first=False):  # (the page engine sorts a dict's keys: lists keep their order)
            return [[k, v[0] if first else v] for k, v in d.items()]
        return {
            "version": core.APP_VERSION, "changes": [[v, list(l)] for v, l in core.CHANGES], "nav": [list(n) for n in core.NAV], "help": core.HELP_ROWS,
            "unzip": core.UNZIP, "media": core.MEDIA_ACTION, "view": VIEW,
            "mediaKinds": list(core.MEDIA_KINDS),
            "paperMore": core.PAPER_MORE, "imgFormats": pairs(core.IMG_FORMATS, True), "imgMore": core.IMG_MORE,
            "dpiMore": core.DPI_MORE, "imgSizes": pairs(core.IMG_SIZES), "imgLimits": pairs(core.IMG_LIMITS),
            "office": pairs(core.OFFICE_KINDS, True),
            "text": pairs(core.TEXT_KINDS, True),
            "zips": pairs(core.ZIP_KINDS, True),
            "colors": pairs(core.COLORS), "languages": pairs(core.LANGUAGES),
            "brands": [list(b[:4]) for b in core.BRANDS], "appColors": core.APP_COLORS,
            "maxFav": core.MAX_FAVORITES, "maxProfiles": self.MAX_PROFILES,
            "github": core.GITHUB_URL or (core.UPDATE_REPO and "https://github.com/" + core.UPDATE_REPO),
            "words": self.words()}

    def words(self):
        """The language that's on: {English: said}, and the ones with a gap in them."""
        return {"lang": core.LANG, "words": dict(core._WORDS),
                "patterns": [[p.pattern, said] for p, said in core._PATTERNS]}


def patch(app):
    """The old code's own windows become boxes on the page."""
    core.show_box = lambda a, title, body="", kind="info", buttons=None, detail=None: \
        app.box(title, body, kind, buttons, detail)
    core.AskPanel = lambda a, title, text, done: app.ask_password(title, text, done)
