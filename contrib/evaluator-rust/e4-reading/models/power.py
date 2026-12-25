"""Does the comparison see a wrong reading? Each mutant is the third model with one rule read in another way.

    python3 -B power.py PART PARTS [SECONDS FOR EACH] [NUMBERS OF THE MUTANTS, 1,2,3]
For each mutant the same random starts as in compare.py are tried until one start gives another record; it prints after how
many seeds. "not seen" says that the random starts can't tell this reading from the right one, so silence proves nothing there.
"""
import importlib.util, json, os, resource, sys, time
resource.setrlimit(resource.RLIMIT_AS, (3 << 30, 3 << 30))
sys.setrecursionlimit(100_000)
HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import starts
from compare import difference, one, load

SOURCE = open(os.path.join(HERE, "three", "e4model.py"), encoding="utf-8").read()
M = [  # name, old text, new text, where to look
    ("shr: far from b = bits(a) on", "near = b <= bits(a)", "near = b < bits(a)", "run"),
    ("certified stop from b = bits(W)+1 on", "b >= bits(self.W) + 2", "b >= bits(self.W) + 1", "run"),
    ("certified stop goes before shl.zero", 'elif op == "shl" and X == 0:', 'elif op == "shl" and X == 0 and b < bits(self.W) + 2:', "run"),
    ("t of and is m", 'min(a, b) if op == "and" else m', "m", "run"),
    ("or, xor: a range also if there is no digit", "for i, v in ((1, a), (2, b)) if min(t, v) >= c]}", "for i, v in ((1, a), (2, b))]}", "run"),
    ("remainder gets the first number", 'one = self.new("natural", n=Q)\n                    two = self.new("natural", n=r)', 'two = self.new("natural", n=r)\n                    one = self.new("natural", n=Q)', "run"),
    ("only a root itself counts as used", "stack += d.kids(d.pool[x])\n        self.pool", "pass\n        self.pool", "run"),
    ("a zero no root reaches is no canonical_zero", 'if any(v == ("natural", 0) for v in d.pool.values()):', 'if any(d.pool[x] == ("natural", 0) for x in [j["admissions"][j["offered"][0]]] + [y for _, _, y in d.literals]):', "run"),
    ("stop before the quote without pending_primitives", 'pending_loops=[], pending_primitives=self.pending("primitive")', "pending_loops=[]", "run"),
    ("add at hold has route unreached", 'if name in ("add", "sub") and sized else dead', "if False else dead", "run"),
    ("cuts from outside in", "for a in reversed(self.opened)", "for a in list(self.opened)", "run"),
    ("origin of a bare none is the outer analysis", 'return self.ev(f, n[4], act, env)', 'g_ = self.ev(f, n[4], act, env)\n        return Got(g_.v, g_.paid, g_.origin and {"activation": act, "origin": "Q-CaseNone", "visit": visit, **place(f, o)})', "run"),
    ("argument_origin only if the variable is the bare none", '**({"argument_origin": r.origin} if r.origin else {})}', '**({"argument_origin": r.origin} if r.origin and depth == 0 else {})}', "run"),
    ("a bare none has no paid_event in prepayment", '"paid_event": r.paid, **({"origin": r.origin} if r.origin else {})} for i, r in enumerate(got, 1)]', '**({"origin": r.origin} if r.origin else {"paid_event": r.paid})} for i, r in enumerate(got, 1)]', "run"),
    ("exact_width null for an interval", "return lo if isinstance(lo, int) and lo == hi else None", 'return lo if isinstance(lo, int) and lo == hi and S["kind"] == "set" else None', "run"),
    ("deficits of a certified stop both null", 'deficits=[None if q.get("certified") else w - W, lack]', 'deficits=[None, None] if q.get("certified") else [w - W, lack]', "run"),
    ("the selected event at a stop after its commit isn't sampled", 'if self.d.j["selection"] == [f, o, visit]:', 'if self.d.j["selection"] == [f, o, visit] and not plan:', "run"),
    ("construction_affordable false when work fails", '"construction_affordable": c <= C', '"construction_affordable": c <= C and w <= W', "run"),
    ("an unmatched call gives cuts", "        except Fail as fail:\n", "        except Fail as fail:\n            self.ended({})\n", "run"),
    ("no rule-selection line for a refused call", "unreached if ruled else None)", "None)", "run"),
    ("depth of a payload that is not empty: the constructor's", 'failure = {"payload_depth": depth, "reason": "non-empty-payload"}', 'failure = {"payload_depth": depth - 1, "reason": "non-empty-payload"}', "run"),
    ("divmod by a computed zero is no zero row", "if Y == 0:\n                R, T, gamma = 3, 0, 1", "if Y == 0:\n                R, T, gamma = 3, 0, 1 if y.name == ZERO else 2", "run"),
    ("⟨0,x⟩ forms its zero", 'zero = V(ZERO, "natural", n=0)', 'zero = self.new("natural", n=0)', "run"),
    ("a refusal for construction of a sized row keeps the work hold out of holds_released", 'line["holds_released"].append([w, 0])\n                line', "line", "run"),
    ("payload of a comparison is always the builtin tuple", '"slots": [self.empty.name]}, v\n            return {"kind": "paired", "w": a + b + 3', '"slots": [["builtin", "empty-tuple"]]}, v\n            return {"kind": "paired", "w": a + b + 3', "run"),
    ("the screen doesn't look through a let", 'while v["sites"][x][0] == "let":\n                        x = v["sites"][x][2]', "pass", "fault"),
    ("all rules are live", "break\n        while roots", "pass\n        while roots", "fault"),
    ("a second declaration of a built-in counts once", "if n in names[:i]:", "if n in names[:i] and n not in BUILTINS:", "fault"),
    ("ordinary sees faults of the selection", 'if observer == "linked-exact":\n        f, o, v', "if True:\n        f, o, v", "fault"),
    ("equal cases of another count are equal contents", '("case", v[1], v[2], v[3], content[v[4]])', '("case", v[1], v[3], content[v[4]])', "fault"),
    ("a missing W and a missing C are two grounds", 'if "W" not in j["grant"] or "C" not in j["grant"]:', 'for _ in {"W", "C"} - set(j["grant"]):', "fault"),
    ("the byte of a repeated member is its first byte", 'self.fail("a member stands twice", quote)', 'self.fail("a member stands twice", quote - len(name.encode()) - 1)', "fault"),
    ("64 open is one too many", "if self.open == 64:", "if self.open == 63:", "fault"),
]
part, parts = int(sys.argv[1]), int(sys.argv[2])
SECONDS = float(sys.argv[3]) if len(sys.argv) > 3 else 20
ONLY = set(map(int, sys.argv[4].split(","))) if len(sys.argv) > 4 else set(range(len(M)))
right = load(os.path.join(HERE, "three"), "right")
for place, k in enumerate(sorted(ONLY)):
    name, old, new, mode = M[k]
    if place % parts != part:
        continue
    count = SOURCE.count(old)
    if count < 1:
        print(f"{k:2} {name}: NOT PLANTED, the text is not there")
        continue
    folder = os.path.join(os.environ.get("OUT", "out"), "mut", f"{k:02}")
    os.makedirs(folder, exist_ok=True)
    open(os.path.join(folder, "e4model.py"), "w", encoding="utf-8").write(SOURCE.replace(old, new, 1))
    wrong = load(folder, f"wrong_{k}")
    begin, seen, tried = time.time(), None, 0

    def run(data):
        out = one(right, data, "linked-exact")
        if out["exit"] in ("capped", "CRASH"):
            raise ValueError(out["why"])
        return out
    for seed in range(5000, 9000):
        try:
            docs = list(starts.faulty(seed, run) if mode == "fault" else starts.variants(seed, run, starts.small if seed % 4 else starts.program))
        except (ValueError, IndexError):
            continue
        for label, data in docs:
            tried += 1
            for observer in ("ordinary", "linked-exact"):
                found = difference(one(right, data, observer), one(wrong, data, observer))
                if found and found[0][0] != "capped":
                    seen = (seed - 4999, tried, label, found[0][:2])
                    break
            if seen:
                break
        if seen or time.time() - begin > SECONDS:
            break
    print(f"{k:2} {name}: " + (f"seen after {seen[0]} seeds, {seen[1]} starts ({seen[2]}; {seen[3]})" if seen else f"NOT SEEN in {tried} starts"), flush=True)
