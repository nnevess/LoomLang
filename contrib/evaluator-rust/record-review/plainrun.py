"""plainrun.py PART FIRST COUNT      the run without a record: 22c0fe1 against 8ca32ea, output, messages and exit codes.
PART: documents (the 434 sealed ones and the examples), random (my two generators), bytes (texts with a fault), lines (command lines)"""

import collections
import concurrent.futures as cf
import glob
import json
import os
import random
import subprocess
import sys
import time

import both
import generate
import recgen

OLD, NEW, ROOM = both.OLD, both.NEW, both.ROOT
OPTIONS = [[], ["--linked-exact"], ["--result-limit", "0"], ["--memory-limit", "0"], ["--linked-exact", "--memory-limit", "1", "--result-limit", "1"]]


def run(program, arguments, data=b"", shown="loom-e3"):
    done = subprocess.run([shown, *arguments], executable=program, input=data, capture_output=True, timeout=100)
    return done.returncode, done.stdout, done.stderr


def pair(arguments, data=b""):
    a, b = run(OLD, arguments, data), run(NEW, arguments, data)
    return a == b, a, b


def job(item):
    kind, name, data = item
    if data is None:
        data = {"spread": lambda p, s: generate.make(s, p)[0], "record": lambda p, s: generate.encode(recgen.make(s, p))}[kind](*name)
    out, bad = collections.Counter(), []
    for options in OPTIONS:
        same, a, b = pair(options, data)
        end = json.loads(a[1])["end"] if a[1] else a[2].split(b":")[0].decode("utf-8", "replace")
        out[f"{'same' if same else 'DIFFERENT'} | exit {a[0]} | {end}"] += 1
        if not same:
            bad.append((str(name), options, str(a)[:300], str(b)[:300]))
    return out, bad


def faults(first, count):
    """Sealed documents with one byte changed, left out or put in."""
    paths = sorted(glob.glob(ROOM + "/compiler/m2/editions/E3/tests/documents/*.json"))
    for seed in range(first, first + count):
        rng = random.Random(f"byte/{seed}")
        data = bytearray(open(rng.choice(paths), "rb").read())
        for _ in range(rng.choice([1, 1, 2])):
            i = rng.randrange(len(data))
            way = rng.random()
            if way < 0.4:
                data[i] = rng.choice(b'"{}[],:0123456789\\ \n\t\x00\x7f\x80\xc3\xffanuelx')
            elif way < 0.7:
                del data[i:i + rng.choice([1, 1, 2, 9])]
            else:
                data[i:i] = rng.choice([b'"', b",", b"[", b"}", b"0", b"\xe2\x80\xa8", b"null", b"\xef\xbb\xbf", b" ", b"1e5"])
        yield "bytes", seed, bytes(data)


def lines():
    doc = ROOM + "/compiler/m2/editions/E3/mixed/MixA.json"
    data = open(doc, "rb").read()
    size = str(len(data))
    cases = [[doc], [doc, "--linked-exact"], ["--linked-exact", doc], [], ["-"], ["--"], ["--help"], [doc, "--help"], ["--nope"], [doc, doc], ["--memory-limit"], ["--memory-limit", "x"],
             ["--memory-limit", "-1"], ["--memory-limit", "4294967296"], ["--memory-limit", "4294967295", doc], ["--result-limit"], ["--result-limit", ""], ["--result-limit", "5", "--memory-limit", "5", doc],
             ["--memory-limit", "+5", doc], ["--memory-limit", " 5", doc], ["--memory-limit=5", doc], ["/nowhere"], ["/tmp"], [""], ["--linked-exact", "--linked-exact", doc], ["ordinary"], ["linked-exact"], ["program-stdin"],
             ["k", "ordinary"], ["k", "ordinary", "program-stdin"], ["k", "ordinary", "program-stdin", size], ["k", "linked-exact", "program-stdin", size], ["k", "ordinary", "program-stdin", size, "x"], ["k", "Ordinary", "program-stdin", size],
             ["k", "ordinary", "program", "7b7d"], ["k", "ordinary", "program-stdin", "0"], ["--linked-exact", "ordinary", "program-stdin", size], ["k", "ordinary", "program-stdin", "--help"], ["ordinary", "program-stdin", size],
             [b"\xff\xfe"], ["k", b"\xff", "program-stdin", size], ["--memory-limit", b"\xff"], ["-h"], ["--version"], ["--memory-limit", "5", "--memory-limit", "6", doc]]
    for arguments in cases:
        same, a, b = pair(arguments, data)
        shown = [x if isinstance(x, str) else repr(x) for x in arguments]
        print("same     " if same else "DIFFERENT", [x.replace(ROOM, "") for x in shown], "" if same else f"\n      old {a[0]} {len(a[1])} bytes {a[2][:70]!r}\n      new {b[0]} {len(b[1])} bytes {b[2][:70]!r}")


def main():
    part, first, count = sys.argv[1], int(sys.argv[2]), int(sys.argv[3])
    if part == "lines":
        return lines()
    if part == "documents":
        paths = sorted(glob.glob(ROOM + "/compiler/m2/editions/E3/**/*.json", recursive=True) + glob.glob(ROOM + "/examples/**/*.json", recursive=True))
        items = [("file", os.path.relpath(p, ROOM), open(p, "rb").read()) for p in paths]
    elif part == "bytes":
        items = faults(first, count)
    else:
        items = [(g, (p, s), None) for s in range(first, first + count) for p in ("a3a-pair", "a3b-pair") for g in ("spread", "record")]
    items = list(items)
    if not items:
        sys.exit("nothing to compare")
    begin, kinds, bad, n = time.time(), collections.Counter(), [], 0
    with cf.ProcessPoolExecutor(3) as pool:
        for out, wrong in pool.map(job, items, chunksize=16):
            n += 1
            kinds += out
            bad += wrong
    print(f"{part} {first} {count}: {n} documents, {sum(kinds.values())} pairs of runs, {len(bad)} different, {time.time() - begin:.0f} s")
    for k, v in sorted(kinds.items()):
        print("  ", v, k)
    for b in bad[:5]:
        print(b)


if __name__ == "__main__":
    main()
