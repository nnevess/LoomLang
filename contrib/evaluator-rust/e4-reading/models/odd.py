"""Every node of a few documents, replaced by every odd value: do the models refuse, report and run alike?
    python3 -B odd.py PART PARTS [SECONDS]      env MODELS: the folders of the models"""
import collections, json, os, resource, sys, time
resource.setrlimit(resource.RLIMIT_AS, (3 << 30, 3 << 30))
HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
from compare import OBSERVERS, difference, load, one
folders = os.environ.get("MODELS", "one,two,three").split(",")
models = [load(os.path.join(HERE, f), f"m{i}") for i, f in enumerate(folders)]
part, parts = int(sys.argv[1]), int(sys.argv[2])
SECONDS = float(sys.argv[3]) if len(sys.argv) > 3 else 50

CONTEXT = {"admission": "A", "admission_map": "M", "build": "B", "descriptors": {"canonical": "K0", "hash": "H0", "profile": "a4-pair"}, "export": "b", "program": "P", "schedule": "no-external-interruption", "scope": "serial-root"}
def start(pool, definitions, declarations=(), selection=("d", "n", 1), schedule=None, builtin=(), grant=None, offered="x"):
    c = json.loads(json.dumps(CONTEXT))
    if schedule:
        c["schedule"] = schedule
    return {"batch": "B", "start": "s", "context": c, "pool": pool, "admissions": {"h": offered}, "offered": ["h"], "builtin_pool": list(builtin), "grant": grant or {"W": 400, "C": 300},
            "declarations": list(declarations) if isinstance(declarations, tuple) else declarations, "program": {"entry": "d", "definitions": definitions}, "selection": list(selection)}
D = lambda root, sites, *p: {"parameters": list(p) or ["p"], "root": root, "sites": sites}
BASES = [
    start({"x": 13, "y": ["natural", 2, "11"], "e": ["tuple", []], "t": ["tuple", ["x", "e"]], "c": ["case", "col", 3, 1, "e"], "o": ["case", "option", 2, 0, "e"]},
          {"d": D("n", {"n": ["let", "v", "m"], "v": ["prim", "divmod", ["a", "b"]], "a": ["local", "d.p"], "b": ["literal", "y"], "m": ["case_of", "g", "col", [[0, "z", "k"], [1, "w", "q"]], "l"], "g": ["literal", "c"],
                        "k": ["local", "d.m.b0"], "q": ["call", "f", ["r"]], "r": ["get", "u", "i"], "u": ["local", "d.n"], "i": ["literal", "x"], "l": ["length", "s"], "s": ["tuple", ["a2"]], "a2": ["local", "d.p"]}),
           "f": {"parameters": ["q"], "rules": [{"patterns": [["con", "option", 1, ["var", "z"]]], "body": "b1"}, {"patterns": [["var", "w"]], "body": "b2"}], "sites": {"b1": ["local", "f.r0.z"], "b2": ["case", "option", 1, "b3"], "b3": ["local", "f.r1.w"]}}},
          (["col", 3], ["two", 2]), ("d", "v", 1), {"selection": ["d", "v", 2], "after": "hold", "cause": "z"}, ["o", "e", "o"]),
    start({"x": 6, "y": 2}, {"d": D("n", {"n": ["prim", "shl", ["a", "b"]], "a": ["local", "d.p"], "b": ["literal", "y"]})}, {"col": 2, "": 0}, ("d", "entry", 1), None, [], {"W": 40, "C": 30}),
]
ODD = [None, 0, 1, 2, 3, 99, 10**30, "", "a.b", "entry", "d", "f", "n", "x", "h", "p", "option", "a4-pair", "no-external-interruption", "\u00e9\U0001f600", [], {}, [[]], ["x"], ["h", "h"], ["d", "n", 1], ["d", "n", 0], {"x": 1}, ["natural", 1, "0"], ["natural", 2, "01"], ["natural", 2, "10"],
       ["tuple", ["x", "x"]], ["case", "truth", 2, 5, "x"], ["local", "d.p"], ["literal", "x"], ["prim", "mul", ["a", "a"]], [["col", 3], ["col", 3]], [["option", 2]]]
def nodes(j, path=()):
    yield path
    if isinstance(j, dict):
        for k in j:
            yield from nodes(j[k], path + (k,))
    elif isinstance(j, list):
        for i, x in enumerate(j):
            yield from nodes(x, path + (i,))
def at(j, path):
    for k in path:
        j = j[k]
    return j
def changes(base):
    text = json.dumps(base)
    for path in nodes(base):
        if not path:
            for v in ODD:
                yield "top", v
            continue
        for v in ODD:
            j = json.loads(text)
            at(j, path[:-1])[path[-1]] = v
            yield f"{path} := {v!r}", j
        j = json.loads(text)
        up = at(j, path[:-1])
        gone = up.pop(path[-1])
        yield f"{path} gone", j
        if isinstance(up, dict):
            for name in ("", "a.b", "entry", "p", "x", "zz"):
                j = json.loads(text)
                up = at(j, path[:-1])
                up[name] = up.pop(path[-1])
                yield f"{path} renamed {name!r}", j
                j = json.loads(text)
                up = at(j, path[:-1])
                if name not in up:
                    up[name] = json.loads(json.dumps(up[path[-1]]))
                    yield f"{path} doubled as {name!r}", j
        else:
            j = json.loads(text)
            up = at(j, path[:-1])
            up.insert(path[-1], json.loads(json.dumps(up[path[-1]])))
            yield f"{path} twice", j
begin, count, left, kinds, groups = time.time(), 0, 0, collections.Counter(), collections.defaultdict(list)
for k, (name, j) in enumerate((f"base {i}: {n}", j) for i, b in enumerate(BASES) for n, j in [("as it is", b), *changes(b)]):
    if k % parts != part:
        continue
    if time.time() - begin > SECONDS:
        left += 1
        continue
    data = json.dumps(j, ensure_ascii=False, separators=(",", ":")).encode()
    for observer in OBSERVERS:
        outs = [one(m, data, observer) for m in models]
        count += 1
        cause = json.loads(outs[0]["lines"][0])["report"]["cause"] if outs[0]["exit"] == 0 and len(outs[0]["lines"]) == 1 else ""
        kinds[f"exit {outs[0]['exit']} {outs[0].get('kind') or ''} {cause}"] += 1
        for i in range(1, len(outs)):
            found = difference(outs[0], outs[i])
            if found:
                groups[i, found[0]].append((len(data), name, observer, found[1][:500], data))
print(f"part {part} of {parts}: {count} comparisons of {len(models)} models in {time.time() - begin:.0f} s, {sum(map(len, groups.values()))} different, {left} documents not reached")
print(dict(kinds))
for g, items in groups.items():
    print(len(items), g, min(items)[1:4])
