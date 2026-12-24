"""A second generator of the reviewer, for whole records. The first one (generate.py) spreads over the rules of a
start document. This one aims at what the lines of a record have to say: nones that nothing pays for, in every
place where they can stand; analyses inside the subjects of others, also across activations; heads of rules that
fail at a chosen depth; comparisons of equal widths that differ at a chosen digit; frames of every kind at once.

    make(seed, profile) -> dict      a start document with a full grant
"""

import random

BUILTIN = {"option": 2, "order": 3, "truth": 2}


class Node:
    __slots__ = ("form", "data", "kids", "name")

    def __init__(self, form, data=None, kids=()):
        self.form, self.data, self.kids, self.name = form, data, list(kids), None


class Definition:
    def __init__(self, name, parameters):
        self.name, self.parameters, self.rules, self.root = name, parameters, None, None


def is_analysis(node):
    while node.form == "let":
        node = node.kids[1]
    return node.form == "case_of"


class Program:
    def __init__(self, seed, profile):
        self.rng = random.Random(f"record/{profile}/{seed}")
        self.a3b = profile == "a3b-pair"
        self.profile = profile
        rng = self.rng
        self.count = dict(BUILTIN)
        self.declared = [["a", rng.choice([2, 3, 4])], ["b", rng.choice([1, 2, 9])]]
        if rng.random() < 0.3:
            self.declared.append([rng.choice(["é", "a b", "", "z" * 40]), rng.choice([2, 10 ** 22])])
        self.count.update(dict(self.declared))
        self.pool, self.labels = {}, {}
        self.definitions = []
        self.widths = [1, 1, 2, 3, 4, 7, 8, 9, 31, 32, 33, 63, 64, 65, 66, 100, 127, 128, 129, 200]

    # ---------------------------------------------------------------------------------- catalogue values

    def label(self, value):
        """The label of a value: a natural, ("t", values) or ("c", choice, number, value)."""
        if isinstance(value, int):
            key, written = value, value
        elif value[0] == "t":
            parts = [self.label(v) for v in value[1]]
            key, written = ("t", tuple(parts)), ["tuple", parts]
        else:
            part = self.label(value[3])
            key, written = ("c", value[1], value[2], part), ["case", value[1], self.count[value[1]], value[2], part]
        if key not in self.labels:
            self.labels[key] = f"v{len(self.labels)}"
            self.pool[self.labels[key]] = written
        return self.labels[key]

    def natural(self):
        rng = self.rng
        if rng.random() < 0.45:
            return rng.choice([0, 0, 1, 1, 2, 3, 4, 5])
        width = rng.choice(self.widths)
        return rng.getrandbits(width - 1) | 1 << width - 1 if width > 1 else rng.randrange(2)

    def number(self, choice):
        count = self.count[choice]
        return rng_number(self.rng, count)

    def value(self, depth=2):
        rng = self.rng
        roll = rng.random()
        if depth <= 0 or roll < 0.4:
            return self.natural() if rng.random() < 0.75 else ("t", ())
        if roll < 0.55:
            return ("t", tuple(self.value(depth - 1) for _ in range(rng.choice([0, 1, 2, 3]))))
        if roll < 0.65:
            return ("c", "option", 0, ("t", ()))
        choice = rng.choice(list(self.count))
        return ("c", choice, self.number(choice), self.value(depth - 1))

    # -------------------------------------------------------------------------------------- expressions

    def leaf(self, env):
        rng = self.rng
        if env and rng.random() < 0.65:
            return Node("local", rng.choice(env[-3:] if rng.random() < 0.5 else env))
        return Node("literal", self.value(rng.choice([0, 0, 1, 2, 3])))

    def expression(self, env, depth, operand=False):
        """operand: it stands below a primitive, where an analysis is not admitted."""
        rng = self.rng
        if depth <= 0:
            return self.leaf(env)
        forms = ["let"] * 4 + ["tuple"] * 4 + ["case"] * 4 + ["prim"] * 5 + ["get"] * 2 + ["length"]
        if self.definitions:
            forms += ["call"] * 7
        if self.a3b and not operand:
            forms += ["case_of"] * 7 + ["bare"] * 5
        form = rng.choice(forms)
        if form == "let":
            node = Node("let")
            first = self.bare(env, depth - 1) if self.a3b and rng.random() < 0.3 else self.expression(env, depth - 1)
            node.kids = [first, self.expression(env + [("l", node)], depth - 1, operand)]
            return node
        if form == "tuple":
            return Node("tuple", None, [self.part(env, depth) for _ in range(rng.choice([0, 1, 1, 2, 2, 3, 5]))])
        if form == "case":
            choice = rng.choice(list(self.count))
            return Node("case", (choice, self.number(choice)), [self.part(env, depth)])
        if form == "prim":
            return self.primitive(env, depth)
        if form == "get":
            size = rng.choice([1, 2, 3, 4])
            subject = Node("tuple", None, [self.part(env, depth - 1) for _ in range(size)]) if rng.random() < 0.6 \
                else self.expression(env, depth - 1, True)
            index = Node("literal", rng.choice([0, 1, size - 1, size, size + 1, 9])) if rng.random() < 0.7 \
                else self.expression(env, depth - 2, True)
            return Node("get", None, [subject, index])
        if form == "length":
            return Node("length", None, [self.expression(env, depth - 1, True)])
        if form == "call":
            return self.call(env, depth)
        if form == "bare":
            return self.bare(env, depth)
        return self.analysis(env, depth)

    def part(self, env, depth):
        """A field, a payload or an argument."""
        if self.a3b and self.rng.random() < 0.25:
            return self.bare(env, depth - 1)
        return self.expression(env, depth - 1)

    def primitive(self, env, depth):
        rng = self.rng
        name = rng.choice(["add", "sub", "compare", "compare"])
        roll = rng.random()
        if roll < 0.5:
            # Two naturals of chosen widths. Equal widths differ at a chosen digit or not at all.
            x = self.natural()
            width = max(x.bit_length(), 1)
            way = rng.random()
            if way < 0.45 and width > 1:
                y = x ^ 1 << rng.randrange(width - 1)
            elif way < 0.6:
                y = x
            elif way < 0.8 and width > 1:
                y = x >> 1 if rng.random() < 0.5 else x << 1
            else:
                y = self.natural()
            kids = [Node("literal", x), Node("literal", y)]
            if rng.random() < 0.4:
                i = rng.randrange(2)
                kids[i] = Node("let", None, [kids[i], None])
                kids[i].kids[1] = Node("local", ("l", kids[i]))
        else:
            kids = [self.expression(env, depth - 1, True), self.expression(env, depth - 1, True)]
            if rng.random() < 0.1:
                kids[1] = kids[0]
        return Node("prim", name, kids)

    def bare(self, env, depth):
        """An expression that ends in a none without a payment of its own, in one of the ways that lead to it."""
        rng = self.rng
        roll = rng.random()
        choice = rng.choice(["a", "b", "order", "truth"])
        if depth > 1 and roll < 0.2:
            node = Node("let")
            node.kids = [self.expression(env, depth - 1), self.bare(env + [("l", node)], depth - 1)]
            return node
        if depth > 1 and roll < 0.35:
            return self.analysis(env, depth, everywhere=lambda e: self.bare(e, depth - 2))
        if depth > 1 and roll < 0.6:
            subject = self.bare(env, depth - 1)
        elif roll < 0.8:
            subject = Node("literal", self.natural())
        elif depth > 1:
            subject = Node("tuple", None, [self.part(env, depth - 1)])
        else:
            subject = Node("literal", ("t", ()))
        numbers = rng.sample(range(min(self.count[choice], 4)), rng.randrange(min(self.count[choice], 4) + 1))
        node = Node("case_of")
        arms = [self.leaf(env + [("b", node, i)]) for i in range(len(numbers))]
        node.data = (choice, numbers, True)
        node.kids = [subject, *arms, self.leaf(env)]
        return node

    def analysis(self, env, depth, everywhere=None):
        rng = self.rng
        roll = rng.random()
        choice = rng.choice(["option", "option", "a", "a", "b", "order"])
        if roll < 0.2:
            subject = self.bare(env, depth - 1)
            choice = rng.choice(["option", "option", "a"])
        elif roll < 0.45:
            subject = self.analysis(env, depth - 1) if depth > 1 else self.leaf(env)
        elif roll < 0.75:
            subject = Node("case", (choice, self.number(choice)), [self.part(env, depth)])
        else:
            subject = self.expression(env, depth - 1)
        size = min(self.count[choice], 4)
        numbers = rng.sample(range(size), rng.randrange(size + 1))
        covered = len(numbers) == self.count[choice]
        other = not covered or rng.random() < 0.3
        node = Node("case_of", (choice, numbers, other))
        body = everywhere or (lambda e: self.expression(e, depth - 1))
        arms = [body(env + [("b", node, i)]) for i in range(len(numbers))]
        node.kids = [subject, *arms] + ([body(env)] if other else [])
        return node

    def call(self, env, depth):
        rng = self.rng
        d = rng.choice(self.definitions[-3:] if rng.random() < 0.6 else self.definitions)
        if d.rules and rng.random() < 0.75:
            head = rng.choice(d.rules)[0]
            return Node("call", d, [self.fitting(pattern, env, depth) for pattern in head])
        return Node("call", d, [self.part(env, depth) for _ in d.parameters])

    def fitting(self, pattern, env, depth):
        """An argument that fits a pattern, or leaves it at one level."""
        rng = self.rng
        levels, inside = [], pattern
        while inside[0] == "con":
            levels.append((inside[1], inside[2], bool(inside[3])))
            if not inside[3]:
                break
            inside = inside[3][0]
        spoiled = rng.randrange(len(levels) + 1) if levels and rng.random() < 0.45 else None
        last = levels and not levels[-1][2]
        whole = rng.random() < 0.4
        if last:
            payload = ("t", ())
            if spoiled == len(levels):
                payload = rng.choice([0, 7, ("t", (1,)), ("c", "option", 0, ("t", ()))])
        else:
            payload = self.value(1)
        built = Node("literal", payload)
        if not last and not whole:
            built = self.part(env, depth) if depth > 0 else self.leaf(env)
        value = payload
        for i in reversed(range(len(levels))):
            choice, number, _ = levels[i]
            if spoiled == i:
                way = rng.random()
                if way < 0.3:
                    value, built = rng.choice([5, ("t", ())]), None
                    built = Node("literal", value)
                    continue
                if way < 0.65 and self.count[choice] > 1:
                    number = (number + 1) % min(self.count[choice], 9)
                else:
                    choice = rng.choice([c for c in self.count if c != choice])
                    number = rng.randrange(min(self.count[choice], 9))
            value = ("c", choice, number, value)
            built = Node("case", (choice, number), [built])
        return Node("literal", value) if whole or last and rng.random() < 0.5 else built

    # -------------------------------------------------------------------------------------- definitions

    def pattern(self, names, levels):
        rng = self.rng
        if levels == 0:
            return ["var", names.pop()]
        choice = rng.choice(["option", "a", "a", "b"])
        number = self.number(choice)
        if levels == 1 and rng.random() < 0.5:
            return ["con", choice, number, []]
        return ["con", choice, number, [self.pattern(names, levels - 1)]]

    def vary(self, pattern):
        """Nearly the same pattern: one level has another number."""
        copy = [list(pattern)]
        while copy[-1][0] == "con" and copy[-1][3]:
            copy[-1][3] = [list(copy[-1][3][0])]
            copy.append(copy[-1][3][0])
        cons = [x for x in copy if x[0] == "con" and self.count[x[1]] > 1]
        if cons:
            x = self.rng.choice(cons)
            x[2] = (x[2] + 1) % min(self.count[x[1]], 9)
        return copy[0]

    def helper(self, depth):
        rng = self.rng
        d = Definition(f"f{len(self.definitions)}", rng.sample(["p", "q", "s", "t", "option"], rng.choice([1, 1, 2, 2, 3])))
        if self.a3b and rng.random() < 0.6:
            d.rules = []
            deep = rng.choice([0, 1, 1, 2, 2, 3, 3, 4, 7, 12, 27])
            for r in range(rng.choice([1, 2, 2, 3, 4])):
                names = rng.sample(["x", "y", "z", "u", "w", "b0", "entry"], 7)
                if d.rules and rng.random() < 0.5:
                    head = [self.vary(p) for p in d.rules[-1][0]]
                else:
                    head = [self.pattern(names, rng.randint(0, deep) if rng.random() < 0.8 else 0) for _ in d.parameters]
                bound = []
                for pattern in head:
                    while pattern[0] == "con" and pattern[3]:
                        pattern = pattern[3][0]
                    if pattern[0] == "var":
                        bound.append(("r", r, pattern[1]))
                d.rules.append((head, self.expression(bound, depth)))
        else:
            env = [("p", x) for x in d.parameters]
            d.root = self.expression(env, depth)
        self.definitions.append(d)

    def loop(self):
        """Calls itself some times: with nothing left to do, inside a frame, or inside the subject of an analysis."""
        rng = self.rng
        d = Definition(f"f{len(self.definitions)}", ["p", "q"])
        p, q = lambda: Node("local", ("p", "p")), lambda: Node("local", ("p", "q"))
        rest = Node("prim", "sub", [p(), Node("literal", 1)])
        grown = rng.choice([q, lambda: Node("tuple", None, [q()]), lambda: Node("case", ("a", 1), [q()]),
                            lambda: Node("prim", "add", [q(), Node("literal", 3)]), lambda: self.bare([("p", "q")], 2)])()
        again = Node("call", d, [rest, grown])
        test = Node("prim", "compare", [p(), Node("literal", 0)])
        node = Node("case_of", ("order", [2], True))
        around = rng.choice(["tail", "tail", "let", "tuple", "case", "add", "subject", "subject", "subject", "argument", "twice"])
        if around == "let":
            again = Node("let", None, [again, None])
            again.kids[1] = Node("tuple", None, [Node("local", ("l", again)), q()])
        elif around == "tuple":
            again = Node("tuple", None, [q(), again])
        elif around == "case":
            again = Node("case", ("option", 1), [again])
        elif around == "add":
            again = Node("prim", rng.choice(["add", "compare"]), [again, p()])
        elif around in ("subject", "twice"):
            again = Node("case_of", (rng.choice(["option", "a", "order"]), [1], True), [again, None, None])
            again.kids[1] = Node("local", ("b", again, 0))
            again.kids[2] = rng.choice([q, p])()
            if around == "twice":
                again = Node("case_of", ("a", [], True), [again, p()])
        elif around == "argument" and self.definitions:
            other = rng.choice(self.definitions)
            again = Node("call", other, [again] + [q() for _ in other.parameters[1:]])
        node.kids = [test, again, rng.choice([q, lambda: Node("tuple", None, [q()]), lambda: self.bare([("p", "q")], 1)])()]
        d.root = node
        self.definitions.append(d)
        return d

    # ------------------------------------------------------------------------------------------ writing

    def flatten(self, d):
        rng = self.rng
        nodes, stack, seen = [], [d.root] if d.rules is None else [body for _, body in d.rules], set()
        while stack:
            node = stack.pop()
            if id(node) not in seen:
                seen.add(id(node))
                nodes.append(node)
                stack += node.kids
        rng.shuffle(nodes)
        for i, node in enumerate(nodes):
            node.name = f"n{i}"
        sites = {}
        for node in nodes:
            kids = [kid.name for kid in node.kids]
            form = node.form
            if form == "local":
                binder = node.data
                path = binder[1] if binder[0] == "p" else binder[1].name if binder[0] == "l" else \
                    f"{binder[1].name}.b{binder[2]}" if binder[0] == "b" else f"r{binder[1]}.{binder[2]}"
                sites[node.name] = ["local", f"{d.name}.{path}"]
            elif form == "literal":
                sites[node.name] = ["literal", self.label(node.data)]
            elif form == "call":
                sites[node.name] = ["call", node.data.name, kids]
            elif form == "tuple":
                sites[node.name] = ["tuple", kids]
            elif form == "case":
                sites[node.name] = ["case", *node.data, kids[0]]
            elif form == "prim":
                sites[node.name] = ["prim", node.data, kids]
            elif form == "case_of":
                choice, numbers, other = node.data
                sites[node.name] = ["case_of", kids[0], choice, [[n, k] for n, k in zip(numbers, kids[1:])], kids[-1] if other else None]
            else:
                sites[node.name] = [form, *kids]
        written = {"parameters": d.parameters, "sites": sites}
        if d.rules is None:
            written["root"] = d.root.name
        else:
            written["rules"] = [{"patterns": head, "body": body.name} for head, body in d.rules]
        return written

    def document(self):
        rng = self.rng
        for _ in range(rng.choice([1, 2, 3, 4])):
            self.helper(rng.choice([1, 2, 2, 3]))
        looping = self.a3b and rng.random() < 0.45
        if looping:
            d = self.loop()
        main = Definition("d", ["i"])
        body = self.expression([("p", "i")], rng.choice([2, 3, 3, 4]))
        if looping:
            times = rng.choice([1, 2, 3, 5, 8, 12])
            again = Node("call", d, [Node("literal", times), self.part([("p", "i")], 2)])
            body = rng.choice([lambda: again, lambda: Node("tuple", None, [body, again]), lambda: Node("let", None, [again, body])])()
        main.root = body
        self.definitions.append(main)
        written = {x.name: self.flatten(x) for x in rng.sample(self.definitions, len(self.definitions))}
        offered = self.label(self.value(2))
        none, empty = ("c", "option", 0, ("t", ())), ("t", ())
        reserved = [self.label(x) for x in rng.choice([[], [], [none], [empty], [none, empty], [0], [5, none]])]
        if rng.random() < 0.3:
            self.label(rng.choice([none, empty, 0]))  # in the catalogue, but perhaps under no root
        return {
            "admissions": {"h": offered}, "batch": "R", "builtin_pool": reserved,
            "context": {"admission": "A", "admission_map": "M", "build": "B",
                        "descriptors": {"canonical": "K0", "hash": "H0", "profile": self.profile},
                        "export": "b", "program": "P", "schedule": "no-external-interruption", "scope": "serial-root"},
            "declarations": self.declared, "grant": {"C": 10 ** 9, "W": 10 ** 9}, "offered": ["h"], "pool": self.pool,
            "program": {"definitions": written, "entry": "d"}, "selection": ["d", "entry", 1], "start": "s"}


def rng_number(rng, count):
    return rng.randrange(min(count, 4)) if rng.random() < 0.9 else rng.randrange(min(count, 9))


def make(seed, profile):
    return Program(seed, profile).document()
