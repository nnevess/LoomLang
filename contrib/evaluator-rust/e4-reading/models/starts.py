"""Random start documents for edition 4 (a4-pair).

    program(seed) -> dict        a start with a full grant, aimed at the seven new operations and their edges
    variants(seed, run)          (name, document bytes) for one seed: the program with a full grant, then the same
                                 program ended at some of its events in several ways. run(data) gives the lines of the
                                 record of a model, from which the events are taken
    faulty(seed, run)            (name, document bytes): starts with a fault of the text, of the document, a ground,
                                 or one blind change

It takes the program shapes of recgen.py and the faults of generate.py, both in ../../record-review.
"""

import json
import os
import random
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(HERE, "..", "..", "record-review"))
import generate
import recgen
from recgen import Definition, Node

PROFILE = "a4-pair"
SEVEN = ["mul", "divmod", "shl", "shr", "and", "or", "xor"]
OLD = ["add", "sub", "compare"]


def bits(n):
    return max(1, n.bit_length())


class Program(recgen.Program):
    def __init__(self, seed):
        super().__init__(seed, "a3b-pair")
        self.profile = PROFILE
        self.rng = random.Random(f"e4/{seed}")
        self.widths = [1, 1, 2, 2, 3, 3, 4, 5, 7, 8, 9, 15, 16, 17, 31, 32, 33, 63, 64, 65, 100]
        # Now and then nothing but small numbers, so that the edges a = b, b = 1 and y = a come often.
        self.small = self.rng.random() < 0.5
        # One seed in three keeps to the shapes of recgen.py: bare nones in every place, rules, unmatched calls.
        self.rules = seed % 3 == 2

    def natural(self):
        rng = self.rng
        if self.small or rng.random() < 0.5:
            return rng.choice([0, 0, 0, 1, 1, 1, 2, 2, 3, 3, 4, 5, 6, 7, 8, 9, 12, 13, 15, 16])
        width = rng.choice(self.widths)
        return rng.getrandbits(width - 1) | 1 << width - 1 if width > 1 else rng.randrange(2)

    def written(self, value):
        """A site that gives this number: a literal, or an event that forms it anew."""
        rng = self.rng
        roll = rng.random()
        if roll < 0.75:
            return Node("literal", value)
        if roll < 0.85 and value > 0:
            return Node("prim", "sub", [Node("literal", value + 1), Node("literal", 1)])
        if value == 0:
            return rng.choice([lambda: Node("prim", "sub", [Node("literal", 1), Node("literal", rng.choice([1, 5]))]),
                               lambda: Node("length", None, [Node("tuple", None, [])]),
                               lambda: Node("prim", "and", [Node("literal", 1), Node("literal", 2)]),
                               lambda: Node("prim", "shl", [Node("literal", 0), Node("literal", 3)]),
                               lambda: Node("get", None, [Node("prim", "divmod", [Node("literal", 5), Node("literal", 0)]), Node("literal", 0)])])()
        if roll < 0.95:
            return Node("prim", "add", [Node("literal", value - 1), Node("literal", 1)])
        return Node("prim", "or", [Node("literal", value), Node("literal", 0)])

    def pair(self, name):
        """Two numbers for an operation, often at one of its edges."""
        rng = self.rng
        x = self.natural()
        a = bits(x)
        if name == "divmod":
            way = rng.randrange(9)
            y = [0, 1, x, x + 1, max(x - 1, 0), 1 << max(a - 1, 0), (1 << a) - 1, 1 << a, self.natural()][way]
        elif name == "shl":
            y = rng.choice([0, 1, 1, 2, 3, 4, 7, 8, 15, 16, 31, 33, self.natural() % 200, 200, 255, 256, 2 ** 40, 2 ** 70 + 1, 10 ** 30])
            if rng.random() < 0.25:
                x = 0
        elif name == "shr":
            y = rng.choice([0, 0, 1, a - 1, a, a + 1, a // 2, (1 << bits(a)) - 1, 1 << bits(a), 1 << max(bits(a) - 1, 0), self.natural(), 2 ** 70])
        elif name in ("and", "or", "xor"):
            way = rng.randrange(7)
            y = [x, x ^ 1, ((1 << a) - 1) ^ x, x ^ (1 << rng.randrange(a)), x >> rng.randrange(1, a + 1), (x << 1) | 1, self.natural()][way]
        elif name == "mul":
            y = rng.choice([0, 1, 2, 3, x, self.natural(), self.natural()])
            if rng.random() < 0.5:
                x, y = y, x
        else:
            y = rng.choice([x, x ^ 1, x + 1, max(x - 1, 0), x >> 1, x << 1, (1 << a) - 1, self.natural()])
        return x, y

    def primitive(self, env, depth):
        rng = self.rng
        name = rng.choice(SEVEN * 3 + OLD * 2 + ["divmod", "shl", "shr"])
        roll = rng.random()
        if roll < 0.62 or depth <= 1:
            x, y = self.pair(name)
            kids = [self.written(x), self.written(y)]
            if rng.random() < 0.2:
                i = rng.randrange(2)
                kids[i] = Node("let", None, [kids[i], None])
                kids[i].kids[1] = Node("local", ("l", kids[i]))
            if rng.random() < 0.06:
                kids[1] = kids[0]
        else:
            kids = [self.expression(env, depth - 1, True), self.expression(env, depth - 1, True)]
            if rng.random() < 0.35 and name != "compare":
                kids[rng.randrange(2)] = self.written(self.natural())
            if rng.random() < 0.1:
                kids[1] = kids[0]
        return Node("prim", name, kids)

    def expression(self, env, depth, operand=False):
        rng = self.rng
        if not self.rules and depth > 0 and rng.random() < 0.22:
            return self.primitive(env, depth)
        if not self.rules and depth > 0 and rng.random() < 0.06:
            return Node("get", None, [Node("prim", "divmod", [self.written(self.natural()), self.written(self.natural())]),
                                      Node("literal", rng.choice([0, 0, 1, 1, 2]))])
        return super().expression(env, depth, operand)


def program(seed):
    maker = Program(seed)
    doc = maker.document()
    rng = maker.rng
    doc["context"]["descriptors"]["profile"] = PROFILE
    if rng.random() < 0.2:  # a number in the other spelling
        for label, value in list(doc["pool"].items()):
            if isinstance(value, int) and rng.random() < 0.5:
                doc["pool"][label] = ["natural", bits(value), bin(value)[2:][::-1]]
    return doc


class Small(Program):
    """A few sites around one corner: bare nones on their way through lets, analyses and rules; heads that fail at a chosen
    depth; an unmatched call inside subjects; numbers that were computed where the rows ask for zero or one."""

    def __init__(self, seed):
        super().__init__(seed)
        self.rng = random.Random(f"e4 small/{seed}")
        self.rules, self.small = True, True

    def argument(self, pattern):
        rng = self.rng
        roll = rng.random()
        if roll < 0.4:
            return self.fitting(pattern, [], rng.choice([0, 1, 2]))
        if roll < 0.7:
            return self.bare([], rng.choice([1, 2, 3]))
        node, inside = [], pattern
        while inside[0] == "con":  # the right cases outside and a bare none, or anything, within
            node.append((inside[1], inside[2]))
            inside = inside[3][0] if inside[3] else ["var", ""]
        built = self.bare([], rng.choice([1, 2])) if rng.random() < 0.6 else self.leaf([])
        for choice, number in reversed(node[:rng.randrange(len(node) + 1)] if node and rng.random() < 0.3 else node):
            built = Node("case", (choice, number), [built])
        return built

    def around(self, node):
        rng = self.rng
        for _ in range(rng.choice([0, 1, 1, 2, 3])):
            way = rng.choice(["subject", "subject", "let", "bound", "tuple", "case", "arm"])
            if way == "subject":
                choice = rng.choice(["option", "a", "order"])
                numbers = rng.sample(range(2), rng.randrange(3))
                outer = Node("case_of", (choice, numbers, True))
                outer.kids = [node, *[self.leaf([("b", outer, i)]) for i in range(len(numbers))], self.bare([], 1) if rng.random() < 0.4 else self.leaf([])]
            elif way == "arm":
                outer = Node("case_of", ("option", [0], True), [Node("literal", rng.choice([0, ("c", "option", 0, ("t", ()))])), node, self.leaf([])])
                if rng.random() < 0.5:
                    outer.kids[1:] = [self.leaf([]), node]
                    outer.kids[0] = Node("literal", ("c", "option", 1, 0))
            elif way in ("let", "bound"):
                outer = Node("let")
                outer.kids = [node, Node("local", ("l", outer))] if way == "bound" else [self.bare([], 1), node]
            elif way == "tuple":
                outer = Node("tuple", None, rng.choice([[node], [self.leaf([]), node], [node, self.bare([], 1)]]))
            else:
                outer = Node("case", ("option", 1), [node])
            node = outer
        return node

    def document(self):
        rng = self.rng
        main = Definition("d", ["i"])
        if rng.random() < 0.7:
            d = Definition("f0", rng.sample(["p", "q", "s"], rng.choice([1, 1, 2])))
            d.rules = []
            for r in range(rng.choice([1, 1, 2, 3])):
                names = ["x", "y", "z"]
                head = [self.pattern(names, rng.choice([0, 0, 1, 1, 2, 3])) for _ in d.parameters]
                bound = []
                for pattern in head:
                    while pattern[0] == "con" and pattern[3]:
                        pattern = pattern[3][0]
                    if pattern[0] == "var":
                        bound.append(("r", r, pattern[1]))
                d.rules.append((head, self.leaf(bound) if rng.random() < 0.6 else self.around(self.leaf(bound))))
            self.definitions = [d]
            aim = rng.choice(d.rules)[0]
            main.root = self.around(Node("call", d, [self.argument(p) for p in aim]))
        else:
            name = rng.choice(SEVEN + ["divmod", "divmod", "shl"])
            x, y = self.pair(name)
            if name == "divmod" and rng.random() < 0.4:
                y = 0
            kids = [self.written(x), self.written(y)]
            if rng.random() < 0.7:
                kids[1] = Node("prim", "sub", [Node("literal", y + 1), Node("literal", 1)])
            node = Node("prim", name, kids)
            main.root = self.around(node) if rng.random() < 0.5 else Node("get", None, [node, Node("literal", rng.choice([0, 1]))]) if name == "divmod" else node
            # an analysis may not stand below an operation, and around() puts none there
        self.definitions.append(main)
        written = {x.name: self.flatten(x) for x in rng.sample(self.definitions, len(self.definitions))}
        offered = self.label(self.value(1))
        none, empty = ("c", "option", 0, ("t", ())), ("t", ())
        reserved = [self.label(x) for x in rng.choice([[], [none], [empty], [0]])]
        return {
            "admissions": {"h": offered}, "batch": "R", "builtin_pool": reserved,
            "context": {"admission": "A", "admission_map": "M", "build": "B",
                        "descriptors": {"canonical": "K0", "hash": "H0", "profile": PROFILE},
                        "export": "b", "program": "P", "schedule": "no-external-interruption", "scope": "serial-root"},
            "declarations": self.declared, "grant": {"C": 1, "W": 1}, "offered": ["h"], "pool": self.pool,
            "program": {"definitions": written, "entry": "d"}, "selection": ["d", "entry", 1], "start": "s"}


def small(seed):
    return Small(seed).document()


def encode(doc):
    return json.dumps(doc, ensure_ascii=False).encode("utf-8", "surrogatepass")


def events_of(lines):
    """(definition, occurrence, visit, w, c, committed) of each event line, from a record."""
    out = []
    for line in lines:
        e = json.loads(line)
        if e["kind"] == "private-event":
            paid = e["attempted_debit"]
            out.append((e["definition"], e["occurrence"], e["visit"], *(paid or (None, None)), paid is not None, e["event"]))
    return out


FULL = {"W": 150_000, "C": 60_000}


def variants(seed, run, maker=program):
    rng = random.Random(f"e4 late/{seed}")
    doc = maker(seed)
    doc["grant"] = dict(FULL)
    data = encode(doc)
    try:
        out = run(data)
    except Exception:
        yield "full grant", data
        return
    yield "full grant", data
    if out["exit"] != 0:
        return
    events = [e for e in events_of(out["lines"]) if e[5]]
    if not events:
        return
    before = [(0, 0)]
    for e in events:
        before.append((before[-1][0] + e[3], before[-1][1] + e[4]))
    n = len(events)
    rich = [i for i, e in enumerate(events) if e[6] in SEVEN]
    other = [i for i, e in enumerate(events) if e[6] not in ("local", "literal", "entry")]
    picks = {n - 1, rng.randrange(n)}
    if rich:
        picks |= {rng.choice(rich), rng.choice(rich), rich[-1]}
    if other:
        picks |= {rng.choice(other), rng.choice(other)}
    entry = doc["program"]["entry"]
    for i in sorted(picks):
        d, o, visit, w, c, _, name = events[i]

        def select():
            e = rng.choice([events[i], events[i], events[rng.randrange(i + 1)], None])
            return [entry, "entry", 7] if e is None else [e[0], e[1], e[2]]

        for after in rng.sample(("before-quote", "hold", "commit"), 2):
            doc["selection"] = select()
            doc["context"]["schedule"] = {"selection": [d, o, visit], "after": after, "cause": rng.choice(["timer", "", "é"])}
            doc["grant"] = {"W": before[i][0] + w + rng.choice([0, 0, 3]), "C": before[i][1] + c + rng.choice([0, 0, 3])}
            yield after, encode(doc)
        doc["context"]["schedule"] = "no-external-interruption"
        ways = [("one work too few", before[i][0] + w - 1, before[i][1] + rng.choice([c, c, 0, 1, 2]))]
        ways.append(("some work too few", before[i][0] + rng.randrange(w), before[i][1] + rng.choice([0, 1, 2, c, c + 1, max(c - 1, 0), 2 * c, 10 ** 6])))
        ways.append(("no work", before[i][0], before[i][1] + rng.choice([0, 1, c, 10 ** 6])))
        if name == "shl":
            ways.append(("little work", before[i][0] + rng.randrange(8), before[i][1] + rng.choice([0, 1, c, c + 5, 300, 10 ** 40])))
            edge = 1 << rng.randrange(8)  # the certified stop depends on bits(W) alone
            ways.append(("work at a power of two", before[i][0] + min(edge - rng.randrange(2), w - 1), before[i][1] + rng.choice([0, 1, c, c + 5])))
        if c:
            ways.append(("construction too few", before[i][0] + w + rng.choice([0, 5]), before[i][1] + rng.randrange(c)))
            ways.append(("no construction", before[i][0] + w, before[i][1]))
        ways.append(("exact", before[i][0] + w, before[i][1] + c))
        for kind, work, construction in rng.sample(ways, min(len(ways), 4)):
            doc["selection"] = select()
            doc["grant"] = {"W": work, "C": construction}
            if rng.random() < 0.12:
                doc["context"]["schedule"] = {"selection": [d, o, visit], "after": rng.choice(["before-quote", "hold", "commit"]), "cause": "x"}
                kind += " and a stop"
            yield kind, encode(doc)
            doc["context"]["schedule"] = "no-external-interruption"


def analysis_operand(rng, doc):
    """An analysis, or a let that ends in one, as an operand: refused by the screen if the site is live."""
    entry = doc["program"]["entry"]
    d = doc["program"]["definitions"][rng.choice(list(doc["program"]["definitions"]))]
    if "rules" in d:
        if not d["rules"]:
            return
        rule = rng.choice(d["rules"])  # perhaps one that no call can reach
        holder, key = rule, "body"
    else:
        holder, key = d, "root"
    sites = d["sites"]
    unit = generate.unit(doc)
    sites["qa"] = ["case_of", "qs", "option", [], "qe"]
    sites["qs"] = ["literal", unit]
    sites["qe"] = ["literal", unit]
    top = "qa"
    if rng.random() < 0.5:
        sites["ql"] = ["let", "qi", "qa"]
        sites["qi"] = ["literal", unit]
        top = "ql"
    if rng.random() < 0.3:
        sites["qm"] = ["let", "qj", top]
        sites["qj"] = ["literal", unit]
        top = "qm"
    way = rng.choice(["left", "right", "length", "get", "bound"])
    sites["qk"] = ["literal", unit]
    if way == "left":
        sites["qp"] = ["prim", rng.choice(SEVEN + OLD), [top, "qk"]]
    elif way == "right":
        sites["qp"] = ["prim", rng.choice(SEVEN + OLD), ["qk", top]]
    elif way == "get":
        sites["qp"] = ["get", "qk", top]
    elif way == "length":
        del sites["qk"]
        sites["qp"] = ["length", top]
    else:  # behind a let binder: allowed
        sites["qb"] = ["let", top, "qr"]
        definition = next(k for k, v in doc["program"]["definitions"].items() if v is d)
        sites["qr"] = ["local", f"{definition}.qb"]
        sites["qp"] = ["prim", rng.choice(SEVEN), ["qb", "qk"]]
    sites["qt"] = ["let", "qp", holder[key]]
    holder[key] = "qt"


def declarations(rng, doc):
    """Any few declarations over the ones there are: built-in names, names that come twice, other counts, both spellings."""
    pairs = generate.pairs_of(doc)
    for _ in range(rng.choice([1, 2, 2, 3])):
        name = rng.choice(["option", "order", "truth", "option"] + [n for n, _ in pairs])
        pairs.insert(rng.randrange(len(pairs) + 1), [name, rng.choice([2, 3, 0, 5])])
    if len({n for n, _ in pairs}) == len(pairs) and rng.random() < 0.5:
        pairs = dict(pairs)
    doc["declarations"] = pairs


def faulty(seed, run):
    rng = random.Random(f"e4 faults/{seed}")
    if rng.random() < 0.3:
        doc = small(seed)
        doc["grant"] = dict(FULL)
    elif rng.random() < 0.5:
        doc = program(seed)
        doc["grant"] = dict(FULL)
    else:
        doc = generate.Maker(rng, "a3b-pair").document()
        doc["context"]["descriptors"]["profile"] = PROFILE
        doc["grant"] = {"W": 3000, "C": 1000}
    if rng.random() < 0.3:
        doc["selection"] = rng.choice([[doc["program"]["entry"], "entry", 0], ["nosuch", "entry", 1], [doc["program"]["entry"], "nosuch", 0]])
    base = json.dumps(doc, ensure_ascii=False)
    for _ in range(4):
        doc = json.loads(base)
        roll = rng.random()
        if roll < 0.28:
            name = "ground: " + generate.ground(rng, doc, True)
        elif roll < 0.36:
            for _ in range(rng.choice([2, 2, 3])):
                generate.ground(rng, doc, True)
            name = "several grounds"
        elif roll < 0.42:
            analysis_operand(rng, doc)
            name = "screen"
        elif roll < 0.46:
            declarations(rng, doc)
            name = "declarations"
        elif roll < 0.66:
            name = "document: " + generate.spoil(rng, doc)
        elif roll < 0.84:
            name = "blind change: " + generate.mutate(rng, doc)
        else:
            yield "text", generate.bytes_fault(rng, encode(doc))
            continue
        yield name, encode(doc)


if __name__ == "__main__":
    print(json.dumps(program(int(sys.argv[1])), ensure_ascii=False))
