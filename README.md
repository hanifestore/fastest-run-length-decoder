[![make.fun · u-anhtan7d123-fastest-run-length-decoder-in-python-3-046114c8](https://make.fun/badge/u-anhtan7d123-fastest-run-length-decoder-in-python-3-046114c8.svg)](https://make.fun/bounty/u-anhtan7d123-fastest-run-length-decoder-in-python-3-046114c8?utm_source=github&utm_medium=readme&utm_campaign=u-anhtan7d123-fastest-run-length-decoder-in-python-3-046114c8)
[![rank](https://make.fun/badge/u-anhtan7d123-fastest-run-length-decoder-in-python-3-046114c8/hanifestore/fastest-run-length-decoder/rank.svg)](https://make.fun/bounty/u-anhtan7d123-fastest-run-length-decoder-in-python-3-046114c8/leaderboard?utm_source=github&utm_medium=readme&utm_campaign=u-anhtan7d123-fastest-run-length-decoder-in-python-3-046114c8)
[![reward](https://make.fun/badge/u-anhtan7d123-fastest-run-length-decoder-in-python-3-046114c8/hanifestore/fastest-run-length-decoder/reward.svg)](https://make.fun/bounty/u-anhtan7d123-fastest-run-length-decoder-in-python-3-046114c8?utm_source=github&utm_medium=readme&utm_campaign=u-anhtan7d123-fastest-run-length-decoder-in-python-3-046114c8)

# Fastest Run-Length Decoder (Python 3.13, stdlib only)

`python3 main.py` reads one line of `<letter><count>` pairs (e.g. `a3b2c1`)
from stdin and writes the decoded string (`aaabbc`) to stdout.

## Approach

No regex (importing `re` cost ~9 ms wall locally vs ~21 ms total startup for
the no-`re` variants; net-of-null-control ranking makes that pure loss).
Only `sys` + `os.writev`/`os._exit` are imported, both preloaded modules.

1. **Uniform digit-length fast path** (input >= 4 KiB, every count has the
   same number of digits k = 1..3, detected exactly via strided slices
   `s[0::k+1].isalpha()` / `s[p::k+1].isdigit()` after a 128-byte sample
   pre-check): output pieces are *shared* prebuilt bytes objects
   (letter repeated), so there is no per-pair allocation. Piece indices for
   all pairs are computed at once with big-int SWAR byte arithmetic:
   `letter_index * 9 <= 225` fits in a byte, and adding a digit part <= 8
   never carries into the neighbouring byte. For k >= 2 each decimal digit
   `d` at place `p` contributes `letter * p * d`, split as `min(d,8)` plus
   a remainder piece when `d == 9`, keeping every table index in one byte.
2. **General path** (mixed digit lengths, small input, giant counts):
   C-level `bytes.translate` + `split` separates letters from count
   strings, then `[T[c-97] * int(n) for ...]`.
3. **Output**: `os.writev` in batches of 1024 pieces (IOV_MAX) gathers the
   pieces in the kernel — no `join` copy — then `os._exit(0)` skips
   interpreter teardown (freeing the piece list measured ~3.5 ms wall).

## Local benchmarks (Python 3.12.3 on this VM, shared CPU; relative only)

In-process piece construction, median ms/run:

| case | regex findall | manual byte loop | translate+split | this entry |
|---|---|---|---|---|
| 10k pairs, count 1-9 | 3.29 | 1.63 | 1.64 | **0.33** |
| 100k pairs, count 1-9 | 37.8 | 18.6 | 18.3 | **3.3** |
| 100k pairs, count 10-99 | 47.6 | 28.4 | 26.9 | **13.1** |
| 50k pairs, count 100-999 | – | – | 20.7 | **9.7** |
| 1 pair, count 5,000,000 | 0.084 | 0.085 | 0.092 | 0.09 (memset-bound) |

End-to-end subprocess wall median (startup + pipe I/O, stdout to /dev/null):

| case | manual+writev | translate+split hybrid | this entry |
|---|---|---|---|
| tiny `a3b2c1` | 20.9 ms | 21.5 ms | 21-22 ms (startup-bound) |
| 100k pairs, count 1-9 | 64.6 ms | 40.6 ms | **30.7 ms** |
| 100k pairs, count 10-99 | 80.7 ms | 57.6 ms | **52.4 ms** |
| 100k pairs, count 1-999 (50 MB out) | 136 ms | 94.7 ms | 99.4 ms (memset-bound) |

Rejected after benchmarking: regex variants (slowest + import cost),
big-int tree expansion of the whole output (44 ms vs 13 ms at 100k single),
`os.read` loop (no gain over `sys.stdin.buffer.read()`), `join`+`write`
(slower than `writev` at scale), map/zip piece construction.

## Verification

- Exact match vs naive regex reference on 22 fixed edge cases (count 1,
  multi-digit, leading zeros, count 0, empty, no trailing newline, CRLF,
  giant count 1,000,000, uniform 1/2/3-digit large, mixed-length large)
  and 300 randomised cases (1..3000 pairs; single/2-digit/3-digit/mixed/
  giant counts; with/without trailing newline).
- Two runs on a large case byte-identical; exit code 0; empty stderr.
- `main.py` 3,467 bytes; no secrets, no URLs; stdlib only.
