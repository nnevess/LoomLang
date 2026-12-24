"""hunt.py [FAULT...]             which of the planted faults (faults.py) do the reviewer's own documents notice?
hunt.py check                 does the reference give the same as the evaluator on all of them?
hunt.py program PROGRAM...    does another program: a trial fix, a build for another machine?

A planted program is compared with the evaluator as it is, on whole records and exit codes: that evaluator gave the
same as the reference on every one of these documents. The documents: random programs of both generators with late
stops and refusals, with odd names and with huge grants, the directed ones, and a loop that forms 1,020 values. If no
document notices a fault, two calls follow: one with a wrong number of bytes, and one whose record is above 1 GiB."""

import concurrent.futures as cf
import hashlib
import os
import pickle
import sys
import time

import both
import campaign
import directed
import generate
import grants
import names
import shapes

FAULTS = both.WORK + "/faults"
STORE = both.WORK + "/hunt-documents.pickle"


def random_part(args):
    generator, seed, profile = args
    if generator == "names":
        found = names.variants(seed, profile)
    elif generator == "grants":
        found = [(name, generate.encode(doc)) for name, doc in grants.variants(seed, profile)]
    else:
        found = campaign.variants(generator, seed, profile)
    return [(f"{generator} {seed} {profile} {name}", data) for name, data in found if data]


def digest(program, data, observer):
    run = both.one(program, data, observer, 60)
    return run[0], hashlib.sha256(run[1]).hexdigest()[:16]


def expected(item):
    group, name, data = item
    return [(group, name, data, observer, digest(both.NEW, data, observer)) for observer in both.OBSERVERS]


def documents():
    if os.path.exists(STORE):
        return pickle.load(open(STORE, "rb"))
    items = []
    with cf.ProcessPoolExecutor(3) as pool:
        for generator, seeds in (("record", range(40000, 40020)), ("spread", range(9200000, 9200040)), ("names", range(52000, 52010)), ("grants", range(62000, 62008))):
            for part in pool.map(random_part, [(generator, s, p) for s in seeds for p in ("a3a-pair", "a3b-pair")]):
                items += [(generator, *x) for x in part]
        for function in directed.CASES:
            items += [("directed " + function.__name__, name, generate.encode(doc)) for name, doc in function()]
        items.append(("a long loop", "loop 510", generate.encode(shapes.shape("loop", 510))))
        out = [x for part in pool.map(expected, items, chunksize=8) for x in part]
    pickle.dump(out, open(STORE, "wb"))
    return out


def check(job):
    program, (group, name, data, observer, right) = job
    return digest(program, data, observer) == right


def last_calls(program):
    """The two calls that need no whole record: which of them ends in another way than it should?"""
    short, long = (generate.encode(shapes.shape("endless", n)) for n in (10, 1_000_000))
    if both.one(program, short, "ordinary", size=len(short) + 1)[:2] != (2, b""):
        return "the call with a wrong number of bytes"
    if both.one(program, long, "ordinary")[:2] != (3, b""):
        return "the call whose record is above 1 GiB"


def hunt(args):
    fault, chosen = args
    program = f"{FAULTS}/{fault}/loom-e3"
    if not os.path.exists(program):
        return fault, None
    docs = documents()
    found = {}
    for group in dict.fromkeys(d[0] for d in docs):
        members = [d for d in docs if d[0] == group]
        tried = 0
        for _, name, data, observer, right in members[:: max(1, len(members) // chosen)]:
            tried += 1
            if digest(program, data, observer) != right:
                found[group] = (tried, name, observer)
                break
        else:
            found[group] = (tried, None, None)
    if not any(name for _, name, _ in found.values()) and (call := last_calls(program)):
        found[call] = (1, call, "ordinary")
    return fault, found


if __name__ == "__main__":
    begin = time.time()
    docs = documents()
    print(len(docs), "comparisons are ready,", f"{time.time() - begin:.0f} s", flush=True)
    if sys.argv[1:2] in (["check"], ["program"]):
        with cf.ProcessPoolExecutor(3) as pool:
            for program in sys.argv[2:] or [both.REFERENCE]:
                same = sum(pool.map(check, [(program, d) for d in docs], chunksize=16))
                print(program, "gives the same in", same, "of", len(docs), f"{time.time() - begin:.0f} s", flush=True)
        sys.exit()
    import faults
    names = sys.argv[1:] or [f[0] for f in faults.FAULTS]
    with cf.ProcessPoolExecutor(3) as pool:
        for fault, found in pool.map(hunt, [(n, 400) for n in names]):
            if found is None:
                print(f"{fault}: NOT BUILT")
                continue
            by = [f"{g.replace('directed ', '')} after {t}" for g, (t, name, _) in found.items() if name]
            print(f"{'noticed' if by else 'NOT NOTICED'} | {fault} | {'; '.join(by)}", flush=True)
    print(f"{time.time() - begin:.0f} s")
