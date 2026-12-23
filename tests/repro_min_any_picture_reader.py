"""4.45.29 repro: an uploaded house photo was handed to whichever of the
image library's forty-odd readers claimed it. Nearly all of that
library's published security faults are in the readers for old and rare
kinds of picture (PSD, TIFF, BMP...), which no house photo is. Prints
BUG, or OK with --fixed. Nothing is contacted."""
import sys

fixed = "--fixed" in sys.argv
READERS = {b"\xff\xd8\xff": "JPEG", b"\x89PNG": "PNG", b"RIFF": "WEBP", b"8BPS": "PSD", b"II*\x00": "TIFF", b"BM": "BMP"}
ALLOWED = ("JPEG", "PNG", "WEBP")


def reader_for(upload: bytes):
    for magic, name in READERS.items():
        if upload.startswith(magic) and (not fixed or name in ALLOWED):
            return name
    return None        # "this computer couldn't read that photo": the browser shrinks it instead


reached = [reader_for(u) for u in (b"8BPS crafted", b"II*\x00 crafted", b"BM crafted")]
ok = reader_for(b"\xff\xd8\xff a photo") == "JPEG"
print(f"{'BUG' if any(reached) else 'OK'}: crafted uploads reached the readers {[r for r in reached if r] or 'of nothing'}; "
      f"a JPEG is {'still read' if ok else 'NOT read'}")
