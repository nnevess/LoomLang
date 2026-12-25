"""Two models of edition 4 on the same random starts, every byte of every line.

    python3 -B compare.py MODE FIRST COUNT [JOBS]     MODE is run (programs that enter) or fault (refused ones, too)
    python3 -B compare.py file PATH...                the documents in these files

A difference is grouped by where it shows, so that one cause gives one group. The bound of each run is LIMIT lines and
SECONDS of time, that of a seed SEED_SECONDS; what meets a bound is counted as capped, never as equal.
"""

import collections
import concurrent.futures as cf
import importlib.util
import json
import os
import re
import resource
import signal
import sys
import time

HERE = os.path.dirname(os.path.abspath(__file__))
FOLDERS = [os.environ.get("MODEL_ONE", os.path.join(HERE, "one")), os.environ.get("MODEL_TWO", os.path.join(HERE, "two"))]
OBSERVERS = ("ordinary", "linked-exact")
LIMIT, SECONDS, MEMORY = 6000, int(os.environ.get("SECONDS", "4")), 3 << 30
SEED_SECONDS = int(os.environ.get("SEED_SECONDS", "12"))  # for one seed; what is left of it then is counted as capped
sys.setrecursionlimit(100_000)
sys.set_int_max_str_digits(0)


def load(folder, name):
    """The model of a folder under a name of its own, so that both can have files of the same name."""
    folder = os.path.abspath(folder)
    before = set(sys.modules)
    sys.path.insert(0, folder)
    spec = importlib.util.spec_from_file_location(name, os.path.join(folder, "e4model.py"))
    module = importlib.util.module_from_spec(spec)
    sys.modules[name] = module
    spec.loader.exec_module(module)
    sys.path.remove(folder)
    for other in set(sys.modules) - before - {name}:
        if (getattr(sys.modules[other], "__file__", None) or "").startswith(folder):
            del sys.modules[other]
    return module


MODELS = None


def models():
    global MODELS
    if MODELS is None:
        MODELS = [load(FOLDERS[0], "model_one"), load(FOLDERS[1], "model_two")]
    return MODELS


class Slow(Exception):
    pass


class Over(Exception):
    """The time of this seed is used up."""


DEADLINE = float("inf")


def alarm(*_):
    raise Slow()


def one(module, data, observer):
    signal.signal(signal.SIGALRM, alarm)
    signal.alarm(SECONDS)
    try:
        out = module.record(data, observer, limit=LIMIT)
        return {"exit": out["exit"], "lines": [bytes(x) for x in out["lines"]], "kind": out.get("kind"), "byte": out.get("byte"), "why": out.get("why")}
    except Slow:
        return {"exit": "capped", "lines": [], "why": "time"}
    except MemoryError:
        return {"exit": "capped", "lines": [], "why": "memory"}
    except Exception as error:
        if type(error).__name__ == "TooLong":
            return {"exit": "capped", "lines": [], "why": "too long"}
        if type(error) is ValueError and "profile" in str(error):
            return {"exit": "no a4-pair", "lines": [], "why": str(error)}  # a start of another edition: not modelled
        where = error.__traceback__
        while where.tb_next:
            where = where.tb_next
        return {"exit": "CRASH", "lines": [], "why": f"{type(error).__name__}: {str(error)[:160]} at line {where.tb_lineno}"}
    finally:
        signal.alarm(0)


def paths(x, y, at=""):
    """Where two JSON values differ: (path, left, right)."""
    if type(x) is not type(y):
        yield at, x, y
    elif isinstance(x, dict):
        for k in list(x) + [k for k in y if k not in x]:
            if k not in x:
                yield f"{at}/{k}", "(no member)", y[k]
            elif k not in y:
                yield f"{at}/{k}", x[k], "(no member)"
            else:
                yield from paths(x[k], y[k], f"{at}/{k}")
    elif isinstance(x, list):
        if len(x) != len(y):
            yield f"{at}/length", x, y
        else:
            for i, (p, q) in enumerate(zip(x, y)):
                yield from paths(p, q, f"{at}/{i}")
    elif x != y:
        yield at, x, y


def row_of(line):
    for f in line.get("fragments") or []:
        price = f.get("e4_price") or f.get("b8_price") or f.get("natural_add_price") or f.get("natural_sub_price")
        if price:
            return price.get("route", "")
    return line.get("transition") or line.get("event") or line.get("kind")


def difference(p, q):
    """None if both give the same, else (group, what is seen)."""
    if "capped" in (p["exit"], q["exit"]):
        return ("capped", p["exit"], q["exit"]), f"{p['why']} | {q['why']}"
    if "CRASH" in (p["exit"], q["exit"]):
        return ("crash", p["why"] if p["exit"] == "CRASH" else "", q["why"] if q["exit"] == "CRASH" else ""), ""
    if p["exit"] != q["exit"]:
        return ("exit", p["exit"], p.get("kind"), q["exit"], q.get("kind")), f"{p.get('why')} | {q.get('why')}"
    if p["exit"] == 2:
        if p["kind"] != q["kind"]:
            return ("kind", p["kind"], q["kind"]), f"{p['why']} | {q['why']}"
        if p["byte"] != q["byte"] and "reader" in (p["kind"], q["kind"]):
            return ("byte",), f"{p['byte']} {p['why']} | {q['byte']} {q['why']}"
        return None
    if p["lines"] == q["lines"]:
        return None
    for i, (x, y) in enumerate(zip(p["lines"], q["lines"])):
        if x != y:
            try:
                x, y = json.loads(x), json.loads(y)
            except ValueError as error:
                return ("no JSON",), str(error)
            found = list(paths(x, y))
            if not found:
                return ("spelling of a line",), f"line {i + 1}"
            where = sorted({re.sub(r"/\d+", "/*", a) for a, _, _ in found})
            group = ("line", x.get("kind"), str(row_of(x)), x.get("phase", ""), " ".join(where)[:300])
            return group, f"line {i + 1}: " + "; ".join(f"{a}: {str(b)[:150]} | {str(c)[:150]}" for a, b, c in found[:4])
    return ("number of lines",), f"{len(p['lines'])} | {len(q['lines'])}"


def documents(mode, seed):
    import starts
    first = models()[seed % 2]  # the aims come from one model on even seeds, from the other on odd ones

    def run(data):
        if time.time() > DEADLINE:
            raise Over()
        out = one(first, data, "linked-exact")
        if out["exit"] in ("capped", "CRASH"):
            raise ValueError(out["why"])
        return out

    if mode == "small":
        return starts.variants(seed, run, starts.small)
    return (starts.variants if mode == "run" else starts.faulty)(seed, run)


def job(args):
    mode, seed = args
    resource.setrlimit(resource.RLIMIT_AS, (MEMORY, MEMORY))
    kinds, bad, features = collections.Counter(), [], collections.Counter()
    global DEADLINE
    DEADLINE = time.time() + SEED_SECONDS
    try:
        for name, data in documents(mode, seed):
            if time.time() > DEADLINE:
                raise Over()
            for observer in OBSERVERS:
                p, q = one(models()[0], data, observer), one(models()[1], data, observer)
                found = difference(p, q)
                capped = found and found[0][0] == "capped"
                state = "same" if found is None else "capped" if capped else "DIFFERENT"
                kinds[f"{state} | {name.split(':')[0]} | exit {p['exit']} {p.get('kind') or ''}".rstrip()] += 1
                if found and not capped:
                    bad.append((found[0], seed, name, observer, found[1][:900], data))
                if observer == "ordinary" and p["exit"] == 0:
                    for line in p["lines"]:
                        e = json.loads(line)
                        if e["kind"] == "private-event":
                            features[f"{row_of(e)} {e['phase']}" + (" +stop" if "stop" in e["terminal"] and "commit" in e["terminal"] else "")] += 1
                        elif e["kind"] == "public-projection":
                            features["end " + "/".join(k for k in ("result", "failure", "stop") if k in e["projection"])] += 1
    except Over:
        kinds["capped | the rest of a seed"] += 1
    except Exception as error:
        import traceback
        bad.append((("generator", type(error).__name__), seed, "", "", traceback.format_exc()[-700:], b""))
    return kinds, bad, features


def report(kinds, bad, features, title):
    total = sum(kinds.values())
    capped = sum(v for k, v in kinds.items() if k.startswith("capped"))
    print(f"{title}: {total} comparisons, {len(bad)} different, {capped} capped")
    groups = collections.defaultdict(list)
    for b in bad:
        groups[b[0]].append(b)
    for group, items in sorted(groups.items(), key=lambda x: -len(x[1])):
        small = min(items, key=lambda b: len(b[5]))
        print(f"\n== {len(items)} x {group}\n   seed {small[1]}, {small[2]}, {small[3]}\n   {small[4]}")
    return groups


def main():
    mode = sys.argv[1]
    if mode == "file":
        for path in sys.argv[2:]:
            data = open(path, "rb").read()
            data = data[:-1] if data.endswith(b"\n") else data
            for observer in OBSERVERS:
                found = difference(one(models()[0], data, observer), one(models()[1], data, observer))
                print(os.path.basename(path), observer, "same" if found is None else found)
        return
    first, count = int(sys.argv[2]), int(sys.argv[3])
    jobs = int(sys.argv[4]) if len(sys.argv) > 4 else 4
    start = time.time()
    kinds, bad, features = collections.Counter(), [], collections.Counter()
    with cf.ProcessPoolExecutor(jobs) as pool:
        for k, b, f in pool.map(job, [(mode, s) for s in range(first, first + count)], chunksize=2):
            kinds += k
            bad += b
            features += f
    groups = report(kinds, bad, features, f"{mode} seeds {first}..{first + count - 1} in {time.time() - start:.0f} s")
    print()
    for k, v in sorted(kinds.items()):
        print(f"{v:8} {k}")
    if mode in ("run", "small"):
        print()
        for k, v in sorted(features.items()):
            print(f"{v:8} {k}")
    out = os.path.join(os.environ.get("OUT", "out"), f"compare-{mode}-{first}")
    os.makedirs(out, exist_ok=True)
    for i, (group, items) in enumerate(sorted(groups.items(), key=lambda x: -len(x[1]))):
        small = min(items, key=lambda b: len(b[5]))
        with open(f"{out}/{i:02}.json", "wb") as f:
            f.write(small[5])
        with open(f"{out}/{i:02}.txt", "w") as f:
            f.write(f"{len(items)} x {group}\nseed {small[1]} {small[2]} {small[3]}\n{small[4]}\n")
    print("smallest document of each group in", out)


if __name__ == "__main__":
    main()
