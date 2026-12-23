"""Runs one start document through the model, the Rust evaluator and the OCaml reference, for both
observers, and compares what each gives. Written by the reviewer; it shares no code with compare/."""
import json, os, re, resource, subprocess, sys

HERE = os.path.dirname(os.path.abspath(__file__))
CRATE = os.path.dirname(HERE)
E3 = os.path.dirname(os.path.dirname(CRATE)) + "/compiler/m2/editions/E3/"
sys.dont_write_bytecode = True
sys.path.insert(0, HERE)
import model

RUST = os.environ.get("LOOM_RUST", CRATE + "/target/release/loom-e3")
REF = os.environ.get("LOOM_REFERENCE", "evaluator.exe")
OBSERVERS = ("ordinary", "linked-exact")


def limit_children(gib=4):
    """The children inherit the address-space cap of the worker."""
    resource.setrlimit(resource.RLIMIT_AS, (gib << 30, gib << 30))


def call(command, data, seconds):
    try:
        done = subprocess.run(command, input=data, stdout=subprocess.PIPE, stderr=subprocess.PIPE, timeout=seconds)
        return done.returncode, done.stdout, done.stderr
    except subprocess.TimeoutExpired:
        return "timeout", b"", b""


def exact(raw):
    """Strict JSON reading of an evaluator's line; naturals stay exact."""
    def pairs(items):
        out = {}
        for k, v in items:
            assert k not in out, "repeated member " + k
            out[k] = v
        return out
    return json.loads(raw.decode("utf-8"), object_pairs_hook=pairs)


KIND = {"reader": "reader", "document": "document", "walk": "walk", "grounds": "grounds", "operand": "screen"}


def rust(data, observer, seconds=30):
    code, out, err = call([RUST] + (["--linked-exact"] if observer == "linked-exact" else []), data, seconds)
    if code == 2:
        assert out == b"", out[:200]
        text = err.decode("utf-8")
        word = text.split(":", 1)[0]
        got = {"end": "refused", "kind": KIND.get(word, word), "text": text.strip()}
        if word == "grounds":
            got["count"] = int(re.fullmatch(r"grounds: (\d+) independent grounds\n?", text).group(1))
        return got
    if code != 0:
        return {"end": f"exit {code}", "text": err.decode("utf-8", "replace")[:300]}
    assert err == b"" and out.endswith(b"\n") and out.count(b"\n") == 1, (out[:200], err[:200])
    line = exact(out)
    got = {"end": line.pop("end")}
    if got["end"] == "pre-entry":
        got["end"] = "report"
        got["report"] = line.pop("report")
        assert not line, line
        return got
    paid = line.pop("paid")
    assert set(paid) == {"work", "construction"}
    got["paid"] = [paid["work"], paid["construction"]]
    if observer == "linked-exact":
        got["selected_debit"], got["available"] = line.pop("selected_debit"), line.pop("available")
    if got["end"] == "returned":
        got["result"] = line.pop("result")
    elif got["end"] == "failed":
        got["failure"] = line.pop("failure")
    elif got["end"] == "cut":
        got["axis"] = line.pop("stop")["axis"]
    elif got["end"] == "interrupted":
        got["cause"] = line.pop("stop")["cause"]
    assert not line, line
    return got


def reference(data, observer, name, seconds=60):
    code, out, err = call([REF, name, observer, "program-stdin", str(len(data))], data, seconds)
    if code == 2:
        assert out == b"", out[:200]
        text = err.decode("utf-8", "replace").strip()
        got = {"end": "refused", "text": text}
        faults = re.search(r"the start has (\d+) pre-entry faults", text)
        if "start document:" in text:
            got["kind"] = "reader"
        elif faults:
            got["kind"], got["count"] = "grounds", int(faults.group(1))
        elif "analysis as a live primitive operand" in text:
            got["kind"] = "screen"
        elif "the walk of the admitted roots reached its bound" in text:
            got["kind"] = "walk"
        else:
            got["kind"] = "document"
        return got
    if code != 0:
        return {"end": f"exit {code}", "text": err.decode("utf-8", "replace")[:300]}
    lines = out.splitlines()
    last = exact(lines[-1])
    if last["kind"] == "pre-entry":
        assert len(lines) == 1
        return {"end": "report", "report": last["report"]}
    assert last["kind"] == "public-projection", last["kind"]
    projection = last["projection"]
    assert projection.pop("later_readable_state") == {} and projection.pop("public_actions") == []
    events, paid, total = [], [0, 0], [0, 0]
    for line in lines[:-1]:
        record = json.loads(line)
        if record["kind"] == "private-event":
            debit = record["event_debit"]
            events.append((record["event"], record["definition"], record["occurrence"], record["visit"],
                           record["phase"], tuple(debit)))
            total = [total[0] + debit[0], total[1] + debit[1]]
            paid = record["committed_pair"]
    assert paid == total, (paid, total)
    got = {"paid": paid, "events": events}
    if observer == "linked-exact":
        got["selected_debit"], got["available"] = projection.pop("selected_debit"), projection.pop("available")
    if "result" in projection:
        got["end"], got["result"] = "returned", projection.pop("result")
    elif "failure" in projection:
        got["end"], got["failure"] = "failed", projection.pop("failure")
    else:
        stop = projection.pop("stop")
        assert len(stop) == 1, stop
        if "axis" in stop:
            got["end"], got["axis"] = "cut", stop["axis"]
        else:
            got["end"], got["cause"] = "interrupted", stop["cause"]
    assert not projection, projection
    return got


def expected(data, observer, **limits):
    out = model.judge(data, observer, **limits)
    if out["end"] == "refused":
        kind = "document" if out["kind"] == "other profile" else out["kind"]
        got = {"end": "refused", "kind": kind, "text": str(out["why"])[:200]}
        if out["kind"] == "grounds":
            got["count"] = out["why"]
        return got
    if out["end"] == "report":
        return out
    out["paid"] = list(out["paid"])
    for name in ("selected_debit", "available"):
        if name in out:
            out[name] = list(out[name])
    return out


PHASE = {"BeforeQuote": "BeforeQuote", "work": "WorkCheck", "construction": "ConstructionCheck", "hold": "FullHold",
         "commit": "Commit"}


def differences(want, got, events=False):
    """The names of the members in which two outcomes differ."""
    if want["end"] != got["end"]:
        return ["end"]
    names = []
    if want["end"] == "refused":
        return [n for n in ("kind", "count") if want.get(n) != got.get(n)]
    if want["end"] == "report":
        return ["report"] if want["report"] != got["report"] else []
    for name in ("paid", "selected_debit", "available", "axis", "cause", "result", "failure"):
        if name == "result" and want["end"] == "returned" and (want.get("result") is None or got.get("result") is None):
            continue
        if want.get(name) != got.get(name):
            names.append(name)
    if events:
        mine = [(e[1], e[2], e[3], e[5]) for e in want["events"]]
        theirs = [(e[1], e[2], e[3], e[5]) for e in got["events"]]
        if mine != theirs:
            names.append("events")
    return names


def name_of(data):
    """The reference wants the start's own name; a document that cannot be read has none."""
    try:
        document = json.loads(data)
        batch, start = document["batch"], document["start"]
        if isinstance(batch, str) and isinstance(start, str):
            return f"{batch}/{start}"
    except Exception:
        pass
    return "E3/unknown"


def one(data, limit=200_000):
    """Every pairwise difference for one document: list of (observer, pair, names, outcomes)."""
    found, kinds = [], []
    name = name_of(data)
    for observer in OBSERVERS:
        m, r, o = expected(data, observer, limit=limit), rust(data, observer), reference(data, observer, name)
        for pair, names in (("model/rust", differences(m, r)), ("model/reference", differences(m, o, events=True)),
                            ("rust/reference", differences(r, o))):
            if names:
                found.append((observer, pair, names, m, r, o))
        kinds.append((m, r, o))
    return found, kinds
