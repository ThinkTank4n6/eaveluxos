"""4.43.3 (Len's controller, Dec 6): newer firmware keeps a built-in effect's
pattern in 32 bytes, not 182. Reading every record as 182 bytes runs out of
answer ("5 short"). Prints BUG or OK; --fixed reads each record by its kind.
No network: the answer is built here, with made-up patterns."""
import sys

def rec(pid, kind):            # id, 25-byte name, kind, mode, speed, brightness, 2 more; colors only for kind 2
    head = bytes([pid]) + b"P%d" % pid + bytes(25 - len(b"P%d" % pid)) + bytes([kind, 0, 128, 255, 83, 1])
    return head + (bytes(150) if kind == 2 else b"")

kinds = [2, 2, 1, 1, 2, 1, 1, 1, 2, 1]                      # 6 built-in effects among 10
d = bytes(22) + bytes([len(kinds)]) + b"".join(rec(i + 1, k) for i, k in enumerate(kinds)) + bytes(13)

def read(d, fixed):
    pos, ids = 23, []
    for _ in range(d[22]):
        size = 32 if fixed and d[pos + 26] == 1 else 182
        if pos + size > len(d): return None
        ids.append(d[pos]); pos += size
    return ids

got = read(d, "--fixed" in sys.argv)
print("OK: all %d patterns read" % len(got) if got == list(range(1, 11)) else "BUG: the answer looks %s" % ("short" if got is None else "garbled"))
