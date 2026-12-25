"""The three models on the test set of E4, and which other readings the set sees.

    TESTS=<folder compiler/m2/editions/E4/tests> python3 -B on_tests.py         the three models as they stand
    TESTS=<the same folder> python3 -B on_tests.py seen                         and with other readings planted, one by one

One run is one start for one observer. Its exit, its length and its SHA-256 are held against expected.tsv. The planted
readings are the switches of one/ and two/ (CHOICES), those of other.py and power.py, and two for S5 and S7."""
import ast, collections, hashlib, json, os, resource, signal, sys, types
from concurrent.futures import ProcessPoolExecutor

HERE = os.path.dirname(os.path.abspath(__file__))
TESTS = os.environ.get("TESTS", os.path.join(HERE, "..", "..", "..", "..", "compiler", "m2", "editions", "E4", "tests"))
SECONDS, LINES = 60, 100_000        # for one run; what meets a bound is no match
CHOICES = {
    "one": {"built-in-redeclared": ["built-in-count"], "pool-equal-contents": ["count-ignored"], "walk-bounds": ["none"]},
    "two": {"arity-expected": ["patterns"], "redeclared-built-in": ["built-in"], "equal-cases": ["no-count"], "walk-bounds": [False],
            "one-visit": ["compound"], "dangling-admission": ["offered"]}}
OFFERED = 'need(isinstance(j["offered"], list) and len(j["offered"]) == 1 and text(j["offered"][0]), "offered")\n'
PLACE = 'frame["child"], frame["position"] = x, i\n'
TWO_MORE = [("S5: a name that isn't mapped is a document error", OFFERED, OFFERED + '    need(j["offered"][0] in adm, "not mapped")\n'),
            ("S7: position counts from 0 in pending_construction", PLACE, 'frame["child"], frame["position"] = x, i - (kind == "construction")\n')]

def table(file, name):
    """a table of another script, read without running it"""
    for n in ast.parse(open(os.path.join(HERE, file), encoding="utf-8").read()).body:
        if isinstance(n, ast.Assign) and getattr(n.targets[0], "id", None) == name:
            return ast.literal_eval(n.value)

def make(who, changes, choices):
    path = os.path.join(HERE, who, "e4model.py"); s = open(path, encoding="utf-8").read()
    for old, new in changes:
        assert old in s, old
        s = s.replace(old, new, 1)
    m = types.ModuleType("e4model_" + who); m.__file__ = path; sys.modules[m.__name__] = m
    exec(compile(s, path, "exec"), m.__dict__)
    for k, v in choices.items():
        assert k in m.CHOICES, k
        m.CHOICES[k] = v
    return m

def late(*_):
    raise TimeoutError("time")

def run(job):
    title, who, changes, choices = job
    resource.setrlimit(resource.RLIMIT_AS, (3 << 30, 3 << 30)); sys.setrecursionlimit(100_000); signal.signal(signal.SIGALRM, late)
    m = make(who, changes, choices); kinds, bad = collections.Counter(), collections.OrderedDict()
    docs = {json.loads(l)["start"]: l + b"\n" for l in open(os.path.join(TESTS, "starts.jsonl"), "rb").read().split(b"\n")[:-1]}
    for l in open(os.path.join(TESTS, "expected.tsv"), encoding="utf-8").read().split("\n")[1:-1]:
        name, observer, code, size, digest = l.split("\t")
        if json.loads(docs[name])["context"]["descriptors"]["profile"] != "a4-pair":
            kinds["another profile"] += 1; continue
        signal.alarm(SECONDS)
        try: r = m.record(docs[name], observer, LINES)
        except Exception as e: r = {"exit": type(e).__name__, "lines": []}
        signal.alarm(0); out = b"".join(x + b"\n" for x in r["lines"])
        same = (str(r["exit"]), str(len(out)), hashlib.sha256(out).hexdigest()) == (code, size, digest)
        kinds[f"match, exit {code}" if same else "NO MATCH"] += 1
        if not same: bad.setdefault(name, []).append(f"{observer}: exit {r['exit']}, {len(out)} bytes, against {code}, {size}")
    return title, len(docs), dict(kinds), bad

if __name__ == "__main__":
    jobs, seen = [(f"{w}/ as it stands", w, [], {}) for w in ("one", "two", "three")], sys.argv[1:] == ["seen"]
    if seen:
        jobs += [(f"{w}/ with {k} = {v}", w, [], {k: v}) for w, c in CHOICES.items() for k, vs in c.items() for v in vs]
        jobs += [(f"other.py {k}", "three", c, {}) for k, c in table("other.py", "OTHER").items()]
        jobs += [(t, "three", [(old, new)], {}) for t, old, new in TWO_MORE]
        jobs += [(f"power.py {i}: {t}", "three", [(old, new)], {}) for i, (t, old, new, _) in enumerate(table("power.py", "M"))]
    wrong = 0
    with ProcessPoolExecutor(3) as pool:
        for i, (title, docs, kinds, bad) in enumerate(pool.map(run, jobs)):
            if i < 3:
                wrong += len(bad); print(f"{title}: {docs} starts, {json.dumps(kinds)}", *[f"\n   {n} {'; '.join(b)}" for n, b in bad.items()])
            else:
                print(f"seen by {len(bad):3} starts" if bad else "NOT SEEN          ", "|", title, "|", ", ".join(list(bad)[:3]))
    sys.exit(1 if wrong else 0)
