"""stored.py     the reviewer's own counts over the stored records of the edition, for RECORD-QUESTIONS.md.

It reads records.jsonl.gz, the documents and expected.jsonl of compiler/m2/editions/E3/tests, and runs no program."""

import collections
import gzip
import json

import both

TESTS = both.ROOT + "/compiler/m2/editions/E3/tests/"
ZERO = ["canonical", "natural-zero"]
RECORDS = [(name, observer, [json.loads(line) for line in text.split("\n") if line])
           for name, observer, text in map(json.loads, gzip.open(TESTS + "records.jsonl.gz"))]
DOCUMENTS = {name: json.load(open(f"{TESTS}documents/{name}.json")) for name, _, _ in RECORDS}


def value(document, label):
    """The natural of a pool entry, or None."""
    entry = document["pool"][label]
    if isinstance(entry, int):
        return entry
    return int(entry[2][::-1], 2) if entry[0] == "natural" else None


def called(document):
    """The definitions that a chain of calls from the entry reaches."""
    found, stack = set(), [document["program"]["entry"]]
    while stack:
        name = stack.pop()
        if name not in found:
            found.add(name)
            stack += [site[1] for site in document["program"]["definitions"][name]["sites"].values() if site[0] == "call"]
    return found


def reached(document, *ways):
    """The pool entries that the roots reach. ways: input, called, uncalled, builtin_pool; without any, all four."""
    stack = [document["admissions"][document["offered"][0]]] if not ways or "input" in ways else []
    stack += document["builtin_pool"] if not ways or "builtin_pool" in ways else []
    for name, definition in document["program"]["definitions"].items():
        if not ways or ("called" if name in called(document) else "uncalled") in ways:
            stack += [site[1] for site in definition["sites"].values() if site[0] == "literal"]
    found = set()
    while stack:
        label = stack.pop()
        if label not in found:
            found.add(label)
            entry = document["pool"][label]
            if isinstance(entry, list):
                stack += entry[1] if entry[0] == "tuple" else [entry[4]] if entry[0] == "case" else []
    return found


def show(title, counts):
    print(title)
    for what, n in sorted(counts.items(), key=str):
        print(f"  {n:4} {', '.join(map(str, what))}")


def contexts():
    """Questions 1, 2 and 3."""
    first, second, third = collections.Counter(), collections.Counter(), collections.Counter()
    for name, _, lines in RECORDS:
        if "start_context" not in lines[0]:
            continue
        context, document = lines[0]["start_context"], DOCUMENTS[name]
        offered = document["admissions"][document["offered"][0]]
        first["its label" if context["admitted_input"] == offered else "the canonical zero" if context["admitted_input"] == ZERO and value(document, offered) == 0 else "OTHER", ] += 1
        zeros = {label for label in document["pool"] if value(document, label) == 0}
        second["canonical_zero" in context and "member canonical_zero" or "no member", "no zero in the pool" if not zeros else "a root reaches the zero" if zeros & reached(document) else "no root reaches the zero"] += 1
        ruled = [name for name, d in document["program"]["definitions"].items() if "rules" in d]
        manifest = context.get("meaning_manifest")
        assert manifest is None or sorted(manifest["head_coverage"]) == sorted(ruled)
        third[context["descriptors"]["profile"], "no manifest" if manifest is None else "a manifest with an empty head_coverage" if not ruled else "a manifest that names every ruled definition"
              + (", one of them never called" if set(ruled) - called(document) else "")] += 1
    show("1. admitted_input is", first)
    show("2. canonical_zero", second)
    show("3. meaning_manifest", third)


def constants():
    """Question 5: records in which a rule makes or hands on a constant while the pool has an equal entry."""
    def uses(x):
        if isinstance(x, dict):
            if x.get("kind") in ("admitted-none", "admitted-empty-tuple", "Q-CaseNone") and "reference" in x:
                yield x["kind"], x["reference"]
            for v in x.values():
                yield from uses(v)
        elif isinstance(x, list):
            for v in x:
                yield from uses(v)
    counts, records = collections.Counter(), collections.Counter()
    for name, observer, lines in RECORDS:
        document, found = DOCUMENTS[name], set()
        pool = document["pool"]
        empty = [label for label, e in pool.items() if e == ["tuple", []]]
        none = [label for label, e in pool.items() if isinstance(e, list) and e[0] == "case" and e[1] == "option" and e[3] == 0 and e[4] in empty]
        for line in lines:
            for kind, reference in uses(line):
                equal = empty if kind == "admitted-empty-tuple" else none
                if equal:
                    by = next((way for way in ("input", "called", "uncalled", "builtin_pool") if reached(document, way) & set(equal)), "no root")
                    found.add((kind == "Q-CaseNone", "the label" if reference in equal else "the built-in name", by))
        if found and observer == "ordinary":
            alone = all(analysis for analysis, _, _ in found)
            records["only in the none of an analysis" if alone else "in an event that pays",] += 1
            for how, by in {(how, by) for analysis, how, by in found if alone or not analysis}:
                counts[how, "reached first by: " + by, "only the none of an analysis" if alone else ""] += 1
    show("5. (ordinary) an equal entry is in the pool, and the record has", counts)
    show("5. the same by record, each counted once", records)


def projections():
    """Question 6."""
    counts = collections.Counter()
    for _, observer, lines in RECORDS:
        if lines[-1]["kind"] == "public-projection":
            p, reads = lines[-1]["projection"], lines[-1]["private_projection_accesses"]
            end = "result" if "result" in p else "failure" if "failure" in p else "cut" if "axis" in p["stop"] else "stop of the schedule"
            counts[observer, end, "accesses" if reads else "no access"] += 1
    show("6. the last line of", counts)


def positions():
    """Question 7: every place that has a member `position`, and the least number there."""
    branches, places, reports = collections.Counter(), collections.defaultdict(list), collections.Counter()

    def walk(x, path):
        if isinstance(x, dict):
            if "position" in x:
                places[path].append(x["position"])
            for name, v in x.items():
                walk(v, f"{path}/{name}")
        elif isinstance(x, list):
            for v in x:
                walk(v, path + "[]")
    for name, observer, lines in RECORDS:
        for line in lines:
            walk(line, line["kind"])
            if "position" in line.get("report", {}):
                reports[name, line["report"]["cause"], line["report"]["position"]] += 1
            if line.get("transition") == "analysis-select" and line["selection"]["kind"] == "branch":
                chosen = line["selection"]
                branches[observer, "equal to branch_position" if chosen["position"] == chosen["binding"]["branch_position"] else "OTHER", "zero" if chosen["position"] == 0 else "above zero"] += 1
    show("7. position of a chosen branch", branches)
    print("   places with a member position, how often, and the least number")
    for path, numbers in sorted(places.items()):
        print(f"  {len(numbers):5} {min(numbers)} {path}")
    show("   the position of a report", reports)


def refusals():
    """Question 8: the refusals by their ending, and those with the words that run.py looks for."""
    endings, words = collections.Counter(), collections.Counter()
    for row in map(json.loads, open(TESTS + "expected.jsonl", encoding="utf-8")):
        for answer in row["answers"].values():
            if answer["exit"] == 2:
                endings[answer["ending"],] += 1
                words[answer["ending"], "analysis as a live primitive operand" in answer["words"]] += 1
    show("8. refusals", endings)
    show("   and whether their words have \"analysis as a live primitive operand\"", words)


if __name__ == "__main__":
    print(len(RECORDS), "stored records of", len(DOCUMENTS), "documents")
    contexts()
    constants()
    projections()
    positions()
    refusals()
