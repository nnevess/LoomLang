"""The three bounds of contract 36, at their edges: 100,000 visits, 100,000 fresh labels, 100,000 grounds."""
import json, os, resource, sys
resource.setrlimit(resource.RLIMIT_AS, (3 << 30, 3 << 30))
HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import compare
compare.SECONDS = 20
from compare import difference, load, one
models = [load(os.path.join(HERE, f), f"m{i}") for i, f in enumerate(os.environ.get("MODELS", "one,two,three").split(","))]
def start(pool, offered, builtin=(), literal=None):
    sites = {"n": ["let", "v", "b"], "v": ["literal", literal], "b": ["local", "d.p"]} if literal else {"n": ["local", "d.p"]}
    return json.dumps({"batch": "B", "start": "s", "context": {"admission": "A", "admission_map": "M", "build": "B", "descriptors": {"canonical": "K0", "hash": "H0", "profile": "a4-pair"}, "export": "b", "program": "P",
        "schedule": "no-external-interruption", "scope": "serial-root"}, "pool": pool, "admissions": {"h": offered}, "offered": ["h"], "builtin_pool": list(builtin), "grant": {"W": 9, "C": 9}, "declarations": [],
        "program": {"entry": "d", "definitions": {"d": {"parameters": ["p"], "root": "n", "sites": sites}}}, "selection": ["d", "n", 1]}, separators=(",", ":")).encode()
CASES = []
for n in (99_998, 99_999, 100_000):
    CASES.append((f"offered tuple with {n} slots: {n + 1} visits", start({"x": 1, "t": ["tuple", ["x"] * n]}, "t")))
for n in (99_997, 99_998, 99_999):
    CASES.append((f"offered number and a literal tuple with {n} slots: {n + 2} visits", start({"x": 1, "t": ["tuple", ["x"] * n]}, "x", literal="t")))
for n in (99_999, 100_000, 100_001):
    CASES.append((f"{n} fresh labels under builtin_pool", start({str(i): i for i in range(n)}, "0", [str(i) for i in range(n)])))
for n in (1, 99_999, 100_000, 100_001):
    CASES.append((f"{n} grounds by one faulty case in a reserved tuple", start({"x": 1, "c": ["case", "nosuch", 2, 0, "x"], "t": ["tuple", ["c"] * n]}, "x", ["t"])))
CASES.append(("99,999 labels twice in builtin_pool", start({str(i): i for i in range(99_999)}, "0", [str(i) for i in range(99_999)] * 2)))
bad, told = 0, []
for name, data in CASES:
    outs = [one(m, data, "ordinary") for m in models]
    same = all(difference(outs[0], o) is None for o in outs[1:])
    bad += not same
    told.append(" ".join(("same     " if same else "DIFFERENT", name, "|", " | ".join(f"exit {o['exit']} {o['kind'] or ''} {len(o['lines'])} lines" for o in outs), "|", str(outs[0]["why"])[:70])))
print(f"walks: {len(CASES)} starts on {len(models)} models, {bad} different")
print("\n".join(told))
