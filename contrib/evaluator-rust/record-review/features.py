"""What a record shows, as a set of short names. A campaign counts them, so that a rare situation that never
came up is seen as missing. It reads the lines of either evaluator."""

import json


def size(n):
    return str(n) if n < 4 else "4 to 9" if n < 10 else "10 to 99" if n < 100 else "100 or more"


def supplier(found, where, value):
    """Whether a value names its payment, its origin or both."""
    names = [name for name in ("paid_event", "origin") if name in value]
    found.add(f"{where}: {' and '.join(names)}")


def of(lines):
    found, events, open_subjects, deepest = set(), 0, 0, 0
    records = [json.loads(line) for line in lines]
    if records[0]["kind"] == "pre-entry":
        return {"one line for a report: " + records[0]["report"]["cause"]}
    last_event = None
    for record in records[:-1]:
        if record["kind"] == "private-event":
            events += 1
            last_event = record
            event, phase = record["event"], record["phase"]
            stop = record["terminal"].get("stop")
            route = record.get("primitive", {}).get("route")
            row = event
            quote = record["fragments"][0] if record["fragments"] else {}
            for name in quote:
                if name.endswith("_price"):
                    row = event + (" on naturals" if "wrong" not in str(quote[name].get("route", "")) and "wrong_kind" not in name else " wrong kind")
            for fragment in record["fragments"]:
                if fragment["phase"] == "Stage" and "route" in fragment:
                    row = f"{event} {fragment['route']}"
            how = "paid" if stop is None else f"refused at {phase} for {stop['axis']}" if "axis" in stop else f"stopped {stop['after']}"
            found.add(f"event {row}: {how}")
            source = record["source"]
            if event == "local":
                kind = ("let" if "let_site" in source else "branch" if "analysis_site" in source else "rule" if "rule" in source else "parameter")
                none = any(k.endswith("_origin") and "origin" in v for k, v in source.items())
                found.add(f"local of a {kind}{' that held a bare none' if none else ''}")
            for name in ("pending_arguments", "pending_primitives", "pending_construction"):
                frames = record.get(name)
                if frames is None:
                    continue
                found.add(f"{name}: {size(len(frames))} open")
                for frame in frames:
                    for operand in frame["completed"]:
                        supplier(found, f"completed in {name}", operand)
                    if frame["activation"] != record["activation"]:
                        found.add(f"{name}: a frame of a caller")
            for operand in source.get("operands", []):
                supplier(found, f"operand of {event}", operand)
            for argument in quote.get("prepayment", []):
                supplier(found, "ready argument", argument)
            for fragment in record["fragments"]:
                name = fragment["phase"]
                if "width_evidence" in fragment:
                    evidence = fragment["width_evidence"]
                    one = lambda x: "one" if x is not None else "many"
                    found.add(f"evidence {event} {evidence['possible_widths']['kind']} {evidence['classification']} S {one(evidence['exact_width'])} D {one(evidence['exact_deficit'])}")
                if name == "PositionCheck":
                    found.add(f"position check: in_range {fragment['in_range']}, {len(fragment['accesses'])} accesses, arity {size(fragment['arity'])}")
                if name == "Stage" and "order_witness" in fragment:
                    witness = fragment["order_witness"]
                    first = witness.get("first_difference", "")
                    found.add(f"witness {witness['method']}" + ("" if witness["method"] == "width" else " equal" if first is None else " at zero" if first == 0 else " above zero"))
                if name == "Stage" and "binary_digits" in fragment:
                    found.add(f"digits of a result: {size(fragment['width'])}")
        else:
            transition = record["transition"]
            if transition == "analysis-enter":
                open_subjects += 1
                deepest = max(deepest, open_subjects)
                found.add("open subjects: " + size(open_subjects))
            elif transition == "analysis-select":
                open_subjects -= 1
                kind = record["selection"]["kind"]
                found.add(f"select {kind} on a {record['subject_header']['kind']}")
                supplier(found, f"subject ({kind})", {"origin" if "origin" in record["subject_origin"] else "paid_event": 1})
                if kind == "branch":
                    found.add(f"branch position {size(record['selection']['position'])}")
            elif transition == "let-extension":
                supplier(found, "let", {name.split("_", 1)[1]: 1 for name in record if name.startswith("initializer_")})
            elif transition == "analysis-subject-cut":
                pass
            elif transition == "rule-selection":
                found.add(f"rules {record['selection']}")
                for entry in record.get("rejected", []):
                    found.add(f"rejected: {entry['failure']['reason']} at depth {size(entry['failure']['payload_depth'])}")
                    found.add(f"rejected at position {size(entry['failing_position'])} with {size(len(entry['discarded_bindings']))} discarded")
                    for row in entry["discarded_bindings"]:
                        found.add("discarded row" + (" with argument_origin" if "argument_origin" in row else ""))
                if "selected" in record:
                    found.add(f"selected rule {size(record['selected']['rule'])}")
                    found.add(f"substitution of {size(len(record['selected']['substitution']))} rows")
                    for row in record["selected"]["substitution"]:
                        found.add(f"row at depth {size(row['payload_depth'])}" + (" with argument_origin" if "argument_origin" in row else ""))
                    for access in record["selected"]["accesses"]:
                        found.add(f"access {access['access']}")
                for argument in record["ready_arguments"]:
                    supplier(found, "ready argument of a ruled call", argument)
    cuts = sum(1 for r in records if r.get("transition") == "analysis-subject-cut")
    stop = last_event["terminal"].get("stop")
    if stop:
        how = "refusal" if "axis" in stop else "stop " + stop["after"]
        found.add(f"{how} with {size(cuts)} subject cuts")
        found.add(f"{how} at event {size(events)}")
        if last_event["event"] == "call":
            ruled = any(r.get("selection") == "unreached" for r in records)
            found.add(f"{how} of a call{' of rules, unreached' if ruled else ''}")
    projection = records[-1]["projection"]
    for name in ("result", "failure", "stop"):
        if name in projection:
            found.add("ending: " + name)
            if name != "stop":
                accesses = records[-1]["private_projection_accesses"]
                found.add(f"{name} with {size(len(accesses))} accesses")
            if name == "failure":
                found.add(f"failure of {size(len(projection['failure']['payload']['arguments']))} arguments with {size(open_subjects)} open subjects")
    context = records[0]["start_context"]
    found.add("context: " + ("canonical_zero" if "canonical_zero" in context else "no canonical_zero"))
    if "meaning_manifest" in context:
        found.add("context: manifest " + str(sorted(set(context["meaning_manifest"]["head_coverage"].values()))))
    return found
