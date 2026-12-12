"""4.45.7 repro (a contributor on Windows, Dec 12): a browser that goes away
mid-answer is ConnectionAbortedError (WinError 10053) on Windows. Only broken
pipe and reset were expected, so every one was logged as "GET ... failed"
with a traceback. Prints BUG, or OK with --fixed. One request to a server on
this computer; nothing else is contacted."""
import logging, os, shutil, sys, tempfile, threading, urllib.request
from pathlib import Path
from unittest import mock
sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), ".."))
from http.server import BaseHTTPRequestHandler
from eaveluxos.server import App, make_server

d = Path(tempfile.mkdtemp())
app = App(d, start=False)
srv = make_server(app, "127.0.0.1", 0)
srv.handle_error = lambda *a: None          # (the stand-in error below isn't this script's subject)
threading.Thread(target=srv.serve_forever, daemon=True).start()
seen = []
h = logging.Handler(); h.emit = lambda r: seen.append(r.getMessage()) if r.levelno >= logging.ERROR else None
logging.getLogger().addHandler(h)
# as 4.45.6 saw it: an error it didn't expect. (Not OSError(10053, ...): on Windows Python
# makes that a ConnectionAbortedError by itself, and this printed OK there: 4.45.8.)
gone = OSError("aborted") if "--fixed" not in sys.argv else ConnectionAbortedError(10053, "aborted")
with mock.patch.object(BaseHTTPRequestHandler, "end_headers", side_effect=gone):
    try:
        urllib.request.urlopen(f"http://127.0.0.1:{srv.server_address[1]}/api/status", timeout=10).read()
    except Exception:
        pass
srv.shutdown(); srv.server_close(); app.store.close(); shutil.rmtree(d, ignore_errors=True)
print("BUG: logged as an error: " + seen[0] if seen else "OK: a client that went away isn't an error")
