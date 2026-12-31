"""The app's tools with no window at all: the new app's own App (next/model.py), its news handled by update().

    from no_window import pc, new_app, wait
    app = new_app(); app.do_add([...]); app.do_tool("Merge PDFs"); app.do_export(); wait(app)
"""
import collections, os, queue, sys, time
import scratch
sys.path.insert(0, os.path.join(scratch.ROOT, "next"))
import dropconvert as pc
import model


def new_app():
    news = []
    e = model.Engine(news.append)  # (never started: update() does its jobs here instead)
    app = model.App(e, collections.defaultdict(lambda: lambda *a, **k: None))
    e.app, app.news = app, news
    model.patch(app)  # (its message and password boxes)
    return app


def update(app, secs=0.0):
    end = time.time() + secs
    while True:
        try:
            app.engine.jobs.get(timeout=0.02)()
        except queue.Empty:
            if time.time() >= end:
                return


def wait(app, until=None, secs=60):
    """Until an export (or whatever's asked) is done."""
    until, end = until or (lambda: not app.converting), time.time() + secs
    while time.time() < end:
        update(app)
        if until():
            return True
    return False


def boxes(app):
    return [(n["title"], n["body"]) for n in app.news if n["ev"] == "box"]
