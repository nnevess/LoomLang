"""The event record of edition 3 (E3) of Loom: a third implementation, written from the page alone.

    record(data, observer, limit=200000)
        {"end": "refused", "kind": ...}   the document is refused, so there is no record
        {"lines": [bytes, ...]}           every line of the record without its LF: the private-event and
                                          private-structure lines and the public-projection line, or the
                                          single pre-entry line
        raises TooLong                    more than limit lines, or one of the two bounds below is passed

Sources: EDITION.md of E3 (a number in brackets is a line of it), the contract in descriptor.json ("contract n"),
PROGRAM-INPUT.md ("PI n") and docs/spec/evaluator. C1 to C8 are the open choices of CHOICES.md, where the page is silent
or can be read in two ways, and S1 to S13 its list of places that another sentence settles. No evaluator was run, and no
source or recorded output of one was read, to write this.

model.py reads and checks the document, counts its grounds and applies the screen before entry. It is imported and
left as it is. The run itself is written anew here, because the record needs names, origins and frames.

Nothing here recurses. Calls, operands and values are walked with explicit stacks, so depth costs only memory.
"""

import json
from collections import namedtuple

from model import BUILTIN, Refused, TooLong, bits, check, grounds, read, screen

# Two bounds of this tool, no rules (134, C8). A record that passes one raises TooLong.
ACCESS_LIMIT = 1_000_000        # accesses of the projection, a shared part again at each of its places
BYTE_LIMIT = 2_000_000_000      # bytes in all lines together

ZERO, EMPTY, NONE = ["canonical", "natural-zero"], ["builtin", "empty-tuple"], ["builtin", "none"]  # 65
EXPRESSION = {"add": "max(0,bits(left+right)-C)", "sub": "max(0,bits(max(left-right,0))-C)"}  # 278


class Stop(Exception):
    """The run ends at a refused or interrupted event. Its one argument is the object under terminal.stop."""


class Failed(Exception):
    """No head of the called definition matches. Its arguments are the name of the definition and the values."""


# ---------------------------------------------------------------------------------------------- values


class Value:
    """A value under its name. parts are the values in its slots; tag is [choice, count, alternative] of a case."""

    __slots__ = ("name", "kind", "number", "parts", "tag")

    def __init__(self, name, kind, number=None, parts=(), tag=None):
        self.name, self.kind, self.number, self.parts, self.tag = name, kind, number, parts, tag


# What a site gives (75, 190-193). paid is the event that supplied the value. A bare none has an origin beside it, and
# its paid is the event that supplied the subject of its analysis.
Result = namedtuple("Result", "value paid origin")


def h(value):
    return bits(value.number) if value.kind == "natural" else 1  # 23


def header(value):
    if value.kind == "natural":
        return {"kind": "natural"}
    if value.kind == "tuple":
        return {"kind": "tuple", "arity": len(value.parts)}
    return {"kind": "case", "choice": value.tag[0], "count": value.tag[1], "alternative": value.tag[2]}


def catalogue(p):
    """Every pool label with its value, then the two constants under a rooted label or a name of their own (65)."""
    values = {}
    for label in p.values:  # model.check fills p.values with the parts of a value before the value
        entry = p.pool[label]
        if entry[0] == "n":
            values[label] = Value(label if entry[1] else ZERO, "natural", entry[1])
        elif entry[0] == "t":
            values[label] = Value(label, "tuple", parts=tuple(values[x] for x in entry[1]))
        else:
            values[label] = Value(label, "case", parts=(values[entry[4]],), tag=list(entry[1:4]))
    # The roots are the offered input, every written literal and builtin_pool (descriptor, offer.roots). Another entry
    # of the admission map is no root, and an entry under no root gives no constant its label (C1).
    stack = [p.admissions[p.offered], *p.reserved]
    stack += [node[1] for d in p.definitions.values() for node in d.sites.values() if node[0] == "literal"]
    rooted = set(stack)
    while stack:
        entry = p.pool[stack.pop()]
        for label in entry[1] if entry[0] == "t" else entry[4:]:
            if label not in rooted:
                rooted.add(label)
                stack.append(label)
    empty, none = Value(EMPTY, "tuple"), None
    for label in rooted:
        if p.pool[label] == ("t", ()):
            empty = values[label]
    for label in rooted:
        if p.pool[label][:4] == ("c", "option", 2, 0) and values[label].parts[0] is empty:
            none = values[label]
    return values, empty, none or Value(NONE, "case", parts=(empty,), tag=["option", 2, 0])


# --------------------------------------------------------------------------------- objects of the record


def encode(line):
    """The byte convention (124). Strings compare by code point, which is also the order of their UTF-8 bytes."""
    return json.dumps(line, ensure_ascii=False, sort_keys=True, separators=(",", ":"), check_circular=False).encode()


def place(d, occurrence):
    """A site object (188)."""
    return {"definition": d.name, "occurrence": occurrence, "site": f"{d.name}.{occurrence}"}


def supplied(result, paid, origin):
    """The paid event, or for a bare none its origin in its place, under the names given."""
    return {origin: result.origin} if result.origin else {paid: result.paid}


def start_context(doc, p, values):
    """One flat object (130, 148, 231)."""
    context = {**doc["context"], "offered": doc["offered"], "selection": doc["selection"],
               "choices": {**BUILTIN, **dict(p.declarations)}, "entry": p.entry, "grant": doc["grant"],
               "admitted_input": values[p.admissions[p.offered]].name}
    if any(v.name is ZERO for v in values.values()):  # also a zero that no root reaches (65, S3)
        context["canonical_zero"] = ZERO
    if p.profile == "a3b-pair":
        coverage = {}
        for name, d in p.definitions.items():
            if d.rules is not None:
                # A head without patterns, of a definition without parameters, counts as all variables (C2).
                covered = any(all(levels[0][0] == "var" for levels in patterns) for patterns, _ in d.rules)
                coverage[name] = "all-variable-head" if covered else "coverage-unestablished"
        context["meaning_manifest"] = {
            "head_coverage": coverage,
            "possible_effects": ["unmatched-call"] if "coverage-unestablished" in coverage.values() else []}
    return context


def low_first(number):
    return format(number, "b")[::-1]


def digit(position, index, digits, value):
    return {"position": position, "index": index, "digit": int(digits[index]), "reference": value.name}  # 196


def size_reads(left, right):
    """The digits of a SizePass (261): every index of the wider operand, also for a Sub whose result is zero (C3)."""
    x, y = low_first(left.number), low_first(right.number)
    out = []
    for i in range(max(len(x), len(y))):
        out += [digit(1, i, x, left)] if i < len(x) else []
        out += [digit(2, i, y, right)] if i < len(y) else []
    return out


def order_witness(left, right):
    """295"""
    x, y = low_first(left.number), low_first(right.number)
    if len(x) != len(y):
        return {"method": "width", "widths": [len(x), len(y)], "digit_reads": []}
    reads, first = [], None
    for i in reversed(range(len(x))):
        reads += [{**digit(1, i, x, left), "sweep": "compare"}, {**digit(2, i, y, right), "sweep": "compare"}]
        if x[i] != y[i]:
            first = i
            break
    return {"method": "digits", "first_difference": first, "digit_reads": reads}


def width_evidence(op, left, right, available, where, profile):
    """S and D of E3-b (59) as 278 writes them. S has the ends low and high, and nothing else when it is a set."""
    a, b = bits(left.number), bits(right.number)
    if op == "add":
        kind, low, high = ("set", a + 1, a + 1) if a == b >= 2 else ("set", max(a, b), max(a, b) + 1)
    elif a >= b + 2:
        kind, low, high = "set", a - 1, a
    else:
        kind, low, high = "interval", 1, 1 if a < b else max(1, a - 1) if a == b else a
    least, most = max(0, low - available), max(0, high - available)

    def written(low, high):
        if kind == "interval":
            return {"kind": kind, "lower": low, "upper": high}
        return {"kind": kind, "members": [low] if low == high else [low, high]}

    return {"classification": "sufficient" if most == 0 else "short" if least > 0 else "undetermined",
            "minimum": least, "exact_width": low if low == high else None,
            "exact_deficit": least if least == most else None,
            "possible_widths": written(low, high), "deficit_image": written(least, most),
            "symbolic_deficit": {**where, "C": available, "operands": [left.name, right.name], "profile": profile,
                                 "price_row": op, "expression": EXPRESSION[op]}}


class Frame:
    """An open frame (235): the children of a site, evaluated in written order. view is its object in the record."""

    def __init__(self, act, occurrence, node):
        form = node[0]
        self.act, self.occurrence, self.node = act, occurrence, node
        self.event = node[1] if form == "prim" else form
        # A call, a tuple and a prim write a list of children. A case has one, and a length or a get has them in line.
        self.children = node[2] if form in ("call", "prim") else node[1] if form == "tuple" else \
            node[3:] if form == "case" else node[1:]
        self.stack = "pending_arguments" if form == "call" else \
            "pending_construction" if form in ("tuple", "case") else "pending_primitives"
        self.results, self.completed, self.reads = [], [], []
        self.view = {**place(act.d, occurrence), "activation": act.number, "completed": self.completed}
        if form == "call":
            self.view["target"] = node[1]
        else:
            self.view["event"] = self.event
        if self.stack == "pending_construction":
            self.view["contribution_reads"] = self.reads

    def next(self):
        """The written child to evaluate next, or None after the last one."""
        position = len(self.results)
        if position == len(self.children):
            return None
        self.view.update(position=position + 1, child=self.children[position])
        return self.children[position]

    def take(self, result):
        """A child has returned: a completed operand (191), or for a call a completed argument without site (192)."""
        self.results.append(result)
        position, value = len(self.results), result.value
        done = {"position": position, "reference": value.name, **supplied(result, "paid_event", "origin")}
        if self.event != "call":
            done["site"] = place(self.act.d, self.children[position - 1])
        self.completed.append(done)
        if self.stack == "pending_construction":
            self.reads.append({"access": "argument-contribution", "phase": "OperandObtained", "position": position,
                               "reference": value.name, "contribution": h(value)})  # 195


class Activation:
    """env gives every binder in scope its value and the members of source that a read of it has (243-246)."""

    def __init__(self, d):
        self.d, self.number, self.env = d, None, {}


# ------------------------------------------------------------------------------------------------- run


class Machine:
    def __init__(self, doc, p, observer, limit):
        self.p, self.observer, self.limit, self.lines, self.size = p, observer, limit, [], 0
        self.values, self.empty, self.none = catalogue(p)
        self.envelope = {"batch": doc["batch"], "start": doc["start"], "observer": observer}
        self.context = start_context(doc, p, self.values)
        self.initial = [p.grant["W"], p.grant["C"]]
        self.left, self.paid, self.latest, self.sample = self.initial, [0, 0], [0, 0], None
        self.commits = self.formed = self.activations = 0
        self.visits, self.subjects = {}, []  # subjects are the analyses whose subject still runs
        self.frames = {"pending_arguments": [], "pending_primitives": [], "pending_construction": []}

    def write(self, line):
        line = encode({**self.envelope, **line})
        self.size += len(line)
        if len(self.lines) >= self.limit or self.size > BYTE_LIMIT:
            raise TooLong()
        self.lines.append(line)

    def structure(self, transition, act, occurrence, members):
        """A line between the events (154, 306)."""
        self.write({"kind": "private-structure", "start_context": self.context, "transition": transition,
                    "available": self.left, "committed_prefix": self.commits, "activation": act.number,
                    **place(act.d, occurrence), **members})

    def visit(self, d, occurrence):
        self.visits[d.name, occurrence] = visit = self.visits.get((d.name, occurrence), 0) + 1
        return visit

    # --- one priced event ---

    def event(self, act, d, occurrence, name, source, price, quote, stage,
              pair=False, arithmetic=None, position=None, route=None):
        """One reached event with its line (201-229). Gives the Result of a paid event, or raises Stop.

        price       [w, c]; quote: the members of the Quote fragment beside phase and requested (257)
        stage       called at the Commit only: gives the value and the members of Stage beside phase (280)
        pair        PairCheck instead of WorkCheck (258, 259)
        arithmetic  (op, left, right) for Add and Sub on two naturals: WorkHold and SizePass, and c is known late
        position    the members of a PositionCheck (264)
        route       for Add, Sub and Compare: the route and the kind of result_source of the paid event (299)
        """
        site, visit = place(d, occurrence), self.visit(d, occurrence)
        (W, C), (w, c) = self.left, price
        after = self.p.stop[3] if self.p.stop and self.p.stop[:3] == (d.name, occurrence, visit) else None
        before, value, debit, paid, stop = self.commits, None, None, None, None
        requested, deficits = [w, c], [max(0, w - W), max(0, c - C)]
        fragments, reached, released, refused = [], [], [], None

        def interrupted(outstanding):
            """The stop object of an interrupted event (142, 144)."""
            stage = {"hold": "after_full_hold", "commit": "after_commit"}.get(after)
            return {**site, "visit": visit, "after": after, "phase": "HostStop", "cause": self.p.stop[4],
                    "committed_prefix": self.commits, "committed_pair": self.paid,
                    "outstanding_at_stop": outstanding, **({"scheduled_stage": stage} if stage else {})}

        if after == "before-quote":
            requested = deficits = None
            stop = interrupted([0, 0])  # C4
        else:
            fragments.append({"phase": "Quote", "requested": [w, None] if arithmetic else [w, c], **quote})
            if pair:  # each axis by itself, also when work fails (136, C5)
                fragments.append({"phase": "PairCheck", "work_affordable": w <= W, "construction_affordable": c <= C})
            else:
                fragments.append({"phase": "WorkCheck", "affordable": w <= W})
            if w > W:
                refused = "work"
                if arithmetic:
                    evidence = width_evidence(*arithmetic, C, {**site, "visit": visit}, self.p.profile)
                    fragments[-1].update(size_pass="unreached", width_evidence=evidence)
                    requested[1], deficits[1] = evidence["exact_width"], evidence["exact_deficit"]  # 144
            elif c > C and not arithmetic:
                refused = "construction"
            elif arithmetic:
                reached.append([w, 0])
                fragments += [{"phase": "WorkHold", "pair": [w, 0], "unreserved": [W - w, C]},
                              {"phase": "SizePass", "construction": c, "digit_reads": size_reads(*arithmetic[1:])}]
                if c > C:
                    refused = "construction"
                    released.append([w, 0])
                    fragments += [{"phase": "ConstructionCheck", "affordable": False, "deficit": c - C},
                                  {"phase": "Release", "pair": [w, 0]}]
            if refused:
                check_name = "ConstructionCheck" if released else "PairCheck" if pair else "WorkCheck"
                stop = {**site, "visit": visit, "axis": refused, "phase": check_name,
                        "limiting_scope": self.p.context["scope"]}  # 233
            else:
                reached.append([w, c])
                fragments.append({"phase": "FullHold", "pair": [w, c], "unreserved": [W - w, C - c],
                                  **({"replaces": [w, 0]} if arithmetic else {})})
                if after == "hold":
                    released.append([w, c])
                    fragments += [{"phase": "HostStop", "after": after, "cause": self.p.stop[4],
                                   "outstanding": [w, c]}, {"phase": "Release", "pair": [w, c]}]
                    stop = interrupted([w, c])
                else:
                    self.commits += 1
                    value, members = stage()
                    paid = {**site, "visit": visit, "activation": act.number if act else 1,  # 146
                            "commit_ordinal": self.commits}
                    debit = self.latest = [w, c]
                    self.left, self.paid = [W - w, C - c], [self.paid[0] + w, self.paid[1] + c]
                    fragments += [{"phase": "PositionCheck", **position}] if position else []
                    fragments += [{"phase": "Stage", **members},
                                  {"phase": "Commit", "debit": debit, "paid_event": paid, "publication": members}]
                    if self.p.selection == (d.name, occurrence, visit):
                        self.sample = debit, self.left
                    if after == "commit":
                        stop = interrupted([0, 0])

        line = {"kind": "private-event", "start_context": self.context, **site, "visit": visit,
                "activation": act.number if act else None, "event": name, "source": source,
                "initial": self.initial, "balances_before": [W, C], "requested": requested, "deficits": deficits,
                "settled": self.left, "attempted_debit": debit, "debit_attempted": debit is not None,
                "event_debit": debit or [0, 0], "latest_debit": self.latest,
                "committed_prefix_before": before, "committed_prefix_after": self.commits,
                "committed_pair": self.paid, "fragments": fragments, "holds_reached": reached,
                "holds_released": released, "holds_consumed": [debit] if debit else [], "outstanding": [0, 0],
                "held_account": [], "request_prefix": [], "trail_prefix": [],
                "pending_arguments": self.frames["pending_arguments"],
                "phase": "Commit" if paid else stop["phase"],
                "terminal": {**({"commit": paid} if paid else {}), **({"stop": stop} if stop else {})}}
        if self.frames["pending_primitives"] or after == "before-quote":  # 224
            line["pending_primitives"] = self.frames["pending_primitives"]
        if self.frames["pending_construction"]:  # 225, also at a stop before the quote
            line["pending_construction"] = self.frames["pending_construction"]
        if after == "before-quote":
            line["pending_loops"] = []
        elif route:  # 297
            line["primitive"] = primitive = {"position_check": "unreached", "result_source": "unreached",
                                             "route": "unreached"}
            if paid:
                primitive.update(route=route[0], result_source={"kind": route[1], "reference": value.name})
                if route[0] == "natural-compare":
                    del primitive["position_check"]
            elif arithmetic and not refused:
                primitive["route"] = route[0]
        self.write(line)
        if stop:
            raise Stop(stop)
        return Result(value, paid, None)

    # --- the forms ---

    def leaf(self, act, occurrence, node):
        if node[0] == "literal":
            value = self.values[node[1]]
            source = {"literal": node[1], "reference": value.name}
        else:
            value, source = act.env[act.d.binder[occurrence]]
        return self.event(act, act.d, occurrence, node[0], source, (1, 0), {},
                          lambda: (value, {"reference": value.name}))

    def form(self, kind, number=None, parts=(), tag=None):
        """A formation: a new value with the next number, whatever its contents are (67)."""
        self.formed += 1
        return Value(["formed", self.formed], kind, number, parts, tag)

    def operate(self, frame):
        """The event of a tuple, a case or a primitive whose children have all returned."""
        values, event = [r.value for r in frame.results], frame.event
        source = {"operands": frame.completed}
        if event in ("tuple", "case"):
            j, tag = len(values), None
            if event == "case":
                tag = [frame.node[1], self.context["choices"][frame.node[1]], frame.node[2]]
                source.update(choice=tag[0], count=tag[1], alternative=tag[2])

            def stage():
                made = self.form(event, parts=tuple(values), tag=tag)
                return made, {"header": header(made), "slots": [x.name for x in values], "reference": made.name}

            return self.event(frame.act, frame.act.d, frame.occurrence, event, source,
                              (sum(map(h, values)) + j + 1, j + 1),  # for a case h+2 and 2
                              {"arity": j, "contribution_reads": frame.reads}, stage, pair=True)
        headers = [{"access": "operand-header", "phase": "Quote", "position": i, "reference": x.name,
                    "contribution": h(x), "kind": x.kind, **({"width": h(x)} if x.kind == "natural" else {})}
                   for i, x in enumerate(values, 1)]  # 270
        if event == "length":
            return self.length(frame, source, headers, *values)
        if event == "get":
            return self.get(frame, source, headers, *values)
        return self.binary(frame, source, headers, *values)

    def primitive(self, frame, source, price, quote, stage, **more):
        return self.event(frame.act, frame.act.d, frame.occurrence, frame.event, source, price, quote, stage, **more)

    def binary(self, frame, source, headers, left, right):
        """Add, Sub and Compare (29-30, 36-38, 50-51; quotes 274-276, stages 287-289)."""
        op, none = frame.event, self.none
        if left.kind != "natural" or right.kind != "natural":
            both = [h(left), h(right)]
            name = "b8_price" if op == "compare" else f"wrong_kind_{op}_price"
            quote = {"operand_headers": headers, name: {"route": "wrong-kind", "contributions": both,
                                                        "alpha": sum(both), "R": 0, "T": 0, "gamma": 1}}
            return self.primitive(frame, source, (sum(both) + 1, 0), quote,
                                  lambda: (none, {"construction": 0, "reference": none.name}),
                                  route=("wrong-kind", "admitted-none"))
        x, y = left.number, right.number
        a, b = bits(x), bits(y)
        m, p = max(a, b), bits(2 * (a + b + 2))
        if op == "compare":
            gamma = 1 + 2 * m if a == b else 1
            quote = {"operand_headers": headers, "b8_price": {"route": "natural-compare", "a": a, "b": b, "m": m,
                                                              "p": p, "alpha": a + b, "R": 3, "T": 4 * p,
                                                              "gamma": gamma}}

            def stage():
                made = self.form("case", parts=(self.empty,), tag=["order", 3, 0 if x < y else 1 if x == y else 2])
                return made, {"header": header(made), "slots": [self.empty.name], "reference": made.name,
                              "construction": 2, "order_witness": order_witness(left, right),
                              "payload_source": {"kind": "admitted-empty-tuple", "reference": self.empty.name}}

            return self.primitive(frame, source, (a + b + 3 + 4 * p + gamma, 2), quote, stage, pair=True,
                                  route=("natural-compare", "order-case"))
        number, R = (x + y, m + 1) if op == "add" else (max(x - y, 0), a)
        w, c = a + b + R + 4 * p + 2 * (m + 1), bits(number)
        quote = {"operand_headers": headers, f"natural_{op}_price": {"left_width": a, "right_width": b, "m": m,
                                                                     "p": p, "T": 4 * p, "R": R, "work": w}}

        def stage():
            made = self.form("natural", number)
            return made, {"natural": number, "width": c, "binary_digits": format(number, "b"), "reference": made.name,
                          "accesses": [{"access": "natural-payload", "phase": "Stage", "position": i,
                                        "reference": operand.name} for i, operand in enumerate((left, right), 1)]}

        return self.primitive(frame, source, (w, c), quote, stage, arithmetic=(op, left, right),
                              route=(f"natural-{op}", "constructed-sum" if op == "add" else "constructed-difference"))

    def selected(self, route, kind, value, accesses, more=()):
        """The Stage of a get or a length (290-293): result_source and the same reference beside it."""
        return value, {"route": route, "result_source": {"kind": kind, "reference": value.name},
                       "reference": value.name, "accesses": accesses, **dict(more)}

    def length(self, frame, source, headers, operand):
        quote = {"operand_headers": headers}
        if operand.kind != "tuple":
            return self.primitive(frame, source, (h(operand) + 1, 0), quote,
                                  lambda: self.selected("wrong-kind", "admitted-none", self.none, []))
        j = headers[0]["arity"] = len(operand.parts)  # only here has an operand header the arity (270)
        return self.primitive(frame, source, (1 + bits(j), bits(j)), quote,
                              lambda: self.selected("tuple", "arity", self.form("natural", j), [],
                                                    {"arity": j, "width": bits(j)}), pair=True)

    def get(self, frame, source, headers, operand, index):
        price, quote = (h(operand) + h(index) + 1, 0), {"operand_headers": headers}  # inside this is 2+bits(i)
        if operand.kind != "tuple" or index.kind != "natural":
            return self.primitive(frame, source, price, quote,
                                  lambda: self.selected("wrong-kind", "admitted-none", self.none, []))
        i, j = index.number, len(operand.parts)
        looked = [{"access": "index-value", "phase": "PositionCheck", "position": 2, "reference": index.name,
                   "value": i}] if j > 0 and bits(i) <= bits(j) else []
        check_members = {"arity": j, "tuple": operand.name, "index": index.name, "in_range": i < j,
                         "accesses": looked}
        if i >= j:
            return self.primitive(frame, source, price, quote, position=check_members,
                                  stage=lambda: self.selected("out-of-range", "admitted-none", self.none, []))
        field = operand.parts[i]
        slot = {"access": "field-slot", "phase": "Stage", "position": 1, "index": i, "reference": operand.name,
                "obtained_reference": field.name}
        return self.primitive(frame, source, price, quote, position=check_members,
                              stage=lambda: self.selected("in-range", "field-slot", field, [slot]))

    def bind(self, callee, values):
        """The Stage of the entry and of a call (284): the next activation number and the parameters."""
        self.activations += 1
        callee.number, bindings = self.activations, []
        for name, value in zip(callee.d.parameters, values):
            binding = {"binder": f"{callee.d.name}.{name}", "bound_by_commit": self.commits, "reference": value.name}
            callee.env["p", name] = value, binding
            bindings.append(binding)
        return None, {"activation": callee.number, "definition": callee.d.name, "bindings": bindings}

    def call(self, frame):
        """The event of a call, then for a definition by rules its rule-selection. Gives what runs next."""
        act, occurrence, results = frame.act, frame.occurrence, frame.results
        target = self.p.definitions[frame.node[1]]
        callee, values = Activation(target), [r.value for r in results]
        ready = [{"position": i, "reference": r.value.name, "paid_event": r.paid,
                  **({"origin": r.origin} if r.origin else {})} for i, r in enumerate(results, 1)]  # 193
        source = {"target": target.name, "child_sites": list(frame.children),
                  "formals": [f"{target.name}.{x}" for x in target.parameters]}
        line = {"target": target.name, "ready_arguments": ready}
        try:
            paid = self.event(act, act.d, occurrence, "call", source, (1, 0), {"prepayment": ready},
                              lambda: self.bind(callee, values)).paid
        except Stop as end:
            if target.rules is not None and "axis" in end.args[0]:  # an interrupted call has none (142, S11)
                self.structure("rule-selection", act, occurrence, {**line, "visit": end.args[0]["visit"],
                                                                   "phase": "WorkCheck", "selection": "unreached"})
            raise
        if target.rules is None:
            return paid, callee, target.root
        line.update(visit=paid["visit"], phase="RuleSelection", callee_activation=callee.number,
                    call_commit_ordinal=paid["commit_ordinal"], rejected=[])
        for r, (patterns, body) in enumerate(target.rules):
            accesses, rows, failure = self.head(target, r, patterns, results, callee.number, paid["commit_ordinal"])
            if failure is None:
                self.structure("rule-selection", act, occurrence, {**line, "selection": "matched", "selected": {
                    "rule": r, "body": place(target, body), "accesses": accesses,
                    "substitution": [row for _, _, row in rows]}})
                for name, value, row in rows:
                    callee.env["r", r, name] = value, row
                return paid, callee, body
            line["rejected"].append({"rule": r, "accesses": accesses, **failure,
                                     "discarded_bindings": [row for _, _, row in rows]})
        self.structure("rule-selection", act, occurrence, {**line, "selection": "unmatched", "failure": {
            "definition": target.name, "argument_references": [x.name for x in values], "held": []}})
        raise Failed(target.name, values)

    def head(self, target, r, patterns, results, activation, ordinal):
        """Tries one head (312-315). Gives the accesses, the rows bound so far and the failure, or None."""
        accesses, rows = [], []
        for position, (levels, argument) in enumerate(zip(patterns, results), 1):
            value = argument.value

            def look(access, depth, **more):
                accesses.append({"access": access, "phase": "RuleSelection", "parameter_position": position,
                                 "payload_depth": depth, "reference": value.name, **more})

            def failed(depth, reason, **more):
                return accesses, rows, {"failing_position": position,
                                        "failure": {"payload_depth": depth, "reason": reason, **more}}

            for depth, level in enumerate(levels):
                if level[0] == "var":  # the last level of its pattern, no access; argument_origin at any depth (C7)
                    row = {"binder": f"{target.name}.r{r}.{level[1]}", "reference": value.name, "rule": r,
                           "parameter_position": position, "payload_depth": depth, "activation": activation,
                           "bound_at_prefix": ordinal, "argument_reference": argument.value.name,
                           "argument_paid_event": argument.paid,
                           **({"argument_origin": argument.origin} if argument.origin else {})}
                    rows.append((level[1], value, row))
                    break
                _, name, number, held = level
                look("pattern-header", depth, header=header(value))
                if value.kind != "case":
                    return failed(depth, "non-case")
                expected = [name, self.context["choices"][name], number]
                if value.tag != expected:
                    return failed(depth, "different-tag", expected=expected, observed=value.tag)
                payload = value.parts[0]
                look("pattern-payload-reference", depth, obtained_reference=payload.name)
                value = payload
                if not held:
                    look("empty-payload-header", depth + 1, header=header(value))
                    if value.kind != "tuple" or value.parts:
                        return failed(depth + 1, "non-empty-payload")
        return accesses, rows, None

    def extend(self, act, occurrence, result):
        """let-extension (158), and the members that a read of the binder has (244)."""
        binding = {"binder": f"{act.d.name}.{occurrence}", "let_site": place(act.d, occurrence),
                   "bound_at_prefix": self.commits, "reference": result.value.name,
                   **supplied(result, "initializer_paid_event", "initializer_origin")}
        self.structure("let-extension", act, occurrence, binding)
        act.env["l", occurrence] = result.value, {**binding, "activation": act.number}

    def enter(self, act, occurrence, node):
        members = {"visit": self.visit(act.d, occurrence), "choice": [node[2], self.context["choices"][node[2]]],
                   "subject_site": place(act.d, node[1]), "subject_prefix_before": self.commits}  # 159
        self.structure("analysis-enter", act, occurrence, members)
        self.subjects.append((act, occurrence, members))

    def select(self, result):
        """analysis-select (160). Gives the body that runs next and None, or None and the bare none."""
        act, occurrence, members = self.subjects.pop()
        subject, arms, otherwise = result.value, act.d.sites[occurrence][3], act.d.sites[occurrence][4]
        came = result.origin or result.paid
        accesses = [{"access": "subject-header", "phase": "AnalysisSelection", "reference": subject.name}]
        body = answer = None
        if subject.kind != "case" or subject.tag[:2] != members["choice"]:
            selection = {"kind": "Q-CaseNone", "reference": self.none.name}
            origin = {**place(act.d, occurrence), "visit": members["visit"], "activation": act.number,
                      "origin": "Q-CaseNone"}
            answer = Result(self.none, result.paid, origin)
        else:
            for i, (number, body) in enumerate(arms):
                if number == subject.tag[2]:
                    payload = subject.parts[0]
                    accesses.append({"access": "payload-reference", "phase": "AnalysisSelection",
                                     "reference": subject.name, "obtained_reference": payload.name})
                    binding = {"binder": f"{act.d.name}.{occurrence}.b{i}", "reference": payload.name,
                               "activation": act.number, "analysis_site": place(act.d, occurrence),
                               "analysis_visit": members["visit"], "branch_position": i,
                               "bound_at_prefix": self.commits, "subject_reference": subject.name,
                               "subject_origin": came}  # 311
                    act.env["b", occurrence, i] = payload, binding
                    selection = {"kind": "branch", "position": i, "binding": binding,  # from zero (S1)
                                 "body": place(act.d, body)}
                    break
            else:
                body = otherwise
                selection = {"kind": "else", "body": place(act.d, body)}
        self.structure("analysis-select", act, occurrence, {
            **members, "accesses": accesses, "selection": selection, "subject_header": header(subject),
            "subject_origin": came, "subject_reference": subject.name})
        return body, answer

    # --- the run ---

    def evaluate(self, act, occurrence):
        """The result of a site. waiting holds what a result goes back to, the innermost last."""
        waiting, result = [], None
        while True:
            if result is None:  # go into the site
                node = act.d.sites[occurrence]
                if node[0] in ("local", "literal"):
                    result = self.leaf(act, occurrence, node)
                elif node[0] == "let":
                    waiting.append(("let", act, occurrence))
                    occurrence = node[1]
                elif node[0] == "case_of":
                    self.enter(act, occurrence, node)
                    waiting.append(("analysis", act, None))
                    occurrence = node[1]
                else:
                    frame = Frame(act, occurrence, node)
                    if frame.children:
                        self.frames[frame.stack].append(frame.view)
                        waiting.append(("frame", frame, None))
                        occurrence = frame.next()
                    else:  # the empty tuple
                        result = self.operate(frame)
                continue
            if not waiting:
                return result
            kind, owner, site = waiting.pop()
            if kind == "let":
                self.extend(owner, site, result)
                act, occurrence, result = owner, owner.d.sites[site][2], None
            elif kind == "analysis":
                act = owner
                occurrence, result = self.select(result)
            elif kind == "call":  # the Commit of the call, no origin, also for a bare none (75, S4)
                result = Result(result.value, owner, None)
            else:
                owner.take(result)
                act, occurrence, result = owner.act, owner.next(), None
                if occurrence is not None:
                    waiting.append((kind, owner, None))
                    continue
                self.frames[owner.stack].pop()  # closed before its own event (235, C6)
                if owner.event == "call":
                    paid, act, occurrence = self.call(owner)
                    waiting.append(("call", paid, None))
                else:
                    result = self.operate(owner)

    def run(self):
        p = self.p
        d, value = p.definitions[p.entry], self.values[p.admissions[p.offered]]
        first = Activation(d)
        try:
            source = {"binder": f"{d.name}.{d.parameters[0]}", "handle": p.offered, "reference": value.name}
            self.event(None, d, "entry", "entry", source, (1, 0), {}, lambda: self.bind(first, [value]))
            answer = self.evaluate(first, d.root).value
            self.project("result", [answer], lambda: shown(answer))
        except Stop as end:
            stop, = end.args
            for act, occurrence, members in reversed(self.subjects):  # innermost first (161)
                self.structure("analysis-subject-cut", act, occurrence, {**members, "stop": stop})
            self.project("stop", [], lambda: {k: stop[k] for k in ("axis", "cause") if k in stop})
        except Failed as end:  # no subject-cut on a failure (81)
            definition, arguments = end.args
            self.project("failure", arguments, lambda: {"held": [], "payload": {
                "definition": definition, "arguments": [shown(x) for x in arguments]}})
        return self.lines

    def project(self, outcome, values, content):
        """The last line (130, 317)."""
        accesses = looks(values, {"phase": "Projection", "observer": self.observer}, outcome == "failure")
        projection = {"public_actions": [], "later_readable_state": {}, outcome: content()}
        if self.observer == "linked-exact":
            projection["selected_debit"], projection["available"] = self.sample or ([0, 0], self.left)
        self.write({"kind": "public-projection", "projection": projection, "private_projection_accesses": accesses})


# ---------------------------------------------------------------------------------------- the projection


def looks(values, common, numbered):
    """The accesses of the answer or of all failure arguments: the text's order, with a shared part again at each of
    its places (130)."""
    out = []
    for i, value in enumerate(values, 1):
        more, stack = {**common, "failure_argument": i} if numbered else common, [value]
        while stack:
            item = stack.pop()
            if len(out) == ACCESS_LIMIT:
                raise TooLong()
            if isinstance(item, dict):
                out.append(item)
            elif item.kind == "natural":
                out.append({"access": "natural-payload", "reference": item.name, **more})
            else:
                out.append({"access": "construction-header", "reference": item.name, **more})
                for position in range(len(item.parts), 0, -1):
                    part = item.parts[position - 1]
                    stack += [part, {"access": "construction-slot", "reference": item.name, "position": position,
                                     "obtained_reference": part.name, **more}]
    return out


def shown(value):
    """A natural as a JSON number, anything else as its text (130)."""
    if value.kind == "natural":
        return value.number
    out, stack = [], [value]
    while stack:
        item = stack.pop()
        if isinstance(item, str):
            out.append(item)
        elif item.kind == "natural":
            out.append(str(item.number))
        elif item.kind == "case":
            out.append(f"{item.tag[0]}.{item.tag[2]}(")
            stack += [")", item.parts[0]]
        else:
            out.append("⟨")
            stack.append("⟩")
            for position in range(len(item.parts) - 1, -1, -1):
                stack += [item.parts[position], ","] if position else [item.parts[position]]
    return "".join(out)


# --------------------------------------------------------------------------------------------- record


def record(data, observer, limit=200000):
    """The record of one purchase of the document in data, for the observer "ordinary" or "linked-exact"."""
    if observer not in ("ordinary", "linked-exact"):
        raise ValueError(observer)
    try:
        doc = read(data)
        p = check(doc)
        found = grounds(p, observer)
        if len(found) > 1:
            raise Refused("grounds", len(found))
        if not found:
            screen(p)
    except Refused as refusal:
        return {"end": "refused", "kind": refusal.kind}
    if found:  # exactly one ground: its report is the whole record (91)
        category, cause, locus, extras = found[0]
        report = {"category": category, "cause": cause, "detail": cause, "phase": "pre-entry", "locus": locus,
                  "subject": {"kind": "program", "program": p.context["program"]}, **extras}
        if limit < 1:
            raise TooLong()
        return {"lines": [encode({"batch": doc["batch"], "start": doc["start"], "observer": observer,
                                  "kind": "pre-entry", "report": report})]}
    return {"lines": Machine(doc, p, observer, limit).run()}
