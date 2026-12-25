"""Two starts of 8,000,001 bytes, made from ../starts/image-input.json: which byte does each model name, under each of its readings?
S12 of READING.md. The files would be too large for the repository."""
import os, sys
HERE = os.path.dirname(os.path.abspath(__file__))
sys.setrecursionlimit(100000)
from compare import load
base = open(os.path.join(HERE, "..", "starts", "image-input.json"), "rb").read().rstrip(b"\n")
N = 8_000_001
blanks = base + b" " * (N - len(base))
long = base.replace(b'"batch":"B"', b'"batch":"' + b"B" * (N - len(base) + 1) + b'"', 1)
texts = {"blanks after the last brace": blanks, "a long batch": long}
for k, d in texts.items(): assert len(d) == N, len(d)
for who, name in (("one", "reader-too-long"), ("two", "too-long"), ("three", None)):
    m = load(os.path.join(HERE, who), "x" + who)
    for v in {"one": ("first-byte-too-many", "shortest-completion", "no-byte"), "two": ("byte", "strict", "no-byte"), "three": (None,)}[who]:
        if name: m.CHOICES[name] = v
        for k, d in texts.items():
            r = m.record(d, "ordinary", 100)
            print(f'{who}, reading {v or "as it stands"} | {k} | exit {r["exit"]}, {len(r["lines"])} lines, byte {r.get("byte")}')
