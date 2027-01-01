"""Makes the pages for searches (heic-to-jpg.html and so on) from index.html, and sitemap.xml. Each one is the whole app, opened on
the right tool. Run it again after any change to index.html: python tools/pages.py   (--check: only says whether they're up to date)"""
import html, json, os, re, sys
W = os.path.dirname(os.path.dirname(os.path.abspath(__file__))); SITE = "https://dropconvert.github.io/"
# file: (tool, how it's set, heading, title in a search, what it does; heading and text are in words.js too)
PAGES = {
    "heic-to-jpg": ("images", {"type": "jpg"}, "HEIC to JPG", "HEIC to JPG converter: free, no upload", "Turn iPhone photos into JPGs that open anywhere, one or many at a time."),
    "heic-to-pdf": ("photos", {}, "HEIC to PDF", "HEIC to PDF converter: free, no upload", "Put iPhone photos into one PDF, in the order you like."),
    "jpg-to-pdf": ("photos", {}, "JPG to PDF", "JPG to PDF converter: free, no upload", "Put photos and pictures into one PDF, with the page size you pick."),
    "pdf-to-jpg": ("images", {"type": "jpg"}, "PDF to JPG", "PDF to JPG converter: free, no upload", "Turn every page of a PDF into a sharp picture, or only the pages you pick."),
    "webp-to-png": ("images", {"type": "png"}, "WebP to PNG", "WebP to PNG converter: free, no upload", "Turn WebP pictures into PNGs, with see-through parts kept."),
    "resize-image": ("images", {"side": "exact"}, "Resize a photo", "Resize image to exact pixels: free, no upload", "Make a photo an exact size in pixels, like 600 × 600 for a form or a profile."),
    "compress-image": ("images", {"max": "own", "own": "200", "unit": "KB"}, "Compress a photo", "Compress image to 200 KB or less: free, no upload", "Make a photo smaller than 200 KB, or the size a form asks for."),
    "merge-pdf": ("merge", {}, "Merge PDF", "Merge PDF files: free, no upload", "Join PDFs into one, in the order you like."),
    "split-pdf": ("split", {}, "Split PDF", "Split PDF: take out pages, free, no upload", "Take out the pages you want, or turn every page into its own PDF."),
    "compress-pdf": ("compress", {}, "Compress PDF", "Compress PDF: under 5, 10 or 25 MB, free", "Make a PDF smaller, or small enough for an email. Text stays sharp."),
    "sign-pdf": ("edit", {}, "Sign PDF", "Sign PDF: free, no account, no upload", "Draw your signature, or use a picture of it, and put it on the page."),
    "pdf-to-text": ("text", {}, "PDF to text", "PDF to text: free, no upload", "Get the words out of a PDF, to copy or save."),
    "video-to-gif": ("video", {"make": "gif"}, "Video to GIF", "Video to GIF: free, no watermark, no upload", "Pick the part you want and turn it into a GIF."),
    "open-rar": ("zip", {}, "Open RAR, 7Z and ZIP", "Open RAR, 7Z and ZIP files online: free, no upload", "See what's inside and take out the files you need."),
}
# the tools' own addresses (LINKS in app.js): the app itself, under another name
TOOLS = ["pdf", "convert", "merge", "split", "compress", "text", "password", "zip", "video", "edit-pdf", "quick"]
NOTE = "<!doctype html>\n<!-- Made from index.html by tools/pages.py: change that, not this. -->\n"
MORE = "Free, with no account and no ads. It runs in your browser, so your files are never uploaded."
def page(name):
    at, put, head, title, text = PAGES[name]; url = SITE + name + ".html"; desc = text + " " + MORE; s = open(os.path.join(W, "index.html"), encoding="utf-8", newline="").read().replace("\r\n", "\n"); q = lambda t: html.escape(t, quote=True)
    def sub(a, b):
        nonlocal s; s, n = re.subn(a, lambda m: b, s, flags=re.S); assert n == 1, (name, a, n)
    sub(r'<html lang="en">', '<html lang="en" data-page="%s">' % q(json.dumps({"at": at, "set": put, "head": head, "text": text}))); sub(r"<title>.*?</title>", "<title>%s</title>" % q(title)); sub(r'<meta name="description" content="[^"]*">', '<meta name="description" content="%s">' % q(desc)); sub(r'<link rel="canonical" href="[^"]*">', '<link rel="canonical" href="%s">' % url)
    sub(r'<meta property="og:url" content="[^"]*">', '<meta property="og:url" content="%s">' % url); sub(r'<meta property="og:title" content="[^"]*">', '<meta property="og:title" content="%s">' % q(title)); sub(r'<meta property="og:description" content="[^"]*">', '<meta property="og:description" content="%s">' % q(desc))
    sub(r"<body>\n", "<body>\n<main><h1>%s</h1><p>%s</p><p>%s</p></main>\n" % (q(head), q(text), q(MORE))); return s.replace("<!doctype html>\n", "<!doctype html>\n<!-- Made from index.html by tools/pages.py: change that, not this. -->\n", 1)
def everything():
    app = open(os.path.join(W, "index.html"), encoding="utf-8", newline="").read().replace("\r\n", "\n").replace("<!doctype html>\n", NOTE, 1); assert not set(TOOLS) & set(PAGES)
    out = {n + ".html": page(n) for n in PAGES}; out.update({n + ".html": app for n in TOOLS}); out["sitemap.xml"] = '<?xml version="1.0" encoding="UTF-8"?>\n<urlset xmlns="http://www.sitemaps.org/schemas/sitemap/0.9">\n' + "".join("  <url><loc>%s</loc></url>\n" % (SITE + n) for n in [""] + [n + ".html" for n in PAGES]) + "</urlset>\n"; return out
if __name__ == "__main__":
    old = [n for n, t in everything().items() if not os.path.exists(os.path.join(W, n)) or open(os.path.join(W, n), encoding="utf-8", newline="").read() != t]
    if "--check" in sys.argv: print("not up to date: " + ", ".join(old) if old else "up to date"); sys.exit(bool(old))
    for n, t in everything().items(): open(os.path.join(W, n), "w", encoding="utf-8", newline="").write(t)
    print("%d made, %d changed" % (len(PAGES) + len(TOOLS) + 1, len(old)))
