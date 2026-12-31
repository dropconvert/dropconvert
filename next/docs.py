"""The PDF viewer's working half: open PDFs, their pages and what's been added to them.

A `Doc` is one open PDF. The file is read into memory and never changed; saving builds a new
one. What draws on, cuts and saves pages is the old Viewer's own code (dropconvert.py), so
saved files are the same. The page asks for pictures of pages, draws the added things itself,
and works in "shown" points: a page as it's turned on screen.
"""
import base64
import os
import tempfile
import threading
import time

import pymupdf as fitz

import dropconvert as core
from model import picture_url

V = core.Viewer


class Stop(Exception):
    """Something can't be done; the words are for the person."""


class Doc:
    for _n in ("_cuts _cut_words _edit_font _windows_font _font_for _edit_width _edit_at _edit_box "
               "_base_font _compose _number_text _number_spot _stamp_number _busy_spot "
               "_draw_number _dress _rot _turned _shown _unshown _axes _frame _box _new _text_font "
               "_windows_fonts _text_lines _text_size _put _mark_pic _fields _on_name "
               "_field_value _page_fills _fill_page _page_words _page_links _page_lines _boxy "
               "_tidy _smooth _add_ink _copy_pages _take_pages _content_box _crop write _snap _push "
               "_remember_step dirty _state _picture _new_data _recent _remember").split():
        locals()[_n] = V.__dict__[_n]
    del _n
    _FALLBACKS = _WIN_FONTS = None
    NUM_WHERE, NUM_STYLE, PEN_W = V.NUM_WHERE, V.NUM_STYLE, V.PEN_W
    count = 0

    def __init__(self, app, path):
        Doc.count += 1
        self.id, self.app, self.path = "d%d" % Doc.count, app, path
        if self.photo():  # (as a page of its own; the photo itself stays as it is)
            made = core.image_to_pdf_doc(path, "Auto")
            self.data = made.tobytes()
            made.close()
        else:
            with open(path, "rb") as f:
                self.data = f.read()
        self.doc, self.password, self.locked = None, None, False
        self.new_pw, self.data_rev, self.numbers = None, 0, None
        self.marks, self.fills, self.hist, self.fwd = [], {}, [], []
        self._mark_no, self._mark_pics = 0, {}
        self.cache, self.th_cache, self._words, self._links, self._lines = {}, {}, {}, {}, {}
        self._fld, self.is_form = {}, False
        self.cur, self.sel, self.sel_from, self.scale = 0, {0}, 0, 1.0
        self.pages, self.turn, self.base_rot, self.size = [], {}, {}, {}
        self.dark_pages, self.ink, self.saved_state = False, core.INKS[0], None
        self.edits, self.said, self.at = {}, "", None
        doc = fitz.open(stream=self.data, filetype="pdf")
        if doc.needs_pass:
            doc.close()
            self.locked = True
        elif doc.page_count < 1:
            raise ValueError("it has no pages")
        else:
            self._load(doc)

    def photo(self):
        """Whether it's a photo that was opened with the app, and not saved as a PDF yet."""
        return os.path.splitext(self.path)[1].lower() in core.IMAGE_EXT

    # ------------------------------------------------ what the borrowed code expects
    def busy(self):
        w = self.app.worker
        return w is not None and w.is_alive()

    def _can_edit(self):
        if not self.doc:
            return False
        if self.busy():
            raise Stop("Wait for the export to finish first.")
        return True

    def say(self, text):
        self.said = text

    def _paint(self, *a):
        pass

    def goto(self, i, frac=None):
        self.at = i

    def _changed(self):
        """Pages moved, turned or went: bring everything up to date."""
        for o in self.pages:
            want = (self.base_rot[o] + self.turn.get(o, 0)) % 360
            p = self.doc[o]
            if p.rotation != want:
                p.set_rotation(want)
                self.size[o] = (max(1.0, p.rect.width), max(1.0, p.rect.height))
                for d in (self._words, self._lines, self._links):
                    d.pop(o, None)
        self.cur = max(0, min(self.cur, len(self.pages) - 1))
        self.sel = {i for i in self.sel if i < len(self.pages)} or {self.cur}

    def _load(self, doc):
        n = doc.page_count
        self.pages, self.turn, self.base_rot, self.size = list(range(n)), {}, {}, {}
        for o in range(n):
            p = doc[o]
            self.base_rot[o] = p.rotation
            self.size[o] = (max(1.0, p.rect.width), max(1.0, p.rect.height))
        try:
            self.is_form = bool(doc.is_form_pdf)
        except Exception:
            self.is_form = False
        self.doc = doc
        try:
            self.toc = [[lv, t.strip() or "…", max(0, p - 1)] for lv, t, p in doc.get_toc()]
        except Exception:
            self.toc = []
        start = next((r.get("page", 0) for r in self._recent()
                      if core._same_path(r["path"], self.path)), 0)
        self.cur = start if isinstance(start, int) and 0 <= start < n else 0
        self.sel, self.sel_from, self.at = {self.cur}, self.cur, self.cur
        self.saved_state = self._state()
        self._remember()

    def unlock(self, password):
        doc = fitz.open(stream=self.data, filetype="pdf")
        if not doc.authenticate(password):
            doc.close()
            return False
        self.password, self.locked = password, False
        self._load(doc)
        return True

    def close(self):
        if self.doc:
            self._remember()
            self.doc.close()
            self.doc = None

    # ------------------------------------------------ for the page
    def _key(self, i):
        o = self.pages[i]
        extra = (self._page_fills(o), self._cuts(o),
                 self.numbers and (i, len(self.pages), tuple(self.numbers.values())))
        return "%d.%d.%d.%x" % (self.data_rev, o, self._rot(o), hash(repr(extra)) & 0xffffffff)

    def _show_mark(self, m):
        r, t = self._shown(m), self._turned(m["o"])
        d = {"v": m["v"], "k": m["k"], "r": [round(v, 2) for v in r],
             "slot": self.pages.index(m["o"]) if m["o"] in self.pages else -1}
        for k in ("text", "size", "color", "style", "bw", "bh", "arrow", "closed", "w"):
            if m.get(k) is not None:
                d[k] = m[k]
        if m["k"] == "mark":
            d["rects"] = [[round(v, 2) for v in (fitz.Rect(q) * t).normalize()] for q in m["rects"]]
        elif m["k"] == "ink":
            x0, y0, x1, y1 = m["r"]
            d["pts"] = [[round(v, 2) for v in fitz.Point(x0 + u * (x1 - x0), y0 + q * (y1 - y0)) * t]
                        for u, q in m["pts"]]
        elif m["k"] == "tick":
            tl, (rx, ry), (dx, dy), w, h = self._frame(m["r"], m["rot"])
            d["pts"] = [[round(v, 2) for v in fitz.Point(tl[0] + rx * w * u + dx * h * q,
                                                         tl[1] + ry * w * u + dy * h * q) * t]
                        for u, q in ((0.08, 0.55), (0.38, 0.85), (0.92, 0.12))]
            d["w"] = max(1.2, h * 0.14)
        d["boxy"], d["turn"] = self._boxy(m), (m["rot"] - self._rot(m["o"])) % 360
        return d

    def state(self):
        d = {"id": self.id, "name": os.path.basename(self.path), "path": self.path,
             "locked": self.locked, "dirty": self.dirty(), "photo": self.photo()}
        if self.doc:
            d.update(
                pages=[[o, round(self.size[o][0], 2), round(self.size[o][1], 2), self._key(i)]
                       for i, o in enumerate(self.pages)],
                marks=[self._show_mark(m) for m in self.marks if m["o"] in self.pages],
                undo=bool(self.hist), redo=bool(self.fwd), form=self.is_form, toc=self.toc,
                numbers=self.numbers, rev=self.data_rev, sel=sorted(self.sel), cur=self.cur,
                pw=bool(self.new_pw if self.new_pw is not None else self.password),
                newPw=self.new_pw is not None)
        return d

    def picture(self, i, s, photo=False):
        """Slot i as a picture, s pixels to a point (without the added things)."""
        o = self.pages[i]
        im = self._picture(o, s)
        if self.numbers:
            self.scale = s
            im = self._draw_number(im, i)
        return picture_url(im, photo)

    # ------------------------------------------------ changing pages
    def at_slots(self, sel, cur):
        n = len(self.pages)
        self.sel = {i for i in sel or [] if 0 <= i < n} or {max(0, min(cur or 0, n - 1))}
        self.cur = cur if cur is not None and 0 <= cur < n else min(self.sel)

    def rotate(self, by=90):
        self._push()
        for i in self.sel:
            o = self.pages[i]
            self.turn[o] = (self.turn.get(o, 0) + by) % 360
            if not self.turn[o]:
                del self.turn[o]
        self._changed()

    def turn_others(self, n):
        """The pages that aren't chosen, n quarter turns: "Rotate all", after turning the chosen ones."""
        self._push()
        for i, o in enumerate(self.pages):
            if i not in self.sel:
                self.turn[o] = (self.turn.get(o, 0) + 90 * n) % 360
                if not self.turn[o]:
                    del self.turn[o]
        self._changed()

    def delete(self):
        if len(self.sel) >= len(self.pages):
            raise Stop("A PDF needs at least one page.")
        self._push()
        k, first = len(self.sel), min(self.sel)
        self.pages = [o for i, o in enumerate(self.pages) if i not in self.sel]
        self.turn = {o: t for o, t in self.turn.items() if o in self.pages}
        self.cur = min(first, len(self.pages) - 1)
        self.sel = {self.cur}
        self._changed()
        self.say("Deleted 1 page. Undo brings it back." if k == 1
                 else "Deleted %d pages. Undo brings them back." % k)

    def move_to(self, at):
        moving = [self.pages[i] for i in sorted(self.sel)]
        before = [o for i, o in enumerate(self.pages) if i < at and i not in self.sel]
        after = [o for i, o in enumerate(self.pages) if i >= at and i not in self.sel]
        if before + moving + after != self.pages:
            self._push()
            self.pages = before + moving + after
            self.cur = len(before)
            self.sel = set(range(len(before), len(before) + len(moving)))
            self._changed()

    def _step(self, a, b):
        if a:
            b.append(self._snap())
            self.pages, self.turn, self.sel, self.cur, self.marks, self.fills = a.pop()
            self._changed()

    def undo(self):
        self._step(self.hist, self.fwd)

    def redo(self):
        self._step(self.fwd, self.hist)

    # these keep their old bodies: they only need the page's choice of slots
    blank_page, duplicate_pages = V.blank_page, V.duplicate_pages

    def _with(self, other, swap):
        self._push()
        new = self._take_pages(other)
        k = len(self.sel)
        if swap:
            at = min(self.sel)
            self.pages = [o for i, o in enumerate(self.pages) if i not in self.sel]
            self.say("Page replaced. Undo puts it back." if k == 1 else
                     "%d pages replaced. Undo puts them back." % k)
        else:
            at = self.cur + 1
            self.say("Put in %d page%s. Undo takes them out." % (len(new), "s" * (len(new) != 1)))
        self.pages[at:at] = new
        self.sel, self.cur = set(range(at, at + len(new))), at
        self._changed()
        self.goto(at)

    def _crop_slots(self):
        slots = sorted(self.sel)
        busy = {m["o"] for m in self.marks} | {o for o in self.pages if self._page_fills(o)}
        ok = [k for k in slots if self.pages[k] not in busy]
        if not ok:
            raise Stop("Crop a page before adding notes, marks or text to it.")
        return ok

    def trim(self):
        n = self._crop(self._crop_slots(), self._content_box)
        self.say("Trimmed %d page%s. Undo puts the margins back." % (n, "s" * (n != 1)) if n
                 else "No white margins to trim there.")

    def crop_to(self, i, r):
        keep = fitz.Rect(self._unshown(self.pages[i], r)).normalize()
        n = self._crop(self._crop_slots(), lambda o: keep)
        self.say("Cropped %d page%s. Undo puts it back." % (n, "s" * (n != 1)) if n else
                 "That box was too small to crop to.")

    # ------------------------------------------------ adding things
    def _add(self, **m):
        self._push()
        self.marks.append(self._new(**m))
        return self.marks[-1]["v"]

    def add(self, m):
        """m: what the page made, in shown points. Returns its number."""
        k, i = m["k"], m["slot"]
        o = self.pages[i]
        rot, color = self._rot(o), m.get("color") or self.ink
        if k == "text":
            text = m["text"].rstrip().replace("\t", "    ")
            if not text.strip():
                return None
            size, bw, bh = m["size"], m.get("bw"), m.get("bh")
            w, h = self._text_size(text, size, bw, bh)
            p = fitz.Point(m["x"], m["y"]) * ~self._turned(o)
            return self._add(k="text", o=o, rot=rot, size=size, color=color, text=text, bw=bw, bh=bh,
                             r=self._box((p.x, p.y), rot, w, h))
        if k == "ink":
            self.ink, n = color, len(self.marks)
            self._add_ink(i, [tuple(p) for p in m["pts"]], bool(m.get("tidy")), m.get("shape"))
            return self.marks[-1]["v"] if len(self.marks) > n else None
        if k == "mark":
            rects = [self._unshown(o, r) for r in m["rects"]]
            u = fitz.Rect(rects[0])
            for r in rects[1:]:
                u |= fitz.Rect(r)
            d = dict(k="mark", o=o, rot=rot, color=color, rects=rects, r=tuple(u))
            if m.get("style"):
                d["style"] = m["style"]
            return self._add(**d)
        if k == "sign":
            png = base64.b64decode(m["png"].split(",")[-1])
            return self._add(k="sign", o=o, rot=rot, png=png, r=self._unshown(o, m["r"]))
        d = dict(k=k, o=o, rot=rot, color=color, r=self._unshown(o, m["r"]))
        if k == "note":
            if not m["text"].strip():
                return None
            d["text"] = m["text"].strip()
        return self._add(**d) if k in ("tick", "redact", "note") else None

    def _find(self, v):
        k = next((k for k, m in enumerate(self.marks) if m["v"] == v), None)
        if k is None:
            raise Stop("")
        return k

    def change(self, v, new):
        """Move, resize, recolour or reword something added. One step to undo."""
        k = self._find(v)
        m = self.marks[k]
        o, d = m["o"], {}
        if "color" in new:
            d["color"] = new["color"]
        if m["k"] == "text" and ({"text", "size", "bw", "bh"} & set(new)):
            text = new.get("text", m["text"]).rstrip().replace("\t", "    ")
            if not text.strip():
                return self.remove([v])
            size = max(5, min(120, new.get("size", m["size"])))
            bw, bh = new.get("bw", m.get("bw")), new.get("bh", m.get("bh"))
            if "size" in new and "bw" not in new and bw:
                bw, bh = bw * size / m["size"], bh and bh * size / m["size"]
            w, h = self._text_size(text, size, bw, bh)
            if "r" in new:
                p = fitz.Point(new["r"][0], new["r"][1]) * ~self._turned(o)
                tl = (p.x, p.y) if self._boxy(m) else self._frame(self._unshown(o, new["r"]), m["rot"])[0]
            else:
                tl = self._frame(m["r"], m["rot"])[0]
            d.update(text=text, size=size, bw=bw, bh=bh, r=self._box(tl, m["rot"], w, h))
        elif "text" in new:
            if not new["text"].strip():
                return self.remove([v])
            d["text"] = new["text"].strip()
        elif "r" in new:
            d["r"] = self._unshown(o, new["r"])
        self._push()
        self.marks[k] = self._new(**dict(m, **d))
        return self.marks[k]["v"]

    def remove(self, vs):
        self._push()
        self.marks = [m for m in self.marks if m["v"] not in vs]

    def mark_picture(self, v, s):
        """Words are drawn by the PDF engine, so they look as they'll be saved."""
        m = self.marks[self._find(v)]
        im, x, y = self._mark_pic(m, s)
        return {"img": picture_url(im), "x": x / s, "y": y / s, "w": im.width / s, "h": im.height / s}

    # ------------------------------------------------ changing the page's own words
    def edit_at(self, i, x, y):
        """The line of text at this spot, ready to be typed over."""
        o = self.pages[i]
        p = fitz.Point(x, y) * ~self._turned(o)
        old = next((m for m in reversed(self.marks) if m["o"] == o and m["k"] == "edit"
                    and p in fitz.Rect(m["cut"]) + (-1, -1, 1, 1)), None)
        if old:
            cut, text, size, data, color = fitz.Rect(old["cut"]), old["text"], old["size"], None, old["color"]
        else:
            line = best = None
            for b in self.doc[o].get_text("dict")["blocks"]:
                for ln in b.get("lines", ()):
                    r = fitz.Rect(ln["bbox"])
                    if p in r + (-1, -1, 1, 1) and ln["spans"]:
                        d = abs((r.y0 + r.y1) / 2 - p.y)
                        if best is None or d < best:
                            line, best = ln, d
            if line is None:
                raise Stop("Click on a line of text. A scan has no text: use Read scan first.")
            if abs(line["dir"][1]) > 0.01:
                raise Stop("Only straight lines of text can be changed.")
            sp = line["spans"][0]
            text = "".join(s["text"] for s in line["spans"]).replace("\xa0", " ").rstrip()
            size, r = sp["size"], fitz.Rect(line["bbox"])
            cut = fitz.Rect(r.x0, r.y0 + r.height * 0.15, r.x1, r.y1 - r.height * 0.12)
            color = "#%06x" % sp.get("color", 0)
            data = dict(cut=tuple(cut), at=tuple(sp["origin"]), size=size, font=self._base_font(sp),
                        color=color, old=text)
            mid, half = (r.x0 + r.x1) / 2, self.doc[o].cropbox.width / 2
            if abs(mid - half) < max(6, half * 0.04) and r.x0 > half * 0.2:
                data["mid"] = mid
            data["span"] = {k: sp[k] for k in ("font", "flags", "size", "color") if k in sp}
        n = "e%d" % time.time_ns()
        self.edits = {n: (o, old and old["v"], data, text)}
        r = (cut * self._turned(o)).normalize()
        return {"id": n, "text": text, "r": [r.x0, r.y0, r.x1, r.y1], "size": size, "color": color,
                "mid": bool((old or data).get("mid"))}

    def edit_done(self, n, new):
        o, v, data, text = self.edits.pop(n, (None,) * 4)
        new = new.rstrip()
        if o is None or new == text:
            return
        if any(ord(c) > 0xFFFF for c in new):
            new = "".join(c for c in new if ord(c) <= 0xFFFF).rstrip()
            self.say("Emoji can't go into the PDF's text, so they were left out.")
        if v is not None:
            k = self._find(v)
            m = dict(self.marks[k], text=new)
            m.pop("fontbuf", None), m.pop("fontfile", None)
        else:
            m = dict(k="edit", o=o, rot=self._rot(o), text=new, **data)
        m.update(self._font_for(o, m.get("span", {}), new))
        if data:
            m["at"] = self._edit_at(m, new)
        else:
            m["at"] = self._edit_at(m, new) if m.get("mid") is not None else m["at"]
        m["r"] = self._edit_box(m, new)
        if v is None:
            self._add(**m)
        else:
            self._push()
            self.marks[k] = self._new(**m)

    # ------------------------------------------------ forms
    def fields(self, i):
        o = self.pages[i]
        t, out = self._turned(o), []
        for f in self._fields(o):
            r = (f["rect"] * t).normalize()
            d = {k: f[k] for k in ("xref", "kind", "name", "multi", "hidden", "most")}
            d.update(r=[r.x0, r.y0, r.x1, r.y1], value=self._field_value(f),
                     size=f["size"] or (12 if f["multi"] else min(24, r.height * 0.7)))
            if f["kind"] == "list":
                d["choices"] = f["choices"]
            out.append(d)
        return out

    def fill(self, i, xref, value):
        o = self.pages[i]
        f = next((f for f in self._fields(o) if f["xref"] == xref), None)
        if not f or f["kind"] == "sign":
            return
        if f["kind"] == "radio":
            new = {g["xref"]: g is f for g in self._fields(o)
                   if g["kind"] == "radio" and g["name"] == f["name"]}
        elif f["kind"] == "check":
            new = {xref: bool(value)}
        else:
            new = {xref: value[:f["most"]] if f["most"] else value}
        now = {g["xref"]: self._field_value(g) for g in self._fields(o)}
        if any(now.get(x) != v for x, v in new.items()):
            self._push()
            self.fills = {**self.fills, **{(o, x): v for x, v in new.items()}}


class Docs:
    """All the open PDFs, and what the page can ask of them: v_<name>(doc id, …)."""

    def __init__(self, app):
        self.app, self.docs, self.devmode = app, [], None
        app.viewer = self
        self.path = None

    # ------------------------------------------------ the calls
    def call(self, name, d, *args):
        """One thing asked for. Pictures wait while an export has MuPDF."""
        fn = getattr(self, "v_" + name)
        doc = self.get(d) if d else None
        try:
            if doc and doc.doc and doc.busy():
                if name in ("page", "thumb", "words", "links", "fields", "lines", "mark", "find"):
                    return {"wait": True}
                raise Stop("Wait for the export to finish first.")
            out = fn(doc, *args) if d else fn(*args)
        except Stop as e:
            return {"say": str(e), "no": True}
        if doc:
            said, doc.said = doc.said, ""
            at, doc.at = doc.at, None
            if said or at is not None:
                out = dict(out if isinstance(out, dict) else {"value": out}, say=said, at=at)
        return out

    def get(self, d):
        doc = next((x for x in self.docs if x.id == d), None)
        if not doc:
            raise KeyError("that PDF was closed")
        return doc

    def any_dirty(self):
        return any(d.dirty() for d in self.docs)

    def state(self):
        return [d.state() for d in self.docs]

    # ----- opening, closing, saving
    def v_open(self, paths):
        """Open PDFs, each in its own tab. Returns the last one's id."""
        got = None
        for p in paths:
            p = os.path.normpath(p)
            have = next((d for d in self.docs if core._same_path(d.path, p)), None)
            if have:
                got = have
                continue
            if self.app.worker is not None and self.app.worker.is_alive():
                raise Stop("Wait for the export to finish first.")
            try:
                self.app._fetch(p)
                got = Doc(self.app, p)
                self.docs.append(got)
                self.app.from_outside = [f for f in self.app.from_outside if f != p]
            except Exception as e:
                self.app.box("Couldn't open %s" % os.path.basename(p), core.error_words(e), "error")
        self.path = got.path if got else self.path
        return {"id": got.id if got else None}

    def v_browse(self):
        self.app.ui["pick_files"]("Open PDFs", [("PDF files", "*.pdf")], lambda ps: self.app.engine.send(
            {"ev": "v_open", "id": self.v_open(ps)["id"]}))

    def v_unlock(self, doc, pw):
        return {"ok": doc.unlock(pw)}

    def v_close(self, doc):
        doc.close()
        self.docs.remove(doc)
        self.path = self.docs[-1].path if self.docs else None

    def v_recent(self):
        out = []
        for r in core.Viewer._recent(self):
            p = r["path"]
            out.append({"path": p, "name": os.path.basename(p), "in": os.path.basename(os.path.dirname(p))})
        return out

    def _save(self, doc, title, name, write):
        def go(dst):
            dst = os.path.normpath(dst)
            try:
                write(dst)
            except Exception as e:
                self.app.box("Couldn't save the PDF", core.error_words(e), "error")
                self.app.engine.send({"ev": "v_saved", "id": doc.id, "ok": False})
                return
            self.app._remember([dst])
        self.app.ui["pick_save"](title, name + ".pdf", self.app.home_of(doc.path), go,
                                 lambda: self.app.engine.send({"ev": "v_saved", "id": doc.id, "ok": False}))

    def v_save(self, doc, then=None):
        """Save as…, and carry on with the saved copy."""
        def write(dst):
            pw = doc.password if doc.new_pw is None else doc.new_pw or None
            cur = doc.cur
            doc.write(dst)
            with open(dst, "rb") as f:
                data = f.read()
            new = fitz.open(stream=data, filetype="pdf")
            if new.needs_pass:
                new.authenticate(pw or "")
            doc.doc.close()
            doc.path, doc.data, doc.password, doc.new_pw = dst, data, pw, None
            doc.marks, doc.fills, doc.hist, doc.fwd, doc.numbers = [], {}, [], [], None
            doc.data_rev += 1
            for d in (doc._mark_pics, doc._words, doc._links, doc._lines, doc._fld):
                d.clear()
            doc._load(new)
            doc.cur = min(cur, len(doc.pages) - 1)
            doc.sel, doc.at = {doc.cur}, None
            self.path = dst
            self.app.engine.send({"ev": "v_saved", "id": doc.id, "ok": True, "then": then,
                                  "say": "Saved as " + os.path.basename(dst)})
        self._save(doc, "Save PDF as", core.stem(doc.path) + (
            "" if doc.photo() else " (edited)" if doc.dirty() else " (copy)"), write)

    def v_extract(self, doc, sel, cur):
        doc.at_slots(sel, cur)
        slots = sorted(doc.sel)
        name = core.stem(doc.path) + (" (page %d)" % (slots[0] + 1) if len(slots) == 1 else
                                      " (pages %d-%d)" % (slots[0] + 1, slots[-1] + 1))

        def write(dst):
            out = doc._compose()
            out.select(slots)
            out.save(dst, garbage=3, deflate=True)
            out.close()
            self.app.engine.send({"ev": "v_say", "id": doc.id, "say": "Saved %d page%s as %s" % (
                len(slots), "s" * (len(slots) != 1), os.path.basename(dst))})
        self._save(doc, "Save pages as", name, write)

    def v_convert(self, doc, action):
        """Hand this PDF to another tool."""
        self.app.do_tool(action)
        self.app.add_paths([doc.path])
        if doc.path in self.app.listbox.files:
            self.app.listbox.sel = [doc.path]

    # ----- pictures and what's on a page
    def v_page(self, doc, i, s):
        return {"img": doc.picture(i, s), "key": doc._key(i)}

    def v_thumb(self, doc, i, s):
        """A small page, with everything that's been added to it."""
        o = doc.pages[i]
        return {"img": picture_url(doc._dress(o, doc._picture(o, s), s))}

    def v_at(self, doc, i):
        """The page being looked at (kept, so it opens there next time)."""
        if 0 <= i < len(doc.pages):
            doc.cur = i

    def v_mark(self, doc, v, s):
        return doc.mark_picture(v, s)

    def v_words(self, doc, i):
        return [[round(r.x0, 1), round(r.y0, 1), round(r.x1, 1), round(r.y1, 1), w, "%d.%d" % ln]
                for r, w, ln in doc._page_words(doc.pages[i])]

    def v_links(self, doc, i):
        out = []
        for r, k in doc._page_links(doc.pages[i]):
            d = {"r": [r.x0, r.y0, r.x1, r.y1]}
            if k.get("uri"):
                d["uri"] = k["uri"]
            elif k.get("page", -1) in doc.pages:
                d["slot"] = doc.pages.index(k["page"])
            else:
                continue
            out.append(d)
        return out

    def v_link(self, uri):
        if uri.lower().startswith(("http://", "https://", "mailto:")):
            os.startfile(uri)

    def v_lines(self, doc, i):
        return [[round(v, 2) for v in ln] for ln in doc._page_lines(doc.pages[i])]

    def v_fields(self, doc, i):
        return doc.fields(i)

    def v_find(self, doc, q, a, b):
        """Matches on slots a to b, so a long PDF can be looked through in steps."""
        out = []
        for i in range(a, min(b, len(doc.pages))):
            p = doc.doc[doc.pages[i]]
            out += [[i, r.x0, r.y0, r.x1, r.y1] for r in
                    ((r * p.rotation_matrix).normalize() for r in p.search_for(q))]
        return out

    # ----- pages
    def v_do(self, doc, what, sel, cur, *args):
        """rotate, delete, move, undo, redo, blank, duplicate, trim, crop"""
        doc.at_slots(sel, cur)
        {"rotate": doc.rotate, "turn_others": doc.turn_others, "delete": doc.delete, "move": doc.move_to, "undo": doc.undo,
         "redo": doc.redo, "blank": doc.blank_page, "duplicate": doc.duplicate_pages,
         "trim": doc.trim, "crop": doc.crop_to}[what](*args)
        return {"sel": sorted(doc.sel), "cur": doc.cur}

    def v_put(self, doc, sel, cur, swap):
        """Another PDF's pages, after this one or in place of the chosen ones."""
        def go(paths):
            try:
                other = fitz.open(paths[0])
                if other.needs_pass or other.page_count < 1:
                    why = "it's locked with a password" if other.needs_pass else "it has no pages"
                    other.close()
                    raise ValueError(why)
            except Exception as e:
                return self.app.box("Couldn't use %s" % os.path.basename(paths[0]),
                                    core.error_words(e), "error")
            doc.at_slots(sel, cur)
            doc._with(other, swap)
            said, doc.said, doc.at = doc.said, "", None
            self.app.engine.send({"ev": "v_say", "id": doc.id, "say": said, "at": doc.cur,
                                  "sel": sorted(doc.sel)})
        self.app.ui["pick_files"]("Replace with pages from" if swap else "Insert pages from",
                                  [("PDF files", "*.pdf")], go)

    def v_numbers(self, doc, where, style):
        doc.numbers = {"where": where, "style": style} if where else None
        doc.say("Page numbers added. Save as… to keep them." if where else "Page numbers taken off.")

    def v_password(self, doc, pw):
        if pw == (doc.password or "") and doc.new_pw is None:
            return
        doc.new_pw = pw
        doc.say("Save as… to make the copy with the password." if pw else
                "Save as… to make a copy without a password.")

    # ----- added things
    def v_add(self, doc, m):
        return {"v": doc.add(m)}

    def v_change(self, doc, v, new):
        return {"v": doc.change(v, new)}

    def v_remove(self, doc, vs):
        doc.remove(vs)

    def v_edit_at(self, doc, i, x, y):
        return doc.edit_at(i, x, y)

    def v_edit_done(self, doc, n, text):
        doc.edit_done(n, text)

    def v_fill(self, doc, i, xref, value):
        doc.fill(i, xref, value)

    # ----- signatures
    def v_signatures(self):
        out = []
        for p in core.saved_signatures():
            try:
                with open(p, "rb") as f:
                    out.append({"path": p, "png": "data:image/png;base64," +
                                base64.b64encode(f.read()).decode()})
            except OSError:
                pass
        return {"kept": out, "fonts": len(core.script_fonts()),
                "name": self.app.settings.get("sign_name", ""),
                "keep": self.app.settings.get("sign_keep", True) is not False}

    def v_forget_signature(self, path):
        if path in core.saved_signatures():
            core.remove_signature(path)

    def _ink_url(self, im):
        if im is None:
            return None
        im.thumbnail((1400, 700))
        return picture_url(im)

    def v_sign_type(self, name, font, color):
        fonts = core.script_fonts()
        if not name.strip() or not fonts:
            return None
        return self._ink_url(core._ink_picture(core.typed_signature(name.strip(), fonts[font % len(fonts)]),
                                               color))

    def v_sign_draw(self, strokes, color, w, h):
        strokes = [[tuple(p) for p in s] for s in strokes if s]
        return self._ink_url(core._ink_picture(core.drawn_signature(strokes, color, (w, h)), color)
                             if strokes else None)

    def v_sign_photo(self):
        def go(paths):
            try:
                im = core.photo_signature(paths[0])
                url, why = self._ink_url(im), "" if im else "No signature found in that picture."
            except Exception:
                url, why = None, "That picture couldn't be opened."
            self.app.engine.send({"ev": "sign_photo", "img": url, "why": why})
        self.app.ui["pick_files"]("Picture of your signature", [(
            "Pictures", "*.png;*.jpg;*.jpeg;*.bmp;*.webp;*.gif;*.tif;*.tiff;*.heic")], go)

    def v_sign_keep(self, url, keep, name):
        """Used (or saved) a signature: keep it on this PC if that's wanted."""
        s = self.app.settings
        s["sign_keep"] = bool(keep)
        if name:
            s["sign_name"] = name
        core.save_settings(s)
        if keep and url:
            core.keep_signature(base64.b64decode(url.split(",")[-1]))

    # ----- printing
    def v_printers(self, doc):
        if not doc.doc.permissions & fitz.PDF_PERM_PRINT:
            raise Stop("This PDF's owner doesn't allow printing it.")
        names, usual = core.printers()
        last = self.app.settings.get("printer")
        now = last if last in names else usual or (names[0] if names else None)
        self.devmode = None
        return {"names": names, "now": now, "can": now and self.v_printer(now)}

    def v_printer(self, name):
        color, both, _ = core.printer_can(name)
        return {"color": color, "both": both}

    def v_print_setup(self, name):
        """The printer's own settings box."""
        def go(hwnd):
            import win32con
            import win32print
            h = win32print.OpenPrinter(name)
            try:
                dm = self.devmode or win32print.GetPrinter(h, 2)["pDevMode"]
                if win32print.DocumentProperties(hwnd, h, name, dm, dm, win32con.DM_IN_BUFFER |
                                                 win32con.DM_OUT_BUFFER | win32con.DM_IN_PROMPT) == 1:
                    self.devmode = dm
                    self.app.engine.send({"ev": "print_setup", "copies": max(1, dm.Copies),
                                          "color": dm.Color == 2, "both": dm.Duplex in (2, 3)})
            finally:
                win32print.ClosePrinter(h)
        self.app.ui["on_window"](go)

    def v_print(self, doc, which, ranges, cur, o, out=None):
        n = len(doc.pages)
        try:
            pages = [cur] if which == "This page" else list(range(n)) if which == "All" else \
                [i for a, b in core.parse_ranges(ranges, n) for i in range(a, b + 1)]
        except ValueError:
            return {"why": "Type the pages like 1-3, 5 (this PDF has %d)." % n}
        app = self.app
        app.settings["printer"] = o["printer"]
        core.save_settings(app.settings)
        fd, tmp = tempfile.mkstemp(suffix=".pdf", prefix="dropconvert-print-")
        os.close(fd)
        try:
            doc.write(tmp)
            with open(tmp, "rb") as f:
                data = f.read()
        finally:
            if os.path.exists(tmp):
                os.remove(tmp)
        password = doc.new_pw or doc.password
        o = dict(o, devmode=self.devmode)
        title = os.path.basename(doc.path)

        def work():
            err = None
            try:
                d = fitz.open(stream=data, filetype="pdf")
                if password:
                    d.authenticate(password)
                core.print_pdf(d, pages, o, title, out, lambda k, of: app.msgs.put(
                    ("printing", "Sending page %d of %d to the printer…" % (k, of))))
                d.close()
            except Exception as e:
                err = "" if getattr(e, "winerror", 0) in (1223, 63) else e
            app.msgs.put(("printed", (o["printer"], err)))
        app.converting = True
        app.printing = app.worker = threading.Thread(target=work, daemon=True)
        app.worker.start()
        return {"ok": True}

    # ----- reading a scan
    def v_read_scan(self, doc):
        if getattr(doc, "reading", False):
            raise Stop("Still reading this one…")
        todo = [o for o in dict.fromkeys(doc.pages) if core.needs_reading(doc.doc[o])]
        if not todo:
            raise Stop("This PDF already has text you can find and copy.")
        tmp, rev = tempfile.mkdtemp(prefix="dropconvert-ocr-"), doc.data_rev
        src = fitz.open(stream=doc.data, filetype="pdf")
        if doc.password is not None:
            src.authenticate(doc.password)
        jobs, found = [], []
        doc.reading = True

        def finish(got):
            doc.reading = False
            src.close()
            self._scan_read(doc, jobs, got, rev, tmp)

        def step():  # (a few pages at a time: drawn here, read on the side)
            if doc.data_rev != rev or not doc.doc:
                return finish([])
            if doc.busy():  # (an export is on: MuPDF does one thing at a time)
                return self.app.after(400, step)
            some = todo[len(found):len(found) + 6]
            pics = [(o, *core.scan_picture(src[o])) for o in some]

            def work():
                try:
                    got = core.read_pictures([im for _, im, _ in pics], tmp)
                except Exception as e:
                    got = e
                self.app.engine.post(lambda: done(got))

            def done(got):
                if isinstance(got, Exception):
                    return finish(got)
                jobs.extend((o, Size(im.size), s) for o, im, s in pics)
                found.extend(got)
                if len(found) == len(todo):
                    return finish(found)
                self.app.engine.send({"ev": "v_say", "id": doc.id, "say":
                                      "Read %d of %d pages…" % (len(found), len(todo))})
                step()
            threading.Thread(target=work, daemon=True).start()
        self.app.after(1, step)
        doc.say("Reading %d page%s…" % (len(todo), "s" * (len(todo) != 1)))

    def _scan_read(self, doc, jobs, found, rev, tmp):
        self_ = _ScanDoc(doc, rev)
        core.show_box, box = (lambda a, *b, **k: self.app.box(*b, **k)), core.show_box
        try:
            V._scan_read(self_, jobs, found, self_.want, tmp)
        finally:
            core.show_box = box
        said, doc.said = doc.said, ""
        self.app.engine.send({"ev": "v_say", "id": doc.id, "say": said or "Read"})


class Size:
    """Only a picture's size: the picture itself isn't kept."""

    def __init__(self, size):
        self.size = size


class _ScanDoc:
    """Lets the old `_scan_read` work on a Doc (it asks which tab it's in)."""

    def __init__(self, doc, rev):
        self.__dict__.update(_d=doc, tab=doc.id, want=(doc.id, rev))

    def __getattr__(self, k):
        return getattr(self._d, k)
