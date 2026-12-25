"""The directed starts of ../../record-review/directed.py as starts of a4-pair, as they are and with the seven new operations in place of the old ones.

    python3 -B directed4.py PART PARTS [SECONDS]
"""
import collections, json, os, random, resource, sys, time, types
resource.setrlimit(resource.RLIMIT_AS, (3 << 30, 3 << 30))
HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import starts  # puts the folder record-review on the path
sys.modules["both"] = types.ModuleType("both")  # directed.py only needs it to run other evaluators
import directed
from compare import OBSERVERS, difference, load, one

folders = os.environ.get("MODELS", "one,two,three").split(",")
models = [load(os.path.join(HERE, f), f"m{i}") for i, f in enumerate(folders)]
part, parts = int(sys.argv[1]), int(sys.argv[2])
SECONDS = float(sys.argv[3]) if len(sys.argv) > 3 else 45
begin, count, groups, kinds, k = time.time(), 0, collections.defaultdict(list), collections.Counter(), 0
left = 0
for function in directed.CASES:
    for name, doc in function():
        k += 1
        if k % parts != part:
            continue
        if time.time() - begin > SECONDS:
            left += 1
            continue
        doc = json.loads(json.dumps(doc))  # a copy: the generator goes on with its own
        doc["context"]["descriptors"]["profile"] = "a4-pair"
        text = json.dumps(doc, ensure_ascii=False)
        rng = random.Random(k)
        for way in range(2):
            doc = json.loads(text)
            if way:
                for d in doc["program"]["definitions"].values():
                    for node in d["sites"].values():
                        if node[0] == "prim":
                            node[1] = rng.choice(starts.SEVEN)
            data = json.dumps(doc, ensure_ascii=False).encode("utf-8", "surrogatepass")
            for observer in OBSERVERS:
                outs = [one(m, data, observer) for m in models]
                count += 1
                kinds[f"exit {outs[0]['exit']} {outs[0].get('kind') or ''}"] += 1
                for i in range(1, len(outs)):
                    found = difference(outs[0], outs[i])
                    if found and found[0][0] != "capped":
                        groups[i, found[0]].append((len(data), function.__name__, name, way, found[1][:500], data))
print(f"part {part}: {count} comparisons of {len(models)} models in {time.time() - begin:.0f} s, {sum(map(len, groups.values()))} different, {left} documents not reached; {dict(kinds)}")
for g, items in groups.items():
    s = min(items)
    print(len(items), g, s[1:5])
    print("   ", s[5].decode()[:3000])
