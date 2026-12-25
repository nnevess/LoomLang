#!/usr/bin/env python3
"""Runs the examples that stand in the pages themselves and compares every byte that the pages show.
The expected values below are copied from the pages; the lines of JSON are read from the pages."""

import json
import os
import re
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import e4model as M                                                     # noqa: E402

PAGES = os.environ.get("PAGES", os.path.join(os.path.dirname(HERE), "pages"))
passed, failed = 0, []


def check(name, got, want):
    global passed
    if got == want:
        passed += 1
        print("ok     " + name)
    else:
        failed.append(name)
        print("FAILED " + name)
        print("       got  " + str(got)[:3000])
        print("       want " + str(want)[:3000])


def blocks(page):
    text = open(os.path.join(PAGES, page), encoding="utf-8").read()
    return re.findall(r"~~~json\n(.*?)\n~~~", text, re.S)


def start(pool, sites, root, W=100000, C=100000, declarations=(), offered=None, definitions=None, schedule=None,
          selection=None, builtin=()):
    first = offered or next(iter(pool))
    program = {"d": {"parameters": ["p"], "root": root, "sites": sites}}
    program.update(definitions or {})
    return {"batch": "B", "start": "s",
            "context": {"admission": "A", "admission_map": "M", "build": "B",
                        "descriptors": {"canonical": "K0", "hash": "H0", "profile": "a4-pair"}, "export": "b",
                        "program": "P", "schedule": schedule or "no-external-interruption", "scope": "serial-root"},
            "pool": pool, "admissions": {"h": first}, "offered": ["h"], "builtin_pool": list(builtin),
            "grant": {"W": W, "C": C}, "declarations": list(declarations),
            "program": {"entry": "d", "definitions": program}, "selection": selection or ["d", root, 1]}


def run(document, observer="ordinary"):
    got = M.record(json.dumps(document, ensure_ascii=False).encode(), observer)
    return got, [json.loads(line) for line in got["lines"]]


def one_operation(op, x, y, W=100000, C=100000):
    """The line of `x op y` and the projection. Before it stand the entry and two reads: 3 work."""
    pool = {"x": x} if x == y else {"x": x, "y": y}
    document = start(pool, {"n": ["prim", op, ["a", "b"]], "a": ["local", "d.p"],
                            "b": ["literal", "x" if x == y else "y"]}, "n", W + 3, C)
    got, lines = run(document)
    assert got["exit"] == 0 and lines[3]["balances_before"] == [W, C]
    return lines[3], lines[-1]["projection"]


# --- E4-i: the division, byte for byte, and the fragments of the certified shift

e4 = blocks("E4/EDITION.md")
got = M.record(e4[0].encode(), "ordinary")
check("E4-i: the division gives exit 0 and 5 lines", (got["exit"], len(got["lines"])), (0, 5))
check("E4-i: the line of the division, every byte", got["lines"][3].decode(), e4[1])
kinds = [json.loads(line) for line in got["lines"]]
check("E4-i: the entry, two reads, the division and the projection",
      [k.get("event", k["kind"]) for k in kinds], ["entry", "local", "literal", "divmod", "public-projection"])

shift = json.loads(e4[0])                                               # "the same program shifts 1 left by 9 with
shift["program"]["definitions"]["d"]["sites"]["n"][1] = "shl"           #  W = 3 and C = 1 at the shift"
shift["pool"] = {"x": 1, "y": 9}
shift["grant"] = {"W": 6, "C": 1}
got, lines = run(shift)
check("E4-i: the fragments of the certified shift, every byte", M.dump(lines[3]["fragments"]).decode(), e4[2])

# --- the prices that the pages name

PRICES = [                                                              # page, op, x, y, result, [w, c]
    ("E4 103", "mul", 2, 2, 4, [56, 3]), ("E4 103", "mul", 3, 3, 9, [56, 4]), ("E4 103", "mul", 12, 5, 60, [87, 6]),
    ("E4 103", "divmod", 1, 2, "\u27e80,1\u27e9", [45, 5]), ("E4 103", "and", 13, 6, 4, [34, 3]),
    ("E4 266", "divmod", 13, 3, "\u27e84,1\u27e9", [85, 7]),
    ("WORDS 9", "mul", 6, 7, 42, [79, 6]), ("WORDS 11", "divmod", 17, 5, "\u27e83,2\u27e9", [95, 7]),
    ("WORDS 13", "divmod", 7, 0, "\u27e80,7\u27e9", [8, 3]), ("WORDS 14", "divmod", 2, 9, "\u27e80,2\u27e9", [58, 6]),
    ("WORDS 16", "shl", 5, 3, 40, [39, 6]), ("WORDS 16", "shr", 40, 3, 5, [38, 3]),
    ("WORDS 16", "shl", 0, 1000, 0, [25, 1]), ("WORDS 18", "xor", 12, 5, 9, [36, 4]),
    ("E3 170", "add", 1, 1, 2, [24, 2]), ("E3 170", "compare", 2, 3, "order.0(\u27e8\u27e9)", [28, 2]),
]
for page, op, x, y, result, pair in PRICES:
    line, projection = one_operation(op, x, y)
    check("%s: %d %s %d" % (page, x, op, y), (line["requested"], line["event_debit"], projection["result"]),
          (pair, pair, result))

line, projection = one_operation("divmod", 17, 5)
check("WORDS 12: quotient, remainder, pair take the numbers 1, 2, 3",
      ([n["reference"] for n in line["fragments"][5]["natural_stages"]], line["fragments"][5]["reference"]),
      ([["formed", 1], ["formed", 2]], ["formed", 3]))

line, projection = one_operation("divmod", 1, 2)                        # DIVISION 116
price = line["fragments"][0]["e4_price"]
check("DIVISION 116: 1 / 2 has a=1, b=2, p=4, R=5, T=32, gamma=5",
      [price[k] for k in ("a", "b", "p", "R", "T", "gamma")], [1, 2, 4, 5, 32, 5])

# E4 156: "1 shifted left by 4 is certified at W = 1. At W = 2 its price is written, and it is refused all the same."
line, projection = one_operation("shl", 1, 4, W=1)
check("E4 156: 1 << 4 at W = 1 is certified", ("work_certificate" in line["fragments"][1], line["requested"]),
      (True, [None, None]))
line, projection = one_operation("shl", 1, 4, W=2)
check("E4 156: at W = 2 the price is written, and it is refused", ("work_certificate" in line["fragments"][1],
      line["requested"][0] is not None, line["phase"]), (False, True, "WorkCheck"))

# E4 146: "Each number of S occurs as c for some operands of these widths, with one exception: 7 for
# divmod.funded at a = 3, b = 2." Checked for all widths up to 5; no c may lie outside S.
missing, outside = [], []
for name, value in (("add.natural", lambda x, y: x + y), ("sub.natural", lambda x, y: max(0, x - y)),
                    ("mul.natural", lambda x, y: x * y), ("divmod.funded", None),
                    ("shl.natural", lambda x, y: x << y), ("shr.natural", lambda x, y: x >> y),
                    ("and.natural", lambda x, y: x & y), ("or.natural", lambda x, y: x | y),
                    ("xor.natural", lambda x, y: x ^ y)):
    for a in range(1, 6):
        for b in range(1, 6):
            occurs = set()
            for x in ([0, 1] if a == 1 else range(1 << a - 1, 1 << a)):
                for y in ([0, 1] if b == 1 else range(1 << b - 1, 1 << b)):
                    if name == "divmod.funded":
                        if y and a >= b:
                            occurs.add(3 + M.bits(x // y) + M.bits(x % y))
                    elif not (name == "shl.natural" and x == 0):
                        occurs.add(M.bits(value(x, y)))
            if not occurs:
                continue
            S = M.possible(name, a, b)
            S = set(S[1]) if S[0] == "set" else set(range(S[1], S[2] + 1))
            missing += [(name, a, b, s) for s in sorted(S - occurs)]
            outside += [(name, a, b, s) for s in sorted(occurs - S)]
check("E4 146: S holds each c that occurs, and nothing else but 7 for a division with a = 3, b = 2",
      (missing, outside), ([("divmod.funded", 3, 2, 7)], []))

# --- the texts of values: MEMBERS 1225 and E3 130

T = {"x": 7, "e": ["tuple", []], "o": ["case", "order", 3, 2, "e"], "n": ["case", "option", 2, 0, "e"], "one": 1,
     "two": 2, "t": ["tuple", ["x", "o"]], "u": ["case", "a", 2, 1, "t"], "v": ["tuple", ["two", "one"]],
     "w": ["tuple", ["one", "n"]]}
for page, label, text in (("MEMBERS 1225", "v", "\u27e82,1\u27e9"), ("MEMBERS 1225", "e", "\u27e8\u27e9"),
                          ("MEMBERS 1225", "n", "option.0(\u27e8\u27e9)"),
                          ("MEMBERS 1225", "u", "a.1(\u27e87,order.2(\u27e8\u27e9)\u27e9)"),
                          ("E3 130", "w", "\u27e81,option.0(\u27e8\u27e9)\u27e9")):
    got, lines = run(start(T, {"n": ["literal", label]}, "n", declarations=[["a", 2]]))
    check("%s: the text of %s" % (page, label), lines[-1]["projection"]["result"], text)

# --- E4 64: `["natural",3,"011"]` is 6, and the number 0 is `["natural",1,"0"]` or 0 and nothing else

for spelling, want in ((["natural", 3, "011"], 6), (["natural", 1, "0"], 0), (0, 0), (["natural", 2, "00"], "refused"),
                       (["natural", 0, ""], "refused"), (["natural", 3, "110"], "refused")):
    got, lines = run(start({"x": spelling}, {"n": ["local", "d.p"]}, "n"))
    check("E4 64: %s is %s" % (json.dumps(spelling), want), lines[-1]["projection"]["result"] if lines else "refused", want)

# --- E3 19: "`f.r0.b0` can be rule zero's variable b0 and also the first arm at r0. Keep the two apart, also when that
# --- arm stands in the body of rule zero." and INPUT 14: "as long as no local reads the name where both are in scope"

body = {"b": ["tuple", ["r0", "w"]], "r0": ["case_of", "s", "option", [[0, "z"]], "k"], "s": ["local", "f.r0.b0"],
        "z": ["literal", "x"], "k": ["literal", "x"], "w": ["local", "f.r0.b0"]}
f = {"f": {"parameters": ["q"], "rules": [{"patterns": [["var", "b0"]], "body": "b"}], "sites": body}}
call = {"n": ["call", "f", ["a"]], "a": ["local", "d.p"]}
pool = {"x": 5, "e": ["tuple", []], "o": ["case", "option", 2, 0, "e"]}
got, lines = run(start(pool, call, "n", offered="o", definitions=f))
check("E3 19: f.r0.b0 is rule zero's variable outside the arm", lines[-1]["projection"]["result"],
      "\u27e85,option.0(\u27e8\u27e9)\u27e9")
body["z"] = ["local", "f.r0.b0"]
got, lines = run(start(pool, call, "n", offered="o", definitions=f))
check("INPUT 14: no local reads the name where both are in scope", (got["exit"], got.get("kind")), (2, "document"))

# --- E3 53: "Empty tuple costs (1,1)."

got, lines = run(start({"x": 7}, {"n": ["tuple", []]}, "n"))
check("E3 53: an empty tuple costs [1,1]", lines[1]["event_debit"], [1, 1])

# --- E3 118: "so option/2 declared twice gives three"

got, lines = run(start({"x": 7}, {"n": ["local", "d.p"]}, "n", declarations=[["option", 2], ["option", 2]]))
check("E3 118: option/2 declared twice gives three grounds", (got["exit"], got["why"]), (2, "3 independent grounds"))

# --- INPUT 68: "one offered ground and 100,000 reserved grounds give a count of 100,001. Moving the offered ground to
# --- the reserved list gives the walk error instead."

pool = {"x": 7, "e": ["tuple", []], "bad": ["case", "z", 1, 0, "e"]}
got, lines = run(start(pool, {"n": ["local", "d.p"]}, "n", offered="bad", builtin=["bad"] * 100000))
check("INPUT 68: one offered ground and 100,000 reserved ones", (got["exit"], got.get("why")),
      (2, "100001 independent grounds"))
got, lines = run(start(pool, {"n": ["local", "d.p"]}, "n", offered="x", builtin=["bad"] * 100001))
check("INPUT 68: 100,001 reserved ones are the error of the walk", (got["exit"], got.get("kind")), (2, "document"))

# --- The contract, entries 126 and 128 (K7b-5 and K7b-7), as far as they say what happens

two = {"n": ["let", "a", "c"], "a": ["case", "a", 0, "q"], "q": ["local", "d.p"], "c": ["call", "f", ["i", "j"]],
       "i": ["local", "d.n"], "j": ["local", "d.n"]}
f = {"f": {"parameters": ["s", "t"], "sites": {"r": ["local", "f.r0.x"]},
           "rules": [{"patterns": [["con", "b", 0, [["var", "x"]]], ["var", "y"]], "body": "r"}]}}
got, lines = run(start({"p": 7}, two, "n", 10, 2, [["a", 1], ["b", 1]], definitions=f))
check("contract 126: with (10,2) the call is paid and no head fits: f(a.0(7), a.0(7))",
      (lines[-1]["projection"], lines[-3]["settled"], lines[-3]["event"]),
      ({"failure": {"held": [], "payload": {"arguments": ["a.0(7)", "a.0(7)"], "definition": "f"}},
        "later_readable_state": {}, "public_actions": []}, [0, 0], "call"))
f = {"f": {"parameters": ["s", "t"], "sites": {"r": ["tuple", ["u", "v"]], "u": ["local", "f.r0.y"],
                                               "v": ["local", "f.r0.x"]},
           "rules": [{"patterns": [["var", "x"], ["var", "y"]], "body": "r"}]}}
got, lines = run(start({"p": 7}, two, "n", 10, 2, [["a", 1]], definitions=f))
check("contract 128: with (10,2) the run is cut at the body's first read",
      (lines[-2]["site"], lines[-2]["terminal"]["stop"]["axis"], lines[-1]["projection"]["stop"]),
      ("f.u", "work", {"axis": "work"}))

# --- E3-h, the example at the end of E3, with the changes that E4 makes for a4-pair: the name of the
# --- profile, and digit_ranges in place of digit_reads and of the accesses in the Stage of add [E4 55]

e3 = blocks("E3/EDITION.md")
document = json.loads(e3[0])
document["context"]["descriptors"]["profile"] = "a4-pair"
got, lines = run(document)
check("E3 325: the record has ten lines", (got["exit"], len(got["lines"])), (0, 10))
for number, text in ((5, e3[1]), (8, e3[2]), (9, e3[3])):
    want = json.loads(text)
    want["start_context"]["descriptors"]["profile"] = "a4-pair"
    if number == 8:
        ranges = [{"first": 0, "last": 0, "position": i, "reference": "u", "sweep": "column"} for i in (1, 2)]
        size, stage, commit = want["fragments"][3], want["fragments"][5], want["fragments"][6]
        del size["digit_reads"], stage["accesses"], commit["publication"]["accesses"]
        size["digit_ranges"] = stage["digit_ranges"] = commit["publication"]["digit_ranges"] = ranges
    check("E3-h: line %d, every byte but those that E4 changes" % number, got["lines"][number - 1].decode(),
          M.dump(want).decode())

print("%d passed, %d failed" % (passed, len(failed)))
sys.exit(1 if failed else 0)
