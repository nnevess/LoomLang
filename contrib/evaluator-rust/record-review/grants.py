"""grants.py FIRST COUNT [JOBS]     whole records with grants that pass 2^64 and 2^128 in the middle of the run, with
visits of the selection and of the stop at and above 2^64, and with stops at events that are not covered. Both
observers, against the reference."""

import collections
import concurrent.futures as cf
import json
import random
import sys
import time

import both
import generate
import model
import recgen


def variants(seed, profile):
    """(name, document) for one seed."""
    rng = random.Random(f"grants/{profile}/{seed}")
    doc = recgen.make(seed, profile)
    doc["context"]["schedule"] = "no-external-interruption"
    doc["grant"] = {"W": 10 ** 9, "C": 10 ** 9}
    try:
        out = model.judge(generate.encode(doc), "linked-exact", limit=300)
    except model.TooLong:
        return []
    events = [e for e in out.get("events", []) if e[4] == "commit"]
    if not events or out.get("size", 0) > 20_000:
        return []
    work, construction = (sum(e[5][i] for e in events) for i in (0, 1))
    entry = doc["program"]["entry"]
    cases = []
    for power in (64, 128, 64 * rng.randrange(3, 40)):
        copy = json.loads(json.dumps(doc))
        copy["grant"] = {"W": 2 ** power + rng.choice([rng.randrange(work + 1), 0, -1, 1]), "C": 2 ** power + rng.choice([rng.randrange(construction + 1), 0, -1])}
        copy["selection"] = [*events[rng.randrange(len(events))][1:4]]
        cases.append((f"grant passes 2^{'n' if power > 128 else power}", copy))
    for visit in (2 ** 64 - 1, 2 ** 64, 2 ** 64 + 1, 10 ** 40):
        copy = json.loads(json.dumps(doc))
        e = events[rng.randrange(len(events))]
        copy["selection"] = [e[1], e[2], visit]
        cases.append(("selection of a visit near 2^64", copy))
        copy = json.loads(json.dumps(copy))
        copy["selection"] = [*e[1:4]]
        copy["context"]["schedule"] = {"after": rng.choice(["before-quote", "hold", "commit"]), "cause": "c", "selection": [e[1], e[2], visit]}
        cases.append(("stop at a visit near 2^64", copy))
    e = events[rng.randrange(len(events))]
    copy = json.loads(json.dumps(doc))
    copy["grant"] = {"W": 2 ** 64, "C": 10 ** 30}
    copy["context"]["schedule"] = {"after": rng.choice(["before-quote", "hold", "commit"]), "cause": "c", "selection": [*e[1:4]]}
    cases.append(("stop with a grant of 2^64", copy))
    for w, c in ((2 ** 64, 0), (work, 2 ** 64), (max(work // 2, 1), 2 ** 65)):
        copy = json.loads(json.dumps(doc))
        copy["grant"] = {"W": w, "C": c}
        cases.append(("one side short, the other huge", copy))
    # A stop at an event that is not covered: before the quote the stop comes first, later the refusal does.
    before = [(0, 0)]
    for e in events:
        before.append((before[-1][0] + e[5][0], before[-1][1] + e[5][1]))
    for i in {len(events) - 1, rng.randrange(len(events)), rng.randrange(len(events))}:
        w, c = events[i][5]
        for after in ("before-quote", "hold", "commit"):
            for name, dw, dc in (("work", -1, 0), ("construction", 0, -1), ("both", -1, -1)):
                if name != "work" and not c:
                    continue
                copy = json.loads(json.dumps(doc))
                copy["grant"] = {"W": before[i][0] + w + dw, "C": before[i][1] + c + dc}
                copy["context"]["schedule"] = {"after": after, "cause": "c", "selection": [*events[i][1:4]]}
                copy["selection"] = [*events[rng.randrange(i + 1)][1:4]]
                cases.append((f"stop {after} at an event that lacks {name}", copy))
    return cases


def job(args):
    seed, profile = args
    kinds, bad = collections.Counter(), []
    for name, copy in variants(seed, profile):
        for observer in both.OBSERVERS:
            same, new, reference = both.compare(generate.encode(copy), observer, 60)
            kinds[f"{'same' if same else 'DIFFERENT'} | {name} | exit {reference[0]}"] += 1
            if not same:
                bad.append((seed, profile, name, observer, both.explain(new, reference)[:900], json.dumps(copy)))
    return kinds, bad


if __name__ == "__main__":
    first, count, jobs = int(sys.argv[1]), int(sys.argv[2]), int(sys.argv[3]) if len(sys.argv) > 3 else 3
    begin, kinds, bad = time.time(), collections.Counter(), []
    with cf.ProcessPoolExecutor(jobs) as pool:
        for k, b in pool.map(job, [(s, p) for s in range(first, first + count) for p in ("a3a-pair", "a3b-pair")]):
            kinds += k
            bad += b
    print(f"grants {first} {count}: {sum(kinds.values())} comparisons, {len(bad)} different, {time.time() - begin:.0f} s")
    for k, v in sorted(kinds.items()):
        print("  ", v, k)
    for b in bad[:3]:
        print(*b[:5], sep="\n")
