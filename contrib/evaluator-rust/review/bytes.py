"""bytes.py PART PARTS COUNT   a valid document with a byte removed, replaced, added or swapped, or a piece cut or doubled: three ways, ordinary observer."""
import collections, json, random, sys, time
import harness, model
harness.limit_children(4)
part, parts, count = map(int, sys.argv[1:4]); E3 = harness.E3
docs = [open(E3 + f, "rb").read() for f in ("mixed/MixA.json", "mixed/MixB.json")]
extra = [b'"', b",", b":", b"[", b"]", b"{", b"}", b"0", b"1", b"-", b".", b"e", b" ", b"\n", b"\t", b"\\", b"/", b"\x00", b"\x1f", b"\x7f", b"\x80", b"\xc3", b"\xff", "⟨".encode(), b"null", b"true", "\ufeff".encode()]
kinds, bad, t = collections.Counter(), [], time.time()
for i in range(part, count, parts):
    rng = random.Random(f"bytes {i}"); raw = rng.choice(docs); at = rng.randrange(len(raw)); how = rng.choice(("remove", "replace", "add", "swap", "cut", "double"))
    if how == "remove": data = raw[:at] + raw[at + 1:]
    elif how == "replace": data = raw[:at] + rng.choice(extra) + raw[at + 1:]
    elif how == "add": data = raw[:at] + rng.choice(extra) + raw[at:]
    elif how == "swap": data = raw[:at] + raw[at + 1:at + 2] + raw[at:at + 1] + raw[at + 2:]
    elif how == "cut": data = raw[:at]
    else: end = min(len(raw), at + rng.randrange(1, 12)); data = raw[:end] + raw[at:end] + raw[end:]
    name = harness.name_of(data); m = harness.expected(data, "ordinary"); r = harness.rust(data, "ordinary"); o = harness.reference(data, "ordinary", name)
    kinds[r["end"] + (" " + r["kind"] if r["end"] == "refused" else "")] += 1
    for pair, names in (("model/rust", harness.differences(m, r)), ("model/reference", harness.differences(m, o, events=True)), ("rust/reference", harness.differences(r, o))):
        if names: bad.append((i, how, at, pair, names, m.get("text"), r.get("text"), o.get("text")))
print(f"part {part}/{parts}: {sum(kinds.values())} documents, {dict(kinds)}, {len(bad)} differences, {time.time()-t:.0f} s")
for b in bad[:12]: print("DIFF", b)
sys.exit(bool(bad) or not kinds)
