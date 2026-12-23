"""The reviewer's own generator of start documents for edition 3, written from the rules alone.

    make(seed, profile) -> (bytes, label)

It was finished before compare/generate.py was opened and shares nothing with it. Expressions are grown as
trees with a wanted kind, then flattened to sites in a random written order. A first run of the reviewer's
model finds the event list, and the grant, the selection and the schedule are then aimed at one event.
"""

import json
import os
import random
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import model

N, ANY = "n", "any"
UNIT = ("t", ())
FIRST = 20_000  # the grant of the first run, so also a bound on its events
PLAIN_NAMES = ["f", "g", "h", "k", "main", "loop", "option", "order", "truth", "entry", "d", "r0", "b0"]
ODD = ["0", "1", "r1", "b1", "a b", " ", "é", "e\u0301", "ß", "SS", "名", "𝔵", "/", "~", "~0", "~1", "-", "⟨", "⟩", "(", ")",
       ",", "(x)", "⟨⟩", "\u200b", "\ufeff", "\u007f", "\u0085", "\u2028", "\U0010ffff", "\ufffe", "null", "[]", "{}", ":", "'",
       "local", "let", "option", "work", "a/b", "%", "$", "x" * 70, "İ", "ı", "K", "K", "Å", "Å", "\u202e", "entry ", "Entry"]
CHOICE_NAMES = ["a", "b", "c", "list", "é", "e\u0301", "", " ", "0", "1", "a b", "Option", "option ", "名", "𝔵", "/", "~1", "-",
                "x" * 60, "\u200b", "\u007f", "\U0010ffff", "[", "]", ":", "'", "=", "K", "K"]


class Node:
    __slots__ = ("form", "kids", "data", "site")

    def __init__(self, form, kids=(), data=None):
        self.form, self.kids, self.data, self.site = form, list(kids), data, None


class Definition:
    def __init__(self, name):
        self.name, self.params, self.kinds, self.rules, self.root, self.result = name, [], [], None, None, ANY


class Maker:
    def __init__(self, rng, profile):
        self.rng, self.profile, self.a3b = rng, profile, profile == "a3b-pair"
        self.pool, self.labels, self.content = {}, {}, {}
        self.odd = rng.random() < 0.15
        self.operand_ok = False  # when set, an analysis may be an operand of a primitive
        self.wrong = rng.choice([0.0, 0.03, 0.03, 0.1, 0.3])
        self.definitions, self.taken = [], set()
        self.choices()

    # ------------------------------------------------------------------------------------- values

    def choices(self):
        rng = self.rng
        self.declared = []
        names = CHOICE_NAMES if self.odd or rng.random() < 0.1 else ["a", "b", "c", "list"]
        for name in rng.sample(names, rng.choice([0, 1, 1, 2, 2, 3])):
            self.declared.append((name, rng.choice([1, 2, 2, 3, 3, 4, 7, 0 if rng.random() < 0.3 else 5, 10 ** 25 if rng.random() < 0.1 else 2])))
        self.count = {"option": 2, "order": 3, "truth": 2, **dict(self.declared)}
        self.payload = {}

    def payload_kind(self, name, number):
        """The usual sort of the payload of one alternative, fixed for the whole program."""
        key = (name, number)
        if key not in self.payload:
            if name in ("order", "truth") or key == ("option", 0):
                kind = UNIT
            elif key == ("option", 1):
                kind = self.rng.choice([N, N, ANY, UNIT])
            else:
                kind = self.rng.choice([UNIT, UNIT, N, N, ("c", name), ("c", "option"), ("t", (N, N)), ANY])
            self.payload[key] = kind
        return self.payload[key]

    def any_kind(self, depth=1):
        rng = self.rng
        roll = rng.random()
        if roll < 0.45:
            return N
        if roll < 0.7:
            if rng.random() < 0.02:
                return ("t", (N,) * rng.choice([7, 8, 15, 16, 31, 32, 127, 128, 255, 256]))
            return ("t", tuple(self.any_kind(depth - 1) if depth > 0 else N for _ in range(rng.choice([0, 1, 2, 2, 3, 4]))))
        return ("c", rng.choice([x for x in self.count if self.count[x] > 0]))

    def natural(self):
        rng = self.rng
        roll = rng.random()
        if roll < 0.5:
            return rng.randrange(9)
        if roll < 0.85:
            return max(0, (1 << rng.randrange(1, 70)) + rng.choice([-2, -1, 0, 1]))
        if roll < 0.97:
            return rng.getrandbits(rng.randrange(1, 130))
        return rng.getrandbits(rng.choice([255, 256, 257, 511, 512, 1000, 1023, 1024, 2047, 2100])) | 1

    def number(self, name):
        count = self.count[name]
        return self.rng.randrange(min(count, 9)) if count < 100 or self.rng.random() < 0.7 else count - 1

    def value(self, kind, depth=3):
        """A model value of a kind: a natural, ("t", fields) or ("c", name, count, number, payload)."""
        rng = self.rng
        if kind == ANY:
            kind = self.any_kind()
        if kind == N:
            return self.natural()
        if kind[0] == "t":
            return ("t", tuple(self.value(k, depth - 1) for k in kind[1]))
        name = kind[1]
        number = self.number(name)
        held = self.payload_kind(name, number)
        if depth <= 0 and held not in (N, UNIT):
            for number in range(min(self.count[name], 9)):
                if self.payload_kind(name, number) in (N, UNIT):
                    held = self.payload_kind(name, number)
                    break
            else:
                held = UNIT
        if rng.random() < 0.04:
            held = rng.choice([N, UNIT, UNIT])
        return ("c", name, self.count[name], number, self.value(held, depth - 1))

    def label(self, value):
        """The pool label of a value; equal content has one label."""
        if isinstance(value, int):
            key = value
        elif value[0] == "t":
            key = ("t", tuple(self.label(v) for v in value[1]))
        else:
            key = ("c", *value[1:4], self.label(value[4]))
        if key not in self.content:
            n = len(self.content)
            label = f"v{n}"
            if self.odd and self.rng.random() < 0.5:
                label = self.rng.choice(["", "v", "é", "⟨", "0", " "]) + (str(n) if n else "")
                if label in self.pool:
                    label = f"v{n}"
            self.content[key] = label
            if isinstance(key, int):
                entry = key
                if self.rng.random() < 0.15:
                    entry = ["natural", key.bit_length() or 1, (bin(key)[2:])[::-1]]
            elif key[0] == "t":
                entry = ["tuple", list(key[1])]
            else:
                entry = ["case", *key[1:]]
            self.pool[label] = entry
        return self.content[key]

    # -------------------------------------------------------------------------------- expressions

    def pick(self, env, want):
        """A variable whose expected kind suits, or None."""
        def suits(kind):
            if want == ANY or kind == want:
                return True
            return isinstance(want, tuple) and isinstance(kind, tuple) and want[0] == kind[0] == "t"
        found = [entry for entry in env if suits(entry[1])]
        if not found:
            return None
        binder, kind = found[-1] if self.rng.random() < 0.4 else self.rng.choice(found)
        return Node("local", data=binder), kind

    def leaf(self, env, want):
        if env and self.rng.random() < 0.6:
            found = self.pick(env, want)
            if found:
                return found
        kind = self.any_kind() if want == ANY else want
        return Node("literal", data=self.value(kind)), kind

    def grow(self, env, want, depth, operand=False):
        """An expression and the kind it is expected to have. operand: B14 allows no analysis at its end."""
        rng = self.rng
        if rng.random() < self.wrong:
            want = ANY
        if depth <= 0 or rng.random() < 0.12:
            return self.leaf(env, want)
        ways = ["let", "call", "call"]
        if self.a3b and (not operand or self.operand_ok):
            ways += ["case_of", "case_of", "case_of"]
        if want == N:
            ways += ["add", "add", "sub", "sub", "length", "get"]
        elif want == ANY:
            ways += ["add", "sub", "length", "get", "tuple", "case", "compare", "compare"]
        elif want[0] == "t":
            ways += ["tuple", "tuple", "tuple", "get"]
        else:
            ways += ["case", "case", "case", "get"]
            if want[1] == "order":
                ways += ["compare"] * 5
            if want[1] == "option":
                ways += ["none"] * 2
        way = rng.choice(ways)
        d = depth - 1
        if way == "let":
            first, kind = self.grow(env, self.any_kind() if rng.random() < 0.8 else ANY, d)
            node = Node("let")
            body, result = self.grow(env + [(("l", node), kind)], want, d, operand)
            node.kids = [first, body]
            return node, result
        if way == "call":
            return self.call(env, want, d)
        if way == "case_of":
            return self.analysis(env, want, d)
        if way in ("add", "sub", "compare"):
            left, _ = self.grow(env, N, d, True)
            node = Node("prim", data=way)
            if rng.random() < 0.12:
                node.kids = [left, left]
            else:
                right, _ = self.grow(env, N, d, True)
                node.kids = [left, right]
            return node, N if way != "compare" else ("c", "order")
        if way == "length":
            subject, _ = self.grow(env, ("t", tuple(N for _ in range(rng.randrange(4)))), d, True)
            return Node("length", [subject]), N
        if way == "get":
            fields = [self.any_kind(0) for _ in range(rng.randrange(1, 5))]
            at = rng.randrange(len(fields))
            if want != ANY:
                fields[at] = want
            subject, kind = self.grow(env, ("t", tuple(fields)), d, True)
            if isinstance(kind, tuple) and kind[0] == "t" and kind[1] and rng.random() < 0.9:
                at = next((i for i, k in enumerate(kind[1]) if k == want), rng.randrange(len(kind[1])))
                result = kind[1][at]
            else:
                at, result = rng.choice([0, 1, 2, 3, 4, 8, 1 << 64, 1 << 70]), ANY
            index = Node("literal", data=at)
            if rng.random() < 0.3:
                index, _ = self.grow(env, N, min(d, 2), True)
                result = ANY
            elif rng.random() < 0.12:
                index = Node("literal", data=rng.choice([len(fields), len(fields) + 1, 1 << 64, (1 << 64) + at]))
                result = ("c", "option")
            return Node("get", [subject, index]), result
        if way == "tuple":
            fields = want[1] if want != ANY else [self.any_kind(0) for _ in range(rng.choice([0, 1, 2, 3, 3, 5, 8]))]
            if want == ANY and rng.random() < 0.02:
                d, fields = 0, [self.any_kind(0) for _ in range(rng.choice([7, 15, 16, 17, 31, 32, 33, 64]))]
            kids = [self.grow(env, k, d) for k in fields]
            return Node("tuple", [k[0] for k in kids]), ("t", tuple(k[1] for k in kids))
        if way == "none":
            return Node("literal", data=("c", "option", 2, 0, UNIT)), ("c", "option")
        name = want[1] if want != ANY else rng.choice([x for x in self.count if self.count[x] > 0])
        number = self.number(name)
        payload, _ = self.grow(env, self.payload_kind(name, number), d)
        return Node("case", [payload], (name, number)), ("c", name)

    def call(self, env, want, depth):
        rng = self.rng
        if not self.definitions:
            return self.leaf(env, want)
        fits = [d for d in self.definitions if want == ANY or d.result == want]
        target = rng.choice(fits or self.definitions)
        kids = [self.grow(env, kind, depth)[0] for kind in target.kinds]
        return Node("call", kids, target.name), target.result

    def analysis(self, env, want, depth):
        rng = self.rng
        name = rng.choice(["option", "order", "order", "truth"] + [x for x in self.count] * 2)
        node = Node("case_of")
        if self.count[name] == 0:
            subject, _ = self.grow(env, ANY, depth)
        else:
            subject, _ = self.grow(env, ("c", name), depth)
        count = self.count[name]
        few = min(count, 6)
        if count <= 6 and rng.random() < 0.55:
            numbers = list(range(count))
        else:
            numbers = rng.sample(range(few), rng.randrange(few + 1)) if few else []
            if count > 6 and rng.random() < 0.4:
                numbers.append(count - 1)
        if rng.random() < 0.35:
            rng.shuffle(numbers)
        arms, result = [], None
        for i, number in enumerate(numbers):
            body, kind = self.grow(env + [(("b", node, i), self.payload_kind(name, number))], want, depth)
            arms.append(body)
            result = kind if result in (None, kind) else ANY
        other = None
        if len(numbers) < count or rng.random() < 0.2:
            other, kind = self.grow(env, want, depth)
            result = kind if result in (None, kind) else ANY
        node.kids = [subject, *arms] + ([other] if other else [])
        node.data = (name, numbers, other is not None)
        return node, result or ANY

    # -------------------------------------------------------------------------------- definitions

    def name(self, stem="f"):
        rng = self.rng
        while True:
            if self.odd:
                name = rng.choice(ODD)
            else:
                name = rng.choice(PLAIN_NAMES) if rng.random() < 0.5 else f"{stem}{len(self.taken)}"
            if name not in self.taken:
                self.taken.add(name)
                return name

    def parameters(self, d, kinds):
        rng = self.rng
        names = ["p", "q", "x", "y", "z", "b0", "b1", "r0", "option"] + (ODD if self.odd else [])
        names = [x for x in dict.fromkeys(names) if x != "entry"]
        d.params, d.kinds = rng.sample(names, len(kinds)), kinds
        return [(("p", i), kind) for i, kind in enumerate(kinds)]

    def helper(self, depth):
        rng = self.rng
        d = Definition(self.name())
        kinds = [ANY if rng.random() < 0.15 else self.any_kind() for _ in range(rng.choice([1, 1, 1, 2, 2, 3, 5]))]
        env = self.parameters(d, kinds)
        d.result = ANY if rng.random() < 0.2 else self.any_kind(0)
        if self.a3b and rng.random() < 0.45:
            if not any(isinstance(k, tuple) and k[0] == "c" for k in kinds) and rng.random() < 0.7:
                kinds[rng.randrange(len(kinds))] = ("c", rng.choice([x for x in self.count if self.count[x]]))
            self.ruled(d, d.result, depth)
        else:
            d.root, _ = self.grow(env, d.result, depth)
        return d

    def pattern(self, kind, names, depth):
        """The levels of one pattern, and the variables it binds."""
        rng = self.rng
        fancy = depth > 0 and (isinstance(kind, tuple) and kind[0] == "c" and rng.random() < 0.75 or rng.random() < 0.06)
        if not fancy:
            name = names.pop()
            return ["var", name], [(name, kind)]
        choice = kind[1] if isinstance(kind, tuple) and kind[0] == "c" else rng.choice([x for x in self.count if self.count[x]])
        if self.count[choice] == 0:
            name = names.pop()
            return ["var", name], [(name, kind)]
        number = self.number(choice)
        held = self.payload_kind(choice, number)
        if held == UNIT and rng.random() < 0.6 or rng.random() < 0.05:
            return ["con", choice, number, []], []
        child, bound = self.pattern(held, names, depth - 1)
        return ["con", choice, number, [child]], bound

    def ruled(self, d, want, depth):
        rng = self.rng
        d.rules, dead = [], False
        for r in range(rng.choice([1, 2, 2, 3, 3, 4, 6])):
            names = ["x", "y", "z", "u", "v", "w", "b0", "b1", "b2", "entry", "n0", d.params[0]] + (ODD if self.odd else [])
            names = list(dict.fromkeys(names))
            rng.shuffle(names)
            patterns, env = [], []
            deep = rng.choice([1, 1, 2, 3])
            plain = rng.random() < 0.12
            for kind in d.kinds:
                written, bound = self.pattern(kind, names, 0 if plain else deep)
                patterns.append(written)
                env += [(("r", r, name), k) for name, k in bound]
            before = self.operand_ok
            if dead and rng.random() < 0.4:
                self.operand_ok = True
            body, _ = self.grow(env, want, depth)
            self.operand_ok = before
            d.rules.append((patterns, body))
            dead = dead or all(x[0] == "var" for x in patterns)
        if not dead and rng.random() < 0.6:
            names = ["x", "y", "z", "u", "v", "w"]
            env = [(("r", len(d.rules), names[i]), k) for i, k in enumerate(d.kinds)]
            body, _ = self.grow(env, want, depth)
            d.rules.append(([["var", names[i]] for i in range(len(d.kinds))], body))

    def loop(self):
        """A recursive helper. On a3a-pair nothing can end it but the grant."""
        rng = self.rng
        d = Definition(self.name("loop"))
        env = self.parameters(d, [N, ANY if rng.random() < 0.3 else N])
        d.result = d.kinds[1]
        n, acc = Node("local", data=("p", 0)), lambda: Node("local", data=("p", 1))
        def step(binder=("p", 0)):
            return Node("prim", [Node("local", data=binder), Node("literal", data=rng.choice([1, 1, 2]))], "sub")
        grown = rng.choice(["add", "tuple", "same", "grow"])
        def more():
            if grown == "add":
                return Node("prim", [acc(), Node("literal", data=rng.randrange(1, 5))], "add")
            if grown == "tuple":
                return Node("tuple", [acc()])
            if grown == "grow":
                return self.grow(env, d.result, 2)[0]
            return acc()
        style = rng.choice(["tail", "tail", "deep", "mutual"]) if self.a3b else rng.choice(["tail", "deep", "mutual"])
        if not self.a3b:
            again = Node("call", [step(), more()], d.name)
            if style == "deep":
                again = Node("tuple", [acc(), again])
            elif style == "mutual":
                other = Definition(self.name("loop"))
                self.parameters(other, list(d.kinds))
                other.root = Node("call", [Node("local", data=("p", 0)), Node("local", data=("p", 1))], d.name)
                other.result = d.result
                again = Node("call", again.kids, other.name)
                self.definitions.append(other)
            d.root = again
            self.definitions.append(d)
            return
        test = Node("prim", [n, Node("literal", data=rng.choice([0, 0, 1, 3]))], "compare")
        node = Node("case_of", data=("order", None, None))
        again = Node("call", [step(), more()], d.name)
        if style == "deep":
            again = Node("tuple", [again, acc()]) if rng.random() < 0.5 else Node("let", [again, acc()])
        if style == "mutual":
            other = Definition(self.name("loop"))
            self.parameters(other, list(d.kinds))
            if rng.random() < 0.5:
                other.rules = [([["var", "x"], ["var", "b0"]],
                                Node("call", [Node("local", data=("r", 0, "x")), Node("local", data=("r", 0, "b0"))], d.name))]
            else:
                other.root = Node("call", [Node("local", data=("p", 0)), Node("local", data=("p", 1))], d.name)
            other.result = d.result
            again = Node("call", again.kids, other.name)
            self.definitions.append(other)
        if rng.random() < 0.5:
            node.data = ("order", [2], True)
            node.kids = [test, again, acc()]
        else:
            order = rng.sample([0, 1, 2], 3)
            node.data = ("order", order, False)
            node.kids = [test] + [again if k == 2 else acc() for k in order]
        d.root = node
        self.definitions.append(d)

    def fold(self):
        """A ruled helper that goes down nested constructors of one choice."""
        rng = self.rng
        names = [x for x, c in self.declared if c >= 2]
        if not names:
            return
        name = rng.choice(names)
        self.payload[(name, 0)], self.payload[(name, 1)] = UNIT, ("c", name)
        d = Definition(self.name("fold"))
        d.params, d.kinds, d.result = ["p"], [("c", name)], N
        again = Node("call", [Node("local", data=("r", 1, "x"))], d.name)
        d.rules = [([["con", name, 0, [] if rng.random() < 0.7 else [["var", "u"]]]], Node("literal", data=rng.randrange(3))),
                   ([["con", name, 1, [["var", "x"]]]], Node("prim", [again, Node("literal", data=rng.randrange(1, 4))], "add"))]
        self.definitions.append(d)
        self.folded = (d, name)

    def deep_pattern(self):
        """A ruled helper whose pattern needs 62 to 64 open containers in the document."""
        rng = self.rng
        names = [x for x, c in self.declared if c >= 2] or ["option"]
        name, levels = rng.choice(names), rng.choice([26, 27, 28, 28])
        written, value = ["var", "x"], rng.choice([UNIT, 5, ("c", name, self.count[name], 0, UNIT)])
        for _ in range(levels):
            written = ["con", name, 1, [written]]
            value = ("c", name, self.count[name], 1, value)
        d = Definition(self.name("deep"))
        d.params, d.kinds, d.result = ["p"], [ANY], ANY
        d.rules = [([written], Node("local", data=("r", 0, "x")))]
        if rng.random() < 0.6:
            d.rules.append(([["var", "x"]], Node("literal", data=7)))
        self.definitions.append(d)
        self.deep = value

    # ------------------------------------------------------------------------------------ writing

    def flatten(self, d):
        rng = self.rng
        nodes, stack, seen = [], [], set()
        roots = [d.root] if d.rules is None else [body for _, body in d.rules]
        stack.extend(roots)
        while stack:
            node = stack.pop()
            if id(node) in seen:
                continue
            seen.add(id(node))
            nodes.append(node)
            stack.extend(node.kids)
        rng.shuffle(nodes)
        used = set(d.params) | {"entry"}
        scheme = rng.choice(["n", "n", "mixed", "odd" if self.odd else "mixed"])
        for i, node in enumerate(nodes):
            options = [f"n{i}"]
            if scheme == "mixed":
                options = [node.form, f"{node.form}{i}", f"b{i % 3}", f"r{i % 3}", str(i)]
            elif scheme == "odd":
                options = [rng.choice(ODD), rng.choice(ODD) + str(i)]
            if node.form == "case_of" and rng.random() < 0.4:
                options.insert(0, f"r{rng.randrange(3)}")
            node.site = next((x for x in options if x not in used), f"n{i}")
            while node.site in used:
                node.site += "'"
            used.add(node.site)
        sites = {}
        for node in nodes:
            kids = [k.site for k in node.kids]
            form = node.form
            if form == "local":
                kind = node.data
                if kind[0] == "p":
                    path = d.params[kind[1]]
                elif kind[0] == "l":
                    path = kind[1].site
                elif kind[0] == "b":
                    path = f"{kind[1].site}.b{kind[2]}"
                else:
                    path = f"r{kind[1]}.{kind[2]}"
                written = ["local", f"{d.name}.{path}"]
            elif form == "literal":
                written = ["literal", self.label(node.data)]
            elif form == "let":
                written = ["let", *kids]
            elif form == "call":
                written = ["call", node.data, kids]
            elif form == "tuple":
                written = ["tuple", kids]
            elif form == "case":
                written = ["case", *node.data, kids[0]]
            elif form == "case_of":
                name, numbers, other = node.data
                arms = [[number, kids[1 + i]] for i, number in enumerate(numbers)]
                written = ["case_of", kids[0], name, arms, kids[-1] if other else None]
            elif form == "prim":
                written = ["prim", node.data, kids]
            else:
                written = [form, *kids]
            sites[node.site] = written
        out = {"parameters": list(d.params), "sites": sites}
        if d.rules is None:
            out["root"] = d.root.site
        else:
            out["rules"] = [{"patterns": patterns, "body": body.site} for patterns, body in d.rules]
        items = list(out.items())
        rng.shuffle(items)
        return dict(items)

    def document(self):
        rng = self.rng
        depth = rng.choice([1, 2, 2, 3, 3, 4])
        self.folded, self.looping = None, False
        main = Definition(self.name("d"))
        kind = ANY if rng.random() < 0.3 else self.any_kind()
        env = self.parameters(main, [kind])
        if rng.random() < 0.06:
            self.looping = True  # the entry may be called again, by itself or by a helper
            self.definitions.append(main)
        for _ in range(rng.choice([0, 0, 1, 1, 2, 3])):
            self.definitions.append(self.helper(rng.randrange(0, depth + 1)))
        if rng.random() < 0.12:
            self.looping = True
            self.loop()
        if self.a3b and rng.random() < 0.15:
            self.fold()
        if self.folded and rng.random() < 0.7:
            kind = ("c", self.folded[1])
            main.kinds, env = [kind], [(("p", 0), kind)]
        if self.a3b and rng.random() < 0.004:
            self.deep_pattern()
        if self.a3b and rng.random() < 0.05:
            self.operand_ok = True
        main.root, _ = self.grow(env, ANY, depth + 1)
        if self.definitions and rng.random() < 0.7:
            target = self.definitions[-1]
            call = Node("call", [self.grow(env, k, 1)[0] for k in target.kinds], target.name)
            if target.name.startswith("deep") and target.rules and rng.random() < 0.8:
                call.kids = [Node("literal", data=self.deep)]
            main.root = Node("let", [main.root, call]) if rng.random() < 0.6 else Node("tuple", [main.root, call])
        reached = [d for d in self.definitions if d is not main]
        if rng.random() < 0.25:
            self.operand_ok = True
            reached.append(self.helper(2))
        everything = reached + [main]
        rng.shuffle(everything)
        written = {d.name: self.flatten(d) for d in everything}
        value = self.value(kind)
        if self.folded and kind == ("c", self.folded[1]):
            value = ("c", kind[1], self.count[kind[1]], 0, UNIT)
            for _ in range(rng.randrange(6)):
                value = ("c", kind[1], self.count[kind[1]], 1, value)
        offered = self.label(value)
        handles = {rng.choice(["h0", "h", "", "é"]): offered}
        handle = next(iter(handles))
        if rng.random() < 0.2:
            handles[handle + "2"] = self.label(self.value(ANY))
        reserved = []
        for _ in range(rng.choice([0, 0, 1, 1, 2, 3])):
            reserved.append(self.label(rng.choice([("c", "option", 2, 0, UNIT), UNIT, 0, self.value(ANY)])))
        if rng.random() < 0.3:
            self.label(self.value(ANY))
        if rng.random() < 0.08:
            # A pool entry that no root reaches may name what no declaration has.
            held = self.label(UNIT)
            for entry in (["case", "nowhere", 3, 1, held], ["case", "option", 9, 8, held], ["case", "option", 2, 2, held])[:rng.randrange(1, 4)]:
                self.pool[f"spare{entry[2]}{entry[3]}"] = entry
        pool = list(self.pool.items())
        if rng.random() < 0.5:
            rng.shuffle(pool)
        declared = [list(x) for x in self.declared]
        labels = ["batch", "S", "", "é"] if self.odd else ["E3"]
        doc = {
            "batch": rng.choice(labels), "start": rng.choice(["x", "X1", "", "start"]),
            "context": {"admission": "A", "admission_map": rng.choice(["M", "", "é"]), "build": "B0",
                        "descriptors": {"canonical": "K0", "hash": "H0", "profile": self.profile}, "export": "b",
                        "program": rng.choice(["P", "", "é"]), "schedule": "no-external-interruption", "scope": "serial-root"},
            "pool": dict(pool), "admissions": handles, "offered": [handle], "grant": {"W": FIRST, "C": FIRST},
            "declarations": dict(self.declared) if rng.random() < 0.3 else declared,
            "program": {"entry": main.name, "definitions": written}, "selection": [main.name, "entry", 1],
            "builtin_pool": reserved,
        }
        return doc


# ------------------------------------------------------------------------------------- aiming the run


def encode(doc):
    return json.dumps(doc, ensure_ascii=False).encode("utf-8", "surrogatepass")


def sites_of(doc):
    return [(d, s, node[0]) for d, body in doc["program"]["definitions"].items() for s, node in body["sites"].items()]


def aim(rng, doc, first=FIRST):
    """Sets the grant, the selection and the schedule from the events of a first run."""
    doc["grant"] = {"W": first, "C": first}
    out = model.judge(encode(doc), "linked-exact", limit=first + 10)
    events = [e for e in out.get("events", [])]
    entry = doc["program"]["entry"]
    if not events:
        doc["grant"] = {"W": rng.randrange(200), "C": rng.randrange(60)}
        doc["selection"] = [entry, "entry", 1]
        return "no run"
    ended = out["end"] == "cut"
    if ended:
        events = events[:-1]
    paid = [(0, 0)]
    for e in events:
        paid.append((paid[-1][0] + e[5][0], paid[-1][1] + e[5][1]))
    total = paid[-1]
    def slack():
        return rng.choice([0, 1, 1, 2, 5, 40, 1000, 10 ** 24 if rng.random() < 0.1 else 7])
    mode = rng.choice(["plenty", "plenty", "plenty", "exact", "work", "work", "work", "construction", "construction", "both",
                       "edge", "zero" if rng.random() < 0.2 else "work"])
    if ended and mode in ("plenty", "exact") and rng.random() < 0.9:
        mode = "work"
    if mode == "plenty":
        grant = (total[0] + slack(), total[1] + slack())
    elif mode == "exact":
        grant = total
    elif mode == "zero":
        grant = (rng.choice([0, 0, 1, 2]), rng.choice([0, 0, 1, 2]))
    else:
        # Aim at one event; events of the rarer rows are preferred.
        weights = [1 if e[0] in ("local.read", "literal.read", "top.entry", "call.ordinary") else 6 for e in events]
        if mode in ("construction", "both"):
            weights = [w if e[5][1] else 0 for w, e in zip(weights, events)]
        if not any(weights):
            mode, weights = "work", [1] * len(events)
        i = rng.choices(range(len(events)), weights)[0]
        (w, c), (needs, holds) = paid[i], events[i][5]
        short_w, short_c = rng.choice([1, 1, needs, rng.randint(1, needs)]), rng.choice([1, 1, holds, rng.randint(1, max(holds, 1))])
        if mode == "work":
            grant = (w + needs - short_w, rng.choice([total[1] + slack(), c + holds, c]))
        elif mode == "construction":
            grant = (rng.choice([total[0] + slack(), w + needs, w + needs + 1]), c + holds - short_c)
        elif mode == "both":
            grant = (w + needs - short_w, c + holds - short_c)
        else:
            grant = (w + needs, c + holds)
    doc["grant"] = {"W": grant[0], "C": grant[1]} if rng.random() < 0.8 else {"C": grant[1], "W": grant[0]}

    # The selection and the schedule: a reached event, the next visit after the last one, or a site at random.
    last = {}
    for e in events:
        last[(e[1], e[2])] = e[3]
    priced = [(d, s) for d, s, form in sites_of(doc) if form not in ("let", "case_of")] + [(entry, "entry")]
    def target():
        roll = rng.random()
        if roll < 0.75:
            e = rng.choice(events)
            return [e[1], e[2], e[3]]
        if roll < 0.85:
            (d, s), visit = rng.choice(list(last.items()))
            return [d, s, visit + rng.choice([1, 1, 2, 10 ** 20])]
        return [*rng.choice(priced), rng.choice([1, 1, 2, 3])]
    doc["selection"] = target()
    if rng.random() < 0.22:
        doc["context"]["schedule"] = {"selection": target(), "after": rng.choice(["before-quote", "hold", "commit"]),
                                      "cause": rng.choice(["timer", "", "é", "work", "no-external-interruption"])}
        if rng.random() < 0.5:
            doc["selection"] = list(doc["context"]["schedule"]["selection"])
    return mode


# ------------------------------------------------------------------------------ grounds, one at a time


def fresh(names, stem):
    i = 0
    while f"{stem}{i}" in names:
        i += 1
    return f"{stem}{i}"


def pairs_of(doc):
    d = doc["declarations"]
    return [list(x) for x in (d.items() if isinstance(d, dict) else d)]


def add_pool(doc, stem, entry):
    """Adds an entry, or gives the label that already has its content."""
    for label, old in doc["pool"].items():
        if old == entry:
            return label
    label = fresh(doc["pool"], stem)
    doc["pool"][label] = entry
    return label


def unit(doc):
    return add_pool(doc, "u", ["tuple", []])


def many_paths(rng, doc):
    """A small pool with very many paths from one root: the walk bounds of offered, literal and reserved roots."""
    levels, faulty = rng.choice([14, 15, 16, 16, 17, 30]), rng.random() < 0.5
    label = add_pool(doc, "w", ["case", "truth", 2, 2, unit(doc)] if faulty else 77)
    for _ in range(levels):
        label = add_pool(doc, "w", ["tuple", [label, label]])
    way = rng.choice(["offered", "literal", "reserved", "reserved"])
    if way == "offered":
        doc["admissions"] = {doc["offered"][0]: label}
    elif way == "literal":
        hang(rng, doc, ["literal", label])
    else:
        doc["builtin_pool"] = doc["builtin_pool"] + [label]


def bad_root(rng, doc):
    """A pool label with one or two root faults under zero or more good levels."""
    names = [x for x, _ in pairs_of(doc)]
    kind = rng.choice(["missing", "count", "number", "both", "zero"])
    held = unit(doc)
    if kind == "missing":
        entry = ["case", fresh(names, "nowhere"), rng.choice([1, 2, 5]), 0, held]
    elif kind == "count":
        entry = ["case", "option", rng.choice([0, 1, 3, 7]), 0, held]
        entry[3] = 0 if entry[2] else 0
    elif kind == "number":
        entry = ["case", "truth", 2, rng.choice([2, 3, 10 ** 20]), held]
    elif kind == "zero":
        entry = ["case", "order", 0, 0, held]
    else:
        entry = ["case", "order", 1, rng.choice([1, 2]), held]
    label = add_pool(doc, "bad", entry)
    for _ in range(rng.choice([0, 0, 1, 2, 3])):
        if rng.random() < 0.5:
            label = add_pool(doc, "bad", ["case", "option", 2, 1, label])
        else:
            others = [label] * rng.choice([1, 1, 1, 2])
            if rng.random() < 0.5:
                others.insert(rng.randrange(len(others) + 1), held)
            label = add_pool(doc, "bad", ["tuple", others])
    return label


def hang(rng, doc, node, extra=None):
    """Adds a site (with its own new children) somewhere in a definition, under a new let at a root."""
    definitions = doc["program"]["definitions"]
    name = rng.choice(list(definitions))
    d = definitions[name]
    sites = d["sites"]
    used = set(sites) | set(d["parameters"]) | {"entry"}
    new = fresh(used, "g")
    if extra:
        for i, (key, leaf) in enumerate(extra.items()):
            site = f"{new}_{key}"
            sites[site] = leaf
            node = json.loads(json.dumps(node).replace(f'"${key}"', json.dumps(site)))
    sites[new] = node
    top = f"{new}_top"
    if "root" in d:
        sites[top] = ["let", new, d["root"]]
        d["root"] = top
    elif d["rules"]:
        rule = rng.choice(d["rules"])
        sites[top] = ["let", new, rule["body"]]
        rule["body"] = top
    else:
        del sites[new]
        for site in [x for x in sites if x.startswith(new + "_")]:
            del sites[site]
    return name, new


def ruled_definition(rng, doc, patterns, parameters=("p",)):
    """A new ruled definition that no call reaches."""
    definitions = doc["program"]["definitions"]
    name = fresh(definitions, "ruled")
    sites, rules = {}, []
    for i, heads in enumerate(patterns):
        sites[f"s{i}"] = ["literal", unit(doc)]
        rules.append({"patterns": heads, "body": f"s{i}"})
    definitions[name] = {"parameters": list(parameters), "rules": rules, "sites": sites}
    return name


def ground(rng, doc, a3b):
    """Plants something that the rules count as one ground, or now and then as two."""
    ways = ["grant", "visit", "unknown", "structural", "handle", "builtin", "duplicate", "offered", "literal", "reserved",
            "constructor undeclared", "constructor range"]
    analysis = ["analysis undeclared", "repeated branch", "branch range", "coverage", "empty rules", "arity", "variable",
                "pattern undeclared", "pattern range"]
    ways += analysis * 2 if a3b else ["missing analysis", "missing analysis", "missing rules", "missing rules",
                                      rng.choice(analysis)]
    way = rng.choice(ways)
    entry = doc["program"]["entry"]
    leaf = ["literal", None]
    if way == "grant":
        for name in rng.choice([["W"], ["C"], ["W", "C"]]):
            doc["grant"].pop(name, None)
    elif way == "visit":
        doc["selection"][2] = 0
    elif way == "unknown":
        other = rng.choice(list(doc["program"]["definitions"]))
        parameters = doc["program"]["definitions"][other]["parameters"]
        doc["selection"][:2] = rng.choice([[entry, "nosuch"], ["nosuch", "entry"], [other, parameters[0]], [entry, ""],
                                           ["", "entry"], [f"{entry}.entry", "entry"]])
    elif way == "structural":
        found = [[d, s] for d, s, form in sites_of(doc) if form in ("let", "case_of")]
        found += [[d, "entry"] for d in doc["program"]["definitions"] if d != entry]
        if not found:
            unknown = hang(rng, doc, ["literal", unit(doc)])
            found = [[unknown[0], unknown[1] + "_top"]]
        doc["selection"][:2] = rng.choice(found)
    elif way == "handle":
        doc["offered"] = [fresh(doc["admissions"], "other")]
        if rng.random() < 0.3:
            doc["admissions"] = {}
    elif way in ("builtin", "duplicate"):
        pairs = pairs_of(doc)
        if way == "builtin":
            name = rng.choice(["option", "order", "truth"])
            pairs.insert(rng.randrange(len(pairs) + 1), [name, rng.choice([0, 2, 3, 5])])
        else:
            if not pairs:
                pairs = [["twice", 2]]
            for _ in range(rng.choice([1, 1, 1, 2])):
                name, count = rng.choice(pairs)
                pairs.insert(rng.randrange(len(pairs) + 1), [name, rng.choice([count, count + 1, 0])])
        doc["declarations"] = pairs
    elif way == "offered":
        doc["admissions"] = {doc["offered"][0]: bad_root(rng, doc)}
    elif way == "literal":
        hang(rng, doc, ["literal", bad_root(rng, doc)])
    elif way == "reserved":
        doc["builtin_pool"] = doc["builtin_pool"] + [bad_root(rng, doc)] * rng.choice([1, 1, 1, 2])
    elif way.startswith("constructor"):
        names = [x for x, _ in pairs_of(doc)]
        name, number = (fresh(names, "nowhere"), rng.randrange(3)) if way.endswith("undeclared") else (
            rng.choice([("option", 2), ("order", 3), ("truth", rng.choice([2, 10 ** 22]))]))
        hang(rng, doc, ["case", name, number, "$a"], {"a": ["literal", unit(doc)]})
    elif way in ("missing analysis", "analysis undeclared", "repeated branch", "branch range", "coverage"):
        lit = ["literal", unit(doc)]
        names = [x for x, _ in pairs_of(doc)]
        if way == "analysis undeclared":
            node, kids = ["case_of", "$s", fresh(names, "nowhere"), rng.choice([[], [[0, "$a"]], [[7, "$a"]]]), rng.choice(["$e", None])], "sae"
        elif way == "repeated branch":
            again = rng.choice([[0, 0, 1], [0, 1, 0], [1, 1, 0], [0, 0, 0, 1]])
            node, kids = ["case_of", "$s", "truth", [[k, f"${'abcd'[i]}"] for i, k in enumerate(again)], rng.choice(["$e", None])], "sabcde"
        elif way == "branch range":
            node, kids = ["case_of", "$s", "option", [[0, "$a"], [1, "$b"], [rng.choice([2, 9]), "$c"]], rng.choice(["$e", None])], "sabce"
        elif way == "coverage":
            node, kids = ["case_of", "$s", "order", rng.choice([[], [[0, "$a"]], [[2, "$a"], [0, "$b"]]]), None], "sab"
        else:
            node, kids = ["case_of", "$s", "truth", [], "$e"], "se"
        text = json.dumps(node)
        hang(rng, doc, node, {k: list(lit) for k in kids if f'"${k}"' in text})
    elif way == "missing rules":
        ruled_definition(rng, doc, [[["var", "x"]]])
    elif way == "empty rules":
        ruled_definition(rng, doc, [], rng.choice([(), ("p",), ("p", "q")]))
    elif way == "arity":
        ruled_definition(rng, doc, [rng.choice([[], [["var", "x"], ["var", "y"]]])], rng.choice([("p",), ("p",), ("p", "q", "r")]))
    elif way == "variable":
        ruled_definition(rng, doc, [[["var", "x"], rng.choice([["var", "x"], ["con", "option", 1, [["var", "x"]]]])]]
                         + ([[["var", "x"], ["var", "y"]]] if rng.random() < 0.5 else []), ("p", "q"))
    elif way == "pattern undeclared":
        inner = ["con", fresh([x for x, _ in pairs_of(doc)], "nowhere"), rng.randrange(3), rng.choice([[], [["var", "x"]]])]
        ruled_definition(rng, doc, [[rng.choice([inner, ["con", "option", 1, [inner]]])]])
    else:
        inner = ["con", *rng.choice([("option", 2), ("order", 3), ("truth", 5)]), rng.choice([[], [["var", "x"]]])]
        ruled_definition(rng, doc, [[rng.choice([inner, ["con", "option", 1, [inner]]])]])
    return way


# ------------------------------------------------------------------------------------ faulty documents


def every_place(value, path=()):
    """Every member and item of a document, as (container, key)."""
    if isinstance(value, dict):
        for k in value:
            yield value, k
            yield from every_place(value[k])
    elif isinstance(value, list):
        for i in range(len(value)):
            yield value, i
            yield from every_place(value[i])


def mutate(rng, doc):
    """One blind change anywhere in the document: the model says what it then means."""
    places = list(every_place(doc))
    container, key = rng.choice(places)
    donors = [c[k] for c, k in rng.sample(places, min(3, len(places)))]
    way = rng.choice(["swap", "swap", "swap", "delete", "scalar", "scalar", "wrap", "repeat", "rename", "order"])
    old = container[key]
    if way == "swap":
        container[key] = json.loads(json.dumps(rng.choice(donors)))
    elif way == "delete":
        del container[key]
    elif way == "scalar":
        if isinstance(old, int):
            container[key] = rng.choice([0, 1, 2, 3, max(0, old - 1), old + 1, 10 ** 21, str(old), None])
        elif isinstance(old, str):
            container[key] = rng.choice(["", "entry", "option", "a", old + "'", old + ".x", old[:-1], 0, None, [old]])
        else:
            container[key] = rng.choice([None, 0, "", [], {}])
    elif way == "wrap":
        container[key] = [old]
    elif way == "repeat" and isinstance(container, list):
        container.insert(key, json.loads(json.dumps(old)))
    elif way == "rename" and isinstance(container, dict):
        new = rng.choice(["extra", key + "'", "entry", "x"])
        if new not in container:
            container[new] = container.pop(key)
    elif way == "order" and isinstance(container, list):
        rng.shuffle(container)
    return way


def spoil(rng, doc):
    """A fault that a rule about documents names. Returns the rule's short name."""
    program = doc["program"]
    definitions = program["definitions"]
    entry = definitions[program["entry"]]
    name = rng.choice(list(definitions))
    d = definitions[name]
    sites = d["sites"]
    site = rng.choice(list(sites))
    lit = ["literal", unit(doc)]
    rule_bodies = [("root", d)] if "root" in d else [("body", r) for r in d["rules"]]
    def top(node, extra):
        """Puts a node on top of one root of the definition, with the old root as $r."""
        if not rule_bodies:
            return
        key, where = rng.choice(rule_bodies)
        text = json.dumps(node, ensure_ascii=False)
        new = fresh(set(sites) | set(d["parameters"]), "z")
        for k, leaf in extra.items():
            sites[f"{new}{k}"] = leaf
            text = text.replace(f'"${k}"', json.dumps(f"{new}{k}", ensure_ascii=False))
        text = text.replace('"$r"', json.dumps(where[key], ensure_ascii=False))
        sites[new] = json.loads(text)
        where[key] = new
    def way_member():
        doc[rng.choice(["admission_mode", "rule_mode", "guard_mode", "result_maps", "fixture_key", "reading", "statement", "extra"])] = "x"
    def way_lacks():
        del doc[rng.choice(list(doc))]
    def way_context():
        if rng.random() < 0.5:
            del doc["context"][rng.choice(list(doc["context"]))]
        else:
            doc["context"][rng.choice(["extra", "reading", "handoff"])] = "x"
    def way_export():
        doc["context"]["export"] = rng.choice(["a", "B", "", 0])
    def way_scope():
        doc["context"]["scope"] = rng.choice(["serial", "Serial-root", "", None])
    def way_offered():
        doc["offered"] = rng.choice([[], doc["offered"] * 2, doc["offered"][0], [0]])
    def way_dangling():
        way = rng.choice(["admission", "literal", "reserved", "tuple", "payload"])
        if way == "admission":
            doc["admissions"]["spare"] = "no such label"
        elif way == "literal":
            top(["let", "$a", "$r"], {"a": ["literal", "no such label"]})
        elif way == "reserved":
            doc["builtin_pool"].append("no such label")
        elif way == "tuple":
            doc["pool"]["loose"] = ["tuple", ["no such label"]]
        else:
            doc["pool"]["loose"] = ["case", "option", 2, 0, "no such label"]
    def way_cycle():
        doc["pool"].update(rng.choice([{"loop0": ["tuple", ["loop0"]]}, {"loop0": ["tuple", ["loop1"]], "loop1": ["case", "option", 2, 1, "loop0"]}]))
    def way_twice():
        way = rng.choice(["natural", "natural as binary", "tuple", "case", "deep"])
        u = unit(doc)
        if way == "natural":
            doc["pool"].update(twin0=123456789, twin1=123456789)
        elif way == "natural as binary":
            doc["pool"].update(twin0=5000001, twin1=["natural", 23, bin(5000001)[2:][::-1]])
        elif way == "tuple":
            doc["pool"].update(twin0=["tuple", [u, u, u, u, u]], twin1=["tuple", [u, u, u, u, u]])
        elif way == "case":
            doc["pool"].update(twin0=["case", "zz", 4, 3, u], twin1=["case", "zz", 4, 3, u])
        else:
            doc["pool"].update(twin0=["tuple", [u, u, u, u, u, u]], twin1=["case", "zz", 4, 3, "twin0"],
                               twin2=["case", "zz", 4, 3, "twin3"], twin3=["tuple", [u, u, u, u, u, u]])
    def way_binary():
        doc["pool"]["binary"] = rng.choice([["natural", 0, ""], ["natural", 3, "110"], ["natural", 2, "111"], ["natural", 2, "12"],
                                            ["natural", 1, ""], ["natural", 2, "00"], ["natural", "1", "1"], ["natural", 1, 1]])
    def way_pool():
        doc["pool"]["form"] = rng.choice([["tuple"], ["tuple", unit(doc)], ["case", "option", 2, 0], ["case", "option", 2], ["set", []], [], "x", None,
                                          {"a": 1}, ["case", "option", "2", 0, unit(doc)], ["case", "option", 2, 0, [unit(doc)]], ["tuple", [], []]])
    def way_grant():
        doc["grant"] = rng.choice([{"W": 1, "C": 1, "X": 1}, {"W": "1", "C": 1}, [1, 1], None, {"W": None, "C": 1}, {"w": 1, "C": 1}])
    def way_declaration():
        pairs = pairs_of(doc)
        pairs.append(rng.choice([["a.b", 2], ["(", 2], [")", 1], [",", 1], ["⟨", 1], ["x⟩", 1], ["y"], ["y", 1, 2], ["y", "1"], [1, 1], "yy", ["y", None]]))
        doc["declarations"] = pairs
    def way_declarations():
        doc["declarations"] = rng.choice([None, "a", 2, {"a.b": 2}, {"a": "2"}])
    def way_selection():
        doc["selection"] = rng.choice([[program["entry"], "entry"], [program["entry"], "entry", "1"], [program["entry"], "entry", 1, 1], None,
                                       {"definition": program["entry"]}, [0, "entry", 1], [program["entry"], None, 1]])
    def way_entry():
        way = rng.choice(["none", "arity", "nullary", "ruled"])
        if way == "none":
            program["entry"] = "no such definition"
        elif way == "arity":
            entry["parameters"].append("second")
        elif way == "nullary":
            entry["parameters"] = []
        else:
            root = entry.pop("root")
            entry["rules"] = [{"patterns": [["var", "x"]], "body": root}]
    def way_name():
        way = rng.choice(["dot definition", "empty definition", "dot site", "empty site", "site entry", "parameter entry", "dot parameter",
                          "empty parameter", "twice parameter", "site is parameter"])
        if way.endswith(" definition"):
            definitions["a.b" if way.startswith("dot") else ""] = {"parameters": ["p"], "root": "x", "sites": {"x": list(lit)}}
        elif way in ("dot site", "empty site", "site entry"):
            top(["let", "$a", "$r"], {"a": list(lit)})
            text = {"dot site": "a.b", "empty site": "", "site entry": "entry"}[way]
            last = [s for s in sites if s.startswith("z") and s.endswith("a")]
            if last:
                old = last[-1]
                sites[text] = sites.pop(old)
                for node in sites.values():
                    if node[0] == "let" and node[1] == old:
                        node[1] = text
        else:
            text = {"parameter entry": "entry", "dot parameter": "a.b", "empty parameter": "", "site is parameter": site}.get(way)
            other = fresh(definitions, "named")
            definitions[other] = {"parameters": [text] if text is not None and way != "site is parameter" else ["x", "x"] if way == "twice parameter" else ["s"],
                                  "root": "s" if way == "site is parameter" else "t", "sites": {"s" if way == "site is parameter" else "t": list(lit)}}
    def way_scope_of():
        way = rng.choice(["none", "other definition", "let own first", "let after", "arm", "else", "parameter of ruled", "bare"])
        if way == "none":
            top(["let", "$a", "$r"], {"a": ["local", f"{name}.nothing"]})
        elif way == "other definition":
            other = rng.choice([x for x in definitions if x != name] or [name + "x"])
            top(["let", "$a", "$r"], {"a": ["local", f"{other}.{(definitions.get(other) or d)['parameters'][0]}"]})
        elif way == "let own first":
            new = fresh(set(sites) | set(d["parameters"]), "z")
            top(["let", "$a", "$r"], {"a": ["local", f"{name}.{new}"]})
        elif way == "let after":
            new = fresh(set(sites) | set(d["parameters"]), "z")
            top(["tuple", ["$l", "$u", "$r"]], {"l": ["let", new + "a", new + "b"], "a": list(lit), "b": list(lit), "u": ["local", f"{name}.{new}l"]})
        elif way in ("arm", "else"):
            new = fresh(set(sites) | set(d["parameters"]), "z")
            arm, other = (["local", f"{name}.{new}.b1"], list(lit)) if way == "arm" else (list(lit), ["local", f"{name}.{new}.b0"])
            top(["case_of", "$r", "option", [[0, "$a"]], "$e"], {"a": arm, "e": other})
        elif way == "parameter of ruled":
            other = fresh(definitions, "named")
            definitions[other] = {"parameters": ["p"], "rules": [{"patterns": [["var", "x"]], "body": "s"}], "sites": {"s": ["local", f"{other}.p"]}}
        else:
            top(["let", "$a", "$r"], {"a": ["local", d["parameters"][0] if d["parameters"] else "p"]})
    def way_ambiguous():
        other = fresh(definitions, "named")
        definitions[other] = {"parameters": ["p"], "rules": [{"patterns": [["var", "b0"]], "body": "r0"}],
                              "sites": {"r0": ["case_of", "s", "option", [[0, "x"]], "y"], "s": list(lit), "x": ["local", f"{other}.r0.b0"],
                                        "y": ["local", f"{other}.r0.b0"]}}
    def way_tree():
        way = rng.choice(["shared tuple", "shared let", "shared call", "shared get", "shared across", "loose", "cycle", "dangling", "shared arms",
                          "shared rules", "loose cycle"])
        if way == "shared tuple":
            top(["tuple", ["$a", "$a", "$r"]], {"a": list(lit)})
        elif way == "shared let":
            top(["let", "$r", "$r"], {})
        elif way == "shared call":
            other = fresh(definitions, "named")
            definitions[other] = {"parameters": ["p", "q"], "root": "s", "sites": {"s": list(lit)}}
            top(["let", "$c", "$r"], {"a": list(lit), "c": ["call", other, ["$a", "$a"]]})
            for node in sites.values():
                if node[0] == "call" and node[2] == ["$a", "$a"]:
                    target = [s for s in sites if s.startswith("z") and s.endswith("a")][-1]
                    node[2] = [target, target]
        elif way == "shared get":
            top(["let", "$g", "$r"], {"a": list(lit), "g": ["get", "$a", "$a"]})
            for node in sites.values():
                if node[0] == "get" and node[1:] == ["$a", "$a"]:
                    target = [s for s in sites if s.startswith("z") and s.endswith("a")][-1]
                    node[1:] = [target, target]
        elif way == "shared across":
            top(["tuple", ["$r", site]], {})
        elif way == "loose":
            sites[fresh(set(sites) | set(d["parameters"]), "z")] = list(lit)
        elif way == "loose cycle":
            sites["cy0"], sites["cy1"] = ["length", "cy1"], ["length", "cy0"]
        elif way == "cycle":
            top(["length", "$a"], {"a": ["length", fresh(set(sites) | set(d["parameters"]), "z")]})
        elif way == "dangling":
            top(["let", "no such site", "$r"], {})
        elif way == "shared arms":
            top(["case_of", "$r", "truth", [[0, "$a"], [1, "$a"]], None], {"a": list(lit)})
        else:
            other = fresh(definitions, "named")
            definitions[other] = {"parameters": ["p"], "rules": [{"patterns": [["var", "x"]], "body": "s"}] * 2, "sites": {"s": list(lit)}}
    def way_call():
        way = rng.choice(["unknown", "few", "many", "nullary"])
        if way == "unknown":
            top(["call", "no such definition", ["$r"]], {})
        elif way == "nullary":
            other = fresh(definitions, "named")
            definitions[other] = {"parameters": [], "root": "s", "sites": {"s": list(lit)}}
            top(["let", "$c", "$r"], {"c": ["call", other, []]})
        else:
            other = fresh(definitions, "named")
            definitions[other] = {"parameters": ["p", "q"], "root": "s", "sites": {"s": list(lit)}}
            top(["call", other, ["$r"] if way == "few" else ["$r", "$a", "$b"]], {} if way == "few" else {"a": list(lit), "b": list(lit)})
    def way_form():
        sites[site] = rng.choice([["app", site], ["local"], ["literal"], ["let", site], ["prim", "mul", [site, site]], ["prim", "add", [site]],
                                  ["prim", "add", [site, site, site]], ["prim", "length", [site]], ["get", site], ["length", [site]], ["tuple", site],
                                  ["case", "option", "1", site], ["case_of", site, "option", {}, None], ["case_of", site, "option", []],
                                  ["case_of", site, "option", [[0]], None], [], None, "x", {}, ["call", name, site], ["head", site], ["lambda", "x", site]])
    def way_pattern():
        other = fresh(definitions, "named")
        definitions[other] = {"parameters": ["p"], "rules": [{"patterns": [rng.choice([
            ["var"], ["var", ""], ["var", "a.b"], ["con", "option", 1], ["con", "option", 1, [["var", "x"], ["var", "y"]]], ["con", "option", "1", []],
            ["nat", 1], ["tuple", []], ["var", "x", "y"], "x", [], ["con", "option", 1, ["var", "x"]], None])], "body": "s"}], "sites": {"s": list(lit)}}
    def way_definition():
        way = rng.choice(["both", "neither", "extra", "rule extra", "rule lacks", "sites list"])
        if way == "both":
            d["root"], d["rules"] = d.get("root", site), d.get("rules", [])
        elif way == "neither":
            d.pop("root", None), d.pop("rules", None)
        elif way == "extra":
            d["result"] = "x"
        elif way == "sites list":
            d["sites"] = list(sites.items())
        else:
            other = fresh(definitions, "named")
            rule = {"patterns": [["var", "x"]], "body": "s", "guard": None} if way == "rule extra" else {"body": "s"}
            definitions[other] = {"parameters": ["p"], "rules": [rule], "sites": {"s": list(lit)}}
    def way_schedule():
        good = [program["entry"], "entry", 1]
        structural = [[a, b, 1] for a, b, form in sites_of(doc) if form in ("let", "case_of")] + [[x, "entry", 1] for x in definitions if x != program["entry"]]
        doc["context"]["schedule"] = rng.choice([
            "timer", None, {}, {"selection": good, "after": "hold"}, {"selection": good, "after": "after-hold", "cause": "t"},
            {"selection": good, "after": "work-check", "cause": "t"}, {"selection": good, "after": "stage", "cause": "t"},
            {"selection": [program["entry"], "entry", 0], "after": "hold", "cause": "t"},
            {"selection": [program["entry"], "nosuch", 1], "after": "hold", "cause": "t"}, {"selection": ["nosuch", "entry", 1], "after": "hold", "cause": "t"},
            {"selection": good, "after": "hold", "cause": 1}, {"selection": good, "after": "hold", "cause": "t", "extra": 1},
            {"selection": rng.choice(structural or [good]), "after": "commit", "cause": "t"}])
    def way_label():
        doc[rng.choice(["batch", "start"])] = rng.choice([0, None, ["x"]])
    ways = {k: v for k, v in locals().items() if k.startswith("way_")}
    way = rng.choice(sorted(ways))
    ways[way]()
    return way[4:]


def bytes_fault(rng, data):
    """A fault of the text itself, or a change of the text that the rules allow."""
    text = data.decode("utf-8", "surrogatepass")
    def at(what):
        places = [i for i in range(len(text)) if text.startswith(what, i)]
        return rng.choice(places) if places else None
    way = rng.choice(["escape", "escape solidus", "control", "utf-8", "surrogate", "bom", "leading zero", "minus", "plus", "fraction", "exponent", "true", "trailing",
                      "trailing comma", "comma", "repeated", "cut", "spaces", "spaces", "odd space", "comment", "single quotes", "deep", "deep64", "empty", "nul end",
                      "upper null", "zeros", "colon", "scalar"])
    if way == "escape":
        i = at('": "')
        return (text[:i + 4] + rng.choice(["\\n", "\\u0041", "\\\\", '\\"', "\\/"]) + text[i + 4:]).encode() if i is not None else data
    if way == "escape solidus":
        return text.replace('"batch"', '"b\\u0061tch"', 1).encode()
    if way == "control":
        i = at('": "')
        return (text[:i + 4] + rng.choice(["\n", "\t", "\x00", "\x1f", "\r"]) + text[i + 4:]).encode() if i is not None else data
    if way == "utf-8":
        i = data.index(b'"')
        bad = rng.choice([b"\xff", b"\xc0\x80", b"\xe0\x80\x80", b"\xf4\x90\x80\x80", b"\xc3", b"\x80", b"\xf0\x9f\x98", b"\xf8\x88\x80\x80\x80"])
        return data[:i + 1] + bad + data[i + 1:]
    if way == "surrogate":
        i = data.index(b'"')
        return data[:i + 1] + b"\xed\xa0\x80" + data[i + 1:]
    if way == "bom":
        return b"\xef\xbb\xbf" + data
    if way in ("leading zero", "minus", "plus", "fraction", "exponent", "true", "zeros"):
        new = {"leading zero": "01", "minus": rng.choice(["-1", "-0"]), "plus": "+1", "fraction": rng.choice(["1.0", "1.", ".5"]), "exponent": rng.choice(["1e3", "1E0"]),
               "true": rng.choice(["true", "false", "True", "NaN"]), "zeros": "00"}[way]
        i = text.index('"W": ') + 5 if '"W": ' in text else None
        if i is None:
            return data
        end = i
        while text[end].isdigit():
            end += 1
        return (text[:i] + new + text[end:]).encode()
    if way == "trailing":
        return data + rng.choice([b"x", b"{}", b" 1", b",", b"}", b"\x0b", b"\xc2\xa0"])
    if way == "trailing comma":
        i = at("]")
        return (text[:i] + "," + text[i:]).encode()
    if way == "comma":
        i = at(", ")
        return (text[:i] + rng.choice([" ", ",,"]) + text[i + 1:]).encode() if i is not None else data
    if way == "repeated":
        i = at('"build": "B0"')
        return (text[:i] + rng.choice(['"build": "B0", ', '"scope": "serial-root", ']) + text[i:]).encode() if i is not None else data
    if way == "cut":
        return data[:rng.randrange(len(data))]
    if way == "spaces":
        out = []
        inside = False
        for c in text:
            if c == '"':
                if not inside and rng.random() < 0.2:
                    out.append(rng.choice([" ", "\n", "\t", "\r\n", "  "]))
                inside = not inside
                out.append(c)
                if not inside and rng.random() < 0.2:
                    out.append(rng.choice([" ", "\n", "\t", "\r\n"]))
                continue
            if not inside and c == " ":
                out.append(rng.choice(["", " ", "\n", "\t"]))
                continue
            out.append(c)
        return (rng.choice(["", "\n", " \t"]) + "".join(out) + rng.choice(["", "\n", "\r\n\r\n", " "])).encode()
    if way == "odd space":
        i = at(", ")
        return (text[:i + 1] + rng.choice(["\u00a0", "\u2028", "\x0b", "\x0c", "\ufeff", "\u3000"]) + text[i + 1:]).encode() if i is not None else data
    if way == "comment":
        return data + rng.choice([b"// x", b"/* x */", b"# x"])
    if way == "single quotes":
        return text.replace('"batch"', "'batch'", 1).encode()
    if way in ("deep", "deep64"):
        n = 65 if way == "deep" else 64
        i = text.index('"batch": ')
        inner = n - 1
        return (text[:i] + '"extra": ' + "[" * inner + "]" * inner + ", " + text[i:]).encode()
    if way == "empty":
        return rng.choice([b"", b" ", b"\n\n"])
    if way == "nul end":
        return data + b"\x00"
    if way == "upper null":
        return (text.replace("null", "Null", 1) if "null" in text else text.replace('"schedule": ', '"schedule": nul, "x": ', 1)).encode()
    if way == "colon":
        i = at('": ')
        return (text[:i + 1] + rng.choice(["", "::", "="]) + text[i + 2:]).encode()
    return rng.choice([b"0", b"null", b'""', b"[]", b"{}", b"7 "])


# ------------------------------------------------------------------------------------------------ make


def make(seed, profile):
    """One document: its bytes and what the generator meant by it."""
    rng = random.Random(f"loom-e3-review/{profile}/{seed}")
    maker = Maker(rng, profile)
    doc = maker.document()
    aimed = aim(rng, doc, rng.choice([60, 200, 600, 1500]) if maker.looping else FIRST)
    label = "run"
    roll = rng.random()
    a3b = profile == "a3b-pair"
    if roll < 0.10:
        label = "one ground: " + ground(rng, doc, a3b)
    elif roll < 0.14:
        for _ in range(rng.choice([2, 2, 2, 3, 4])):
            ground(rng, doc, a3b)
        label = "several grounds"
    elif roll < 0.19:
        label = "document: " + spoil(rng, doc)
    elif roll < 0.25:
        for _ in range(rng.choice([1, 1, 1, 2])):
            label = "blind change: " + mutate(rng, doc)
    elif roll > 0.996:
        many_paths(rng, doc)
        label = "many paths"
    data = encode(doc)
    if 0.25 <= roll < 0.28:
        label = "text"
        data = bytes_fault(rng, data)
    elif rng.random() < 0.1:
        data = json.dumps(doc, ensure_ascii=False, separators=(",", ":")).encode("utf-8", "surrogatepass")
    return data, label, aimed


if __name__ == "__main__":
    sys.stdout.buffer.write(make(int(sys.argv[2]), sys.argv[1])[0] + b"\n")
