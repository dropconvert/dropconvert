"""Opens DropConvert's phone page on this computer: http://localhost:8124 (Ctrl+C stops it)."""
import os, sys, time, webbrowser
sys.dont_write_bytecode = True
sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "tests"))
from drive import serve
s = serve(8124); print("http://localhost:8124   (Ctrl+C stops it)")
if "--quiet" not in sys.argv: webbrowser.open("http://localhost:8124")
try:
    while True: time.sleep(1)
except KeyboardInterrupt: pass
