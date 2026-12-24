"""calls.py      odd calls of the record form: exit codes and messages of both evaluators side by side."""

import subprocess
import sys

import both

data = open(both.ROOT + "/compiler/m2/editions/E3/mixed/MixA.json", "rb").read()
n = len(data)
name = both.key(data)


def show(title, arguments, stdin):
    out = []
    for program in (both.NEW, both.REFERENCE):
        done = subprocess.run([program, *arguments], input=stdin, capture_output=True, timeout=60)
        out.append((done.returncode, len(done.stdout), done.stderr[:110]))
    a, b = out
    print(("same code " if a[0] == b[0] and a[1] == b[1] else "DIFFERENT "), title)
    print("      new      ", *a)
    print("      reference", *b)


show("as it should be", [name, "ordinary", "program-stdin", str(n)], data)
for title, key in [("another key", "x/y"), ("an empty key", ""), ("a key with a space", " " + name), ("a key that is not UTF-8", b"\xff/\xfe"), ("a key of 100,000 bytes", "k" * 100_000)]:
    show(title, [key, "ordinary", "program-stdin", str(n)], data)
for title, size in [("one byte too many announced", str(n + 1)), ("one too few", str(n - 1)), ("zero in front", "0" + str(n)), ("plus in front", "+" + str(n)), ("space in front", " " + str(n)), ("space behind", str(n) + " "),
                    ("empty", ""), ("minus one", "-1"), ("hexadecimal", hex(n)), ("other digits", "".join(chr(0x661 - 1 + int(c)) for c in str(n))), ("not UTF-8", b"\xff"), ("8000001", "8000001"), ("2^64", str(2 ** 64)), ("10^30", "1" + "0" * 30), ("with underscore", f"{n // 100}_{n % 100:02}")]:
    show("bytes: " + title, [name, "ordinary", "program-stdin", size], data)
show("no input, 0 bytes", [name, "ordinary", "program-stdin", "0"], b"")
show("line feed after the document, counted", [name, "ordinary", "program-stdin", str(n + 1)], data + b"\n")
show("line feed after the document, not counted", [name, "ordinary", "program-stdin", str(n)], data + b"\n")
for observer in ["Ordinary", "ordinary ", "linked_exact", "linked-exact ", "", "o"]:
    show(f"observer {observer!r}", [name, observer, "program-stdin", str(n)], data)
for way in ["program", "Program-stdin", "program-stdin ", "stdin"]:
    show(f"way {way!r}", [name, "ordinary", way, str(n)], data)
show("way program with the document in hexadecimal", [name, "ordinary", "program", data.hex()], b"")
show("five arguments", [name, "ordinary", "program-stdin", str(n), "x"], data)
show("three arguments", [name, "ordinary", "program-stdin"], data)
big = data[:-1] + b" " * (8_000_000 - n) + data[-1:]
show("exactly 8,000,000 bytes", [name, "ordinary", "program-stdin", "8000000"], big)
show("8,000,001 bytes", [name, "ordinary", "program-stdin", "8000001"], big + b" ")
