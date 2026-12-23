"""grid.py PART PARTS [MAX]   interruptions on the edition's own programs, three ways, both observers.
For every start that runs: up to MAX events, spread over the run, each with the three points, with the observer's
selection once at the same event and once at another one."""
import collections, glob, json, random, sys, time
import harness, model
harness.limit_children(4)
part, parts = int(sys.argv[1]), int(sys.argv[2]); most = int(sys.argv[3]) if len(sys.argv) > 3 else 8
E3 = harness.E3
files = sorted(f for d in ("mixed", "derived", "gaps", "prices") for f in glob.glob(E3 + d + "/**/*.json", recursive=True))
kinds, programs, docs, bad, rows, t = collections.Counter(), 0, 0, [], collections.Counter(), time.time()
for number, f in enumerate(files):
    if number % parts != part: continue
    raw = open(f, "rb").read()
    try: doc = json.loads(raw)
    except Exception: continue
    if not isinstance(doc, dict) or "context" not in doc: continue
    out = model.judge(raw, "ordinary")
    if out["end"] in ("refused", "report") or not out["events"]: continue
    programs += 1; rng = random.Random("grid " + f[len(E3):]); events = out["events"]
    picked = sorted(rng.sample(range(len(events)), min(most, len(events))))
    for i in picked:
        for after in ("before-quote", "hold", "commit"):
            d = json.loads(raw); e = events[i]; other = events[rng.randrange(len(events))]
            d["context"]["schedule"] = {"selection": [e[1], e[2], e[3]], "after": after, "cause": "stop " + after}
            here = rng.random() < .5; d["selection"] = [e[1], e[2], e[3]] if here else [other[1], other[2], other[3]]
            data = (json.dumps(d, separators=(",", ":"), ensure_ascii=False) + "\n").encode()
            found, got = harness.one(data); docs += 1; rows[after, e[0]] += 1
            for m, r, o in got: kinds[r["end"]] += 1
            if found: bad.append((f[len(E3):], i, after, found[0][:3]))
print(f"part {part}/{parts}: {programs} programs, {docs} documents, {2*docs} runs on each evaluator, {dict(kinds)}, {len(bad)} with a difference, {time.time()-t:.0f} s")
for b in bad[:10]: print("DIFF", b)
sys.exit(bool(bad) or not docs)
