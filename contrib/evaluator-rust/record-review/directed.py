"""Directed start documents for whole records: what random programs seldom reach. Each function gives
(name, document). Run: python3 -B directed.py [WORD...]   (the names that contain a word)"""

import json
import random
import sys
import time

import both
import generate
import model

CASES = []


def case(function):
    CASES.append(function)
    return function


def start(definitions, pool, entry="d", profile="a3b-pair", W=10 ** 6, C=10 ** 6, declarations=(), offered=None, builtin=(),
          selection=None, schedule="no-external-interruption", **more):
    doc = {
        "admissions": {"h": offered or next(iter(pool))}, "batch": "T", "builtin_pool": list(builtin),
        "context": {"admission": "A", "admission_map": "M", "build": "B",
                    "descriptors": {"canonical": "K0", "hash": "H0", "profile": profile}, "export": "b", "program": "P",
                    "schedule": schedule, "scope": "serial-root"},
        "declarations": [list(x) for x in declarations], "grant": {"C": C, "W": W}, "offered": ["h"], "pool": pool,
        "program": {"definitions": definitions, "entry": entry}, "selection": selection or [entry, "entry", 1], "start": "t"}
    doc.update(more)
    return doc


def plain(parameters, root, sites):
    return {"parameters": parameters, "root": root, "sites": sites}


def stops(name, doc, targets, grants=()):
    """The document as it is, with each stop at each target, and with each of these grants."""
    yield name, doc
    for definition, occurrence, visit in targets:
        for after in ("before-quote", "hold", "commit"):
            copy = json.loads(json.dumps(doc))
            copy["context"]["schedule"] = {"after": after, "cause": "timer", "selection": [definition, occurrence, visit]}
            copy["selection"] = [definition, occurrence, visit]
            yield f"{name}, {after} at {definition}.{occurrence} {visit}", copy
    for work, construction in grants:
        copy = json.loads(json.dumps(doc))
        copy["grant"] = {"W": work, "C": construction}
        yield f"{name}, W {work} C {construction}", copy


# ------------------------------------------------------------------------------------- deep patterns


def nested(choice, count, number, levels, inside, pool, stem="k"):
    """Labels for number(number(...(inside)))."""
    label = inside
    for i in range(levels):
        pool[f"{stem}{i}"] = ["case", choice, count, number, label]
        label = f"{stem}{i}"
    return label


@case
def deep_patterns():
    """Heads of 7 to 28 levels: a match, a failure at every level of each sort, and a payload that is not empty."""
    for levels in (7, 8, 9, 12, 16, 20, 24, 27, 28):
        for fails in [None, *range(levels + 1)] if levels in (7, 9) else [None, 0, 6, 7, levels - 1, levels]:
            for way in ("number", "choice", "natural", "tuple"):
                if fails is None and way != "number":
                    continue
                pool = {"e": ["tuple", []], "seven": 7, "pair": ["tuple", ["e", "seven"]]}
                label = "e"
                for i in reversed(range(levels)):
                    entry = ["case", "a", 3, 1, label]
                    if fails == i:
                        entry = {"number": ["case", "a", 3, 2, label], "choice": ["case", "b", 2, 1, label], "natural": 9, "tuple": ["tuple", [label]]}[way]
                    pool[f"k{i}"] = entry
                    label = f"k{i}"
                if fails == levels:
                    label = "seven"
                    for i in reversed(range(levels)):
                        pool[f"k{i}"] = ["case", "a", 3, 1, label]
                        label = f"k{i}"
                for child in (["var", "x"], None):
                    pattern = child or ["con", "a", 1, []]
                    for _ in range(levels if child else levels - 1):
                        pattern = ["con", "a", 1, [pattern]]
                    body = {"r0": ["local", "f.r0.x"] if child else ["literal", "seven"], "r1": ["tuple", ["r2"]], "r2": ["local", "f.r1.y"]}
                    f = {"parameters": ["p", "q"], "sites": body, "rules": [
                        {"patterns": [pattern, ["var", "u"]], "body": "r0"}, {"patterns": [["var", "y"], ["con", "a", 1, [["var", "w"]]]], "body": "r1"}]}
                    d = plain(["i"], "n0", {"n0": ["call", "f", ["n1", "n2"]], "n1": ["local", "d.i"], "n2": ["literal", "k0"]})
                    doc = start({"d": d, "f": f}, pool, offered=label, declarations=[("a", 3), ("b", 2)])
                    yield f"head of {levels} levels, fails at {fails} by {way}, {'variable' if child else 'empty payload'}", doc


# ------------------------------------------------------------------------------------- long naturals


def naturals(x, y, op, **more):
    pool = {"i": 0}
    pool |= {"x": x} if x else {}
    pool |= {"y": y} if y not in (0, x) else {}
    at = {v: k for k, v in pool.items()}
    sites = {"n0": ["tuple", ["n1"]], "n1": ["prim", op, ["n2", "n3"]], "n2": ["literal", at[x]], "n3": ["literal", at[y]]}
    return start({"d": plain(["p"], "n0", sites)}, pool, profile="a3a-pair", offered=next(iter(pool)), W=10 ** 9, C=10 ** 9, **more)


@case
def long_naturals():
    """Thousands of digits, with every limb limit near, and each ending of the arithmetic."""
    rng = random.Random(5)
    for width in (1023, 1024, 1025, 2048, 4095, 4096, 4097, 6000):
        top = 1 << width - 1
        some = top | rng.getrandbits(width - 1)
        for name, x, y in [("ones and one", (top << 1) - 1, 1), ("power less one", top, 1), ("equal", some, some), ("last digit", some | 1, some & ~1),
                           ("first digit below the top", some | top >> 1, some & ~(top >> 1)), ("half", some, some >> width // 2), ("short from long", some >> 1, some)]:
            for op in ("add", "sub", "compare"):
                yield f"{width} digits, {name}, {op}", naturals(x, y, op)


@case
def longer_naturals():
    """The same with 4,000 to 10,000 decimal digits."""
    rng = random.Random(9)
    for width in (13290, 20000, 33220):
        top = 1 << width - 1
        some = top | rng.getrandbits(width - 1)
        for name, x, y in [("ones and one", (top << 1) - 1, 1), ("equal", some, some), ("last digit", some | 1, some & ~1), ("half", some, some >> width // 2),
                           ("short from long", some >> 1, some), ("random", some, top | rng.getrandbits(width - 1))]:
            for op in ("add", "sub", "compare"):
                yield f"{width} digits, {name}, {op}", naturals(x, y, op)


@case
def long_refusals():
    """Refusals of long sums and differences for work and for construction, with the evidence of the widths."""
    for a, b in [(3000, 3000), (3000, 2999), (3000, 2998), (2999, 3000), (3000, 1), (1, 3000)]:
        x, y = (1 << a) - 1, (1 << b - 1) | 1
        for op in ("add", "sub"):
            for work, construction in [(100, 0), (100, a - 2), (100, a - 1), (100, a), (100, a + 1), (100, 10 ** 30), (10 ** 9, 0), (10 ** 9, a - 2)]:
                doc = naturals(x, y, op)
                doc["grant"] = {"W": work, "C": construction}
                yield f"{op} of {a} and {b} digits, W {work} C {construction}", doc


@case
def decimal_limits():
    """Decimal numerals around powers of ten, in every place where a natural is printed."""
    for digits in (18, 19, 20, 38, 39, 57, 100, 1000, 3000):
        for x in (10 ** digits - 1, 10 ** digits, 10 ** digits + 1):
            yield f"10^{digits} {x - 10 ** digits:+d}", naturals(x, 1, "add")


# ---------------------------------------------------------------------------------- positions and fields


@case
def far_fields():
    """get at and beyond field 64, and around the powers of two where the width of the index changes."""
    for arity in (64, 65, 66, 127, 128, 129, 255, 256, 257, 300):
        fields = [f"v{i % 7}" for i in range(arity)]
        for index in sorted({0, 63, 64, 65, arity - 2, arity - 1, arity, arity + 1, 2 ** arity.bit_length() - 1, 2 ** arity.bit_length(), 2 ** 32, 2 ** 32 + 1, 2 ** 32 + 64, 2 ** 64, 2 ** 64 + 1, 2 ** 65}):
            pool = {**{f"v{i}": i + 1 for i in range(7)}, "t": ["tuple", fields]}
            known = {v: k for k, v in pool.items() if isinstance(v, int)}
            label = known.get(index, "ix")
            pool.setdefault(label, index)
            sites = {"n0": ["get", "n1", "n2"], "n1": ["literal", "t"], "n2": ["literal", label]}
            yield f"field {index} of {arity}", start({"d": plain(["p"], "n0", sites)}, pool, profile="a3a-pair", offered="t")


@case
def far_fields_formed():
    """The same with a tuple that the run forms, so that slots, operands and frames are long too."""
    for arity in (65, 131, 200):
        kids = [f"m{i}" for i in range(arity)]
        sites = {"n0": ["get", "n1", "n2"], "n1": ["tuple", kids], "n2": ["literal", "ix"], **{k: ["literal", f"v{i % 3}"] for i, k in enumerate(kids)}}
        for index in (64, arity - 1, arity):
            pool = {"v0": 0, "v1": 1, "v2": ["tuple", []], "ix": index}
            for after in ("no", "hold", "commit"):
                schedule = "no-external-interruption" if after == "no" else {"after": after, "cause": "c", "selection": ["d", "n0", 1]}
                yield f"field {index} of a new tuple of {arity}, stop {after}", start({"d": plain(["p"], "n0", sites)}, pool, profile="a3a-pair", offered="v0", schedule=schedule)


# ------------------------------------------------------------- what the planted faults asked for


@case
def failures_inside_subjects():
    """A call that no rule fits, below open analyses of its own and of outer activations. A failure cuts no subject."""
    pool = {"e": ["tuple", []], "seven": 7, "one": 1}
    f = {"parameters": ["p"], "sites": {"r0": ["local", "f.r0.x"], "r1": ["literal", "seven"]}, "rules": [
        {"patterns": [["con", "a", 1, [["var", "x"]]]], "body": "r0"}, {"patterns": [["con", "a", 0, []]], "body": "r1"}]}
    for depth in (0, 1, 2, 3, 12):
        for around in ("nothing", "let", "tuple", "operand", "argument"):
            for other in ("none", "plain", "ruled"):
                sites = {"c": ["call", "f", ["v"]], "v": ["literal", "seven"]}
                top = "c"
                if around == "let":
                    sites |= {"l": ["let", "c", "l2"], "l2": ["local", "g.l"]}
                    top = "l"
                elif around == "tuple":
                    sites |= {"t": ["tuple", ["t1", "c", "t2"]], "t1": ["literal", "one"], "t2": ["literal", "one"]}
                    top = "t"
                elif around == "operand":
                    sites |= {"o": ["prim", "add", ["o1", "c"]], "o1": ["literal", "one"]}
                    top = "o"
                elif around == "argument":
                    sites |= {"g1": ["call", "k", ["g2", "c"]], "g2": ["literal", "one"]}
                    top = "g1"
                for i in range(depth):
                    sites |= {f"s{i}": ["case_of", top, "a", [[1, f"b{i}"]], f"e{i}"], f"b{i}": ["local", f"g.s{i}.b0"], f"e{i}": ["literal", "one"]}
                    top = f"s{i}"
                definitions = {"g": plain(["q"], top, sites), "f": f, "k": plain(["x", "y"], "z", {"z": ["local", "k.y"]})}
                if other == "none":
                    entry = "g"
                else:
                    entry = "d"
                    call = {"m": ["case_of", "m1", "option", [[0, "m2"]], "m3"], "m1": ["call", "g" if other == "plain" else "h", ["m4"]], "m2": ["literal", "one"], "m3": ["literal", "seven"], "m4": ["local", "d.i"]}
                    definitions["d"] = plain(["i"], "m", call)
                    if other == "ruled":
                        definitions["h"] = {"parameters": ["w"], "rules": [{"patterns": [["var", "y"]], "body": "h1"}],
                                            "sites": {"h1": ["case_of", "h2", "a", [], "h4"], "h2": ["call", "g", ["h3"]], "h3": ["local", "h.r0.y"], "h4": ["literal", "one"]}}
                doc = start(definitions, pool, entry=entry, declarations=[("a", 2)])
                doc["selection"] = ["g", "c", 1]
                yield from stops(f"failure under {depth} analyses, in {around}, caller {other}", doc, [("g", "c", 1)] if depth in (1, 3) else [])


@case
def choices_that_look_alike():
    """Analyses and heads that meet a case of another choice: the same count and number, names of one length, one a part of the other."""
    pairs = [("a", "b", 2, 2), ("order", "truth", 3, 2), ("truth", "order", 2, 3), ("aa", "a", 2, 2), ("a", "aa", 2, 2), ("é", "e\u0301", 2, 2), ("a", "b", 3, 2), ("option", "Option", 2, 2), ("", " ", 2, 2)]
    for wanted, found, n, m in pairs:
        declared = [(c, k) for c, k in ((wanted, n), (found, m)) if c not in ("option", "order", "truth")]
        for number in (0, 1):
            for formed in (False, True):
                pool = {"e": ["tuple", []], "seven": 7, "v": ["case", found, m, number, "seven"], "w": ["case", wanted, n, number, "seven"]}
                for branches, other in (([[0, "b0"], [1, "b1"]], "e0"), ([[number, "b0"]], "e0"), ([], "e0")):
                    sites = {"n0": ["case_of", "s", wanted, [list(b) for b in branches], other], "s": ["case", found, number, "x"] if formed else ["literal", "v"], "e0": ["literal", "e"]}
                    if formed:
                        sites["x"] = ["literal", "seven"]
                    for i, (_, body) in enumerate(branches):
                        sites[body] = ["local", f"d.n0.b{i}"]
                    yield f"case_of {wanted} meets {found}.{number}, formed {formed}, {len(branches)} branches", start({"d": plain(["p"], "n0", sites)}, pool, offered="w", declarations=declared)
                rules = [{"patterns": [["con", wanted, number, [["var", "x"]]]], "body": "r0"}, {"patterns": [["con", found, 1 - number, [["var", "y"]]]], "body": "r1"},
                         {"patterns": [["con", found, number, [["con", wanted, number, []]]]], "body": "r2"}, {"patterns": [["var", "z"]], "body": "r3"}]
                f = {"parameters": ["p"], "rules": rules, "sites": {"r0": ["local", "f.r0.x"], "r1": ["local", "f.r1.y"], "r2": ["literal", "seven"], "r3": ["local", "f.r3.z"]}}
                sites = {"n0": ["call", "f", ["s"]], "s": ["case", found, number, "x"] if formed else ["literal", "v"]}
                if formed:
                    sites["x"] = ["literal", "seven"]
                yield f"heads of {wanted} meet {found}.{number}, formed {formed}", start({"d": plain(["p"], "n0", sites), "f": f}, pool, offered="w", declarations=declared)


@case
def small_fields():
    """get in tuples of zero to nine fields, with every index up to 20: the empty tuple has no width to compare with."""
    for arity in range(10):
        for index in range(21):
            pool = {"zero": 0, "one": 1, "t": ["tuple", ["one"] * arity]}
            label = {0: "zero", 1: "one"}.get(index, "ix")
            pool.setdefault(label, index)
            for formed in (False, True):
                sites = {"n0": ["get", "n1", "n2"], "n1": ["literal", "t"], "n2": ["literal", label]}
                if formed:
                    sites["n1"] = ["tuple", [f"m{i}" for i in range(arity)]]
                    sites |= {f"m{i}": ["literal", "one"] for i in range(arity)}
                yield f"field {index} of {arity}, formed {formed}", start({"d": plain(["p"], "n0", sites)}, pool, profile="a3a-pair", offered="t")


@case
def first_differences():
    """compare of equal widths on both sides of 64 and 128, with the first difference in each neighbourhood."""
    rng = random.Random(11)
    for width in (2, 3, 63, 64, 65, 66, 127, 128, 129, 200):
        for place in sorted({0, 1, 2, 31, 62, 63, 64, 65, 126, 127, 128, 129, width - 2} & set(range(width - 1))):
            some = 1 << width - 1 | rng.getrandbits(width - 1)
            other = some ^ 1 << place ^ (rng.getrandbits(place) if place else 0)
            for x, y in ((some, other), (other, some)):
                yield f"{width} digits, first difference at {place}", naturals(x, y, "compare")


@case
def small_sums():
    """add and sub of 0 to 4 with every grant around the prices: what a refusal knows about the width of the sum."""
    for op in ("add", "sub"):
        for x in range(5):
            for y in range(5):
                doc = naturals(x, y, op)
                for work, construction in [(w, c) for w in (3, 4, 9, 10, 11, 12, 17, 18, 19, 20, 25, 26, 27, 33, 34, 35) for c in (0, 1, 2, 3)][(x * 5 + y) % 3::3]:
                    copy = json.loads(json.dumps(doc))
                    copy["grant"] = {"W": work, "C": construction}
                    yield f"{x} {op} {y}, W {work} C {construction}", copy


@case
def sums_past_64_bits():
    """add, sub and compare of naturals around 2^64 and 2^128, where the evaluator changes how it keeps a number."""
    for n in (64, 128):
        for x, y in [(2**n - 1, 0), (2**n - 1, 1), (2**n - 1, 2**n - 1), (2**(n - 1), 2**(n - 1)), (2**(n - 1), 2**(n - 1) - 1), (2**n - 2, 1),
                     (2**n, 0), (2**n, 1), (2**n, 2**n - 1), (2**n, 2**n), (2**n + 1, 2**n), (1, 2**n - 1), (1, 2**n), (2**(n - 1), 2**n)]:
            for op in ("add", "sub", "compare"):
                yield f"{x} {op} {y}", naturals(x, y, op)


@case
def rooted_constants():
    """The none, the empty tuple and the zero of the catalogue, reached by a root in one way only or not at all."""
    ways = ["unrooted", "literal of an uncalled definition", "literal of a rule that never fits", "branch not taken", "builtin_pool", "offered", "another handle", "part of a rooted value", "part of an unrooted value"]
    for way in ways:
        for what in ("none", "empty", "both", "zero"):
            pool = {"seven": 7}
            entry = {"none": ["case", "option", 2, 0, "e"], "both": ["case", "option", 2, 0, "e"], "empty": ["tuple", []], "zero": 0}[what]
            if what in ("none", "both"):
                pool["e"] = ["tuple", []]
            label = "x" if what != "empty" else "e"
            pool[label] = entry
            definitions, more = {}, {}
            sites = {"n0": ["tuple", ["a", "b", "c", "z"]], "a": ["prim", "add", ["a1", "a2"]], "a1": ["tuple", []], "a2": ["literal", "seven"], "b": ["case_of", "b1", "order", [], "b2"], "b1": ["literal", "seven"], "b2": ["literal", "seven"],
                     "c": ["case", "option", 0, "c1"], "c1": ["tuple", []], "z": ["prim", "sub", ["z1", "z2"]], "z1": ["literal", "seven"], "z2": ["literal", "seven"]}
            offered = "seven"
            if way.startswith("literal of an uncalled"):
                definitions["u"] = plain(["q"], "m", {"m": ["literal", label]})
            elif way.startswith("literal of a rule"):
                definitions["u"] = {"parameters": ["q"], "rules": [{"patterns": [["var", "v"]], "body": "m"}, {"patterns": [["con", "truth", 1, []]], "body": "k"}], "sites": {"m": ["local", "u.r0.v"], "k": ["literal", label]}}
                sites["b1"] = ["call", "u", ["b3"]]
                sites["b3"] = ["literal", "seven"]
            elif way == "branch not taken":
                sites["b"] = ["case_of", "b1", "order", [[0, "b4"]], "b2"]
                sites["b4"] = ["literal", label]
            elif way == "builtin_pool":
                more["builtin"] = [label]
            elif way == "offered":
                offered = label
            elif way == "part of a rooted value":
                pool["whole"] = ["tuple", ["seven", label]]
                offered = "whole"
            elif way == "part of an unrooted value":
                pool["whole"] = ["tuple", ["seven", label]]
            definitions["d"] = plain(["i"], "n0", sites)
            doc = start(definitions, pool, offered=offered, **more)
            if way == "another handle":
                doc["admissions"]["k"] = label
            yield from stops(f"{what}: {way}", doc, [("d", "n0", 1)])


def everywhere(name, doc, limit=400):
    """The document as it is, with each stop at each of its events, and with too little for each of them."""
    yield name, doc
    events = [e for e in model.judge(generate.encode(doc), "linked-exact", limit=limit)["events"] if e[4] == "commit"]
    work = construction = 0
    for row, definition, occurrence, visit, _, (w, c) in events:
        place = f"{definition}.{occurrence} {visit}"
        for after in ("before-quote", "hold", "commit"):
            copy = json.loads(json.dumps(doc))
            copy["context"]["schedule"] = {"after": after, "cause": "timer", "selection": [definition, occurrence, visit]}
            copy["selection"] = [definition, occurrence, visit]
            yield f"{name}, {after} at {place}", copy
        short = [(w - 1, c)]
        if c:
            short.append((w, c - 1))
        if row in ("add.natural", "sub.natural"):
            short += [(w - 1, x) for x in {0, c - 1, c + 1, c + 40} - {c}]
        for a, b in short:
            copy = json.loads(json.dumps(doc))
            copy["grant"] = {"W": work + a, "C": construction + b}
            copy["selection"] = [definition, occurrence, visit]
            yield f"{name}, {a} of {w} work and {b} of {c} construction left at {place}", copy
        work, construction = work + w, construction + c


@case
def late_origins():
    """Bare nones that are spoken of after their analysis has run again, in every place that can hold one."""
    pool = {"zero": 0, "five": 5, "x2": ["case", "a", 2, 1, "five"], "x1": ["case", "a", 2, 1, "x2"], "x0": ["case", "a", 2, 1, "x1"]}
    more = {"offered": "x0", "declarations": [("a", 2), ("b", 3)]}
    top = {"n0": ["call", "g", ["n1"]], "n1": ["local", "d.p"]}
    three = {"k1": ["case_of", "q1", "b", [], "z1"], "q1": ["local", "g.x"], "z1": ["literal", "zero"], "k2": ["case_of", "q2", "a", [[1, "again"]], "e2"],
             "q2": ["local", "g.x"], "again": ["call", "g", ["y"]], "y": ["local", "g.k2.b0"], "e2": ["local", "g.x"],
             "k3": ["case_of", "q3", "b", [], "z3"], "q3": ["local", "g.x"], "z3": ["literal", "zero"]}
    pair = plain(["u", "v", "w"], "r", {"r": ["tuple", ["r1", "r2"]], "r1": ["local", "f.u"], "r2": ["local", "f.w"]})
    ruled = {"parameters": ["u", "v", "w"], "sites": {"r": ["tuple", ["r1", "r2"]], "r1": ["local", "f.r1.m"], "r2": ["local", "f.r1.o"]}, "rules": [
        {"patterns": [["var", "h"], ["var", "n"], ["con", "option", 1, [["var", "k"]]]], "body": "r3"},
        {"patterns": [["con", "option", 0, [["var", "m"]]], ["var", "n"], ["var", "o"]], "body": "r"}]}
    ruled["sites"]["r3"] = ["local", "f.r0.h"]
    yield from everywhere("held by the frames of a call", start({"d": plain(["p"], "n0", top), "g": plain(["x"], "c", {"c": ["call", "f", ["k1", "k2", "k3"]], **three}), "f": pair}, pool, **more))
    yield from everywhere("held by the frames of a call by rules", start({"d": plain(["p"], "n0", top), "g": plain(["x"], "c", {"c": ["call", "f", ["k1", "k2", "k3"]], **three}), "f": ruled}, pool, **more))
    yield from everywhere("held by the frames of a tuple", start({"d": plain(["p"], "n0", top), "g": plain(["x"], "c", {"c": ["tuple", ["k1", "k2", "k3"]], **three})}, pool, **more))
    # An operand of a primitive may be no analysis, but it may be a call that ends in one.
    ends = plain(["x"], "s", {"s": ["case_of", "q", "b", [], "z"], "q": ["local", "h.x"], "z": ["literal", "zero"]})
    goes = plain(["x"], "s", {"s": ["case_of", "q", "a", [[1, "c"]], "e"], "q": ["local", "m.x"], "c": ["call", "g", ["y"]], "y": ["local", "m.s.b0"], "e": ["local", "m.x"]})
    for form in ("add", "sub", "compare", "get"):
        g = plain(["x"], "c", {"c": ["get", "k1", "k2"] if form == "get" else ["prim", form, ["k1", "k2"]], "k1": ["call", "h", ["q1"]], "q1": ["local", "g.x"], "k2": ["call", "m", ["q2"]], "q2": ["local", "g.x"]})
        yield from everywhere(f"held by the frames of {form}", start({"d": plain(["p"], "n0", top), "g": g, "h": ends, "m": goes}, pool, **more))
    last = {"l": ["let", "o", "t"], "o": ["case_of", "s", "b", [], "z"], "z": ["literal", "zero"], "s": ["case_of", "s0", "a", [[1, "c"]], "e"], "s0": ["local", "g.x"],
            "c": ["call", "g", ["y"]], "y": ["local", "g.s.b0"], "e": ["local", "g.x"], "t": ["tuple", ["t1", "t2"]], "t1": ["local", "g.l"], "t2": ["local", "g.x"]}
    yield from everywhere("made after the inner ones", start({"d": plain(["p"], "n0", top), "g": plain(["x"], "l", last)}, pool, **more))
    inner = {"l": ["let", "i", "s"], "i": ["local", "g.x"], "s": ["case_of", "q", "a", [[1, "t"]], "e"], "q": ["local", "g.l"], "e": ["local", "g.l"], "t": ["tuple", ["c", "t1", "t2"]],
             "c": ["call", "g", ["y"]], "y": ["local", "g.s.b0"], "t1": ["local", "g.l"], "t2": ["local", "g.s.b0"]}
    yield from everywhere("bindings read after the inner ones", start({"d": plain(["p"], "n0", top), "g": plain(["x"], "l", inner)}, pool, **more))
    for by in ("root", "rules"):
        f = plain(["x"], "r", {"r": ["local", "f.x"]}) if by == "root" else {"parameters": ["x"], "sites": {"r": ["local", "f.r0.x"]}, "rules": [{"patterns": [["var", "x"]], "body": "r"}]}
        sites = {"n0": ["call", "f", ["o3"]], "o3": ["case_of", "o2", "b", [], "z3"], "o2": ["case_of", "o1", "b", [], "z2"], "o1": ["case_of", "c", "b", [], "z1"],
                 "c": ["call", "i", ["q"]], "q": ["local", "d.p"], **{f"z{i}": ["literal", "zero"] for i in (1, 2, 3)}}
        yield from everywhere(f"three deep over a call, read by {by}", start({"d": plain(["p"], "n0", sites), "f": f, "i": plain(["x"], "t", {"t": ["tuple", ["t1"]], "t1": ["local", "i.x"]})}, pool, **more))
        # The value of a call is never bare, whatever its body ends with.
        k = plain(["x"], "s", {"s": ["case_of", "q", "b", [], "z"], "q": ["local", "k.x"], "z": ["literal", "zero"]})
        if by == "rules":
            k = {"parameters": ["x"], "rules": [{"patterns": [["con", "b", 0, []]], "body": "z"}, {"patterns": [["var", "y"]], "body": "s"}],
                 "sites": {"s": ["case_of", "q", "b", [], "z2"], "q": ["local", "k.r1.y"], "z": ["literal", "zero"], "z2": ["literal", "zero"]}}
        sites = {"n0": ["tuple", ["a1", "a2", "a3", "a4", "a5"]], "a1": ["call", "k", ["p1"]], "p1": ["local", "d.p"],
                 "a2": ["case_of", "p2", "a", [[1, "i2"]], "z2"], "p2": ["local", "d.p"], "i2": ["case_of", "p3", "b", [], "z3"], "p3": ["local", "d.a2.b0"], "z2": ["literal", "zero"], "z3": ["literal", "zero"],
                 "a3": ["let", "p4", "i3"], "p4": ["literal", "five"], "i3": ["case_of", "p5", "b", [], "z4"], "p5": ["local", "d.a3"], "z4": ["literal", "zero"],
                 "a4": ["case", "a", 0, "i4"], "i4": ["case_of", "a6", "b", [], "z5"], "a6": ["call", "k", ["p6"]], "p6": ["literal", "five"], "z5": ["literal", "zero"],
                 "a5": ["prim", "sub", ["i5", "i6"]], "i5": ["call", "k", ["p7"]], "p7": ["literal", "five"], "i6": ["length", "i7"], "i7": ["call", "k", ["p8"]], "p8": ["literal", "five"]}
        yield from everywhere(f"out of chosen bodies, callee by {by}", start({"d": plain(["p"], "n0", sites), "k": k}, pool, **more))


@case
def late_refusals():
    """A counting loop with a sum and a difference in each turn, cut at every event: the visits of a refusal pass one."""
    pool = {"n": 4, "zero": 0, "one": 1, "big": 2 ** 63 - 3}
    f = plain(["p", "q"], "t0", {"t0": ["case_of", "t1", "order", [[2, "t4"]], "t9"], "t1": ["prim", "compare", ["t2", "t3"]], "t2": ["local", "f.p"], "t3": ["literal", "zero"], "t9": ["local", "f.q"],
                                 "t4": ["call", "f", ["s0", "a0"]], "s0": ["prim", "sub", ["s1", "s2"]], "s1": ["local", "f.p"], "s2": ["literal", "one"],
                                 "a0": ["prim", "add", ["a1", "a2"]], "a1": ["local", "f.q"], "a2": ["local", "f.p"]})
    sites = {"n0": ["call", "f", ["n1", "n2"]], "n1": ["local", "d.i"], "n2": ["literal", "big"]}
    yield from everywhere("four turns", start({"d": plain(["i"], "n0", sites), "f": f}, pool))


@case
def more_than_ten():
    """More than ten, and more than a hundred, of what a line counts: rules, branches, parameters, fields, definitions, lets."""
    many = 130
    for number in (0, 8, 9, 10, 11, 63, 64, 65, 99, 100, 127, 128, 129):
        pool = {"seven": 7, "two": 2, "x": ["case", "c", many, number, "seven"]}
        # Rule i is that of case 129 - i, so that the numbers of the rule and of the case differ.
        rules = [{"patterns": [["con", "c", many - 1 - i, [["var", "m"]]], ["var", "k"]], "body": f"b{i}"} for i in range(many)]
        sites = {}
        for i in range(many):
            sites |= {f"b{i}": ["tuple", [f"m{i}", f"k{i}"]], f"m{i}": ["local", f"f.r{i}.m"], f"k{i}": ["local", f"f.r{i}.k"]}
        top = {"n0": ["call", "f", ["n1", "n2"]], "n1": ["local", "d.p"], "n2": ["literal", "two"]}
        rule = many - 1 - number
        doc = start({"d": plain(["p"], "n0", top), "f": {"parameters": ["u", "v"], "rules": rules, "sites": sites}}, pool, offered="x", declarations=[("c", many)])
        yield from stops(f"rule {rule} of {many}", doc, [("f", f"m{rule}", 1), ("f", f"b{rule}", 1)], [(5, 0)])
        # The same case met by an analysis whose branches stand in the other order.
        branches = [[many - 1 - i, f"b{i}"] for i in range(many)]
        sites = {"a": ["case_of", "s", "c", branches, None], "s": ["local", "d.p"]}
        for i in range(many):
            sites |= {f"b{i}": ["prim", "add", [f"l{i}", f"r{i}"]], f"l{i}": ["local", f"d.a.b{i}"], f"r{i}": ["literal", "two"]}
        doc = start({"d": plain(["p"], "a", sites)}, pool, offered="x", declarations=[("c", many)])
        yield from stops(f"branch {rule} of {many}", doc, [("d", f"l{rule}", 1), ("d", f"b{rule}", 1)], [(3, 0)])
    # No rule fits: every head is in the line.
    pool = {"seven": 7, "x": ["case", "c", many, 5, "seven"]}
    rules = [{"patterns": [["var", "k"], ["con", "c", 129 - i, [["var", "m"]]]] if i != 124 else [["var", "k"], ["con", "c", 5, []]], "body": f"b{i}"} for i in range(many)]
    sites = {f"b{i}": ["local", f"f.r{i}.k"] for i in range(many)}
    top = {"n0": ["call", "f", ["n1", "n2"]], "n1": ["local", "d.p"], "n2": ["local", "d.p"]}
    yield from stops("none of 130 rules", start({"d": plain(["p"], "n0", top), "f": {"parameters": ["u", "v"], "rules": rules, "sites": sites}}, pool, offered="x", declarations=[("c", many)]), [("d", "n0", 1)])
    # Many parameters: the one that fails, a bare none among them, and variables of the last ones.
    for count in (11, 64, 65, 130):
        names = [f"q{i}" for i in range(count)]
        for fails in (0, 8, 9, 10, count - 1):
            heads = [[["con", "option", 1, [["var", f"v{i}"]]] if i != fails else ["con", "option", 0, []] for i in range(count)], [["var", f"v{i}"] for i in range(count)]]
            sites = {"t": ["tuple", [f"t{i}" for i in range(count)]], "z": ["local", f"f.r0.v{(fails + 1) % count}"], **{f"t{i}": ["local", f"f.r1.v{i}"] for i in range(count)}}
            top = {"n0": ["call", "f", [f"a{i}" for i in range(count)]]}
            for i in range(count):
                top |= {f"a{i}": ["literal", "some"]} if i % 7 != 3 else {f"a{i}": ["case_of", f"s{i}", "order", [], f"e{i}"], f"s{i}": ["literal", "some"], f"e{i}": ["literal", "seven"]}
            pool = {"some": ["case", "option", 2, 1, "seven"], "seven": 7}
            doc = start({"d": plain(["p"], "n0", top), "f": {"parameters": names, "rules": [{"patterns": heads[0], "body": "z"}, {"patterns": heads[1], "body": "t"}], "sites": sites}}, pool)
            yield from stops(f"argument {fails} of {count} fails", doc, [("d", "n0", 1), ("f", f"t{count - 1}", 1)], [(1 + count, 0)])
    # Many definitions, each called by the one before, and many lets around each other.
    chain = {"d": plain(["p"], "n0", {"n0": ["call", "f0", ["n1"]], "n1": ["local", "d.p"]})}
    for i in range(many):
        chain[f"f{i}"] = plain(["x"], "c", {"c": ["call", f"f{i + 1}", ["t"]], "t": ["local", f"f{i}.x"]}) if i < many - 1 else plain(["x"], "l", {"l": ["length", "t"], "t": ["local", f"f{i}.x"]})
    yield from stops("130 definitions", start(chain, {"x": ["tuple", ["y"]], "y": 5}), [("f128", "c", 1), ("f129", "l", 1)], [(140, 0)])
    sites = {f"l{i}": ["let", f"i{i}", f"l{i + 1}"] for i in range(many)} | {f"i{i}": ["prim", "add", [f"a{i}", f"b{i}"]] for i in range(many)}
    for i in range(many):
        sites |= {f"a{i}": ["local", f"d.l{i - 1}" if i else "d.p"], f"b{i}": ["local", f"d.l{i // 2}" if i > 1 else "d.p"]}
    sites[f"l{many}"] = ["tuple", ["y0", "y1", "y2"]]
    sites |= {"y0": ["local", "d.l0"], "y1": ["local", "d.l10"], "y2": ["local", f"d.l{many - 1}"]}
    yield from stops("130 lets", start({"d": plain(["p"], "l0", sites)}, {"x": 1}), [("d", "a100", 1), ("d", "y1", 1)], [(3000, 200)])


def main():
    words = sys.argv[1:]
    begin, count, bad, codes = time.time(), 0, 0, {}
    for function in CASES:
        if words and not any(w in function.__name__ for w in words):
            continue
        here = 0
        for name, doc in function():
            data = json.dumps(doc, ensure_ascii=False).encode()
            for observer in both.OBSERVERS:
                same, new, reference = both.compare(data, observer)
                count += 1
                here += 1
                codes[reference[0]] = codes.get(reference[0], 0) + 1
                if not same:
                    bad += 1
                    if bad <= 6:
                        print("DIFFERENT", function.__name__, "|", name, "|", observer, "\n" + both.explain(new, reference)[:900])
                        open(f"{both.WORK}/directed-bad-{bad}.json", "wb").write(data)
        print(f"{function.__name__}: {here} comparisons, {time.time() - begin:.0f} s", flush=True)
    print(f"{count} comparisons, {bad} different, exit codes of the reference {codes}")


if __name__ == "__main__":
    main()
