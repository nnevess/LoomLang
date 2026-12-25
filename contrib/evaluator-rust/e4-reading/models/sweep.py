"""Every operation of prim on every pair of small numbers, at every grant next to an edge of its rules.

    python3 -B sweep.py PART PARTS [TOP]      compares the models in MODELS (folders, separated by commas) on all x, y < TOP
"""
import collections, importlib.util, json, os, resource, sys, time
resource.setrlimit(resource.RLIMIT_AS, (3 << 30, 3 << 30))
sys.setrecursionlimit(100_000)
HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
from compare import load, difference, one

folders = os.environ.get("MODELS", "one,two,three").split(",")
models = [load(os.path.join(HERE, f), "m_" + str(i)) for i, f in enumerate(folders)]
part, parts = int(sys.argv[1]), int(sys.argv[2])
TOP = int(sys.argv[3]) if len(sys.argv) > 3 else 12
OPS = ("add", "sub", "compare", "mul", "divmod", "shl", "shr", "and", "or", "xor")
BASE = json.load(open(os.path.join(HERE, "..", "starts", "example.json"), encoding="utf-8"))  # line 263 of EDITION.md
bits = lambda n: max(1, n.bit_length())


def doc(op, x, y, W, C, observer_selection=None):
    d = json.loads(json.dumps(BASE))
    d["pool"] = {"x": x, "y": y} if x != y else {"x": x}
    s = d["program"]["definitions"]["d"]["sites"]
    s["n"][1] = op
    s["b"] = ["literal", "y" if x != y else "x"]
    d["grant"] = {"W": W + 3, "C": C}
    return json.dumps(d, ensure_ascii=False, separators=(",", ":")).encode()


start, n, groups, phases = time.time(), 0, collections.defaultdict(list), collections.Counter()
for i, (op, x, y) in enumerate((op, x, y) for op in OPS for x in range(TOP) for y in range(TOP)):
    if i % parts != part:
        continue
    full = json.loads(models[0].record(doc(op, x, y, 10**6, 10**4), "ordinary")["lines"][3])
    w, c = full["requested"]
    a, b = bits(x), bits(y)
    Ws = {w, w - 1, 0} | ({1, 2 ** max(0, b - 2) - 1, 2 ** max(0, b - 2), 2 ** max(0, b - 1)} if op == "shl" else set())
    for W in sorted(v for v in Ws if v >= 0):
        for C in sorted({0, max(0, c - 1), c, c + 1, a, a + b}):
            data = doc(op, x, y, W, C)
            outs = [one(m, data, "linked-exact") for m in models]
            n += 1
            line = json.loads(outs[0]["lines"][3])
            cert = any("work_certificate" in f for f in line["fragments"])
            phases[op, line["phase"], "certified" if cert else ""] += 1
            for k in range(1, len(outs)):
                found = difference(outs[0], outs[k])
                if found:
                    groups[k, found[0]].append((len(data), data, found[1][:600]))
print(f"part {part} of {parts}: {n} starts on {len(models)} models in {time.time() - start:.0f} s, {sum(map(len, groups.values()))} different")
for g, items in groups.items():
    print(len(items), g, min(items)[2], min(items)[1].decode()[:900])
if part == 0:
    print(dict(phases))
