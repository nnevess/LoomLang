"""three.py GENERATOR FIRST COUNT [JOBS]     three opinions on whole records: the evaluator, the reference and the model
that was written from the page alone (recmodel.py). GENERATOR: spread, record, or directed (FIRST and COUNT then choose
every COUNT-th case from FIRST on)."""

import collections
import concurrent.futures as cf
import json
import sys
import time

import both
import campaign
import directed
import generate
import recmodel


def three(name, data):
    out, bad = collections.Counter(), []
    for observer in both.OBSERVERS:
        new, reference = both.one(both.NEW, data, observer, 60), both.one(both.REFERENCE, data, observer, 60)
        if len(new[1]) > 4_000_000:
            out["left out, longer than 4 MB"] += 1
            continue
        try:
            model = recmodel.record(data, observer, 20_000)
        except recmodel.TooLong:
            out["left out, too long for the model"] += 1
            continue
        wanted = (2, b"") if "lines" not in model else (0, b"".join(line + b"\n" for line in model["lines"]))
        verdict = ("all three the same" if new[:2] == reference[:2] == wanted else "ONLY THE MODEL DIFFERS" if new[:2] == reference[:2]
                   else "ONLY THE EVALUATOR DIFFERS" if reference[:2] == wanted else "ONLY THE REFERENCE DIFFERS" if new[:2] == wanted else "THREE ANSWERS")
        out[f"{verdict} | exit {new[0]}"] += 1
        if verdict != "all three the same":
            bad.append((name, observer, verdict, both.explain(new, (wanted[0], wanted[1], b""))[:900], data.decode()))
    return out, bad


def job(args):
    generator, seed, profile = args
    out, bad = collections.Counter(), []
    for name, data in campaign.variants(generator, seed, profile):
        if data:
            o, b = three(f"{generator} {seed} {profile} {name}", data)
            out += o
            bad += b
    return out, bad


def single(item):
    return three(item[0], generate.encode(item[1]))


if __name__ == "__main__":
    generator, first, count = sys.argv[1], int(sys.argv[2]), int(sys.argv[3])
    jobs = int(sys.argv[4]) if len(sys.argv) > 4 else 3
    begin, out, bad = time.time(), collections.Counter(), []
    with cf.ProcessPoolExecutor(jobs) as pool:
        if generator == "directed":
            results = pool.map(single, [x for function in directed.CASES for x in function()][first::count], chunksize=8)
        else:
            results = pool.map(job, [(generator, s, p) for s in range(first, first + count) for p in ("a3a-pair", "a3b-pair")])
        for o, b in results:
            out += o
            bad += b
    print(f"three {generator} {first} {count}: {sum(out.values())} comparisons, {len(bad)} not the same, {time.time() - begin:.0f} s")
    for k, v in sorted(out.items()):
        print("  ", v, k)
    for b in bad[:4]:
        print(*b[:4], sep="\n")
