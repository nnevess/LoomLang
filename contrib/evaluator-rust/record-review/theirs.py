"""theirs.py [FAULT...]     which of the reviewer's planted faults (faults.py) does ../compare/record.py notice?
theirs.py cases         only makes the cases, counts them by group and kind, and says how far they reach

The cases are those of record.py, made with its own functions as its main() does and with as many programs (500). A
planted program is judged as record.py judges one: by the runner of the edition, by the record that is too long, and
by the cases until one of them differs. Left out is only what record.py does with its own planted bugs."""

import collections
import json
import os
import pickle
import random
import re
import sys
import time
from multiprocessing import Pool, set_start_method
from pathlib import Path

import both

os.environ["LOOM_RUST"], os.environ["LOOM_REFERENCE"] = both.NEW, both.REFERENCE
sys.path.insert(0, both.CRATE + "/compare")
import evaluators
import faults
import record
from generate import Generator

# record.py seeds a part of its choices with the printed name of this class, and there it stands in the main script.
Plain = record.Plain
Plain.__module__ = "__main__"
STORE = both.WORK + "/theirs-cases.pickle"
FAULTS = both.WORK + "/faults"


def cases(programs=500):
    if os.path.exists(STORE):
        return pickle.load(open(STORE, "rb"))
    found, runs = record.stored()
    jobs = [("elsewhere", document, i) for i, (_, document) in enumerate(record.elsewhere())]
    for group, generator in (("random", Generator), ("plain", Plain)):
        for profile in ("a3a-pair", "a3b-pair"):
            jobs += [(group, None, (seed, profile, generator)) for seed in range(programs)]
    with Pool(3) as pool:
        found += pool.map(record.answered, record.special(), chunksize=1)
        for some in pool.imap(record.ended, runs, chunksize=1):
            found += some
        for some in pool.imap(record.compared, jobs, chunksize=8):
            found += some
    random.Random(0).shuffle(found)
    pickle.dump(found, open(STORE, "wb"))
    return found


def reach():
    """How far a get goes, how deep a head fails and how long a natural is, in the right records of the cases."""
    fields, depths, digits, left_out = collections.Counter(), collections.Counter(), [0], 0
    for *_, (_, record_, _) in ALL_CASES:
        if len(record_) > 30_000_000:
            left_out += 1
            continue
        fields.update(int(x) for x in re.findall(rb'"access":"field-slot","index":(\d+)', record_))
        depths.update((int(x), why.decode()) for x, why in re.findall(rb'"payload_depth":(\d+),"reason":"([a-z-]+)"', record_))
        digits += [max(map(len, re.findall(rb'(?<![0-9a-zA-Z"])\d+', record_)), default=0)]
    print("fields that a get takes, counted from zero:", sorted(fields.items()))
    print("depths at which a head fails:", sorted(depths.items()))
    print("decimal digits of the longest number:", max(digits), "| records of more than 30 MB, left out here:", left_out)


def judge(job):
    program, i = job
    return record.judge((program, ALL_CASES[i]))


def quietly(check):
    saved, sys.stdout = sys.stdout, open(os.devnull, "w")
    try:
        return check()
    finally:
        sys.stdout = saved


def main():
    global ALL_CASES
    begin = time.time()
    ALL_CASES = cases()
    print(len(ALL_CASES), "cases of record.py,", f"{time.time() - begin:.0f} s", flush=True)
    names = sys.argv[1:] or [f[0] for f in faults.FAULTS]
    if names == ["cases"]:
        for (group, kind), n in sorted(collections.Counter((c[0], c[4]) for c in ALL_CASES).items()):
            print(f"{n:6} {group}: {kind}")
        reach()
        return
    # The workers are forked now, so they have the cases already.
    with Pool(int(os.environ.get("JOBS", 3))) as pool:
        for name in names:
            program = Path(both.NEW if name == "none" else f"{FAULTS}/{name}/loom-e3")
            by, tried = "", 0
            while not by and tried < len(ALL_CASES):
                more = range(tried, min(3 * tried + 64, len(ALL_CASES)))
                right = pool.map(judge, [(program, i) for i in more], chunksize=8)
                tried = more.stop
                if not all(right):
                    first = next(i for i, passed in zip(more, right) if not passed)
                    by = f"by {right.count(False)} of the {len(more)} cases up to {tried}, first {ALL_CASES[first][0]}: {ALL_CASES[first][4]}"
            if not by:
                evaluators.RUST = program
                by = "" if quietly(record.judged) else "by run.py alone"
                by = by or ("" if quietly(record.leaves_out_a_long_record) else "by the record that is too long alone")
            print(f"{'noticed' if by else 'NOT NOTICED'} | {name} | {by}", flush=True)
    print(f"{time.time() - begin:.0f} s")


if __name__ == "__main__":
    set_start_method("fork")  # the workers find the cases in the memory that they get from here
    main()
