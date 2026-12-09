"""Find a commit object whose id starts with the 7 hex digits given (a second commit with the same abbreviation)."""
import hashlib, sys, multiprocessing as mp
PREFIX = sys.argv[1].lower(); TREE = sys.argv[2]
HEAD = (f"tree {TREE}\nauthor x <x@example.org> 1700000000 +0000\ncommitter x <x@example.org> 1700000000 +0000\n\nnonce ").encode()
def work(k):
    body_len = len(HEAD) + 12 + 1
    base = hashlib.sha1(b"commit %d\0" % body_len + HEAD)
    want = bytes.fromhex(PREFIX[:6]); nib = PREFIX[6]
    n = k
    while True:
        h = base.copy(); nonce = b"%012d\n" % n; h.update(nonce); d = h.digest()
        if d[:3] == want and "%x" % (d[3] >> 4) == nib:
            return (HEAD + nonce).decode()
        n += 4
if __name__ == "__main__":
    with mp.Pool(4) as p:
        for r in p.imap_unordered(work, range(4)):
            open("collision.txt", "w").write(r); print("found"); p.terminate(); break
