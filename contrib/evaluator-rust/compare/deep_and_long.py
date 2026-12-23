"""Test 4: deep values, long loops, large numbers, and the speed of a long loop.

    LOOM_REFERENCE=PATH python3 -B deep_and_long.py

The wanted answer and prices of every case are worked out here from EDITION.md E3-b, apart from
both evaluators. Each family runs small on both evaluators and large on this one alone. This
evaluator gets a process stack of only 256 KiB, so any recursion over a value would crash it.
"""

import json
import subprocess
import sys
import time
from multiprocessing import Pool

from evaluators import REFERENCE, RUST, canonical, key, reference, rust
from small_cases import plain, refused, ruled, start

# The prices, as [work, construction].


def width(x):
    return max(1, x.bit_length())


def p(a, b):
    return width(2 * (a + b + 2))


def add(a, b, total):
    m = max(a, b)
    return a + b + (m + 1) + 4 * p(a, b) + 2 * (m + 1), total


def sub(a, b, difference):
    return a + b + a + 4 * p(a, b) + 2 * (max(a, b) + 1), difference


def compare(a, b):
    return a + b + 3 + 4 * p(a, b) + 1 + (2 * a if a == b else 0), 2


def tuple_of(*contributions):
    return sum(contributions) + len(contributions) + 1, len(contributions) + 1


CASE = (1 + 2, 2)  # around a tuple or a case
READ = CALL = ENTRY = (1, 0)


def get(index):
    return 2 + width(index), 0


def total(*prices):
    return [sum(price[0] for price in prices), sum(price[1] for price in prices)]


def countdown(n, step):
    """The sum of step(k) for k from 1 to n, where step(k) depends on the widths of k and k - 1."""
    bill = [0, 0]
    for w in range(1, width(n) + 1):
        low, high = 2 ** (w - 1), min(2**w - 1, n)
        for k, count in ((low, 1), (high, high - low)):
            work, construction = step(k)
            bill = [bill[0] + count * work, bill[1] + count * construction]
    return bill


# The families. Each gives a document for a size, and the wanted end, prices and number of events.

FAR = 10**30
ZERO_TEST = dict(t=["prim", "compare", ["t1", "t2"]], t1=["local", "f.n"], t2=["literal", "zero"])
LESS = dict(m=["prim", "sub", ["m1", "m2"]], m1=["local", "f.n"], m2=["literal", "one"])


def test_and_less(k):
    """The events that every round of a loop on k has: the test for zero, and k - 1."""
    return total(READ, READ, compare(width(k), 1), READ, READ, sub(width(k), 1, width(k - 1)))


def document(definitions, n, **pool):
    pool = {"v": n, "zero": 0, "one": 1} | pool
    return start(definitions, pool, grant=(FAR, FAR), declarations=[["a", 1]])


def returned(result):
    return {"end": "returned", "result": result}


def loop(n):
    """f(n) = n if n is 0, else f(n - 1)"""
    definitions = {
        "d": plain(["p"], "c", c=["call", "f", ["a"]], a=["local", "d.p"]),
        "f": plain(["n"], "c", c=["case_of", "t", "order", [[1, "end"]], "again"], **ZERO_TEST,
                   end=["local", "f.n"], again=["call", "f", ["m"]], **LESS),
    }
    rounds = countdown(n, lambda k: total(test_and_less(k), CALL))
    paid = total(ENTRY, READ, CALL, rounds, READ, READ, compare(1, 1), READ)
    return document(definitions, n), returned(0), paid, 7 * n + 7


def loop_by_rules(n):
    """Two definitions that call each other. The rules look at the outcome of the comparison."""
    definitions = {
        "d": plain(["p"], "c", c=["call", "f", ["t", "a"]], t=["prim", "compare", ["b", "z"]],
                   z=["literal", "zero"], a=["local", "d.p"], b=["local", "d.p"]),
        "f": ruled(["c", "n"], [([["con", "order", 1, []], ["var", "n"]], "end"),
                                ([["var", "c"], ["var", "n"]], "again")],
                   end=["local", "f.r0.n"], again=["call", "g", ["x"]], x=["local", "f.r1.n"]),
        "g": plain(["n"], "l", l=["let", "m", "c"], m=["prim", "sub", ["n1", "one"]], n1=["local", "g.n"],
                   one=["literal", "one"], c=["call", "f", ["t", "m2"]], t=["prim", "compare", ["m1", "z"]],
                   m1=["local", "g.l"], z=["literal", "zero"], m2=["local", "g.l"]),
    }
    rounds = countdown(n, lambda k: total(
        READ, CALL, READ, READ, sub(width(k), 1, width(k - 1)),
        READ, READ, compare(width(k - 1), 1), READ, CALL))
    paid = total(ENTRY, READ, READ, compare(width(n), 1), READ, CALL, rounds, READ)
    return document(definitions, n), returned(0), paid, 10 * n + 7


def nested_calls(n):
    """f(n) = 0 if n is 0, else n + f(n - 1). All n sums wait for the innermost call."""
    definitions = {
        "d": plain(["p"], "c", c=["call", "f", ["a"]], a=["local", "d.p"]),
        "f": plain(["n"], "c", c=["case_of", "t", "order", [[1, "end"]], "s"], **ZERO_TEST,
                   end=["literal", "zero"], s=["prim", "add", ["s1", "s2"]], s1=["local", "f.n"],
                   s2=["call", "f", ["m"]], **LESS),
    }
    bill, result = [0, 0], 0
    for k in range(1, n + 1):
        w, before = width(k), width(result)
        result += k
        work, construction = add(w, before, width(result))
        bill[0] += work
        bill[1] += construction
    rounds = countdown(n, lambda k: total(test_and_less(k), READ, CALL))
    paid = total(ENTRY, READ, CALL, rounds, bill, READ, READ, compare(1, 1), READ)
    return document(definitions, n), returned(result), paid, 9 * n + 7


BUILD = plain(
    ["n", "x"], "c", c=["case_of", "t", "order", [[1, "end"]], "again"], **ZERO_TEST, end=["local", "f.x"],
    again=["call", "f", ["m", "k"]], **LESS, k=["case", "a", 0, "w"], w=["tuple", ["w1", "w2"]],
    w1=["local", "f.n"], w2=["local", "f.x"],
)


def build_bill(n):
    rounds = countdown(n, lambda k: total(test_and_less(k), READ, READ, tuple_of(width(k), 1), CASE, CALL))
    return total(rounds, READ, READ, compare(1, 1), READ)


def deep_text(n):
    return "".join([f"a.0(⟨{k}," for k in range(1, n + 1)]) + "0" + "⟩)" * n


def deep_result(n):
    """A loop wraps its value n times in a case around a pair, and the whole value is printed."""
    definitions = {
        "d": plain(["p"], "c", c=["call", "f", ["a", "z"]], a=["local", "d.p"], z=["literal", "zero"]),
        "f": BUILD,
    }
    paid = total(ENTRY, READ, READ, CALL, build_bill(n))
    return document(definitions, n), returned(deep_text(n)), paid, 11 * n + 8


def deep_failure(n):
    """The same value goes to a definition that has no rule for it, so the run fails with it."""
    definitions = {
        "d": plain(["p"], "s", s=["call", "g", ["c", "z2"]], z2=["literal", "zero"],
                   c=["call", "f", ["a", "z"]], a=["local", "d.p"], z=["literal", "zero"]),
        "f": BUILD,
        "g": ruled(["x", "y"], [([["con", "a", 0, []], ["var", "y"]], "end")], end=["local", "g.r0.y"]),
    }
    payload = {"definition": "g", "arguments": [deep_text(n), 0]}
    paid = total(ENTRY, READ, READ, CALL, build_bill(n), READ, CALL)
    return document(definitions, n), {"end": "failed", "failure": {"held": [], "payload": payload}}, paid, 11 * n + 10


def deep_taken_apart(n):
    """The same value, taken apart again by rules that add up what is in it."""
    definitions = {
        "d": plain(["p"], "s", s=["call", "g", ["c", "z2"]], z2=["literal", "zero"],
                   c=["call", "f", ["a", "z"]], a=["local", "d.p"], z=["literal", "zero"]),
        "f": BUILD,
        "g": ruled(["l", "s"], [([["con", "a", 0, [["var", "x"]]], ["var", "s"]], "again"),
                                ([["var", "x"], ["var", "s"]], "end")],
                   end=["local", "g.r1.s"], again=["call", "g", ["rest", "sum"]],
                   rest=["get", "x1", "i1"], x1=["local", "g.r0.x"], i1=["literal", "one"],
                   sum=["prim", "add", ["s1", "item"]], s1=["local", "g.r0.s"],
                   item=["get", "x2", "i0"], x2=["local", "g.r0.x"], i0=["literal", "zero"]),
    }
    bill, result = [0, 0], 0
    for k in range(1, n + 1):
        before = width(result)
        result += k
        work, construction = add(before, width(k), width(result))
        bill[0] += work
        bill[1] += construction
    apart = total(READ, READ, get(1), READ, READ, READ, get(0), CALL)
    paid = total(ENTRY, READ, READ, CALL, build_bill(n), READ, CALL, bill, [n * x for x in apart], READ)
    return document(definitions, n), returned(result), paid, 20 * n + 11


def shared_parts(n):
    """A loop puts its value n times into a pair twice, ⟨x, x⟩, and then lets it go."""
    definitions = {
        "d": plain(["p"], "c", c=["call", "f", ["a", "z"]], a=["local", "d.p"], z=["literal", "zero"]),
        "f": plain(["n", "x"], "c", c=["case_of", "t", "order", [[1, "end"]], "again"], **ZERO_TEST,
                   end=["literal", "one"], again=["call", "f", ["m", "y"]], **LESS,
                   y=["tuple", ["y1", "y2"]], y1=["local", "f.x"], y2=["local", "f.x"]),
    }
    rounds = countdown(n, lambda k: total(test_and_less(k), READ, READ, tuple_of(1, 1), CALL))
    paid = total(ENTRY, READ, READ, CALL, rounds, READ, READ, compare(1, 1), READ)
    return document(definitions, n), returned(1), paid, 10 * n + 8


def shared_until_the_cut(n):
    """d(p) = d(⟨p, p⟩) without end. The grant covers n rounds, and the next read is refused."""
    definitions = {"d": plain(["p"], "c", c=["call", "d", ["t"]], t=["tuple", ["a", "b"]], a=["local", "d.p"],
                              b=["local", "d.p"])}
    later = total(READ, READ, tuple_of(1, 1), CALL)
    paid = total(ENTRY, READ, READ, tuple_of(2, 2), CALL, [(n - 1) * x for x in later])
    made = document(definitions, 2)
    made["grant"]["W"] = paid[0]
    return made, {"end": "cut", "stop": {"axis": "work"}}, paid, 4 * n + 2


def doubling(n):
    """A number doubled n times."""
    definitions = {
        "d": plain(["p"], "c", c=["call", "f", ["a", "z"]], a=["local", "d.p"], z=["literal", "one"]),
        "f": plain(["n", "x"], "c", c=["case_of", "t", "order", [[1, "end"]], "again"], **ZERO_TEST,
                   end=["local", "f.x"], again=["call", "f", ["m", "s"]], **LESS,
                   s=["prim", "add", ["x1", "x1"]], x1=["local", "f.x"]),
    }
    rounds = countdown(n, lambda k: total(test_and_less(k), READ, READ, CALL))
    sums = total(*(add(w, w, w + 1) for w in range(1, n + 1)))
    paid = total(ENTRY, READ, READ, CALL, rounds, sums, READ, READ, compare(1, 1), READ)
    return document(definitions, n), returned(2**n), paid, 10 * n + 8


def large_number(n):
    """A number of n digits is read and printed."""
    x = 7 * 10 ** (n - 1) + 3
    return document({"d": plain(["p"], "a", a=["local", "d.p"])}, x), returned(x), total(ENTRY, READ), 2


def deep_program(n):
    """n written tuples inside each other, under n written lets, the last of which is read."""
    sites = {f"l{i}": ["let", f"i{i}", f"l{i + 1}"] for i in range(n)} | {f"i{i}": ["local", "d.p"] for i in range(n)}
    sites |= {f"l{n + i}": ["tuple", [f"l{n + i + 1}"]] for i in range(n)} | {f"l{2 * n}": ["local", f"d.l{n - 1}"]}
    paid = total([n, 0], ENTRY, READ, tuple_of(width(2)), *([tuple_of(1)] * (n - 1)))
    return document({"d": plain(["p"], "l0", **sites)}, 2), returned("⟨" * n + "2" + "⟩" * n), paid, 2 * n + 2


def nested_patterns(n):
    """A pattern of n constructors, which nests the JSON of the document about 2n levels deep."""
    pattern = ["var", "x"]
    pool = {"v": 5}
    for i in range(n):
        pattern = ["con", "a", 0, [pattern]]
        pool[f"v{i + 1}"] = ["case", "a", 1, 0, f"v{i}" if i else "v"]
    definitions = {
        "d": plain(["p"], "c", c=["call", "f", ["a"]], a=["local", "d.p"]),
        "f": ruled(["n"], [([pattern], "x")], x=["local", "f.r0.x"]),
    }
    deep = start(definitions, pool, offered=f"v{n}", grant=(FAR, FAR), declarations=[["a", 1]])
    return deep, returned(5), total(ENTRY, READ, CALL, READ), 4


FAMILIES = [
    # The largest size that both evaluators run, and the size for this one alone.
    (loop, 300, 10_000_000),
    (loop_by_rules, 200, 1_000_000),
    (nested_calls, 100, 1_000_000),
    (deep_result, 100, 1_000_000),
    (deep_failure, 100, 1_000_000),
    (deep_taken_apart, 100, 1_000_000),
    (shared_parts, 100, 1_000_000),
    (shared_until_the_cut, 100, 1_000_000),
    (doubling, 200, 100_000),
    (large_number, 200, 1_000_000),
    (deep_program, 200, 100_000),
    (nested_patterns, 28, 99_999),
]


# What the system reports for a finished process includes the memory of the one that started it. So
# this small debugger stops the evaluator on its way out and reads the peak of the evaluator itself.
LAUNCHER = """
import ctypes, os, resource, sys, time
ptrace = ctypes.CDLL(None).ptrace
ptrace.argtypes = [ctypes.c_long] * 4
TRACEME, CONTINUE, SETOPTIONS, TRACEEXIT, EXIT_EVENT = 0, 7, 0x4200, 1 << 6, 5 | 6 << 8
resource.setrlimit(resource.RLIMIT_STACK, (256 << 10, 256 << 10))
began = time.perf_counter()
child = os.fork()
if child == 0:
    os.dup2(1, 2)
    ptrace(TRACEME, 0, 0, 0)
    os.execv(sys.argv[1], sys.argv[1:])
os.waitpid(child, 0)
ptrace(SETOPTIONS, child, 0, TRACEEXIT)
ptrace(CONTINUE, child, 0, 0)
peak = 0
while os.WIFSTOPPED(status := os.waitpid(child, 0)[1]):
    if status >> 8 == EXIT_EVENT:
        with open(f"/proc/{child}/status") as file:
            peak = next(int(line.split()[1]) for line in file if line.startswith("VmHWM"))
        ptrace(CONTINUE, child, 0, 0)
    else:
        ptrace(CONTINUE, child, 0, os.WSTOPSIG(status))
print(os.waitstatus_to_exitcode(status), time.perf_counter() - began, peak / 1024, file=sys.stderr)
"""


def measured(text, *options):
    """Runs this evaluator with a small stack. Gives exit code, output, seconds and its peak MiB."""
    command = [sys.executable, "-I", "-S", "-c", LAUNCHER, RUST, *options]
    run = subprocess.run(command, input=text, capture_output=True, check=True)
    code, seconds, peak = run.stderr.split()
    return int(code), run.stdout, float(seconds), float(peak)


def spelled(value):
    """JSON text of a value of any depth. The json module of Python recurses, so patterns that
    are too deep for it are written here."""
    try:
        return canonical(value)
    except RecursionError:
        rules = value["program"]["definitions"]["f"]["rules"]
        depth, pattern = 0, rules[0]["patterns"][0]
        while pattern[0] == "con":
            depth, pattern = depth + 1, pattern[3][0]
        rules[0]["patterns"] = ["DEEP"]
        deep = '["con","a",0,[' * depth + '["var","x"]' + "]]" * depth
        return canonical(value).replace(b'"DEEP"', deep.encode())


def levels(text):
    """The most brackets of a JSON text that are open at once."""
    # What stands outside the quotes. A string here has no escapes.
    marks = b"".join(text.split(b'"')[::2])
    depth = most = 0
    for mark in marks:
        depth += (mark in b"[{") - (mark in b"]}")
        most = max(most, depth)
    return most


def answer(end, paid):
    return canonical({**end, "paid": {"work": paid[0], "construction": paid[1]}}) + b"\n"


def small(number):
    family, size, _ = FAMILIES[number]
    made, end, paid, _ = family(size)
    text = canonical(made)
    return rust(text) == reference(text)[0] == {**end, "paid": paid}


def large(number):
    family, _, size = FAMILIES[number]
    made, end, paid, events = family(size)
    text = spelled(made)
    code, out, seconds, peak = measured(text)
    return code == 0 and out == answer(end, paid), events, seconds, peak, len(text), out[:200]


def main():
    faults = 0

    def verdict(good):
        nonlocal faults
        faults += not good
        return "pass" if good else "FAIL"

    print("Small sizes, both evaluators against the answer worked out here:")
    with Pool() as pool:
        for (family, size, _), good in zip(FAMILIES, pool.imap(small, range(len(FAMILIES)))):
            print(f"  {verdict(good)}  {family.__name__} {size}")

    print("Large sizes, this evaluator against the answer worked out here. NOT COMPARED with the reference:")
    for number, (family, _, size) in enumerate(FAMILIES):
        good, events, seconds, peak, length, out = large(number)
        print(f"  {verdict(good)}  {family.__name__} {size:,}: {events:,} events, {seconds:.2f} s, "
              f"{peak:,.0f} MiB, document of {length:,} bytes" + ("" if good else f"\n{out!r}"))

    print("The reference refuses JSON nested over 64 levels, so the last document is NOT COMPARED:")
    for size, accepts in ((28, True), (29, False)):
        text = canonical(nested_patterns(size)[0])
        good = rust(text)["result"] == 5 and (reference(text)[0] == refused("document")) != accepts
        what = "both accept" if accepts else "only this evaluator accepts"
        print(f"  {verdict(good)}  {what} {size} constructors, nested {levels(text)} levels deep")
    size = FAMILIES[-1][-1]
    print(f"        {size} constructors are nested {levels(spelled(nested_patterns(size)[0]))} levels deep")

    print("Speed of the long loop, three runs, and one of a loop that is ten times as long:")
    for size in (10_000_000, 10_000_000, 10_000_000, 100_000_000):
        made, end, paid, events = loop(size)
        code, out, seconds, peak = measured(canonical(made))
        good = code == 0 and out == answer(end, paid)
        rate = events / seconds / 1e6
        print(f"  {verdict(good)}  {events:,} events in {seconds:.2f} s, {rate:.0f} million a second, {peak:.0f} MiB")
    print("The same loop on the reference, which also writes a record of every event:")
    for size in (1000, 2000, 4000):
        made, end, paid, events = loop(size)
        text = canonical(made)
        command = [REFERENCE, key(text), "ordinary", "program-stdin", str(len(text))]
        began = time.perf_counter()
        subprocess.run(command, input=text, stdout=subprocess.DEVNULL, check=True)
        seconds = time.perf_counter() - began
        theirs, records = reference(text)
        good = theirs == {**end, "paid": paid}
        good = good and sum(record["kind"] == "private-event" for record in records) == events
        print(f"  {verdict(good)}  {events:,} events in {seconds:.2f} s")

    print("Limits of this evaluator:")
    endless = {"d": plain(["p"], "t", t=["tuple", ["a", "c"]], a=["local", "d.p"], c=["call", "d", ["b"]],
                          b=["local", "d.p"])}
    code, out, seconds, peak = measured(canonical(document(endless, 2)), "--memory-limit", "256")
    good = code == 3 and json.loads(out)["end"] == "memory-limit" and peak < 600
    print(f"  {verdict(good)}  endless calls stop at a memory limit of 256 MiB: {seconds:.2f} s, {peak:,.0f} MiB")
    made, _, paid, _ = doubling(100)
    f = made["program"]["definitions"]["f"]["sites"]
    f["s"] = ["tuple", ["x1", "x2"]]
    f["x2"] = ["local", "f.x"]
    code, out, seconds, peak = measured(canonical(made))
    line = json.loads(out)
    good = code == 3 and line["end"] == "returned" and "result" not in line and "incomplete" in line
    print(f"  {verdict(good)}  a pair of itself 100 times over has no printable text: {seconds:.2f} s, {peak:,.0f} MiB")
    print("failed:", faults)
    sys.exit(1 if faults else 0)


if __name__ == "__main__":
    main()
