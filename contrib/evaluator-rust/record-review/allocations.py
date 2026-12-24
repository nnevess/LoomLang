"""Lets the allocations of a run fail, one run for each of them, and says how the runs end.

    python3 -B allocations.py [PROGRAM] [--most N]

PROGRAM is this evaluator, or a copy of it with memory-1.patch. Run k of a document gets no memory from
its k-th allocation on, or only the k-th fails, so there are two groups of runs for each document. A
document with more than N allocations (4000 if not given) has N/2 of them tried, spread evenly, and
the last N/2. A run without the whole record must print nothing, and it must not end with 0, or with
2 unless the document is refused. The exit code of this script is 1 if one broke this rule, or if a
run did not end within ten seconds. It needs Linux with glibc and a C compiler.
"""

import collections
import concurrent.futures
import json
import os
import subprocess
import sys
from pathlib import Path

import both
import shapes

LIBRARY = Path(both.WORK) / "allocations.so"
EDITION = Path(both.ROOT) / "compiler/m2/editions/E3"
SOURCE = r"""
#include <errno.h>
#include <stdio.h>
#include <stdlib.h>
#include <unistd.h>
void *__libc_malloc(size_t), *__libc_calloc(size_t, size_t), *__libc_realloc(void *, size_t);
static long first, only, count;
__attribute__((constructor)) static void begin(void) {
  char *text = getenv("FAILS"); first = text ? atol(text) : 0;
  only = getenv("ONLY") != 0; count = 0;
}
__attribute__((destructor)) static void end(void) {
  if (getenv("COUNT")) { char line[40]; int n = snprintf(line, 40, "%ld\n", count); if (write(2, line, n)) {} }
}
static int fails(void) {
  count++;
  if (first && (only ? count == first : count >= first)) { errno = ENOMEM; return 1; }
  return 0;
}
void *malloc(size_t n) { return fails() ? 0 : __libc_malloc(n); }
void *calloc(size_t n, size_t m) { return fails() ? 0 : __libc_calloc(n, m); }
void *realloc(void *p, size_t n) { return fails() ? 0 : __libc_realloc(p, n); }
"""


def run(program, data, **settings):
    command = [str(program), "x/x", "ordinary", "program-stdin", str(len(data))]
    environment = {"LD_PRELOAD": str(LIBRARY), **settings}
    try:
        done = subprocess.run(command, input=data, capture_output=True, env=environment, timeout=10)
    except subprocess.TimeoutExpired as late:
        return "no end within ten seconds", late.stdout or b"", late.stderr or b""
    return done.returncode, done.stdout, done.stderr


def documents():
    yield "MixA", (EDITION / "mixed/MixA.json").read_bytes()
    yield "a report", (EDITION / "tests/documents/report-no-grant-at-all.json").read_bytes()
    yield "a document that is refused", b'{"profile": 1}'
    for name, size in [("frames", 12), ("subjects", 40), ("wide", 60)]:
        yield f"{name} {size}", json.dumps(shapes.shape(name, size)).encode()


def tried(allocations, most):
    """All allocations, or half of MOST spread evenly and the other half at the end."""
    if allocations <= most:
        return list(range(1, allocations + 1))
    end = allocations - most // 2
    return sorted({1 + end * i // (most // 2) for i in range(most // 2)} | set(range(end + 1, allocations + 1)))


def main(arguments):
    most = 4000
    if "--most" in arguments:
        at = arguments.index("--most")
        most = int(arguments[at + 1])
        del arguments[at : at + 2]
    program = Path(arguments[0]) if arguments else both.NEW
    LIBRARY.parent.mkdir(parents=True, exist_ok=True)
    subprocess.run(["cc", "-shared", "-fPIC", "-O1", "-x", "c", "-", "-o", LIBRARY], input=SOURCE.encode(), check=True)
    broken = 0
    for name, data in documents():
        code, whole, counted = run(program, data, COUNT="1")
        allocations = int(counted.split()[-1])
        numbers = tried(allocations, most)
        print(f"{name}: exit {code}, {len(whole)} bytes, {len(numbers)} of {allocations} allocations", flush=True)
        for way in ({}, {"ONLY": "1"}):
            with concurrent.futures.ThreadPoolExecutor(3) as pool:
                ends = list(pool.map(lambda k: run(program, data, FAILS=str(k), **way), numbers))
            kinds = collections.defaultdict(list)
            for number, (end, output, message) in zip(numbers, ends):
                size = "the same output" if output == whole else "nothing" if not output else "A PART"
                says = message.decode(errors="replace").split("\n")[0]
                if says.startswith("memory allocation of"):
                    says = "a memory allocation failed"
                kinds[end, size, says[:60]].append(number)
                broken += (output != whole and (output != b"" or end in (0, 2) and code != 2)) or isinstance(end, str)
            print("  only one fails" if way else "  that one and all later ones fail")
            for (end, size, says), at in sorted(kinds.items(), key=lambda kind: kind[1][0]):
                print(f"    {len(at)} runs, {at[0]} to {at[-1]}: {end}, {size}, {says!r}", flush=True)
    print("runs against the rule:", broken)
    return broken > 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
