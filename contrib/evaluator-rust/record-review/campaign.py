"""campaign.py GENERATOR FIRST COUNT [JOBS]     random programs, the whole record against the reference.
GENERATOR is record (recgen.py), spread (generate.py), or plain (generate.py, only the programs as they come).

For each seed: the program as the generator aims it, and then, but not for plain, the same program with a full grant
and up to six of its events, late ones first, each with the three stops of the schedule and with one work and one
construction too few. The selected event is the target, an earlier event, or one that never comes. Both observers."""

import collections
import concurrent.futures as cf
import json
import random
import sys
import time

import both
import features
import generate
import model
import recgen


def variants(generator, seed, profile):
    """(name, document bytes) for one seed."""
    rng = random.Random(f"late/{profile}/{seed}")
    if generator == "record":
        doc = recgen.make(seed, profile)
    else:
        data, label, aimed = generate.make(seed, profile)
        yield "aimed: " + label.split(":")[0], data
        if generator == "plain" or label != "run":
            return
        doc = json.loads(data)
    doc["context"]["schedule"] = "no-external-interruption"
    limit = 400
    doc["grant"] = {"W": 10 ** 9, "C": 10 ** 9}
    try:
        out = model.judge(generate.encode(doc), "linked-exact", limit=limit)
    except model.TooLong:
        doc["grant"] = {"W": 900, "C": 10 ** 6}
        try:
            out = model.judge(generate.encode(doc), "linked-exact", limit=2000)
        except model.TooLong:
            return
    events = [e for e in out.get("events", []) if e[4] == "commit"]
    if not events:
        return
    if generator == "record":
        # A value can be written out in far more places than it has parts. Such a text has tests of its own.
        yield ("full grant", generate.encode(doc)) if out.get("size", 0) < 20_000 else ("skipped, the text is too long", None)
    before = [(0, 0)]
    for e in events:
        before.append((before[-1][0] + e[5][0], before[-1][1] + e[5][1]))
    n = len(events)
    # A record grows with the square of the open frames. Long ones get two events instead of six.
    doc["grant"] = {"W": before[-1][0], "C": before[-1][1]}
    long = len(both.one(both.NEW, generate.encode(doc), "ordinary")[1]) > 1_500_000
    plain = ("local.read", "literal.read", "top.entry")
    rich = [i for i, e in enumerate(events) if e[0] not in plain]
    picks = {n - 1, rng.randrange(n), rng.randrange(n * 2 // 3, n)}
    picks |= {rich[-1], rng.choice(rich), rng.choice(rich[len(rich) // 2:])} if rich else set()
    for i in sorted(picks, reverse=True)[:2 if long else 6]:
        row, d, o, visit, _, (w, c) = events[i]
        entry = doc["program"]["entry"]
        def select():
            e = rng.choice([events[i], events[i], events[rng.randrange(i + 1)], None])
            return [entry, "entry", 7] if e is None else [e[1], e[2], e[3]]
        for after in ("before-quote", "hold", "commit"):
            doc["selection"] = select()
            doc["context"]["schedule"] = {"selection": [d, o, visit], "after": after, "cause": "timer"}
            doc["grant"] = {"W": before[i][0] + w + rng.choice([0, 3]), "C": before[i][1] + c + rng.choice([0, 3])}
            yield f"{after}", generate.encode(doc)
        doc["context"]["schedule"] = "no-external-interruption"
        short = [("one work too few", before[i][0] + w - 1, before[i][1] + rng.choice([c, c, 0, 1, 2]))]
        if w > 2:
            short.append(("some work too few", before[i][0] + rng.randrange(w), before[i][1] + rng.choice([0, 1, c, c + 1])))
        if c:
            short.append(("construction too few", before[i][0] + w, before[i][1] + rng.randrange(c)))
        for name, work, construction in short:
            doc["selection"] = select()
            doc["grant"] = {"W": work, "C": construction}
            yield name, generate.encode(doc)


def job(args):
    generator, seed, profile, timeout = args
    kinds, seen, bad, lines, size = collections.Counter(), collections.Counter(), [], 0, 0
    for name, data in variants(generator, seed, profile):
        if data is None:
            kinds[name] += 1
            continue
        for observer in both.OBSERVERS:
            same, new, reference = both.compare(data, observer, timeout)
            kinds[f"{'same' if same else 'DIFFERENT'} | {name} | exit {reference[0]}"] += 1
            size += len(reference[1])
            lines += reference[1].count(b"\n")
            if not same:
                bad.append((seed, profile, name, observer, both.explain(new, reference)[:900], data.decode()))
            if reference[0] == 0 and observer == "ordinary" and len(reference[1]) < 3_000_000:
                for feature in features.of(reference[1].splitlines()):
                    seen[feature] += 1
    return kinds, seen, bad, lines, size


def main():
    generator, first, count = sys.argv[1], int(sys.argv[2]), int(sys.argv[3])
    jobs = int(sys.argv[4]) if len(sys.argv) > 4 else 4
    start = time.time()
    kinds, seen, bad, lines, size = collections.Counter(), collections.Counter(), [], 0, 0
    work = [(generator, seed, profile, 60) for seed in range(first, first + count) for profile in ("a3a-pair", "a3b-pair")]
    with cf.ProcessPoolExecutor(jobs) as pool:
        for k, s, b, l, z in pool.map(job, work, chunksize=8):
            kinds += k
            seen += s
            bad += b
            lines += l
            size += z
    total = sum(kinds.values())
    print(f"{generator} seeds {first}..{first + count - 1}: {total} comparisons, {len(bad)} different, {lines} lines, {size} bytes, {time.time() - start:.0f} s")
    json.dump({"first": first, "count": count, "kinds": kinds, "features": seen, "bad": bad},
              open(f"{both.WORK}/campaign-{generator}-{first}.json", "w"), ensure_ascii=False)
    for b in bad[:5]:
        print(*b[:5], sep="\n")


if __name__ == "__main__":
    main()
