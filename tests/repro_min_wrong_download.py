"""4.45.16 repro: Install now on a Raspberry Pi copy from the .tar.gz said
"The update couldn't be prepared: not a gzip file". The download for a Linux
computer was always the .deb first, whatever this copy was installed from,
and the installer opens what it's given as a .tar.gz.
Prints BUG, or OK with --fixed. Nothing is contacted."""
import gzip
import sys

fixed = "--fixed" in sys.argv
RELEASE = {"eaveluxos_4.45.15_arm64.deb": b"!<arch>\ndebian-binary", "EaveLuxOS-Linux-aarch64.tar.gz": gzip.compress(b"the program")}


def download_for(exe):
    order = [".deb", ".tar.gz"]
    if fixed and not exe.startswith(("/opt/", "/usr/")):          # 4.45.16
        order.reverse()
    return next(n for ending in order for n in RELEASE if n.endswith(ending))


name = download_for("/home/john/eaveluxos/eaveluxos")
try:
    gzip.decompress(RELEASE[name])
    print("OK: a copy from the .tar.gz is given", name)
except gzip.BadGzipFile:
    print("BUG: The update couldn't be prepared: not a gzip file (it was given " + name + ")")
