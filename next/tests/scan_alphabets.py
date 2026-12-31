"""Languages this PC's Windows can't read, with a stand-in for its reader: the right language is
asked for, and Russian, Greek, Chinese, Japanese, Korean and mixed pages come out as the same text."""
import tempfile; from scan_lang import *
from PIL import Image
bad = 0
def ok(n, x, note=""):
    global bad; bad += not x; print("ok   " if x else "FAIL ", n, "" if x else note)
SAY = {"ru-RU": "Отчёт охватывает все поставки между январём и мартом", "el-GR": "Η έκθεση καλύπτει όλες τις παραδόσεις μεταξύ Ιανουαρίου", "zh-Hans-CN": "本 报 告 涵 盖 一 月 至 三 月 的 所 有 交 付", "ja": "この 報 告 書 は す べ て の 配 達 を 含 み ま す", "ko": "이 보고서는 모든 배송을 다룹니다", "fr-FR": TEXT["fr"][:90]}
def boxes(t):
    out, x, y, n = [], 60, 200, 0
    for w in t.split():
        wide = sum(40 if ord(ch) > 0x2e7f else 20 for ch in w); gap = 4 if c._packed(w) else 14
        if x + wide > 900: x, y, n = 60, y + 64, n + 1
        out.append((w, x, y, wide, 40, n)); x += wide + gap
    return out
junk = [("Il", 60, 200, 40, 40, 0), ("0T", 160, 200, 40, 40, 0), ("ll|", 260, 200, 40, 40, 0), ("1", 300, 200, 9, 40, 0)]
asked = []
for tag, t in SAY.items():
    asked.clear(); c.ocr_languages = lambda: ["en-US", tag]
    def fake(pngs, lang="", tag=tag, t=t):
        asked.append(lang); return [(boxes(t) if lang == tag else (boxes(bare(t)) if tag == "fr-FR" else junk), 0) for _ in pngs]
    c.windows_ocr = fake; im = Image.new("L", (1700, 2200), 255); (w, turn, _), = c.read_pictures([im], tempfile.mkdtemp(dir=T)); ok("%s asked for, and used" % tag, tag in asked and " ".join(x[0] for x in w) == t, (asked, [x[0] for x in w][:6]))
    good, share = c._word_sense(w); ok("   counts as words", good >= 8 and share > .35, (good, share))
    d = fitz.open(); c._typed_page(d, -1, w, 0, (1700, 2200), 200 / 72); got = d[0].get_text(); want = t.replace(" ", "") if c._packed(t[0]) else t; ok("   typed out the same", got.split() == want.split() if not c._packed(t[0]) else got.replace("\n", "").replace(" ", "") == want and " " not in got.strip(), (got, want))
    p = d.new_page(); ok("   and put on the page unseen, for Find", c.put_words(p, w, 0, (1700, 2200), 200 / 72) == len(w) and (p.get_text().split() == t.split() or ord(t[0]) > 0x2e7f and "".join(p.get_text().split()) == "".join(t.split())), p.get_text()[:80])
ok("a language Windows lacks is named", c.scan_hint("pt") == "Portuguese" and c.scan_hint("fr") == "", (c.scan_hint("pt"), c.scan_hint("fr")))
ok("each language is told apart", [c.guess_language(t.split()) for t in TEXT.values()] == list(TEXT), [c.guess_language(t.split()) for t in TEXT.values()]); ok("a parts list isn't called a language", c.guess_language("M6 bolt 24 EA 0.15 A4-70 REF 1190".split()) == "")
ok("part numbers aren't mended", [c._mend_word(x, "pt") for x in ("A4-70", "B12C", "x86s", "ISO9001", "M6x20")] == ["A4-70", "B12C", "x86s", "ISO9001", "M6x20"], [c._mend_word(x, "pt") for x in ("A4-70", "B12C", "x86s", "ISO9001", "M6x20")]); print("alphabet fails", bad)
