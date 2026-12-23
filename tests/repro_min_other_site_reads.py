"""4.45.22 repro (audit): a page of another website, open in a browser on
the app computer, asks this app to read the controller. "This computer" is
trusted without a sign-in (the default), and reading needed nothing else,
so every such request went to the controller over the home network.
Prints BUG, or OK with --fixed. Nothing is contacted."""
import sys

fixed = "--fixed" in sys.argv
controller_reads = 0


def get(path, came_from, site):
    """The app's answer to a GET; site is the browser's Sec-Fetch-Site."""
    global controller_reads
    trusted = came_from == "127.0.0.1"           # this computer: no sign-in asked
    if not trusted:
        return 401
    if fixed and site in ("cross-site", "same-site"):
        return 403                               # 4.45.22: asked by another website's page
    if path == "/api/local?fresh=1":
        controller_reads += 1                    # a full read over the home network
    return 200


for _ in range(100):                             # the other page asks again and again
    get("/api/local?fresh=1", "127.0.0.1", "cross-site")
own = get("/api/local?fresh=1", "127.0.0.1", "same-origin")
print(f"{'BUG' if controller_reads > 1 else 'OK'}: another website's page caused {controller_reads - 1} "
      f"reads of the controller; the app's own page got {own}")
