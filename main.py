import sys
from os import writev, _exit

d = sys.stdin.buffer.read()
s = d[:-1] if d[-1:] == b"\n" else d
T = [b"a", b"b", b"c", b"d", b"e", b"f", b"g", b"h", b"i", b"j", b"k", b"l", b"m",
     b"n", b"o", b"p", b"q", b"r", b"s", b"t", b"u", b"v", b"w", b"x", b"y", b"z"]
out = None

# Fast path: every count has the same number of digits k (1..3), input large
# enough to amortise building shared piece tables.  Pieces are shared bytes
# objects (letter repeated), so no per-pair allocation; piece indices are
# computed for all pairs at once with big-int (SWAR) byte arithmetic:
# letter index * 9 fits in a byte (<=225) and adding a digit value <=8
# never carries into the neighbouring byte.
if len(s) >= 4096:
    IDX9 = bytes.maketrans(b"abcdefghijklmnopqrstuvwxyz",
                           bytes(i * 9 for i in range(26)))
    for k in (1, 2, 3):
        if len(s) % (k + 1):
            continue
        t = s[:128]
        if not (t[0::k + 1].isalpha()
                and all(t[p::k + 1].isdigit() for p in range(1, k + 1))):
            continue
        e = s[0::k + 1]
        digs = [s[p::k + 1] for p in range(1, k + 1)]
        if not (e.isalpha() and all(g.isdigit() for g in digs)):
            continue
        n = len(e)
        L9 = int.from_bytes(e.translate(IDX9), "big")
        if k == 1:
            if 48 in digs[0]:  # count 0: fall through to general path
                break
            DIGM1 = bytes.maketrans(b"123456789", bytes(range(9)))
            P = [c * m for c in T for m in range(1, 10)]
            idx = (L9 + int.from_bytes(digs[0].translate(DIGM1), "big")
                   ).to_bytes(n, "big")
            out = list(map(P.__getitem__, idx))
        else:
            # Each decimal digit d at place p contributes letter*p*d, split
            # as min(d,8) + (1 if d==9) so table index letter*9+part fits
            # in one byte (part <= 8).
            DMIN = bytes.maketrans(b"0123456789",
                                   bytes([0, 1, 2, 3, 4, 5, 6, 7, 8, 8]))
            DREST = bytes.maketrans(b"0123456789", bytes([0] * 9 + [1]))
            lists = []
            for pos, g in enumerate(digs):
                place = 10 ** (k - 1 - pos)
                P = [c * (place * m) for c in T for m in range(9)]
                idx = (L9 + int.from_bytes(g.translate(DMIN), "big")
                       ).to_bytes(n, "big")
                lists.append(list(map(P.__getitem__, idx)))
                if 57 in g:
                    idx = (L9 + int.from_bytes(g.translate(DREST), "big")
                           ).to_bytes(n, "big")
                    lists.append(list(map(P.__getitem__, idx)))
            out = [None] * (n * len(lists))
            for j, lst in enumerate(lists):
                out[j::len(lists)] = lst
        break

if out is None:
    # General path (mixed digit lengths, small input, giant counts):
    # C-level translate/split to separate letters from count strings.
    SPACE = bytes.maketrans(b"abcdefghijklmnopqrstuvwxyz", b" " * 26)
    letters = d.translate(None, b"0123456789\n\r")
    counts = d.translate(SPACE).split()
    out = [T[c - 97] * int(n) for c, n in zip(letters, counts)]

# writev gathers the pieces in the kernel: no join copy.  Batches of 1024
# respect IOV_MAX.  _exit skips interpreter teardown (freeing the piece
# list); all output is already written synchronously by writev.
for i in range(0, len(out), 1024):
    writev(1, out[i:i + 1024])
_exit(0)
