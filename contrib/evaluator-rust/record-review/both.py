"""Runs both evaluators on one document and compares the whole record, byte by byte.

    python3 -B both.py FILE [ordinary|linked-exact]      prints the outcome and the first difference
    both.compare(data, observer) -> (same, new, reference), each an (exit code, stdout, stderr)
"""

import json
import os
import subprocess
import sys
import tempfile

HERE = os.path.dirname(os.path.abspath(__file__))
CRATE = os.path.dirname(HERE)
ROOT = os.path.dirname(os.path.dirname(CRATE))
NEW = os.environ.get("LOOM_RUST", CRATE + "/target/release/loom-e3")  # the evaluator that is judged
REFERENCE = os.environ.get("LOOM_REFERENCE", "")  # evaluator.exe of the reference, built outside the repository
OLD = os.environ.get("LOOM_OLD", "")  # the evaluator before the record was added, commit 8ca32ea
WORK = os.environ.get("LOOM_WORK", os.path.join(tempfile.gettempdir(), "record-review"))  # results and copies
os.makedirs(WORK, exist_ok=True)
OBSERVERS = ["ordinary", "linked-exact"]


def key(data):
    try:
        document = json.loads(data)
        return f"{document['batch']}/{document['start']}"
    except (ValueError, KeyError, TypeError, RecursionError):
        return "a/b"


def one(program, data, observer, timeout=120, name=None, size=None):
    command = [program, name or key(data), observer, "program-stdin", str(len(data) if size is None else size)]
    try:
        done = subprocess.run(command, input=data, capture_output=True, timeout=timeout)
    except subprocess.TimeoutExpired:
        return ("timeout", b"", b"")
    return (done.returncode, done.stdout, done.stderr)


def compare(data, observer, timeout=120):
    new, reference = one(NEW, data, observer, timeout), one(REFERENCE, data, observer, timeout)
    # The same exit code and the same record. A message only where there is no record, in any words.
    same = new[:2] == reference[:2] and bool(new[2]) == bool(reference[2]) == (new[0] != 0)
    return same, new, reference


def paths(a, b, where=""):
    """Every place where two JSON values differ."""
    if type(a) is not type(b):
        yield where, a, b
    elif isinstance(a, dict):
        for name in sorted(set(a) | set(b)):
            if name not in a or name not in b:
                yield f"{where}/{name}", a.get(name, "ABSENT"), b.get(name, "ABSENT")
            else:
                yield from paths(a[name], b[name], f"{where}/{name}")
    elif isinstance(a, list):
        if len(a) != len(b):
            yield where + "/length", len(a), len(b)
        for i, (x, y) in enumerate(zip(a, b)):
            yield from paths(x, y, f"{where}/{i}")
    elif a != b:
        yield where, a, b


def explain(new, reference, most=8):
    lines = [f"exit codes: new {new[0]}, reference {reference[0]}"]
    a, b = new[1].split(b"\n"), reference[1].split(b"\n")
    lines.append(f"lines: new {len(a) - 1}, reference {len(b) - 1}")
    for i, (x, y) in enumerate(zip(a, b), 1):
        if x != y:
            try:
                found = list(paths(json.loads(x), json.loads(y)))
            except ValueError:
                found = [("not JSON", x[:200], y[:200])]
            lines.append(f"line {i} is the first that differs")
            lines += [f"  {where}: new {str(p)[:200]} | reference {str(q)[:200]}" for where, p, q in found[:most]]
            break
    for name, run in (("new", new), ("reference", reference)):
        if run[2]:
            lines.append(f"{name} says: {run[2][:300]!r}")
    return "\n".join(lines)


if __name__ == "__main__":
    data = open(sys.argv[1], "rb").read()
    for observer in sys.argv[2:3] or OBSERVERS:
        same, new, reference = compare(data, observer)
        print(observer, "SAME" if same else "DIFFERENT", f"{len(new[1])} bytes, {new[1].count(b'\n')} lines")
        if not same or new[0]:
            print(explain(new, reference))
