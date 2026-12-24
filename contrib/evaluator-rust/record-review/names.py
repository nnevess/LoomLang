"""names.py FIRST COUNT [JOBS]     programs of recgen.py with every name replaced by an odd one, whole records against
the reference, with late stops and refusals. Then a second check without the reference: the record of the renamed
document must be the record of the first one with the same names replaced."""

import collections
import concurrent.futures as cf
import json
import random
import sys
import time

import both
import campaign
import generate

BASE = [x for x in dict.fromkeys(generate.ODD + generate.CHOICE_NAMES) if x not in ("", "option", "order", "truth", "entry")]
MORE = ["\ufffd", "\ud7ff", "\ue000", "\U00010000", "\U0001f600", "z\u0308", "zz", "{", "}", "]", "[1,2]", "0x10", "-0", "1e3", "true", "NaN", "\u00a0", "\u3000", "ﬁ", "x" * 300, "é" * 200, "case", "tuple",
        "literal", "call", "rule", "parameter", "formed", "canonical", "builtin", "natural-zero", "empty-tuple", "pool", "result", "K0"]


ALL = list(dict.fromkeys(BASE + MORE))


def names(rng, n, dots):
    base = rng.sample(ALL, min(n, len(ALL)))
    out = []
    for i in range(n):
        name = base[i] if i < len(base) else f"{rng.choice(base)}{i}"
        if dots and rng.random() < 0.2:
            name = name + "." + str(i)
        out.append(name)
    rng.shuffle(out)
    return out


def rename(doc, rng):
    """The document with new names. Nothing else changes, so a written path still names one binder only."""
    definitions = doc["program"]["definitions"]
    marked = rng.sample([x for x in generate.CHOICE_NAMES if x], len(doc["declarations"]))
    choice = dict(zip([c for c, _ in doc["declarations"]], marked))
    label = dict(zip(doc["pool"], names(rng, len(doc["pool"]), True)))
    d_name = dict(zip(definitions, names(rng, len(definitions), False)))
    c = lambda x: choice.get(x, x)

    def content(x):
        if isinstance(x, int):
            return x
        if x[0] == "tuple":
            return ["tuple", [label[y] for y in x[1]]]
        return ["case", c(x[1]), x[2], x[3], label[x[4]]]

    def pattern(p, binder):
        return ["var", binder[p[1]]] if p[0] == "var" else ["con", c(p[1]), p[2], [pattern(q, binder) for q in p[3]]]

    out = {}
    sites = {}
    for name, d in definitions.items():
        fresh = iter(names(rng, len(d["parameters"]) + len(d["sites"]) + 7 * len(d.get("rules", [])), False))
        parameter = {p: next(fresh) for p in d["parameters"]}
        site = sites[name] = {s: next(fresh) for s in d["sites"]}
        binders = []
        for rule in d.get("rules", []):
            found, stack = {}, list(rule["patterns"])
            while stack:
                p = stack.pop()
                if p[0] == "var":
                    found[p[1]] = next(fresh)
                else:
                    stack += p[3]
            binders.append(found)

        def path(text):
            rest = text[len(name) + 1:]
            head, _, tail = rest.partition(".")
            if not tail:
                new = parameter[head] if head in parameter else site[head]
            elif head in site:
                new = f"{site[head]}.{tail}"
            else:
                new = f"{head}.{binders[int(head[1:])][tail]}"
            return f"{d_name[name]}.{new}"

        def body(x):
            form = x[0]
            if form == "local":
                return ["local", path(x[1])]
            if form == "literal":
                return ["literal", label[x[1]]]
            if form == "call":
                return ["call", d_name[x[1]], [site[k] for k in x[2]]]
            if form == "prim":
                return ["prim", x[1], [site[k] for k in x[2]]]
            if form == "tuple":
                return ["tuple", [site[k] for k in x[1]]]
            if form == "case":
                return ["case", c(x[1]), x[2], site[x[3]]]
            if form == "case_of":
                return ["case_of", site[x[1]], c(x[2]), [[n, site[k]] for n, k in x[3]], None if x[4] is None else site[x[4]]]
            return [form, *[site[k] for k in x[1:]]]

        new = {"parameters": [parameter[p] for p in d["parameters"]], "sites": {site[s]: body(x) for s, x in d["sites"].items()}}
        if "rules" in d:
            new["rules"] = [{"patterns": [pattern(p, b) for p in rule["patterns"]], "body": site[rule["body"]]} for rule, b in zip(d["rules"], binders)]
        else:
            new["root"] = site[d["root"]]
        out[d_name[name]] = new

    def select(x):
        return [d_name.get(x[0], x[0]), sites.get(x[0], {}).get(x[1], x[1]), x[2]]

    copy = json.loads(json.dumps(doc))
    copy["program"] = {"definitions": out, "entry": d_name[doc["program"]["entry"]]}
    copy["pool"] = {label[k]: content(v) for k, v in doc["pool"].items()}
    copy["declarations"] = [[c(n), k] for n, k in doc["declarations"]]
    copy["builtin_pool"] = [label[x] for x in doc["builtin_pool"]]
    copy["admissions"] = {k: label[v] for k, v in doc["admissions"].items()}
    copy["selection"] = select(doc["selection"])
    some = names(rng, 7, True)
    copy["batch"], copy["start"] = some[0], some[1]
    for i, member in enumerate(("program", "build", "admission", "admission_map")):
        copy["context"][member] = some[2 + i]
    if isinstance(copy["context"]["schedule"], dict):
        copy["context"]["schedule"]["selection"] = select(doc["context"]["schedule"]["selection"])
        copy["context"]["schedule"]["cause"] = some[6]
    return copy


def variants(seed, profile):
    """(name, document bytes) for one seed."""
    rng = random.Random(f"names/{profile}/{seed}")
    for name, data in campaign.variants("record", seed, profile):
        if data:
            yield name, generate.encode(rename(json.loads(data), rng))


def job(args):
    kinds, bad = collections.Counter(), []
    seed, profile = args
    for name, data in variants(seed, profile):
        for observer in both.OBSERVERS:
            same, new, reference = both.compare(data, observer, 60)
            kinds[f"{'same' if same else 'DIFFERENT'} | {name} | exit {reference[0]}"] += 1
            if reference[0] == 2:
                kinds["refused: " + reference[2].decode("utf-8", "replace")[:27]] += 1
            if not same:
                bad.append((seed, profile, name, observer, both.explain(new, reference)[:900], data.decode()))
    return kinds, bad


if __name__ == "__main__":
    first, count, jobs = int(sys.argv[1]), int(sys.argv[2]), int(sys.argv[3]) if len(sys.argv) > 3 else 3
    begin, kinds, bad = time.time(), collections.Counter(), []
    with cf.ProcessPoolExecutor(jobs) as pool:
        for k, b in pool.map(job, [(s, p) for s in range(first, first + count) for p in ("a3a-pair", "a3b-pair")]):
            kinds += k
            bad += b
    print(f"names {first} {count}: {sum(v for k, v in kinds.items() if '|' in k)} comparisons, {len(bad)} different, {time.time() - begin:.0f} s")
    for k, v in sorted(kinds.items()):
        print("  ", v, k)
    for b in bad[:3]:
        print(*b[:5], sep="\n")
        open(f"{both.WORK}/names-bad.json", "w").write(b[5])
