"""What the models give for one start: measure.py PATH... (or - for standard input). Bytes as they stand, but one LF at the end of a file is not part of the document."""
import json, os, sys
HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
from compare import load, one, difference
folders = os.environ.get("MODELS", "one,two,three").split(",")
models = [load(os.path.join(HERE, f), f"m{i}") for i, f in enumerate(folders)]
for path in sys.argv[1:]:
    data = sys.stdin.buffer.read() if path == "-" else open(path, "rb").read()
    data = data[:-1] if data.endswith(b"\n") else data
    print("==", path, len(data), "bytes")
    for observer in ("ordinary", "linked-exact"):
        outs = [one(m, data, observer) for m in models]
        same = [difference(outs[0], o) is None for o in outs[1:]]
        o = outs[0]
        line = f"  {observer}: exit {o['exit']}, {len(o['lines'])} lines, models agree: {all(same)}"
        if o["exit"] == 2:
            line += " | " + " | ".join(f"{x.get('kind')} {x.get('byte')} {str(x.get('why'))[:80]}" for x in outs)
        elif o["lines"]:
            last = json.loads(o["lines"][-1])
            line += " | last: " + json.dumps({k: last[k] for k in ("projection", "report") if k in last}, ensure_ascii=False)[:500]
        else:
            line += " | " + str(o.get("why"))
        print(line)
