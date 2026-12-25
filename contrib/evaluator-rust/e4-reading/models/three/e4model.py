"""A third small model of edition 4, written by the person who compares the other two, from the pages alone.

[n] is line n of EDITION.md of E4, [M n] of MEMBERS.md, [F n] of EDITION.md of E3, [K n] entry n of the contract, [PI n] PROGRAM-INPUT.md.
"""
import json
import sys
import threading

sys.setrecursionlimit(1_000_000)
sys.set_int_max_str_digits(0)

CHOICES = {}
PRIMS = ("add", "sub", "compare", "mul", "divmod", "shl", "shr", "and", "or", "xor")
MARKS = ".(),⟨⟩"
BUILTINS = {"option": 2, "order": 3, "truth": 2}


def bits(n):
    return max(1, n.bit_length())


class TooLong(Exception):
    pass


class Refuse(Exception):
    def __init__(self, kind, why, byte=None):
        super().__init__(why)
        self.kind, self.why, self.byte = kind, why, byte


# ---------------------------------------------------------------- the reader [61, 62, 68], [PI 18, 68]

class Reader:
    def __init__(self, data):
        self.d, self.i, self.open = data, 0, 0

    def fail(self, why, at=None):
        at = self.i if at is None else at
        raise Refuse("reader", why, min(at, 8_000_000))

    def space(self):
        d, i, n = self.d, self.i, len(self.d)
        while i < n and d[i] in b" \t\r\n":
            i += 1
        self.i = i

    def peek(self):
        if self.i >= len(self.d):
            self.fail("the text ends too soon")
        return self.d[self.i]

    def document(self):
        self.space()
        if self.peek() != 0x7B:
            self.fail("a document is one object")
        v = self.value()
        self.space()
        if self.i < len(self.d):
            self.fail("something follows the document")
        if len(self.d) > 8_000_000:
            self.fail("too long", 8_000_000)
        return v

    def value(self):
        c = self.peek()
        if c == 0x7B:
            return self.object()
        if c == 0x5B:
            return self.array()
        if c == 0x22:
            return self.string()[0]
        if 0x30 <= c <= 0x39:
            j = self.i + 1
            if c != 0x30:
                while j < len(self.d) and 0x30 <= self.d[j] <= 0x39:
                    j += 1
            n = int(self.d[self.i:j])
            self.i = j
            return n
        if c == 0x6E:
            for want in b"null":
                if self.peek() != want:
                    self.fail("no such word")
                self.i += 1
            return None
        self.fail("no value begins so")

    def opener(self):
        if self.open == 64:
            self.fail("too many open")
        self.open += 1
        self.i += 1

    def object(self):
        self.opener()
        out = {}
        self.space()
        if self.peek() == 0x7D:
            self.i += 1
            self.open -= 1
            return out
        while True:
            self.space()
            if self.peek() != 0x22:
                self.fail("a name is due")
            name, quote = self.string()
            if name in out:
                self.fail("a member stands twice", quote)
            self.space()
            if self.peek() != 0x3A:
                self.fail("a colon is due")
            self.i += 1
            self.space()
            out[name] = self.value()
            self.space()
            c = self.peek()
            if c == 0x2C:
                self.i += 1
            elif c == 0x7D:
                self.i += 1
                self.open -= 1
                return out
            else:
                self.fail("a comma or the end of the object is due")

    def array(self):
        self.opener()
        out = []
        self.space()
        if self.peek() == 0x5D:
            self.i += 1
            self.open -= 1
            return out
        while True:
            self.space()
            out.append(self.value())
            self.space()
            c = self.peek()
            if c == 0x2C:
                self.i += 1
            elif c == 0x5D:
                self.i += 1
                self.open -= 1
                return out
            else:
                self.fail("a comma or the end of the list is due")

    def string(self):
        d, n = self.d, len(self.d)
        self.i += 1
        begin = i = self.i
        while True:
            if i >= n:
                self.fail("the text ends in a string", n)
            c = d[i]
            if c == 0x22:
                self.i = i + 1
                return d[begin:i].decode("utf-8"), i
            if c < 0x20 or c == 0x5C:
                self.fail("no such byte in a string", i)
            if c < 0x80:
                i += 1
                continue
            if 0xC2 <= c <= 0xDF:
                k, lo, hi = 1, 0x80, 0xBF
            elif 0xE0 <= c <= 0xEF:
                k, lo, hi = 2, 0xA0 if c == 0xE0 else 0x80, 0x9F if c == 0xED else 0xBF
            elif 0xF0 <= c <= 0xF4:
                k, lo, hi = 3, 0x90 if c == 0xF0 else 0x80, 0x8F if c == 0xF4 else 0xBF
            else:
                self.fail("no UTF-8", i)
            i += 1
            for _ in range(k):
                if i >= n:
                    self.fail("the text ends in a character", n)
                if not lo <= d[i] <= hi:
                    self.fail("no UTF-8", i)
                lo, hi = 0x80, 0xBF
                i += 1


# ---------------------------------------------------------------- the document [63-67], [F 15-19]

def bad(why):
    raise Refuse("document", why)


def need(ok, why):
    if not ok:
        bad(why)


def members(v, names, what):
    need(isinstance(v, dict) and set(v) == set(names), f"{what}: exactly {sorted(names)}")


def text(v):
    return isinstance(v, str)


def num(v):
    return isinstance(v, int) and not isinstance(v, bool)


def plain(name):
    return text(name) and name != "" and "." not in name


class Doc:
    pass


def children(node):
    k = node[0]
    if k == "let":
        return [node[1], node[2]]
    if k == "call":
        return list(node[2])
    if k == "tuple":
        return list(node[1])
    if k == "case":
        return [node[3]]
    if k == "case_of":
        return [node[1]] + [b for _, b in node[3]] + ([] if node[4] is None else [node[4]])
    if k == "prim":
        return list(node[2])
    if k == "length":
        return [node[1]]
    if k == "get":
        return [node[1], node[2]]
    return []


def shape(node, what):
    need(isinstance(node, list) and node and text(node[0]), what)
    k, n = node[0], len(node)
    ok = {
        "local": lambda: n == 2 and text(node[1]),
        "literal": lambda: n == 2 and text(node[1]),
        "let": lambda: n == 3 and text(node[1]) and text(node[2]),
        "call": lambda: n == 3 and text(node[1]) and isinstance(node[2], list) and all(map(text, node[2])),
        "tuple": lambda: n == 2 and isinstance(node[1], list) and all(map(text, node[1])),
        "case": lambda: n == 4 and text(node[1]) and num(node[2]) and text(node[3]),
        "case_of": lambda: n == 5 and text(node[1]) and text(node[2]) and isinstance(node[3], list)
        and all(isinstance(b, list) and len(b) == 2 and num(b[0]) and text(b[1]) for b in node[3]) and (node[4] is None or text(node[4])),
        "prim": lambda: n == 3 and node[1] in PRIMS and isinstance(node[2], list) and len(node[2]) == 2 and all(map(text, node[2])),
        "length": lambda: n == 2 and text(node[1]),
        "get": lambda: n == 3 and text(node[1]) and text(node[2]),
    }.get(k)
    need(ok is not None and ok(), what)


def pattern(p, what):
    need(isinstance(p, list) and p, what)
    if p[0] == "var":
        need(len(p) == 2 and plain(p[1]), what)
    elif p[0] == "con":
        need(len(p) == 4 and text(p[1]) and num(p[2]) and isinstance(p[3], list) and len(p[3]) <= 1, what)
        for q in p[3]:
            pattern(q, what)
    else:
        bad(what)


def variables(p, at=0):
    """(depth, name) of every variable, outer to inner."""
    if p[0] == "var":
        yield at, p[1]
    for q in p[3] if p[0] == "con" else []:
        yield from variables(q, at + 1)


def check(j):
    d = Doc()
    d.j = j
    members(j, "batch start context pool admissions offered builtin_pool grant declarations program selection".split(), "the document")
    need(text(j["batch"]) and text(j["start"]), "batch and start")
    c = j["context"]
    members(c, "admission admission_map build descriptors export program schedule scope".split(), "context")
    need(all(text(c[k]) for k in ("admission", "admission_map", "build", "program")), "strings of the context")
    members(c["descriptors"], ("canonical", "hash", "profile"), "descriptors")
    need(c["export"] == "b" and c["scope"] == "serial-root" and c["descriptors"]["canonical"] == "K0" and c["descriptors"]["hash"] == "H0", "fixed texts")
    need(text(c["descriptors"]["profile"]), "the profile is a string")
    if c["descriptors"]["profile"] != "a4-pair":
        raise ValueError("another profile")
    # the pool [64]
    pool = j["pool"]
    need(isinstance(pool, dict), "pool")
    d.pool = {}
    for label, v in pool.items():
        if num(v):
            d.pool[label] = ("natural", v)
            continue
        need(isinstance(v, list) and v and text(v[0]), "a value of the pool")
        if v[0] == "natural":
            need(len(v) == 3 and num(v[1]) and text(v[2]) and len(v[2]) == v[1] >= 1 and set(v[2]) <= {"0", "1"} and (v[2][-1] == "1" or v[2] == "0"), "natural")
            d.pool[label] = ("natural", int(v[2][::-1], 2))
        elif v[0] == "tuple":
            need(len(v) == 2 and isinstance(v[1], list) and all(text(x) and x in pool for x in v[1]), "tuple")
            d.pool[label] = ("tuple", tuple(v[1]))
        elif v[0] == "case":
            need(len(v) == 5 and text(v[1]) and num(v[2]) and num(v[3]) and text(v[4]) and v[4] in pool, "case")
            d.pool[label] = ("case", v[1], v[2], v[3], v[4])
        else:
            bad("a value of the pool")
    kids = lambda v: v[1] if v[0] == "tuple" else (v[4],) if v[0] == "case" else ()
    state, order = {}, []
    for root in d.pool:
        stack = [(root, 0)]
        while stack:
            x, i = stack.pop()
            if i == 0:
                if state.get(x) == 2:
                    continue
                need(state.get(x) != 1, "a value contains itself")
                state[x] = 1
            ks = kids(d.pool[x])
            if i < len(ks):
                stack.append((x, i + 1))
                if state.get(ks[i]) != 2:
                    need(state.get(ks[i]) != 1, "a value contains itself")
                    stack.append((ks[i], 0))
            else:
                state[x] = 2
                order.append(x)
    content, seen = {}, {}
    for x in order:
        v = d.pool[x]
        key = v if v[0] == "natural" else ("tuple", tuple(content[y] for y in v[1])) if v[0] == "tuple" else ("case", v[1], v[2], v[3], content[v[4]])
        need(key not in seen, "two labels hold equal contents")
        seen[key] = content[x] = len(seen)
    d.order = order
    adm = j["admissions"]
    need(isinstance(adm, dict) and all(text(x) and x in pool for x in adm.values()), "admissions")
    need(isinstance(j["offered"], list) and len(j["offered"]) == 1 and text(j["offered"][0]), "offered")
    need(isinstance(j["builtin_pool"], list) and all(text(x) and x in pool for x in j["builtin_pool"]), "builtin_pool")
    need(isinstance(j["grant"], dict) and set(j["grant"]) <= {"W", "C"} and all(map(num, j["grant"].values())), "grant")
    dec = j["declarations"]
    if isinstance(dec, dict):
        d.declared = list(dec.items())
    else:
        need(isinstance(dec, list) and all(isinstance(x, list) and len(x) == 2 for x in dec), "declarations")
        d.declared = [tuple(x) for x in dec]
    need(all(text(n) and num(k) and not any(m in n for m in MARKS) for n, k in d.declared), "declarations")
    s = j["selection"]
    need(isinstance(s, list) and len(s) == 3 and text(s[0]) and text(s[1]) and num(s[2]), "selection")
    # the program [65, 66]
    p = j["program"]
    members(p, ("entry", "definitions"), "program")
    defs = p["definitions"]
    need(isinstance(defs, dict) and text(p["entry"]) and p["entry"] in defs, "entry")
    d.defs, d.entry = defs, p["entry"]
    for f, v in defs.items():
        need(plain(f) and isinstance(v, dict) and set(v) in ({"parameters", "sites", "root"}, {"parameters", "sites", "rules"}), "a definition")
        ps, sites = v["parameters"], v["sites"]
        need(isinstance(ps, list) and all(plain(x) and x != "entry" for x in ps) and len(set(ps)) == len(ps), "parameters")
        need(isinstance(sites, dict) and all(plain(x) and x != "entry" for x in sites) and not set(ps) & set(sites), "sites")
        for node in sites.values():
            shape(node, "a node")
        if "rules" in v:
            need(isinstance(v["rules"], list), "rules")
            for r in v["rules"]:
                members(r, ("patterns", "body"), "a rule")
                need(isinstance(r["patterns"], list) and text(r["body"]), "a rule")
                for q in r["patterns"]:
                    pattern(q, "a pattern")
        else:
            need(text(v["root"]), "root")
    need("root" in defs[d.entry] and len(defs[d.entry]["parameters"]) == 1, "the entry has a root and one parameter")
    d.binder = {}
    for f, v in defs.items():
        sites, met = v["sites"], set()
        if "root" in v:
            starts = [(v["root"], [("p", f, x) for x in v["parameters"]])]
        else:
            starts = []
            for i, r in enumerate(v["rules"]):
                names = []
                for q in r["patterns"]:
                    names += [x for _, x in variables(q) if x not in names]
                starts.append((r["body"], [("r", f, i, x) for x in names]))
        stack = list(reversed(starts))
        while stack:
            o, scope = stack.pop()
            need(o in sites, "a site that is not there")
            need(o not in met, "a site at two places")
            met.add(o)
            node = sites[o]
            k = node[0]
            if k == "local":
                hits = [b for b in scope if written(b) == node[1]]
                need(len(hits) == 1, "a local names one binder")
                d.binder[f, o] = hits[0]
            elif k == "literal":
                need(node[1] in pool, "a literal names a label")
            elif k == "let":
                stack += [(node[1], scope), (node[2], scope + [("l", f, o)])]
            elif k == "case_of":
                stack.append((node[1], scope))
                stack += [(b, scope + [("b", f, o, i)]) for i, (_, b) in enumerate(node[3])]
                stack += [] if node[4] is None else [(node[4], scope)]
            else:
                if k == "call":
                    need(node[1] in defs and len(node[2]) == len(defs[node[1]]["parameters"]) >= 1, "a call")
                ks = children(node)
                if k == "prim" and ks[0] == ks[1]:
                    ks = ks[:1]
                stack += [(x, scope) for x in ks]
        need(met == set(sites), "a site on no path")
    # the schedule [215-223]
    h = c["schedule"]
    d.stop = None
    if h != "no-external-interruption":
        members(h, ("selection", "after", "cause"), "schedule")
        t = h["selection"]
        need(isinstance(t, list) and len(t) == 3 and text(t[0]) and text(t[1]) and num(t[2]) and t[2] >= 1 and t[0] in defs, "the selection of the schedule")
        need(t[1] == "entry" and t[0] == d.entry or t[1] in defs[t[0]]["sites"] and defs[t[0]]["sites"][t[1]][0] not in ("let", "case_of"), "a site with an event")
        need(h["after"] in ("before-quote", "hold", "commit") and text(h["cause"]), "after and cause")
        d.stop = (t[0], t[1], t[2], h["after"], h["cause"])
    # the walks [K 36]
    d.literals = [(f, o, n[1]) for f, v in defs.items() for o, n in v["sites"].items() if n[0] == "literal"]
    size = {}
    for x in order:
        size[x] = min(10**9, 1 + sum(size[y] for y in kids(d.pool[x])))
    first = [adm[j["offered"][0]]] if j["offered"][0] in adm else []
    need(sum(size[x] for x in first + [x for _, _, x in d.literals]) <= 100_000, "walk of the offered value and the literals")
    met, stack = set(), list(j["builtin_pool"])
    while stack:
        x = stack.pop()
        if x not in met:
            met.add(x)
            stack += kids(d.pool[x])
    need(len(met) <= 100_000, "walk of the reserved labels")
    d.kids = kids
    return d


def written(b):
    return f"{b[1]}.{b[2]}" if b[0] in "pl" else f"{b[1]}.{b[2]}.b{b[3]}" if b[0] == "b" else f"{b[1]}.r{b[2]}.{b[3]}"


# ---------------------------------------------------------------- the grounds [F 89-120] and the screen [205, 207]

def grounds(d, observer):
    j, out = d.j, []
    add = lambda cat, cause, locus, **extra: out.append((cat, cause, locus, extra))
    if "W" not in j["grant"] or "C" not in j["grant"]:
        add("configuration", "missing-required-grant", {"kind": "export", "export": j["context"]["export"]})
    if observer == "linked-exact":
        f, o, v = j["selection"]
        locus = {"kind": "selection", "selection": j["selection"]}
        if v == 0:
            add("configuration", "visit-zero", locus)
        if f not in d.defs or o != "entry" and o not in d.defs[f]["sites"]:
            add("configuration", "unknown-occurrence", locus)
        elif o == "entry" and f != d.entry or o != "entry" and d.defs[f]["sites"][o][0] in ("let", "case_of"):
            add("admission", "structural-selection", locus)
    if j["offered"][0] not in j["admissions"]:
        add("admission", "unadmitted-handle", {"kind": "handle", "admission_map": j["context"]["admission_map"], "offered": j["offered"]})
    names = [n for n, _ in d.declared]
    for i, n in enumerate(names):
        locus = {"kind": "declaration", "declaration_position": i}
        if n in BUILTINS:
            add("admission", "built-in-choice-redeclared", locus, choice=n)
        if n in names[:i]:
            add("admission", "duplicate-choice-declaration", locus, choice=n)
    counts = dict(BUILTINS)
    for n, k in d.declared:
        counts[n] = None if n in BUILTINS or names.count(n) > 1 else k
    d.counts = counts
    GONE = object()
    of = lambda n: counts.get(n, GONE)          # a number, None if the name denotes no single choice, GONE if not declared

    def root(label, locus):
        stack = [(label, (label,))]
        while stack:
            x, path = stack.pop()
            v = d.pool[x]
            if v[0] == "case":
                extra = dict(alternative=v[3], catalogue_reference=x, choice=v[1], count=v[2], path=list(path))
                if of(v[1]) is GONE or of(v[1]) is not None and of(v[1]) != v[2]:
                    add("admission", "choice-descriptor-outside-program", locus, **extra)
                if v[3] >= v[2]:
                    add("admission", "root-case-number-out-of-range", locus, **extra)
            stack += [(y, path + (y,)) for y in reversed(d.kids(v))]
    if j["offered"][0] in j["admissions"]:
        x = j["admissions"][j["offered"][0]]
        root(x, {"kind": "input", "handle": j["offered"][0], "reference": x})
    for f, o, x in d.literals:
        root(x, {"kind": "literal", "definition": f, "occurrence": o, "reference": x, "site": f"{f}.{o}"})
    faults = {}                                 # how many grounds the paths from a label give, each path counted

    def below(x):
        todo = [x]
        while todo:
            y = todo[-1]
            kids = d.kids(d.pool[y])
            left = [k for k in kids if k not in faults]
            if left:
                todo += left
                continue
            v = d.pool[y]
            faults[y] = sum(faults[k] for k in kids)
            if v[0] == "case":
                faults[y] += (of(v[1]) is GONE or of(v[1]) is not None and of(v[1]) != v[2]) + (v[3] >= v[2])
            todo.pop()
        return faults[x]
    need(sum(below(x) for x in j["builtin_pool"]) <= 100_000, "grounds of the reserved labels")     # [K 36], [E3 118]
    for x in j["builtin_pool"]:
        root(x, {"kind": "builtin", "reference": x})
    for f, v in d.defs.items():
        for o, n in v["sites"].items():
            if n[0] == "case":
                locus = {"kind": "constructor", "definition": f, "occurrence": o}
                if of(n[1]) is GONE:
                    add("admission", "undeclared-choice", locus, choice=n[1], alternative=n[2])
                elif of(n[1]) is not None and n[2] >= of(n[1]):
                    add("admission", "case-number-out-of-range", locus, choice=n[1], alternative=n[2], count=of(n[1]))
            if n[0] == "case_of":
                locus, k, met = {"kind": "occurrence", "definition": f, "occurrence": o}, of(n[2]), set()
                if k is GONE:
                    add("admission", "undeclared-analysis-choice", locus, choice=n[2])
                known = {} if k is GONE or k is None else {"count": k}
                for i, (a, _) in enumerate(n[3]):
                    if a in met:
                        add("admission", "duplicate-branch-number", locus, choice=n[2], position=i, alternative=a, **known)
                    met.add(a)
                    if known and a >= k:
                        add("admission", "branch-number-out-of-range", locus, choice=n[2], position=i, alternative=a, **known)
                if known and n[4] is None and len({a for a in met if a < k}) < k:
                    add("admission", "incomplete-case-coverage", locus)
        if "rules" in v:
            if not v["rules"]:
                add("admission", "empty-rule-definition", {"kind": "definition", "definition": f})
            for i, r in enumerate(v["rules"]):
                if len(r["patterns"]) != len(v["parameters"]):
                    add("admission", "rule-head-arity", {"kind": "rule-head", "definition": f, "rule": i}, expected=len(v["parameters"]), observed=len(r["patterns"]))
                met = set()
                for q, p in enumerate(r["patterns"], 1):
                    depth = 0
                    while True:
                        locus = {"kind": "rule-head", "definition": f, "rule": i, "parameter_position": q, "payload_depth": depth}
                        if p[0] == "var":
                            if p[1] in met:
                                add("admission", "duplicate-pattern-variable", locus, variable=p[1])
                            met.add(p[1])
                            break
                        if of(p[1]) is GONE:
                            add("admission", "undeclared-pattern-choice", locus, choice=p[1])
                        elif of(p[1]) is not None and p[2] >= of(p[1]):
                            add("admission", "pattern-alternative-out-of-range", locus, choice=p[1], alternative=p[2], count=of(p[1]))
                        if not p[3]:
                            break
                        p, depth = p[3][0], depth + 1
    return out


def screen(d):
    met, todo = {d.entry}, [d.entry]
    while todo:
        f = todo.pop()
        v = d.defs[f]
        if "root" in v:
            roots = [v["root"]]
        else:
            roots = []
            for r in v["rules"]:
                roots.append(r["body"])
                if all(p[0] == "var" for p in r["patterns"]) and len({p[1] for p in r["patterns"]}) == len(r["patterns"]):
                    break
        while roots:
            o = roots.pop()
            n = v["sites"][o]
            ks = children(n)
            roots += ks
            if n[0] in ("prim", "get", "length"):
                for x in ks:
                    while v["sites"][x][0] == "let":
                        x = v["sites"][x][2]
                    if v["sites"][x][0] == "case_of":
                        raise Refuse("screen", f"{f}.{o}: an operand is an analysis")
            if n[0] == "call" and n[1] not in met:
                met.add(n[1])
                todo.append(n[1])


# ---------------------------------------------------------------- values

class V:
    __slots__ = ("name", "kind", "n", "slots", "tag")

    def __init__(self, name, kind, n=None, slots=(), tag=None):
        self.name, self.kind, self.n, self.slots, self.tag = name, kind, n, slots, tag

    def h(self):
        return bits(self.n) if self.kind == "natural" else 1

    def header(self):
        if self.kind == "natural":
            return {"kind": "natural"}
        if self.kind == "tuple":
            return {"kind": "tuple", "arity": len(self.slots)}
        return {"kind": "case", "choice": self.tag[0], "count": self.tag[1], "alternative": self.tag[2]}


ZERO = ["canonical", "natural-zero"]


class Stop(Exception):
    pass


class Fail(Exception):
    pass


def place(f, o):
    return {"definition": f, "occurrence": o, "site": f"{f}.{o}"}


def digits(n):
    return bin(n)[2:]


class Got:
    """What a site gives: the value, the payment that supplied it, and the origin of a bare none."""
    __slots__ = ("v", "paid", "origin")

    def __init__(self, v, paid, origin=None):
        self.v, self.paid, self.origin = v, paid, origin


class Run:
    def __init__(self, d, observer, limit):
        self.d, self.observer, self.limit, self.lines = d, observer, limit, []
        j = d.j
        self.W, self.C = j["grant"]["W"], j["grant"]["C"]
        self.commits, self.total, self.latest, self.formed, self.acts = 0, [0, 0], [0, 0], 0, 0
        self.visits, self.frames, self.opened = {}, [], []
        self.sample = None
        self.names()
        self.context()

    def dump(self, line):
        if len(self.lines) >= self.limit:
            raise TooLong()
        self.lines.append(json.dumps(line, ensure_ascii=False, sort_keys=True, separators=(",", ":")).encode())

    # E4-c, names [183-199]
    def names(self):
        d, j = self.d, self.d.j
        used, stack = set(), [j["admissions"][j["offered"][0]]] + list(j["builtin_pool"]) + [x for _, _, x in d.literals]
        while stack:
            x = stack.pop()
            if x not in used:
                used.add(x)
                stack += d.kids(d.pool[x])
        self.pool, self.empty, self.none = {}, None, None
        for x in d.order:
            v = d.pool[x]
            if v[0] == "natural":
                self.pool[x] = V(ZERO if v[1] == 0 else x, "natural", n=v[1])
            elif v[0] == "tuple":
                self.pool[x] = V(x, "tuple", slots=tuple(self.pool[y] for y in v[1]))
                if not v[1] and x in used:
                    self.empty = self.pool[x]
            else:
                self.pool[x] = V(x, "case", slots=(self.pool[v[4]],), tag=(v[1], v[2], v[3]))
                if v[1:4] == ("option", 2, 0) and d.pool[v[4]] == ("tuple", ()) and x in used:
                    self.none = self.pool[x]
        self.empty = self.empty or V(["builtin", "empty-tuple"], "tuple")
        self.none = self.none or V(["builtin", "none"], "case", slots=(self.empty,), tag=("option", 2, 0))

    # [M 63-95]
    def context(self):
        d, j = self.d, self.d.j
        c = dict(j["context"])
        c["admitted_input"] = self.pool[j["admissions"][j["offered"][0]]].name
        if any(v == ("natural", 0) for v in d.pool.values()):
            c["canonical_zero"] = ZERO
        c["choices"] = {**dict(d.declared), **BUILTINS}
        c["entry"], c["grant"], c["offered"], c["selection"] = d.entry, j["grant"], j["offered"], j["selection"]
        cover = {f: "all-variable-head" if any(all(p[0] == "var" for p in r["patterns"]) for r in v["rules"]) else "coverage-unestablished"
                 for f, v in d.defs.items() if "rules" in v}
        c["meaning_manifest"] = {"head_coverage": cover, "possible_effects": ["unmatched-call"] if "coverage-unestablished" in cover.values() else []}
        self.start_context = c

    # the pending lists [M 46-49, 259-317]
    def pending(self, kind):
        out = []
        for fr in self.frames:
            if fr["kind"] == kind:
                out.append({k: v for k, v in fr.items() if k != "kind"})
        return out

    def structure(self, transition, f, o, act, **more):
        self.dump({"activation": act, "available": [self.W, self.C], "batch": self.d.j["batch"], "committed_prefix": self.commits, "kind": "private-structure",
                   "observer": self.observer, "start": self.d.j["start"], "start_context": self.start_context, "transition": transition, **place(f, o), **more})

    def ended(self, stop):
        for a in reversed(self.opened):
            self.structure("analysis-subject-cut", a["f"], a["o"], a["act"], choice=a["choice"], stop=stop, subject_prefix_before=a["before"], subject_site=a["site"], visit=a["visit"])

    def event(self, f, o, act, name, source, q, after_refusal=None):
        """One event. q has kind, w, c, quote, stage and what its row needs. Gives (result, paid_event)."""
        key = f, o
        visit = self.visits[key] = self.visits.get(key, 0) + 1
        W, C = self.W, self.C
        plan = self.d.stop if self.d.stop and self.d.stop[:3] == (f, o, visit) else None
        here = {**place(f, o), "visit": visit}
        line = {"activation": act, "attempted_debit": None, "balances_before": [W, C], "batch": self.d.j["batch"], "committed_prefix_before": self.commits,
                "debit_attempted": False, "event": name, "event_debit": [0, 0], "fragments": [], "held_account": [], "holds_consumed": [], "holds_reached": [],
                "holds_released": [], "initial": [self.d.j["grant"]["W"], self.d.j["grant"]["C"]], "kind": "private-event", "observer": self.observer, "outstanding": [0, 0],
                "pending_arguments": self.pending("argument"), "request_prefix": [], "source": source, "start": self.d.j["start"], "start_context": self.start_context,
                "terminal": {}, "trail_prefix": [], **here}
        for member, kind in (("pending_construction", "construction"), ("pending_primitives", "primitive")):
            if self.pending(kind):
                line[member] = self.pending(kind)

        def close(phase, stop=None):
            line["phase"] = phase
            line["committed_prefix_after"], line["committed_pair"] = self.commits, list(self.total)
            line["latest_debit"], line["settled"] = list(self.latest), [self.W, self.C]
            if stop is not None:
                line["terminal"]["stop"] = stop
            self.dump(line)

        def host(after, outstanding):
            s = {"after": after, "cause": plan[4], "committed_pair": list(self.total), "committed_prefix": self.commits, "outstanding_at_stop": outstanding, "phase": "HostStop", **here}
            if after != "before-quote":
                s["scheduled_stage"] = {"hold": "after_full_hold", "commit": "after_commit"}[after]
            return s

        def finish(stop, public):
            self.ended(stop)
            raise Stop(public)

        if plan and plan[3] == "before-quote":
            line.update(requested=None, deficits=None, pending_loops=[], pending_primitives=self.pending("primitive"))
            s = host("before-quote", [0, 0])
            close("HostStop", s)
            finish(s, {"cause": plan[4]})

        prim = name in PRIMS
        dead = {"position_check": "unreached", "result_source": "unreached", "route": "unreached"}
        w, c, fr = q["w"], q["c"], line["fragments"]
        sized, paired = q["kind"] == "sized", q["kind"] == "paired"
        fr.append({"phase": "Quote", **q["quote"], "requested": [None, None] if q.get("certified") else [w, None] if sized else [w, c]})

        def refuse(axis, phase):
            if prim:
                line["primitive"] = dead
            s = {"axis": axis, "limiting_scope": "serial-root", "phase": phase, **here}
            close(phase, s)
            if after_refusal:
                after_refusal(visit)
            finish(s, {"axis": axis})

        if paired:
            fr.append({"phase": "PairCheck", "work_affordable": w <= W, "construction_affordable": c <= C})
            if w > W or c > C:
                line.update(requested=[w, c], deficits=[max(0, w - W), max(0, c - C)])
                refuse("work" if w > W else "construction", "PairCheck")
        elif q.get("certified") or w > W:
            check = {"phase": "WorkCheck", "affordable": False}
            if sized:
                low = q["S"]
                D = image(low, C)
                one, lack = only(low), only(D)
                check.update(size_pass="unreached", width_evidence={
                    "classification": "sufficient" if top(D) == 0 else "short" if bottom(D) > 0 else "undetermined", "deficit_image": D, "exact_deficit": lack, "exact_width": one,
                    "minimum": D["members"][0] if D["kind"] == "set" else D["lower"], "possible_widths": low,
                    "symbolic_deficit": {"C": C, "expression": f"max(0,{q['E']}-C)", "operands": q["refs"], "price_row": q["price_row"], "profile": "a4-pair", **here}})
                line.update(requested=[None if q.get("certified") else w, None if q.get("certified") else one], deficits=[None if q.get("certified") else w - W, lack])
                if q.get("certified"):
                    b = q["quote"]["e4_price"]["b"]
                    check["work_certificate"] = {"available": W, "power": b - 1, "row": "shl.natural", "width": b, "symbolic_deficit": {
                        "W": W, "expression": "a+b+R+T+gamma-W", "operands": q["refs"], "price_row": "shl.natural", "profile": "a4-pair", **here}}
            else:
                line.update(requested=[w, c], deficits=[w - W, 0])
            fr.append(check)
            refuse("work", "WorkCheck")
        else:
            fr.append({"phase": "WorkCheck", "affordable": True})
        line.update(requested=[w, c], deficits=[0, 0])
        hold = {"phase": "FullHold", "pair": [w, c], "unreserved": [W - w, C - c]}
        if sized:
            fr.append({"phase": "WorkHold", "pair": [w, 0], "unreserved": [W - w, C]})
            line["holds_reached"].append([w, 0])
            if "size" in q:
                fr.append({"phase": "SizePass", "construction": c, **q["size"]})
            if c > C:
                fr.append({"phase": "ConstructionCheck", "affordable": False, "deficit": c - C})
                fr.append({"phase": "Release", "pair": [w, 0]})
                line["holds_released"].append([w, 0])
                line["deficits"] = [0, c - C]
                refuse("construction", "ConstructionCheck")
            hold["replaces"] = [w, 0]
        fr.append(hold)
        line["holds_reached"].append([w, c])
        if plan and plan[3] == "hold":
            fr.append({"phase": "HostStop", "after": "hold", "cause": plan[4], "outstanding": [w, c]})
            fr.append({"phase": "Release", "pair": [w, c]})
            line["holds_released"].append([w, c])
            if prim:
                line["primitive"] = {**dead, "route": f"natural-{name}"} if name in ("add", "sub") and sized else dead
            s = host("hold", [w, c])
            close("HostStop", s)
            finish(s, {"cause": plan[4]})
        if "position" in q:
            fr.append({"phase": "PositionCheck", **q["position"]})
        self.W, self.C = W - w, C - c
        self.commits += 1
        self.total = [self.total[0] + w, self.total[1] + c]
        self.latest = [w, c]
        paid = {"activation": 1 if act is None else act, "commit_ordinal": self.commits, **here}
        stage, result = q["stage"](self.commits)
        fr.append({"phase": "Stage", **stage})
        fr.append({"phase": "Commit", "debit": [w, c], "paid_event": paid, "publication": stage})
        line.update(attempted_debit=[w, c], debit_attempted=True, event_debit=[w, c], holds_consumed=[[w, c]])
        if prim:
            line["primitive"] = {"result_source": {"kind": q["source_kind"], "reference": result.name}, "route": q["route"]}
            if not (name == "compare" and paired):
                line["primitive"]["position_check"] = "unreached"
        line["terminal"]["commit"] = paid
        if self.d.j["selection"] == [f, o, visit]:
            self.sample = [[w, c], [self.W, self.C]]
        if plan:
            s = host("commit", [0, 0])
            close("Commit", s)
            finish(s, {"cause": plan[4]})
        close("Commit")
        return result, paid

    def new(self, kind, **more):
        self.formed += 1
        return V(["formed", self.formed], kind, **more)

    # ------------------------------------------------------------ the sites
    def ev(self, f, o, act, env):
        n = self.d.defs[f]["sites"][o]
        k = n[0]
        if k == "literal":
            v = self.pool[n[1]]
            r, paid = self.event(f, o, act, "literal", {"literal": n[1], "reference": v.name}, self.read(v))
            return Got(r, paid)
        if k == "local":
            v, source = env[self.d.binder[f, o]]
            r, paid = self.event(f, o, act, "local", source, self.read(v))
            return Got(r, paid)
        if k == "let":
            got = self.ev(f, n[1], act, env)
            supply = {"initializer_origin": got.origin} if got.origin else {"initializer_paid_event": got.paid}
            row = {"binder": f"{f}.{o}", "bound_at_prefix": self.commits, "let_site": place(f, o), "reference": got.v.name, **supply}
            self.structure("let-extension", f, o, act, **row)
            return self.ev(f, n[2], act, {**env, ("l", f, o): (got.v, {**row, "activation": act})})
        if k == "case_of":
            return self.analysis(f, o, act, env, n)
        if k == "call":
            return self.call(f, o, act, env, n)
        kind = "construction" if k in ("tuple", "case") else "primitive"
        frame = {"kind": kind, "activation": act, "child": None, "completed": [], "event": n[1] if k == "prim" else k, "position": 0, **place(f, o)}
        if kind == "construction":
            frame["contribution_reads"] = []
        got = []
        ks = children(n)
        for i, x in enumerate(ks, 1):
            frame["child"], frame["position"] = x, i
            self.frames.append(frame)
            g = self.ev(f, x, act, env)
            self.frames.pop()
            got.append(g)
            frame["completed"] = frame["completed"] + [{"position": i, "reference": g.v.name, "site": place(f, x), **({"origin": g.origin} if g.origin else {"paid_event": g.paid})}]
            if kind == "construction":
                frame["contribution_reads"] = frame["contribution_reads"] + [{"access": "argument-contribution", "contribution": g.v.h(), "phase": "OperandObtained", "position": i, "reference": g.v.name}]
        operands = frame["completed"]
        vs = [g.v for g in got]
        if kind == "construction":
            s = sum(v.h() for v in vs)
            source = {"operands": operands}
            if k == "tuple":
                w, c, tag = s + len(vs) + 1, len(vs) + 1, None
            else:
                w, c, tag = s + 2, 2, (n[1], self.d.counts[n[1]], n[2])
                source.update(choice=n[1], count=tag[1], alternative=n[2])

            def stage(_):
                v = self.new(k, slots=tuple(vs), tag=tag)
                return {"header": v.header(), "reference": v.name, "slots": [x.name for x in vs]}, v
            q = {"kind": "paired", "w": w, "c": c, "quote": {"arity": len(vs), "contribution_reads": frame["contribution_reads"]}, "stage": stage}
            return Got(*self.event(f, o, act, k, source, q))
        heads = []
        for i, v in enumerate(vs, 1):
            head = {"access": "operand-header", "contribution": v.h(), "kind": v.kind, "phase": "Quote", "position": i, "reference": v.name}
            if v.kind == "natural":
                head["width"] = bits(v.n)
            if k == "length" and v.kind == "tuple":
                head["arity"] = len(v.slots)
            heads.append(head)
        q = self.length(vs[0]) if k == "length" else self.get(*vs) if k == "get" else self.prim(n[1], *vs)
        q["quote"] = {**q.get("quote", {}), "operand_headers": heads}
        q["refs"] = [v.name for v in vs]
        return Got(*self.event(f, o, act, n[1] if k == "prim" else k, {"operands": operands}, q))

    def read(self, v):
        return {"kind": "work", "w": 1, "c": 0, "quote": {}, "stage": lambda _: ({"reference": v.name}, v)}

    def length(self, t):
        if t.kind != "tuple":
            return {"kind": "work", "w": t.h() + 1, "c": 0, "stage": lambda _: ({"accesses": [], "reference": self.none.name, "result_source": {"kind": "admitted-none", "reference": self.none.name}, "route": "wrong-kind"}, self.none)}
        j = len(t.slots)

        def stage(_):
            v = self.new("natural", n=j)
            return {"accesses": [], "arity": j, "reference": v.name, "result_source": {"kind": "arity", "reference": v.name}, "route": "tuple", "width": bits(j)}, v
        return {"kind": "paired", "w": 1 + bits(j), "c": bits(j), "stage": stage}

    def get(self, t, i):
        q = {"kind": "work", "w": t.h() + i.h() + 1, "c": 0}
        ok = t.kind == "tuple" and i.kind == "natural"
        j = len(t.slots)
        if ok:
            q["position"] = {"accesses": [{"access": "index-value", "phase": "PositionCheck", "position": 2, "reference": i.name, "value": i.n}] if j >= 1 and bits(i.n) <= bits(j) else [],
                             "arity": j, "in_range": i.n < j, "index": i.name, "tuple": t.name}
        if ok and i.n < j:
            v, route, kind = t.slots[i.n], "in-range", "field-slot"
            looks = [{"access": "field-slot", "index": i.n, "obtained_reference": v.name, "phase": "Stage", "position": 1, "reference": t.name}]
        else:
            v, route, kind, looks = self.none, "out-of-range" if ok else "wrong-kind", "admitted-none", []
        q["stage"] = lambda _: ({"accesses": looks, "reference": v.name, "result_source": {"kind": kind, "reference": v.name}, "route": route}, v)
        return q

    # table E4-b [85-101], S [127-140], ranges [158-173]
    def prim(self, op, x, y):
        old = op in ("add", "sub", "compare")
        if x.kind != "natural" or y.kind != "natural":
            alpha = x.h() + y.h()
            price = {"R": 0, "T": 0, "alpha": alpha, "contributions": [x.h(), y.h()], "gamma": 1, "route": "wrong-kind" if old else f"{op}.wrong-kind"}
            member = {"add": "wrong_kind_add_price", "sub": "wrong_kind_sub_price", "compare": "b8_price"}.get(op, "e4_price")
            return {"kind": "work", "w": alpha + 1, "c": 0, "quote": {member: price}, "route": price["route"], "source_kind": "admitted-none",
                    "stage": lambda _: ({"construction": 0, "reference": self.none.name}, self.none)}
        X, Y = x.n, y.n
        a, b = bits(X), bits(Y)
        m = max(a, b)
        p = bits(2 * (a + b + 2))
        rng = lambda pos, first, last, sweep: {"first": first, "last": last, "position": pos, "reference": (x, y)[pos - 1].name, "sweep": sweep}
        whole = [rng(1, 0, a - 1, "column"), rng(2, 0, b - 1, "column")]
        if op == "compare":
            gamma = 1 + 2 * m if a == b else 1
            alt = 0 if X < Y else 1 if X == Y else 2
            if a != b:
                witness = {"digit_ranges": [], "method": "width", "widths": [a, b]}
            else:
                f = (X ^ Y).bit_length() - 1 if X != Y else None
                witness = {"digit_ranges": [rng(i, a - 1, f or 0, "compare") for i in (1, 2)], "first_difference": f, "method": "digits"}

            def stage(_):
                v = self.new("case", slots=(self.empty,), tag=("order", 3, alt))
                return {"construction": 2, "header": v.header(), "order_witness": witness, "payload_source": {"kind": "admitted-empty-tuple", "reference": self.empty.name},
                        "reference": v.name, "slots": [self.empty.name]}, v
            return {"kind": "paired", "w": a + b + 3 + 4 * p + gamma, "c": 2, "stage": stage, "route": "natural-compare", "source_kind": "order-case",
                    "quote": {"b8_price": {"R": 3, "T": 4 * p, "a": a, "alpha": a + b, "b": b, "gamma": gamma, "m": m, "p": p, "route": "natural-compare"}}}

        def number(n, ranges):
            def stage(_):
                v = self.new("natural", n=n)
                return {"binary_digits": digits(n), "digit_ranges": ranges, "natural": n, "reference": v.name, "width": bits(n)}, v
            return stage
        if op in ("add", "sub"):
            n = X + Y if op == "add" else max(X - Y, 0)
            R = m + 1 if op == "add" else a
            w = a + b + R + 4 * p + 2 * (m + 1)
            if op == "add":
                S = many(a + 1) if a == b >= 2 else many(m, m + 1)
            else:
                S = span(1, 1) if a < b else span(1, max(1, a - 1)) if a == b else span(1, a) if a == b + 1 else many(a - 1, a)
            return {"kind": "sized", "w": w, "c": bits(n), "S": S, "size": {"digit_ranges": whole}, "stage": number(n, whole), "route": f"natural-{op}", "price_row": op,
                    "source_kind": "constructed-sum" if op == "add" else "constructed-difference", "E": "bits(left+right)" if op == "add" else "bits(max(left-right,0))",
                    "quote": {f"natural_{op}_price": {"R": R, "T": 4 * p, "left_width": a, "m": m, "p": p, "right_width": b, "work": w}}}
        u, l = 2**b - 1 if b < 200_000 else None, 0 if b == 1 else 2 ** (b - 1) if b < 200_000 else None
        price = {"a": a, "alpha": a + b, "b": b, "route": f"{op}.natural"}
        q = {"kind": "sized", "price_row": f"{op}.natural", "quote": {"e4_price": price},
             "source_kind": {"mul": "constructed-product", "divmod": "formed-tuple", "shl": "constructed-shift", "shr": "constructed-shift"}.get(op, "constructed-bits"),
             "E": {"mul": "bits(left*right)", "divmod": "3+bits(quotient)+bits(remainder)", "shl": "bits(left<<right)", "shr": "bits(left>>right)", "and": "bits(left&right)",
                   "or": "bits(left|right)", "xor": "bits(left^right)"}[op]}
        if op == "mul":
            R = a + b
            T, gamma, n = R + 8 * p, a * b + 2 * R, X * Y
            q.update(c=bits(n), S=many(1, m) if min(a, b) == 1 else many(a + b - 1, a + b), size={"digit_ranges": whole}, stage=number(n, []))
        elif op == "divmod":
            price["divisor_classification"] = {"classification": "positive" if Y else "zero", "method": "validated-width" if b >= 2 else "zero-mark", "reference": y.name}
            if Y == 0:
                R, T, gamma = 3, 0, 1
                price["route"] = "divmod.zero"

                def stage(_):
                    zero = V(ZERO, "natural", n=0)
                    v = self.new("tuple", slots=(zero, x))
                    return {"construction": 3, "header": v.header(), "reference": v.name, "slots": [ZERO, x.name],
                            "slot_origins": [{"reference": ZERO, "source": "descriptor-canonical-zero"}, {"reference": x.name, "source": "obtained-dividend"}]}, v
                q.update(kind="paired", c=3, stage=stage)
            else:
                Q, r = divmod(X, Y)
                K, B, R = max(1, a - b + 1), b + 1, a + 4
                price["K"] = K
                widths = {"quotient": bits(Q), "remainder": bits(r)}
                short = a < b
                T, gamma = (8 * p, R) if short else (B + K + 8 * p, B + K * (B + 1) + b + R)
                price["route"] = "divmod.short" if short else "divmod.funded"
                c = 3 + bits(Q) + bits(r)

                def stage(_):
                    one = self.new("natural", n=Q)
                    two = self.new("natural", n=r)
                    v = self.new("tuple", slots=(one, two))
                    parts = [{"binary_digits": digits(z.n), "natural": z.n, "reference": z.name, "role": role, "width": bits(z.n)} for z, role in ((one, "quotient"), (two, "remainder"))]
                    return {"construction": c, "digit_ranges": [rng(1, a - 1, 0, "remainder-emission")] if short else [], "header": v.header(), "natural_stages": parts,
                            "reference": v.name, "slots": [one.name, two.name], "widths": widths}, v
                q.update(c=c, stage=stage)
                if short:
                    q["kind"] = "paired"
                else:
                    q["price_row"] = "divmod.funded"            # the row's name [M 662]; my first version wrote divmod.natural
                    q.update(S=span(a + 4, a + 4) if b == 1 else span(max(5, a - b + 4), R), size={"digit_ranges": [rng(1, a - 1, 0, "dividend"), rng(2, 0, b - 1, "divisor")], "widths": widths})
        elif op == "shl" and X == 0:
            R, gamma = 1, 1
            p = bits(2 * (R + 2))
            T = 4 * p
            price["route"] = "shl.zero"
            q.update(kind="paired", c=1, stage=number(0, []))
        elif op == "shl":
            if b >= bits(self.W) + 2:           # the certified stop [148-154]
                q.update(certified=True, w=None, c=None, S={"kind": "interval", "lower": {"power": b - 1, "plus": a, "minus": 0}, "upper": {"power": b, "plus": a, "minus": 1}})
                return q
            R = a + u
            p = bits(2 * (R + 2))
            T, gamma = 4 * p, b + R
            q.update(c=a + Y, S=span(a + l, a + u), size={"digit_ranges": [rng(2, b - 1, 0, "amount")]}, stage=lambda k: number(X << Y, [rng(1, 0, a - 1, "copy")])(k))
        elif op == "shr":
            near = b <= bits(a)
            R = max(1, a - l) if near else 1
            p = bits(2 * (a + 2))
            T, gamma = 4 * p, b + R if near else 1
            n = X >> Y if Y < a else 0
            q.update(c=max(1, a - Y), stage=number(n, [rng(1, Y, a - 1, "copy")] if Y < a else []), S=span(max(1, a - u), max(1, a - l)) if near else span(1, 1))
            if near:
                q["size"] = {"digit_ranges": [rng(2, b - 1, 0, "amount")]}
            else:
                q["quote"]["header_size"] = {"basis": "headers", "construction": 1, "size_pass": "unreached"}
        else:
            n = X & Y if op == "and" else X | Y if op == "or" else X ^ Y
            c, t = bits(n), min(a, b) if op == "and" else m
            R, T = t, 4 * p
            gamma = R + 1
            S = {"and": many(a) if a == b else span(1, min(a, b)), "or": many(m), "xor": many(m) if a != b else span(1, max(1, a - 1))}[op]
            q.update(c=c, S=S, size={"digit_ranges": [rng(i, min(t, v) - 1, c - 1, "column") for i, v in ((1, a), (2, b)) if min(t, v) >= c]},
                     stage=number(n, [rng(i, 0, min(c, v) - 1, "column") for i, v in ((1, a), (2, b))]))
        price.update(R=R, T=T, gamma=gamma, p=p)
        q["w"] = a + b + R + T + gamma
        q["route"] = price["route"]
        return q

    # [M 1011-1048]
    def analysis(self, f, o, act, env, n):
        key = f, o
        visit = self.visits[key] = self.visits.get(key, 0) + 1
        choice = [n[2], self.d.counts[n[2]]]
        before, site = self.commits, place(f, n[1])
        self.structure("analysis-enter", f, o, act, choice=choice, subject_prefix_before=before, subject_site=site, visit=visit)
        self.opened.append({"f": f, "o": o, "act": act, "choice": choice, "before": before, "site": site, "visit": visit})
        got = self.ev(f, n[1], act, env)
        self.opened.pop()
        v, supply = got.v, got.origin or got.paid
        looks = [{"access": "subject-header", "phase": "AnalysisSelection", "reference": v.name}]
        head = dict(choice=choice, subject_header=v.header(), subject_origin=supply, subject_prefix_before=before, subject_reference=v.name, subject_site=site, visit=visit)
        if v.kind != "case" or [v.tag[0], v.tag[1]] != choice:
            self.structure("analysis-select", f, o, act, accesses=looks, selection={"kind": "Q-CaseNone", "reference": self.none.name}, **head)
            return Got(self.none, got.paid, {"activation": act, "origin": "Q-CaseNone", "visit": visit, **place(f, o)})
        for i, (alt, body) in enumerate(n[3]):
            if alt == v.tag[2]:
                load = v.slots[0]
                looks.append({"access": "payload-reference", "obtained_reference": load.name, "phase": "AnalysisSelection", "reference": v.name})
                row = {"activation": act, "analysis_site": place(f, o), "analysis_visit": visit, "binder": f"{f}.{o}.b{i}", "bound_at_prefix": self.commits, "branch_position": i,
                       "reference": load.name, "subject_origin": supply, "subject_reference": v.name}
                self.structure("analysis-select", f, o, act, accesses=looks, selection={"kind": "branch", "binding": row, "body": place(f, body), "position": i}, **head)
                return self.ev(f, body, act, {**env, ("b", f, o, i): (load, row)})
        self.structure("analysis-select", f, o, act, accesses=looks, selection={"kind": "else", "body": place(f, n[4])}, **head)
        return self.ev(f, n[4], act, env)

    def call(self, f, o, act, env, n):
        g, d = n[1], self.d.defs[n[1]]
        frame = {"kind": "argument", "activation": act, "child": None, "completed": [], "position": 0, "target": g, **place(f, o)}
        got = []
        for i, x in enumerate(n[2], 1):
            frame["child"], frame["position"] = x, i
            self.frames.append(frame)
            r = self.ev(f, x, act, env)
            self.frames.pop()
            got.append(r)
            frame["completed"] = frame["completed"] + [{"position": i, "reference": r.v.name, **({"origin": r.origin} if r.origin else {"paid_event": r.paid})}]
        ready = [{"position": i, "reference": r.v.name, "paid_event": r.paid, **({"origin": r.origin} if r.origin else {})} for i, r in enumerate(got, 1)]
        binders = [f"{g}.{p}" for p in d["parameters"]]
        ruled = "rules" in d

        def stage(ordinal):
            self.acts += 1
            return {"activation": self.acts, "bindings": [{"binder": b, "bound_by_commit": ordinal, "reference": r.v.name} for b, r in zip(binders, got)], "definition": g}, None

        def unreached(visit):
            self.structure("rule-selection", f, o, act, phase="WorkCheck", ready_arguments=ready, selection="unreached", target=g, visit=visit)
        q = {"kind": "work", "w": 1, "c": 0, "quote": {"prepayment": ready}, "stage": stage}
        _, paid = self.event(f, o, act, "call", {"child_sites": list(n[2]), "formals": binders, "target": g}, q, unreached if ruled else None)
        new = self.acts
        if not ruled:
            env2 = {("p", g, p): (r.v, {"binder": f"{g}.{p}", "bound_by_commit": self.commits, "reference": r.v.name}) for p, r in zip(d["parameters"], got)}
            return Got(self.ev(g, d["root"], new, env2).v, paid)
        rejected, line = [], dict(call_commit_ordinal=self.commits, callee_activation=new, phase="RuleSelection", ready_arguments=ready, target=g, visit=paid["visit"])
        for i, rule in enumerate(d["rules"]):
            looks, rows, env2, failure, at = [], [], {}, None, None
            for q, (p, r) in enumerate(zip(rule["patterns"], got), 1):
                v, depth = r.v, 0
                look = lambda access, **more: looks.append({"access": access, "parameter_position": q, "payload_depth": depth, "phase": "RuleSelection", "reference": v.name, **more})
                while p[0] == "con":
                    look("pattern-header", header=v.header())
                    want = (p[1], self.d.counts[p[1]], p[2])
                    if v.kind != "case":
                        failure = {"payload_depth": depth, "reason": "non-case"}
                        break
                    if v.tag != want:
                        failure = {"payload_depth": depth, "reason": "different-tag", "expected": list(want), "observed": list(v.tag)}
                        break
                    look("pattern-payload-reference", obtained_reference=v.slots[0].name)
                    v, depth = v.slots[0], depth + 1
                    if not p[3]:
                        look("empty-payload-header", header=v.header())
                        if v.kind != "tuple" or v.slots:
                            failure = {"payload_depth": depth, "reason": "non-empty-payload"}
                        break
                    p = p[3][0]
                if failure:
                    at = q
                    break
                if p[0] == "var":
                    row = {"activation": new, "argument_paid_event": r.paid, "argument_reference": r.v.name, "binder": f"{g}.r{i}.{p[1]}", "bound_at_prefix": self.commits,
                           "parameter_position": q, "payload_depth": depth, "reference": v.name, "rule": i, **({"argument_origin": r.origin} if r.origin else {})}
                    rows.append(row)
                    env2["r", g, i, p[1]] = (v, row)
            if failure is None:
                self.structure("rule-selection", f, o, act, rejected=rejected, selection="matched", selected={"accesses": looks, "body": place(g, rule["body"]), "rule": i, "substitution": rows}, **line)
                return Got(self.ev(g, rule["body"], new, env2).v, paid)
            rejected.append({"accesses": looks, "discarded_bindings": rows, "failing_position": at, "failure": failure, "rule": i})
        self.structure("rule-selection", f, o, act, rejected=rejected, selection="unmatched", failure={"argument_references": [r.v.name for r in got], "definition": g, "held": []}, **line)
        raise Fail(g, [r.v for r in got])

    # ------------------------------------------------------------ the whole run and its projection [M 1206-1285]
    def go(self):
        d, j = self.d, self.d.j
        e, h = d.entry, j["offered"][0]
        param = d.defs[e]["parameters"][0]
        v = self.pool[j["admissions"][h]]

        def stage(ordinal):
            self.acts += 1
            return {"activation": self.acts, "bindings": [{"binder": f"{e}.{param}", "bound_by_commit": ordinal, "reference": v.name}], "definition": e}, None
        shown, looks = {}, []
        try:
            self.event(e, "entry", None, "entry", {"binder": f"{e}.{param}", "handle": h, "reference": v.name}, {"kind": "work", "w": 1, "c": 0, "quote": {}, "stage": stage})
            got = self.ev(e, d.defs[e]["root"], 1, {("p", e, param): (v, {"binder": f"{e}.{param}", "bound_by_commit": 1, "reference": v.name})})
            shown["result"] = self.show(got.v, looks)
        except Stop as stop:
            shown["stop"] = stop.args[0]
        except Fail as fail:
            shown["failure"] = {"held": [], "payload": {"arguments": [self.show(x, looks, i) for i, x in enumerate(fail.args[1], 1)], "definition": fail.args[0]}}
        shown.update(later_readable_state={}, public_actions=[])
        if self.observer == "linked-exact":
            shown["selected_debit"], shown["available"] = self.sample or [[0, 0], [self.W, self.C]]
        self.dump({"batch": j["batch"], "kind": "public-projection", "observer": self.observer, "private_projection_accesses": looks, "projection": shown, "start": j["start"]})

    def show(self, v, looks, argument=None):
        extra = {"observer": self.observer, "phase": "Projection", **({} if argument is None else {"failure_argument": argument})}

        def walk(v):
            if len(looks) > 2_000_000:
                raise TooLong()
            if v.kind == "natural":
                looks.append({"access": "natural-payload", "reference": v.name, **extra})
                return str(v.n)
            looks.append({"access": "construction-header", "reference": v.name, **extra})
            parts = []
            for i, x in enumerate(v.slots, 1):
                looks.append({"access": "construction-slot", "obtained_reference": x.name, "position": i, "reference": v.name, **extra})
                parts.append(walk(x))
            return "⟨" + ",".join(parts) + "⟩" if v.kind == "tuple" else f"{v.tag[0]}.{v.tag[2]}({parts[0]})"
        t = walk(v)
        return v.n if v.kind == "natural" else t


# S and D [127-145, 152-154]
def many(*s):
    return {"kind": "set", "members": sorted(set(s))}


def span(lo, hi):
    return {"kind": "interval", "lower": lo, "upper": hi}


def image(S, C):
    if S["kind"] == "set":
        return many(*(max(0, s - C) for s in S["members"]))

    def end(e):
        if isinstance(e, int):
            return max(0, e - C)
        return 0 if small(e, C) else {**e, "minus": e["minus"] + C}
    return span(end(S["lower"]), end(S["upper"]))


def small(e, C):
    """2^power + plus <= minus + C, without writing the power out if it is long."""
    room = e["minus"] + C - e["plus"]
    return room > 0 and bits(room) > e["power"]


def ends(S):
    return (S["members"][0], S["members"][-1]) if S["kind"] == "set" else (S["lower"], S["upper"])


def only(S):
    lo, hi = ends(S)
    return lo if isinstance(lo, int) and lo == hi else None


def bottom(S):
    lo = ends(S)[0]
    return lo if isinstance(lo, int) else 1


def top(S):
    hi = ends(S)[1]
    return hi if isinstance(hi, int) else 1


def record(data, observer, limit=100_000):
    out = {}

    def work():
        try:
            d = check(Reader(data).document())
            g = grounds(d, observer)
            if len(g) > 1:
                raise Refuse("grounds", f"{len(g)} grounds")
            if g:
                cat, cause, locus, extra = g[0]
                j = d.j
                report = {"category": cat, "cause": cause, "detail": cause, "locus": locus, "phase": "pre-entry", "subject": {"kind": "program", "program": j["context"]["program"]}, **extra}
                line = {"batch": j["batch"], "kind": "pre-entry", "observer": observer, "report": report, "start": j["start"]}
                out["r"] = {"exit": 0, "lines": [json.dumps(line, ensure_ascii=False, sort_keys=True, separators=(",", ":")).encode()]}
                return
            screen(d)
            run = Run(d, observer, limit)
            run.go()
            out["r"] = {"exit": 0, "lines": run.lines}
        except Refuse as r:
            out["r"] = {"exit": 2, "lines": [], "kind": r.kind, "byte": r.byte, "why": r.why}
        except BaseException as e:
            out["e"] = e
    old = threading.stack_size(512 << 20)
    try:
        t = threading.Thread(target=work)
        t.start()
        t.join()
    finally:
        threading.stack_size(old)
    if "e" in out:
        raise out["e"]
    return out["r"]
