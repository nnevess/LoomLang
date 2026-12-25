"""One of the three models as an evaluator, for the runner of the test set of E4:

    python3 run.py --set large --jobs 4 --cmd "python3 -B <this folder>/evaluator.py two {observer}"

It reads a start on standard input. Exit 0 with the record, 2 with a line on standard error if the page refuses the
document, 3 without a line if the start has another profile, which the models don't have."""
import importlib.util, os, sys
sys.setrecursionlimit(100_000)
who, observer = sys.argv[1:3]
spec = importlib.util.spec_from_file_location("e4model_" + who, os.path.join(os.path.dirname(os.path.abspath(__file__)), who, "e4model.py"))
model = importlib.util.module_from_spec(spec)
sys.modules[spec.name] = model
spec.loader.exec_module(model)
try:
    r = model.record(sys.stdin.buffer.read(), observer, 100_000)
except ValueError as e:
    print(f"no answer: {e}", file=sys.stderr)
    sys.exit(3)
if r["exit"] == 2:
    word = r["kind"] if r["kind"] in ("reader", "document") else "refused"
    print(f"{word}: {r.get('why')}" + (f", byte {r['byte']}" if r.get("byte") is not None else ""), file=sys.stderr)
sys.stdout.buffer.write(b"".join(l + b"\n" for l in r["lines"]))
sys.exit(r["exit"])
