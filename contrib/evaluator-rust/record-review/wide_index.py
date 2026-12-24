"""wide_index.py [PROGRAM]     get with an index of 2^32 and above, against the reference.

Give it a build for 32 bits: there primitives.rs:180 cuts the index. The run without a record is shown beside it. It
gets a memory limit of its own, because the usual one is 0 on 32 bits."""

import json
import subprocess
import sys

import both
import directed
import generate

program = sys.argv[1] if len(sys.argv) > 1 else both.NEW


def last(record):
    return json.loads(record.splitlines()[-1])["projection"].get("result") if record else None


for index in (1, 2, 3, 2 ** 32, 2 ** 32 + 1, 2 ** 33 + 1, 2 ** 64, 2 ** 64 + 1):
    pool = {"one": 1, "seven": 7, "t": ["tuple", ["seven", "one"]]}
    label = "one" if index == 1 else "index"
    pool.setdefault(label, index)
    sites = {"n0": ["get", "n1", "n2"], "n1": ["literal", "t"], "n2": ["literal", label]}
    data = generate.encode(directed.start({"d": directed.plain(["p"], "n0", sites)}, pool, profile="a3a-pair", offered="t"))
    reference, judged = both.one(both.REFERENCE, data, "ordinary"), both.one(program, data, "ordinary")
    plain = subprocess.run([program, "--memory-limit", "1024"], input=data, capture_output=True)
    answer = json.loads(plain.stdout) if plain.stdout else {}
    print(f"index {index}: {'same' if judged[:2] == reference[:2] else 'DIFFERENT'} | the reference {last(reference[1])} | the record {last(judged[1])}, exit {judged[0]}"
          f" | without a record {answer.get('result', answer.get('end'))}, exit {plain.returncode}")
