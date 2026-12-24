"""speed.py [ROUNDS]     the time of the plain run: 8ca32ea and 22c0fe1 in turn, the least of some rounds."""

import subprocess
import sys
import time

import both

PROGRAMS = {"old": both.OLD, "new": both.NEW}
CASES = [("endless", 20_000_000), ("loop", 2_000_000), ("sums", 60_000), ("chain", 100_000), ("square", 3_000), ("pool", 100_000)]

rounds = int(sys.argv[1]) if len(sys.argv) > 1 else 5
for name, n in CASES:
    data = subprocess.run([sys.executable, "-B", both.HERE + "/shapes.py", name, str(n)], capture_output=True).stdout
    least, outs = {}, set()
    for _ in range(rounds):
        for label, program in PROGRAMS.items():
            begin = time.perf_counter()
            done = subprocess.run([program], input=data, capture_output=True)
            least[label] = min(least.get(label, 1e9), time.perf_counter() - begin)
            outs.add((done.returncode, done.stdout[-200:]))
    a, b = least.values()
    print(f"{name} {n}: {a * 1000:.0f} ms, {b * 1000:.0f} ms, {b / a:.2f} times | {'same end' if len(outs) == 1 else 'DIFFERENT'} | exit {next(iter(outs))[0]} {next(iter(outs))[1][-70:]!r}", flush=True)
