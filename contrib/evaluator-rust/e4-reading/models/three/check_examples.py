"""The expected outputs that stand in the pages themselves, on the third model."""
import copy, json, os, resource, sys
resource.setrlimit(resource.RLIMIT_AS, (3 << 30, 3 << 30))
HERE = os.path.dirname(os.path.abspath(__file__))
PAGES = os.environ.get("PAGES", os.path.join(HERE, "..", "pages"))
sys.path.insert(0, HERE)
import e4model as m

e4 = open(os.path.join(PAGES, "E4/EDITION.md"), encoding="utf-8").read().split("\n")
e3 = open(os.path.join(PAGES, "E3/EDITION.md"), encoding="utf-8").read().split("\n")
doc = json.loads(e4[262])
bad = 0


def say(what, ok):
    global bad
    bad += not ok
    print("ok  " if ok else "FAIL", what)


def run(d, observer="ordinary"):
    r = m.record(json.dumps(d, ensure_ascii=False).encode(), observer)
    return r, [json.loads(x) for x in r["lines"]]


r, lines = run(doc)
say("13 divmod 3, the line of the division", r["lines"][3].decode() == e4[268])
d = copy.deepcopy(doc)
d["pool"] = {"x": 1, "y": 9}
d["program"]["definitions"]["d"]["sites"]["n"][1] = "shl"
d["grant"] = {"W": 6, "C": 1}
r, lines = run(d)
say("1 shl 9 at W = 3, the fragments", json.dumps(lines[3]["fragments"], ensure_ascii=False, sort_keys=True, separators=(",", ":")) == e4[274])
for op, x, y, want in [("mul", 2, 2, [56, 3]), ("mul", 3, 3, [56, 4]), ("mul", 12, 5, [87, 6]), ("divmod", 1, 2, [45, 5]), ("and", 13, 6, [34, 3]), ("mul", 6, 7, [79, 6]), ("divmod", 17, 5, [95, 7]),
                       ("divmod", 7, 0, [8, 3]), ("divmod", 2, 9, [58, 6]), ("shl", 5, 3, [39, 6]), ("shr", 40, 3, [38, 3]), ("shl", 0, 1000, [25, 1]), ("xor", 12, 5, [36, 4])]:
    d = copy.deepcopy(doc)
    d["pool"] = {"x": x, "y": y} if x != y else {"x": x}
    if x == y:                                  # two labels may not hold equal contents
        d["program"]["definitions"]["d"]["sites"]["b"] = ["literal", "x"]
    d["program"]["definitions"]["d"]["sites"]["n"][1] = op
    d["grant"] = {"W": 10**4, "C": 100}
    r, lines = run(d)
    say(f"{x} {op} {y} costs {want}", lines[3]["requested"] == want)
for W, certified in ((1, True), (2, False)):
    d = copy.deepcopy(doc)
    d["pool"] = {"x": 1, "y": 4}
    d["program"]["definitions"]["d"]["sites"]["n"][1] = "shl"
    d["grant"] = {"W": W + 3, "C": 9}
    r, lines = run(d)
    say(f"1 shl 4 at W = {W}: certified {certified}", ("work_certificate" in lines[3]["fragments"][1]) == certified and lines[3]["phase"] == "WorkCheck")
# the example of E3, whose lines differ here only in the profile, in the ranges and in the accesses that E4 drops
d = json.loads(e3[321])
d["context"]["descriptors"]["profile"] = "a4-pair"
r, lines = run(d)
say("E3-h: ten lines", len(lines) == 10)
for at, n in ((4, 327), (7, 331), (8, 335)):
    want = json.loads(e3[n].replace("a3b-pair", "a4-pair"))
    if at == 7:
        rng = [{"first": 0, "last": 0, "position": i, "reference": "u", "sweep": "column"} for i in (1, 2)]
        for f in want["fragments"]:
            if f["phase"] == "SizePass":
                del f["digit_reads"]
                f["digit_ranges"] = rng
            for s in (f, f.get("publication", {})):
                if "accesses" in s:
                    del s["accesses"]
                    s["digit_ranges"] = rng
    say(f"E3-h: line {at + 1}", lines[at] == want)
print("failures:", bad)
