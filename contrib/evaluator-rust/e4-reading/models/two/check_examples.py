"""Runs the examples that stand in the pages themselves through e4model and compares every byte that the pages show.

    python3 -I check_examples.py

The expected outputs are read from the page files (E4/EDITION.md 263, 269, 275 and E3/EDITION.md 322, 328, 332, 336); the
prices that a page names in a sentence are listed below with their file and line. Nothing else counts as expected.
"""

import json
import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import e4model as model                                     # noqa: E402

PAGES = os.environ.get("PAGES", os.path.join(os.path.dirname(HERE), "pages"))
done, failed = 0, 0


def check(what, got, expected):
    global done, failed
    done += 1
    if got == expected:
        print(f"ok    {what}")
        return
    failed += 1
    print(f"FAIL  {what}\n      got      {got!r}\n      expected {expected!r}")


def page_line(file, number, begins):
    with open(os.path.join(PAGES, file), encoding="utf-8") as page:
        line = page.read().split("\n")[number - 1]
    if not line.startswith(begins):
        raise SystemExit(f"{file} line {number} is not what this script was written for")
    return line


def compact(value):
    return json.dumps(value, ensure_ascii=False, sort_keys=True, separators=(",", ":")).encode()


# ------------------------------------------------------------------------ E4-i, the first example: 13 divided by 3

start = page_line("E4/EDITION.md", 263, '{"batch":"B"')
answer = model.record(start.encode(), "ordinary")
check("E4-i 266: exit 0", answer["exit"], 0)
check("E4-i 266: the record has 5 lines", len(answer["lines"]), 5)
lines = [json.loads(line) for line in answer["lines"]]
check("E4-i 266: the entry, two reads, the division and the projection",
      [line.get("event", line["kind"]) for line in lines], ["entry", "local", "literal", "divmod", "public-projection"])
check("E4-i 269: the line of the division, every byte", answer["lines"][3],
      page_line("E4/EDITION.md", 269, '{"activation":1').encode())
price = lines[3]["fragments"][0]["e4_price"]
check("E4-i 266: a = 4, b = 2, K = 3, p = 5, R = 8, T = 3+3+40, gamma = 3+12+2+8 = 25",
      [price[x] for x in ("a", "b", "K", "p", "R", "T", "gamma")], [4, 2, 3, 5, 8, 3 + 3 + 40, 25])
check("E4-i 266: w = 4+2+8+46+25 = 85, c = 3+3+1 = 7", lines[3]["requested"], [4 + 2 + 8 + 46 + 25, 3 + 3 + 1])

# ------------------------------------------------------------------- E4-i, the second: 1 shifted left by 9, certified

shift = json.loads(start)
shift["program"]["definitions"]["d"]["sites"]["n"][1] = "shl"
shift["pool"] = {"x": 1, "y": 9}
shift["grant"] = {"W": 6, "C": 1}                           # the entry and two reads leave W = 3
answer = model.record(compact(shift), "ordinary")
lines = [json.loads(line) for line in answer["lines"]]
check("E4-i 272: W = 3 and C = 1 at the shift", lines[3]["balances_before"], [3, 1])
check("E4-i 275: the fragments of the certified stop, every byte", compact(lines[3]["fragments"]),
      page_line("E4/EDITION.md", 275, '[{"e4_price"').encode())


# --------------------------------------------------------------------------------- the prices named in the pages


def start_of(op, x, y, grant=(10 ** 9, 10 ** 9)):
    document = json.loads(start)
    pool = document["pool"] = {"x": x}
    if y != x:
        pool["y"] = y
    sites = document["program"]["definitions"]["d"]["sites"]
    sites["n"][1] = op
    sites["b"][1] = "y" if y != x else "x"
    document["grant"] = {"W": grant[0], "C": grant[1]}
    return compact(document)


def paid(op, x, y):
    """[w, c] and the answer of x op y as a whole run gives them."""
    lines = [json.loads(line) for line in model.record(start_of(op, x, y), "linked-exact")["lines"]]
    return lines[3]["event_debit"], lines[4]["projection"]["result"], [
        line["publication"]["reference"] for line in lines[3]["fragments"] if line["phase"] == "Commit"][0]


for where, op, x, y, debit, result in (
        ("E4-b 103", "mul", 2, 2, [56, 3], 4), ("E4-b 103", "mul", 3, 3, [56, 4], 9),
        ("E4-b 103", "mul", 12, 5, [87, 6], 60), ("E4-b 103", "divmod", 1, 2, [45, 5], "⟨0,1⟩"),
        ("E4-b 103", "and", 13, 6, [34, 3], 4), ("E4-i 266", "divmod", 13, 3, [85, 7], "⟨4,1⟩"),
        ("DIVISION 116", "divmod", 1, 2, [1 + 2 + 5 + 32 + 5, 5], "⟨0,1⟩"),
        ("WORDS 9", "mul", 6, 7, [79, 6], 42), ("WORDS 11", "divmod", 17, 5, [95, 7], "⟨3,2⟩"),
        ("WORDS 13", "divmod", 7, 0, [8, 3], "⟨0,7⟩"), ("WORDS 14", "divmod", 2, 9, [58, 6], "⟨0,2⟩"),
        ("WORDS 16", "shl", 5, 3, [39, 6], 40), ("WORDS 16", "shr", 40, 3, [38, 3], 5),
        ("WORDS 16", "shl", 0, 1000, [25, 1], 0), ("WORDS 18", "xor", 12, 5, [36, 4], 9),
        ("E3 170, MixA", "add", 1, 1, [24, 2], 2), ("E3 170, MixA", "compare", 2, 3, [28, 2], "order.0(⟨⟩)")):
    check(f"{where}: {x} {op} {y} gives {result} for {debit}", list(paid(op, x, y)[:2]), [debit, result])

lines = [json.loads(line) for line in model.record(start_of("divmod", 17, 5), "ordinary")["lines"]]
stage = next(x for x in lines[3]["fragments"] if x["phase"] == "Stage")
check("WORDS 12: the names 1, 2, 3 for quotient, remainder, pair", [*stage["slots"], stage["reference"]],
      [["formed", 1], ["formed", 2], ["formed", 3]])
price = next(x for x in json.loads(model.record(start_of("divmod", 1, 2), "ordinary")["lines"][3])["fragments"])["e4_price"]
check("DIVISION 116: 1 divided by 2 has a = 1, b = 2, p = 4, R = 5, T = 32, gamma = 5",
      [price[x] for x in ("a", "b", "p", "R", "T", "gamma")], [1, 2, 4, 5, 32, 5])

for W, what, member in ((1, "certified", "work_certificate"), (2, "with its price written, and refused", "width_evidence")):
    line = json.loads(model.record(start_of("shl", 1, 4, (W + 3, 0)), "ordinary")["lines"][3])
    check(f"E4-b 156: 1 shl 4 at W = {W} is {what}",
          [line["balances_before"][0], "R" in line["fragments"][0]["e4_price"], "work_certificate" in line["fragments"][-1],
           member in line["fragments"][-1], line["phase"], line["terminal"]["stop"]["axis"]],
          [W, W == 2, W == 1, True, "WorkCheck", "work"])

# ------------------------------------------------------------------------------ the example at the end of E3, for a4-pair
#
# The page gives it for a3b-pair, which this model doesn't run. E4-a says what is another for a4-pair: the name of the
# profile, and in the line of the paid add `digit_ranges` in place of `digit_reads` (E4 55, E4 162: operand 1 and operand 2,
# 0 to 0, `column`) and in its Stage in place of `accesses`. All other bytes stay.


def for_a4(line):
    line = json.loads(line)
    line["start_context"]["descriptors"]["profile"] = "a4-pair"
    ranges = [{"first": 0, "last": 0, "position": position, "reference": "u", "sweep": "column"} for position in (1, 2)]
    for fragment in line.get("fragments", ()):
        if fragment.pop("digit_reads", None):
            fragment["digit_ranges"] = ranges
        for stage in (fragment, fragment.get("publication", {})):
            if stage.pop("accesses", None):
                stage["digit_ranges"] = ranges
    return compact(line)


text = page_line("E3/EDITION.md", 322, '{"admissions"')
try:
    model.record(text.encode(), "ordinary")
    check("E3 322 as it stands asks for a3b-pair, which this model refuses to run", "it ran", "ValueError")
except ValueError:
    check("E3 322 as it stands asks for a3b-pair, which this model refuses to run", "ValueError", "ValueError")
answer = model.record(text.replace("a3b-pair", "a4-pair").encode(), "ordinary")
check("E3 325: the record has ten lines", (answer["exit"], len(answer["lines"])), (0, 10))
for number, line, what in ((5, 328, "a rule selection"), (8, 332, "the paid add"), (9, 336, "the refused tuple")):
    expected = page_line("E3/EDITION.md", line, "{")
    if number != 8:                                         # there only the profile is another: compare the text itself
        check(f"E3 {line}: line {number}, {what}, every byte but the profile", answer["lines"][number - 1],
              expected.replace("a3b-pair", "a4-pair").encode())
    else:
        check(f"E3 {line}: line {number}, {what}, with the ranges of E4-b", answer["lines"][number - 1], for_a4(expected))

print(f"{done} checks, {failed} failed")
sys.exit(1 if failed else 0)
