"""sweep.py [PROGRAM...]    the record under many limits of address space, from too little to enough

For each shape and each limit: does the program print the whole record and end with 0, or print nothing and end in
another way? Anything between the two is WRONG. Counts the endings by kind."""

import collections
import json
import re
import sys

import both
import limited
import shapes

# A shape, its size, and the MiB of address space to try.
SWEEPS = [
    ("endless", 3000, range(3, 40)),
    ("wide", 300, range(3, 60, 2)),
    ("subjects", 1500, range(3, 90, 3)),
    ("doubling", 12, range(3, 40)),
    ("pool", 20000, range(3, 60, 2)),
    ("lets", 3000, range(3, 60, 2)),
    ("frames", 60, range(3, 60, 2)),
    ("sums", 300, range(3, 60, 2)),
]


def main():
    for program in sys.argv[1:] or [both.NEW]:
        total = collections.Counter()
        for name, n, limits in SWEEPS:
            data = json.dumps(shapes.shape(name, n)).encode()
            whole = limited.run(program, data)
            assert whole[0] == 0 and whole[1], (name, n, whole)
            kinds = collections.Counter()
            for memory in limits:
                status, size, digest, *_, message = limited.run(program, data, memory=memory)
                if status == 0:
                    kind = "whole, exit 0" if (size, digest) == whole[1:3] else "WRONG: exit 0 and another output"
                else:
                    how = f"signal {-status}" if status < 0 else f"exit {status}"
                    kind = f"nothing, {how}" if size == 0 else f"WRONG: {how} and {size} bytes"
                    if status == 2:
                        kind = "WRONG: exit 2"
                    kind += ", " + re.sub(r"\d+", "N", message.split("\n")[0].replace(f"{program}: ", ""))[:60]
                kinds[kind] += 1
            total += kinds
            print(name, n, whole[1], "bytes |", "; ".join(f"{k}: {v}" for k, v in sorted(kinds.items())), flush=True)
        print(program, dict(total), flush=True)


if __name__ == "__main__":
    main()
