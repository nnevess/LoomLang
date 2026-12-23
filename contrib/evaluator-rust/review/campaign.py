"""campaign.py GENERATOR PROFILE FIRST COUNT [OUT]   compares COUNT documents from seed FIRST, three ways.
GENERATOR is mine or author (compare/generate.py). OUT gets a summary as JSON, which tables.py reads.
REVIEW_JOBS sets the number of processes (4). The exit code is 0 only without a difference or an error."""
import collections, concurrent.futures as cf, hashlib, importlib.util, json, os, sys, time, traceback
import harness, model

def mine(seed, profile):
    import generate
    data, label, aimed = generate.make(seed, profile)
    return data, label, aimed

def outcome(o):
    if o["end"] == "refused":
        return "refused: " + o["kind"]
    if o["end"] == "report":
        return "report: " + o["report"]["cause"]
    if o["end"] == "cut":
        return "cut: " + o["axis"]
    return o["end"]

def known(m, r, o):
    """Differences that are already explained, by the finding they belong to."""
    if "nesting bound reached" in o.get("text", ""):
        return "nesting limit"
    return None

def chunk(job):
    generator, profile, first, count = job
    make = mine if generator == "mine" else __import__("author").make
    out = dict(kinds=collections.Counter(), tags=collections.Counter(), labels=collections.Counter(), aims=collections.Counter(),
               events=collections.Counter(), known=collections.Counter(), diffs=[], errors=[], digests=[], sizes=[0, 0], long=0)
    for seed in range(first, first + count):
        try:
            data, label, aimed = make(seed, profile)
        except Exception:
            out["errors"].append((seed, "generator", traceback.format_exc()[-1500:])); continue
        out["labels"][label] += 1; out["aims"][aimed] += 1
        out["digests"].append(hashlib.sha256(data).digest()[:12])
        out["sizes"][0] += len(data); out["sizes"][1] = max(out["sizes"][1], len(data))
        model.TAGS.clear()
        try:
            found, kinds = harness.one(data)
        except Exception:
            out["errors"].append((seed, "harness", traceback.format_exc()[-1500:])); continue
        for t in model.TAGS: out["tags"][t] += 1
        for observer, (m, r, o) in zip(harness.OBSERVERS, kinds):
            out["kinds"][observer + " | " + outcome(o)] += 1
            if observer == "linked-exact":
                for e in o.get("events", ()): out["events"][e[0]] += 1
        reasons = {known(m, r, o) for m, r, o in kinds}
        if found and None not in reasons:
            for reason in reasons: out["known"][reason] += 1
            continue
        for observer, pair, names, m, r, o in found:
            strip = lambda x: {k: v for k, v in x.items() if k != "events"}
            out["diffs"].append((seed, label, observer, pair, names, strip(m), strip(r), strip(o)))
    return out

def main():
    generator, profile, first, count = sys.argv[1], sys.argv[2], int(sys.argv[3]), int(sys.argv[4])
    size = 250
    jobs = [(generator, profile, s, min(size, first + count - s)) for s in range(first, first + count, size)]
    total, start = None, time.time()
    with cf.ProcessPoolExecutor(int(os.environ.get("REVIEW_JOBS", "4")), initializer=harness.limit_children) as pool:
        for out in pool.map(chunk, jobs):
            if total is None:
                total = out; continue
            for k in ("kinds", "tags", "labels", "aims", "events", "known"): total[k].update(out[k])
            for k in ("diffs", "errors", "digests"): total[k].extend(out[k])
            total["sizes"] = [total["sizes"][0] + out["sizes"][0], max(total["sizes"][1], out["sizes"][1])]
    n = len(total["digests"])
    print(f"{generator} {profile} seeds {first}..{first + count - 1}: {n} documents, {len(set(total['digests']))} distinct, mean {total['sizes'][0] // max(n, 1)} bytes, "
          f"largest {total['sizes'][1]}, {time.time() - start:.0f} s, {len(total['diffs'])} differences, {len(total['errors'])} errors, known {dict(total['known'])}")
    if len(sys.argv) > 5:
        keep = {k: (dict(v) if isinstance(v, collections.Counter) else v) for k, v in total.items() if k != "digests"}
        keep.update(generator=generator, profile=profile, first=first, count=count, documents=n, digests=[d.hex() for d in total["digests"]])
        json.dump(keep, open(sys.argv[5], "w"), ensure_ascii=True)
    return total

if __name__ == "__main__":
    t = main()
    if "-v" in sys.argv or os.environ.get("V"):
        for name in ("kinds", "labels", "aims", "events"):
            print(name, json.dumps(dict(sorted(t[name].items())), ensure_ascii=False, indent=0))
    for d in t["diffs"][:12]: print("DIFF", str(d)[:900])
    for e in t["errors"][:4]: print("ERROR", e[0], e[1], e[2])
    sys.exit(bool(t["diffs"] or t["errors"]))
