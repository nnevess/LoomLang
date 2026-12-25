"""What does the other reading of a place give? The third model, with that reading planted, against itself.
    python3 -B other.py [PLACE START.json]…"""
import json, os, sys, types
HERE = os.path.dirname(os.path.abspath(__file__))
SOURCE = open(os.path.join(HERE, "three", "e4model.py"), encoding="utf-8").read()
OTHER = {
    "activation": [('            self.acts += 1\n            return {"activation": self.acts, "bindings": [{"binder": b, "bound_by_commit": ordinal, "reference": r.v.name} for b, r in zip(binders, got)], "definition": g}, None',
                    '            self.acts += 1\n            self.taken = self.acts\n            return {"activation": self.acts, "bindings": [{"binder": b, "bound_by_commit": ordinal, "reference": r.v.name} for b, r in zip(binders, got)], "definition": g}, None'),
                   ('            if stop is not None:\n                line["terminal"]["stop"] = stop\n', '            if stop is not None:\n                line["terminal"]["stop"] = stop\n            if line["event"] == "call" and line["terminal"].get("commit"):\n                line["activation"] = self.taken\n')],
    "redeclared": [("counts[n] = None if n in BUILTINS or names.count(n) > 1 else k", "counts[n] = BUILTINS[n] if n in BUILTINS else None if names.count(n) > 1 else k")],
    "contents": [('("case", v[1], v[2], v[3], content[v[4]])', '("case", v[1], v[3], content[v[4]])')],
    "arity": [('expected=len(v["parameters"]), observed=len(r["patterns"])', 'expected=len(r["patterns"]), observed=len(v["parameters"])')],
}
def model(name, changes=()):
    s = SOURCE
    for old, new in changes:
        assert s.count(old) == 1, (name, s.count(old), old[:80])
        s = s.replace(old, new)
    m = types.ModuleType(name)
    m.__file__ = os.path.join(HERE, "three", "e4model.py")
    exec(compile(s, name, "exec"), m.__dict__)
    return m
def walk(a, b, path=""):
    if isinstance(a, dict) and isinstance(b, dict):
        for k in sorted(set(a) | set(b)):
            if k not in a or k not in b:
                yield f"{path}.{k}", a.get(k, "absent"), b.get(k, "absent")
            else:
                yield from walk(a[k], b[k], f"{path}.{k}")
    elif isinstance(a, list) and isinstance(b, list) and len(a) == len(b):
        for i, (x, y) in enumerate(zip(a, b)):
            yield from walk(x, y, f"{path}[{i}]")
    elif a != b:
        yield path, a, b
def compare(place, data, out=print):
    right, wrong = model("right"), model(place, OTHER[place])
    found = 0
    for observer in ("ordinary", "linked-exact"):
        r, w = right.record(data, observer, 100000), wrong.record(data, observer, 100000)
        found += (r["exit"], r["lines"]) != (w["exit"], w["lines"])
        out(f"{place} {observer}: exit {r['exit']} and {len(r['lines'])} lines, against exit {w['exit']} and {len(w['lines'])} lines; {w.get('why')}")
        for i, (x, y) in enumerate(zip(r["lines"], w["lines"]), 1):
            for p, a, b in walk(json.loads(x), json.loads(y)):
                out(f"   line {i} {p}: {json.dumps(a)} against {json.dumps(b)}")
    return found
if __name__ == "__main__":
    for place, path in zip(sys.argv[1::2], sys.argv[2::2]):
        compare(place, open(path, "rb").read())
