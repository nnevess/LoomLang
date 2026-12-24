"""A model of edition 3 of Loom, written by the reviewer from the edition's rules alone.

It is a third implementation beside the Rust evaluator and the OCaml reference, made to say what each
document should give before either of them is asked. It was written before the reviewer opened the Rust
sources or the author's generator. Sources: EDITION.md and descriptor.json of E3, PROGRAM-INPUT.md (PI),
and the pages of docs/spec/evaluator.

    judge(data, observer) -> dict   the expected outcome of the document bytes for one observer

Outcomes: {"end": "returned" | "cut" | "interrupted" | "failed" | "report" | "refused", ...}.
Every call also collects the names of the rules it met in TAGS (a set, cleared by the caller).
"""

import sys

sys.setrecursionlimit(1_000_000)
sys.set_int_max_str_digits(0)

TAGS = set()
BUILTIN = {"option": 2, "order": 3, "truth": 2}
MARKS = ".(),⟨⟩"


def tag(*names):
    TAGS.update(names)


class Refused(Exception):
    """The document is refused. kind: reader, document, walk, grounds, screen."""

    def __init__(self, kind, why):
        super().__init__(f"{kind}: {why}")
        self.kind, self.why = kind, why


class TooLong(Exception):
    pass


def document_error(why):
    tag("doc." + why)
    raise Refused("document", why)


# ---------------------------------------------------------------------------------------------- reader


def read(data):
    """PI "The document": objects, arrays, strings without escapes, canonical naturals, null."""
    try:
        text = data.decode("utf-8", "strict")
    except UnicodeDecodeError:
        tag("reader.utf-8")
        raise Refused("reader", "utf-8")
    n, i = len(text), 0

    def fail(why):
        tag("reader." + why)
        raise Refused("reader", why)

    def space(i):
        while i < n and text[i] in " \t\r\n":
            i += 1
        return i

    def string(i):
        end = i + 1
        while True:
            if end >= n:
                fail("unterminated string")
            c = text[end]
            if c == '"':
                return text[i + 1:end], end + 1
            if c == "\\":
                fail("escape")
            if ord(c) < 0x20:
                fail("control character")
            end += 1

    def scalar(i):
        c = text[i]
        if c == '"':
            return string(i)
        if "0" <= c <= "9":
            end = i
            while end < n and "0" <= text[end] <= "9":
                end += 1
            if c == "0" and end > i + 1:
                fail("leading zero")
            if end < n and text[end] in ".eE":
                fail("not a natural")
            return int(text[i:end]), end
        if text.startswith("null", i):
            return None, i + 4
        fail("not a permitted value")

    # An explicit stack: [container, pending name or None]
    stack, i = [], space(0)
    if i >= n:
        fail("empty")
    value = None
    state = "value"
    while True:
        i = space(i)
        if state == "value":
            if i >= n:
                fail("ends early")
            c = text[i]
            if c in "{[":
                if len(stack) == 64:
                    fail("more than 64 open")
                stack.append([{} if c == "{" else [], None])
                if len(stack) == 64:
                    tag("reader.64 open containers accepted")
                i = space(i + 1)
                if i < n and text[i] == ("}" if c == "{" else "]"):
                    i += 1
                    value = stack.pop()[0]
                    state = "after"
                elif c == "{":
                    state = "name"
                continue
            value, i = scalar(i)
            state = "after"
        elif state == "name":
            if i >= n or text[i] != '"':
                fail("member name")
            name, i = string(i)
            if name in stack[-1][0]:
                fail("repeated member")
            stack[-1][1] = name
            i = space(i)
            if i >= n or text[i] != ":":
                fail("colon")
            i += 1
            state = "value"
        else:
            if not stack:
                if i < n:
                    fail("trailing input")
                return value
            container, name = stack[-1]
            if isinstance(container, dict):
                container[name] = value
            else:
                container.append(value)
            if i >= n:
                fail("ends early")
            c = text[i]
            i += 1
            if c == ",":
                state = "name" if isinstance(container, dict) else "value"
            elif c == ("}" if isinstance(container, dict) else "]"):
                value = stack.pop()[0]
            else:
                fail("delimiter")


# -------------------------------------------------------------------------------------------- document


def is_nat(x):
    return isinstance(x, int) and not isinstance(x, bool)


def is_str(x):
    return isinstance(x, str)


def members(value, required, optional, what):
    if not isinstance(value, dict):
        document_error(what + " is not an object")
    for name in value:
        if name not in required and name not in optional:
            document_error(what + " has another member")
    for name in required:
        if name not in value:
            document_error(what + " lacks a member")


def proper(name, what):
    if not is_str(name):
        document_error(what + " is not a string")
    if name == "":
        document_error(what + " is empty")
    if "." in name:
        document_error(what + " has a dot")


class Program:
    pass


def check(doc):
    """E3-a. Raises Refused("document", ...) or returns the resolved program."""
    p = Program()
    members(doc, ["batch", "start", "context", "pool", "admissions", "offered", "grant", "declarations",
                  "program", "selection", "builtin_pool"], [], "document")
    for name in ("batch", "start"):
        if not is_str(doc[name]):
            document_error("label is not a string")
    context = doc["context"]
    members(context, ["admission", "admission_map", "build", "descriptors", "export", "program", "schedule",
                      "scope"], [], "context")
    for name in ("admission", "admission_map", "build", "export", "program", "scope"):
        if not is_str(context[name]):
            document_error("context member is not a string")
    members(context["descriptors"], ["canonical", "hash", "profile"], [], "descriptors")
    for name in ("canonical", "hash", "profile"):
        if not is_str(context["descriptors"][name]):
            document_error("descriptor is not a string")
    p.profile = context["descriptors"]["profile"]
    if p.profile not in ("a3a-pair", "a3b-pair"):
        raise Refused("other profile", p.profile)
    if context["export"] != "b":
        document_error("export")
    if context["scope"] != "serial-root":
        document_error("scope")
    p.context, p.export = context, "b"

    # The pool.
    pool = doc["pool"]
    if not isinstance(pool, dict):
        document_error("pool is not an object")
    p.pool = {}
    for label, entry in pool.items():
        if is_nat(entry):
            p.pool[label] = ("n", entry)
        elif isinstance(entry, list) and entry and entry[0] == "natural":
            if len(entry) != 3 or not is_nat(entry[1]) or not is_str(entry[2]):
                document_error("binary natural shape")
            width, digits = entry[1], entry[2]
            if width < 1 or len(digits) != width:
                document_error("binary natural width")
            if any(c not in "01" for c in digits):
                document_error("binary natural digit")
            if width > 1 and digits[-1] != "1":
                document_error("binary natural high zero")
            p.pool[label] = ("n", int(digits[::-1], 2))
            tag("pool.binary natural")
        elif isinstance(entry, list) and entry and entry[0] == "tuple":
            if len(entry) != 2 or not isinstance(entry[1], list) or not all(map(is_str, entry[1])):
                document_error("pool tuple shape")
            p.pool[label] = ("t", tuple(entry[1]))
        elif isinstance(entry, list) and entry and entry[0] == "case":
            if len(entry) != 5 or not is_str(entry[1]) or not is_nat(entry[2]) or not is_nat(entry[3]) \
                    or not is_str(entry[4]):
                document_error("pool case shape")
            p.pool[label] = ("c", entry[1], entry[2], entry[3], entry[4])
        else:
            document_error("pool entry form")
    for entry in p.pool.values():
        for child in children(entry):
            if child not in p.pool:
                document_error("dangling pool reference")
    # Acyclic, then unique content. Content is compared through canonical numbers of the children.
    order, colour = [], {}
    for start in p.pool:
        if start in colour:
            continue
        colour[start] = 1
        stack = [(start, iter(children(p.pool[start])))]
        while stack:
            label, rest = stack[-1]
            for child in rest:
                if colour.get(child) == 1:
                    document_error("cyclic pool")
                if child not in colour:
                    colour[child] = 1
                    stack.append((child, iter(children(p.pool[child]))))
                    break
            else:
                colour[label] = 2
                order.append(label)
                stack.pop()
    p.values, content = {}, {}
    for label in order:
        entry = p.pool[label]
        if entry[0] == "n":
            value = entry[1]
            key = ("n", value)
        elif entry[0] == "t":
            value = ("t", tuple(p.values[c] for c in entry[1]))
            key = ("t", tuple(id(p.values[c]) if not is_nat(p.values[c]) else ("n", p.values[c]) for c in entry[1]))
        else:
            value = ("c", entry[1], entry[2], entry[3], p.values[entry[4]])
            held = p.values[entry[4]]
            key = ("c", entry[1], entry[2], entry[3], id(held) if not is_nat(held) else ("n", held))
        if key in content:
            document_error("pool content twice")
        content[key] = label
        p.values[label] = value

    # Admissions, offered handles, reserved roots.
    if not isinstance(doc["admissions"], dict):
        document_error("admissions is not an object")
    for label in doc["admissions"].values():
        if not is_str(label):
            document_error("admission is not a string")
        if label not in p.pool:
            document_error("dangling admission")
    p.admissions = doc["admissions"]
    offered = doc["offered"]
    if not isinstance(offered, list) or len(offered) != 1 or not is_str(offered[0]):
        document_error("offered is not one handle")
    p.offered = offered[0]
    if not isinstance(doc["builtin_pool"], list) or not all(map(is_str, doc["builtin_pool"])):
        document_error("builtin_pool is not a list of labels")
    for label in doc["builtin_pool"]:
        if label not in p.pool:
            document_error("dangling builtin_pool label")
    p.reserved = doc["builtin_pool"]

    grant = doc["grant"]
    members(grant, [], ["W", "C"], "grant")
    for amount in grant.values():
        if not is_nat(amount):
            document_error("grant is not a natural")
    p.grant = grant

    declarations = doc["declarations"]
    if isinstance(declarations, dict):
        pairs = list(declarations.items())
        tag("doc.declarations as an object")
    elif isinstance(declarations, list):
        pairs = []
        for pair in declarations:
            if not isinstance(pair, list) or len(pair) != 2:
                document_error("declaration shape")
            pairs.append(tuple(pair))
    else:
        document_error("declarations form")
    for name, count in pairs:
        if not is_str(name) or not is_nat(count):
            document_error("declaration shape")
        if any(c in MARKS for c in name):
            document_error("declared name has a mark")
    p.declarations = pairs

    selection = doc["selection"]
    if not isinstance(selection, list) or len(selection) != 3 or not is_str(selection[0]) \
            or not is_str(selection[1]) or not is_nat(selection[2]):
        document_error("selection shape")
    p.selection = tuple(selection)

    program(p, doc["program"])
    schedule(p, context["schedule"])
    return p


def children(entry):
    return entry[1] if entry[0] == "t" else entry[4:5] if entry[0] == "c" else ()


def program(p, written):
    members(written, ["entry", "definitions"], [], "program")
    if not isinstance(written["definitions"], dict):
        document_error("definitions is not an object")
    p.definitions, p.entry = {}, written["entry"]
    for name, definition in written["definitions"].items():
        proper(name, "definition name")
        members(definition, ["parameters", "sites"], ["root", "rules"], "definition")
        if ("root" in definition) == ("rules" in definition):
            document_error("root or rules")
        d = Program()
        d.name, d.parameters = name, definition["parameters"]
        if not isinstance(d.parameters, list):
            document_error("parameters is not a list")
        for parameter in d.parameters:
            proper(parameter, "parameter")
            if parameter == "entry":
                document_error("parameter named entry")
        if len(set(d.parameters)) != len(d.parameters):
            document_error("parameters repeat")
        if not isinstance(definition["sites"], dict):
            document_error("sites is not an object")
        d.sites = {}
        for site, node in definition["sites"].items():
            proper(site, "site name")
            if site == "entry":
                document_error("site named entry")
            if site in d.parameters:
                document_error("parameter has the name of a site")
            d.sites[site] = syntax(node)
        d.rules, d.root = None, None
        if "root" in definition:
            if not is_str(definition["root"]):
                document_error("root is not a string")
            d.root = definition["root"]
        else:
            if not isinstance(definition["rules"], list):
                document_error("rules is not a list")
            d.rules = []
            for rule in definition["rules"]:
                members(rule, ["patterns", "body"], [], "rule")
                if not isinstance(rule["patterns"], list) or not is_str(rule["body"]):
                    document_error("rule shape")
                d.rules.append(([pattern(x) for x in rule["patterns"]], rule["body"]))
        p.definitions[name] = d
    if not is_str(p.entry) or p.entry not in p.definitions:
        document_error("no entry definition")
    entry = p.definitions[p.entry]
    if entry.rules is not None:
        document_error("ruled entry")
    if len(entry.parameters) != 1:
        document_error("entry is not unary")
    for d in p.definitions.values():
        tree(p, d)


def syntax(node):
    """The written form of one site, without looking at names."""
    if not isinstance(node, list) or not node or not is_str(node[0]):
        document_error("site form")
    form, rest = node[0], node[1:]

    def shape(ok):
        if not ok:
            document_error("site shape")

    if form in ("local", "literal"):
        shape(len(rest) == 1 and is_str(rest[0]))
        return (form, rest[0])
    if form == "let":
        shape(len(rest) == 2 and all(map(is_str, rest)))
        return (form, *rest)
    if form == "call":
        shape(len(rest) == 2 and is_str(rest[0]) and isinstance(rest[1], list) and all(map(is_str, rest[1])))
        if not rest[1]:
            document_error("nullary call")
        return (form, rest[0], tuple(rest[1]))
    if form == "tuple":
        shape(len(rest) == 1 and isinstance(rest[0], list) and all(map(is_str, rest[0])))
        return (form, tuple(rest[0]))
    if form == "case":
        shape(len(rest) == 3 and is_str(rest[0]) and is_nat(rest[1]) and is_str(rest[2]))
        return (form, *rest)
    if form == "case_of":
        shape(len(rest) == 4 and is_str(rest[0]) and is_str(rest[1]) and isinstance(rest[2], list)
              and (rest[3] is None or is_str(rest[3])))
        arms = []
        for arm in rest[2]:
            shape(isinstance(arm, list) and len(arm) == 2 and is_nat(arm[0]) and is_str(arm[1]))
            arms.append(tuple(arm))
        return (form, rest[0], rest[1], tuple(arms), rest[3])
    if form == "prim":
        shape(len(rest) == 2 and is_str(rest[0]) and isinstance(rest[1], list) and len(rest[1]) == 2
              and all(map(is_str, rest[1])))
        if rest[0] not in ("add", "sub", "compare"):
            document_error("primitive outside the edition")
        return (form, rest[0], tuple(rest[1]))
    if form == "length":
        shape(len(rest) == 1 and is_str(rest[0]))
        return (form, rest[0])
    if form == "get":
        shape(len(rest) == 2 and all(map(is_str, rest)))
        return (form, *rest)
    document_error("site form outside the edition")


def pattern(written):
    """A list from the outside in: constructors, then a variable or a bare constructor."""
    levels = []
    while True:
        if not isinstance(written, list) or not written or not is_str(written[0]):
            document_error("pattern form")
        if written[0] == "var":
            if len(written) != 2:
                document_error("pattern form")
            proper(written[1], "pattern variable")
            levels.append(("var", written[1]))
            return levels
        if written[0] != "con" or len(written) != 4 or not is_str(written[1]) or not is_nat(written[2]) \
                or not isinstance(written[3], list):
            document_error("pattern form")
        if len(written[3]) > 1:
            document_error("pattern with several children")
        levels.append(("con", written[1], written[2], len(written[3])))
        if not written[3]:
            return levels
        written = written[3][0]


def tree(p, d):
    """One path to every site from one root; scopes; references. Fills d.binder for every local."""
    d.binder, d.parent = {}, {}
    seen = set()
    roots = []
    if d.rules is None:
        roots.append((d.root, {("p", x): f"{d.name}.{x}" for x in d.parameters}))
    else:
        for i, (patterns, body) in enumerate(d.rules):
            scope = {}
            for levels in patterns:
                if levels[-1][0] == "var":
                    scope[("r", i, levels[-1][1])] = f"{d.name}.r{i}.{levels[-1][1]}"
            roots.append((body, scope))
    work = [(site, scope) for site, scope in reversed(roots)]
    while work:
        site, scope = work.pop()
        if site not in d.sites:
            document_error("dangling site")
        if site in seen:
            document_error("site with two paths")
        seen.add(site)
        node = d.sites[site]
        form = node[0]
        if form == "local":
            found = [binder for binder, name in scope.items() if name == node[1]]
            if not found:
                document_error("local out of scope")
            if len(found) > 1:
                document_error("ambiguous local")
            d.binder[site] = found[0]
            tag("scope." + {"p": "parameter", "l": "let", "b": "arm", "r": "rule variable"}[found[0][0]])
        elif form == "literal":
            if node[1] not in p.pool:
                document_error("dangling literal")
        elif form == "let":
            work.append((node[2], {**scope, ("l", site): f"{d.name}.{site}"}))
            work.append((node[1], scope))
        elif form == "call":
            if node[1] not in p.definitions:
                document_error("unknown callee")
            if len(p.definitions[node[1]].parameters) != len(node[2]):
                document_error("call arity")
            work.extend((c, scope) for c in reversed(node[2]))
        elif form == "tuple":
            work.extend((c, scope) for c in reversed(node[1]))
        elif form == "case":
            work.append((node[3], scope))
        elif form == "case_of":
            if node[4] is not None:
                work.append((node[4], scope))
            for i, (_, body) in reversed(list(enumerate(node[3]))):
                work.append((body, {**scope, ("b", site, i): f"{d.name}.{site}.b{i}"}))
            work.append((node[1], scope))
        elif form == "prim":
            left, right = node[2]
            if left == right:
                tag("scope.repeated position")
                work.append((left, scope))
            else:
                work.append((right, scope))
                work.append((left, scope))
        elif form == "length":
            work.append((node[1], scope))
        elif form == "get":
            work.append((node[2], scope))
            work.append((node[1], scope))
    if len(seen) != len(d.sites):
        document_error("disconnected site")


def priced(p, definition, occurrence):
    """None when unknown, else whether the occurrence has an event of its own."""
    d = p.definitions.get(definition)
    if d is None:
        return None
    if occurrence == "entry":
        return definition == p.entry
    if occurrence not in d.sites:
        return None
    return d.sites[occurrence][0] not in ("let", "case_of")


def schedule(p, written):
    p.stop = None
    if is_str(written):
        if written != "no-external-interruption":
            document_error("schedule word")
        return
    members(written, ["selection", "after", "cause"], [], "schedule")
    target = written["selection"]
    if not isinstance(target, list) or len(target) != 3 or not is_str(target[0]) or not is_str(target[1]) \
            or not is_nat(target[2]):
        document_error("schedule target shape")
    if not is_str(written["cause"]):
        document_error("schedule cause")
    if written["after"] not in ("before-quote", "hold", "commit"):
        document_error("schedule phase")
    known = priced(p, target[0], target[1])
    if known is None:
        document_error("schedule target unknown")
    if not known:
        document_error("schedule target structural")
    if target[2] == 0:
        document_error("schedule visit zero")
    p.stop = (target[0], target[1], target[2], written["after"], written["cause"])


# --------------------------------------------------------------------------------------------- grounds


def resolve(p, name):
    """The count, "none" without a declaration, "many" without a unique one."""
    found = [count for n, count in p.declarations if n == name]
    if name in BUILTIN:
        return "many" if found else BUILTIN[name]
    return "none" if not found else found[0] if len(found) == 1 else "many"


def grounds(p, observer):
    """E3-d. Every independent ground as (category, cause, locus, extras)."""
    out = []

    def ground(category, cause, kind, locus, extras=None):
        out.append((category, cause, {"kind": kind, **locus}, extras or {}))
        tag(f"ground.{cause}")

    if "W" not in p.grant or "C" not in p.grant:
        ground("configuration", "missing-required-grant", "export", {"export": p.export})
        tag("ground.missing " + "".join(x for x in "WC" if x not in p.grant))
    if observer == "linked-exact":
        selection = list(p.selection)
        if p.selection[2] == 0:
            ground("configuration", "visit-zero", "selection", {"selection": selection})
        known = priced(p, p.selection[0], p.selection[1])
        if known is None:
            ground("configuration", "unknown-occurrence", "selection", {"selection": selection})
        elif not known:
            ground("admission", "structural-selection", "selection", {"selection": selection})
    if p.offered not in p.admissions:
        ground("admission", "unadmitted-handle", "handle",
               {"admission_map": p.context["admission_map"], "offered": [p.offered]})
    earlier = set()
    for i, (name, _) in enumerate(p.declarations):
        if name in BUILTIN:
            ground("admission", "built-in-choice-redeclared", "declaration", {"declaration_position": i},
                   {"choice": name})
        if name in earlier:
            ground("admission", "duplicate-choice-declaration", "declaration", {"declaration_position": i},
                   {"choice": name})
        earlier.add(name)

    # Roots, with every path. The offered input and the literals share 100,000 visits.
    visits = [0]
    roots = []
    if p.offered in p.admissions:
        roots.append((p.admissions[p.offered], "input", {"handle": p.offered}))
    for d in p.definitions.values():
        for site, node in d.sites.items():
            if node[0] == "literal":
                roots.append((node[1], "literal", {"definition": d.name, "occurrence": site, "site": f"{d.name}.{site}"}))
    for label, kind, locus in roots:
        walk(p, label, kind, locus, ground, visits)
    reserved_walk(p, ground)

    for d in p.definitions.values():
        for site, node in d.sites.items():
            where = {"definition": d.name, "occurrence": site}
            if node[0] == "case":
                count = resolve(p, node[1])
                if count == "none":
                    ground("admission", "undeclared-choice", "constructor", where,
                           {"choice": node[1], "alternative": node[2]})
                elif count != "many" and node[2] >= count:
                    ground("admission", "case-number-out-of-range", "constructor", where,
                           {"choice": node[1], "alternative": node[2], "count": count})
            elif node[0] == "case_of":
                count = resolve(p, node[2])
                resolved = count not in ("none", "many")
                if count == "none":
                    ground("admission", "undeclared-analysis-choice", "occurrence", where, {"choice": node[2]})
                numbers = set()
                for i, (number, _) in enumerate(node[3]):
                    extras = {"choice": node[2], "position": i, "alternative": number}
                    if resolved:
                        extras["count"] = count
                    if number in numbers:
                        ground("admission", "duplicate-branch-number", "occurrence", where, extras)
                    numbers.add(number)
                    if resolved and number >= count:
                        ground("admission", "branch-number-out-of-range", "occurrence", where, extras)
                if resolved and node[4] is None and len([x for x in numbers if x < count]) < count:
                    ground("admission", "incomplete-case-coverage", "occurrence", where)
                if resolved and node[4] is None and count == 0 and not node[3]:
                    tag("ground.empty analysis of an empty choice is covered")
                if p.profile == "a3a-pair":
                    ground("profile", "missing-operation-row", "occurrence", where,
                           {"operation": "analysis", "profile": p.profile})
                    tag("ground.missing row analysis")
        if d.rules is None:
            continue
        if not d.rules:
            ground("admission", "empty-rule-definition", "definition", {"definition": d.name})
        if p.profile == "a3a-pair":
            ground("profile", "missing-operation-row", "definition", {"definition": d.name},
                   {"operation": "rule-selection", "profile": p.profile})
            tag("ground.missing row rule-selection")
        for r, (patterns, _) in enumerate(d.rules):
            if len(patterns) != len(d.parameters):
                ground("admission", "rule-head-arity", "rule-head", {"definition": d.name, "rule": r},
                       {"expected": len(d.parameters), "observed": len(patterns)})
            variables = set()
            for position, levels in enumerate(patterns, 1):
                for depth, level in enumerate(levels):
                    where = {"definition": d.name, "rule": r, "parameter_position": position, "payload_depth": depth}
                    if level[0] == "var":
                        if level[1] in variables:
                            ground("admission", "duplicate-pattern-variable", "rule-head", where,
                                   {"variable": level[1]})
                        variables.add(level[1])
                    else:
                        count = resolve(p, level[1])
                        if count == "none":
                            ground("admission", "undeclared-pattern-choice", "rule-head", where, {"choice": level[1]})
                        elif count != "many" and level[2] >= count:
                            ground("admission", "pattern-alternative-out-of-range", "rule-head", where,
                                   {"choice": level[1], "alternative": level[2], "count": count})
    return out


def unrooted(p):
    """Notes a faulty pool entry that no root reaches: it is no ground."""
    stack = [node[1] for d in p.definitions.values() for node in d.sites.values() if node[0] == "literal"] + list(p.reserved)
    if p.offered in p.admissions:
        stack.append(p.admissions[p.offered])
    seen = set(stack)
    while stack:
        for child in children(p.pool[stack.pop()]):
            if child not in seen:
                seen.add(child)
                stack.append(child)
    for label, entry in p.pool.items():
        if entry[0] == "c" and label not in seen and (entry[3] >= entry[2] or resolve(p, entry[1]) not in ("many", entry[2])):
            tag("pool.faulty entry under no root")


def case_grounds(p, root, label, path, kind, locus, ground):
    entry = p.pool[label]
    if entry[0] != "c":
        return 0
    _, name, stored, number, _ = entry
    where = {**locus, "reference": root}
    extras = {"alternative": number, "catalogue_reference": label, "choice": name, "count": stored, "path": list(path)}
    count, found = resolve(p, name), 0
    if count == "none" or (count != "many" and count != stored):
        ground("admission", "choice-descriptor-outside-program", kind, where, extras)
        tag(f"ground.descriptor at {kind}", "ground.descriptor " + ("missing" if count == "none" else "count"))
        found += 1
    elif count == "many":
        tag("ground.descriptor unavailable")
    if number >= stored:
        ground("admission", "root-case-number-out-of-range", kind, where, extras)
        tag(f"ground.root number at {kind}")
        found += 1
    if len(path) > 1 and found:
        tag("ground.nested root fault")
    return found


def walk(p, root, kind, locus, ground, visits):
    stack = [(root, (root,))]
    while stack:
        label, path = stack.pop()
        visits[0] += 1
        if visits[0] > 100_000:
            tag("walk.offered and literal visits")
            raise Refused("walk", "offered and literal visits")
        case_grounds(p, root, label, path, kind, locus, ground)
        for child in reversed(children(p.pool[label])):
            stack.append((child, path + (child,)))


def reserved_walk(p, ground):
    """Fresh labels and grounds are bounded, not visits, so shared labels are counted, not walked again."""
    fresh, own, below = set(), {}, {}

    def note(*_):
        own_count[0] += 1

    for root in p.reserved:
        stack = [root]
        while stack:
            label = stack[-1]
            if label in below:
                stack.pop()
                continue
            if label not in fresh:
                fresh.add(label)
                if len(fresh) > 100_000:
                    tag("walk.reserved labels")
                    raise Refused("walk", "reserved labels")
            todo = [c for c in children(p.pool[label]) if c not in below]
            if todo:
                stack.extend(todo)
                continue
            own_count = [0]
            saved = set(TAGS)
            case_grounds(p, root, label, (label,), "builtin", {}, note)
            TAGS.clear(), TAGS.update(saved)
            below[label] = own_count[0] + sum(below[c] for c in children(p.pool[label]))
            stack.pop()
    total = sum(below[root] for root in p.reserved)
    if total > 100_000:
        tag("walk.reserved grounds")
        raise Refused("walk", "reserved grounds")
    if total > 2000:
        for _ in range(total):
            ground("admission", "root-case-number-out-of-range", "builtin", {}, {})
        return
    for root in p.reserved:
        if not below[root]:
            continue
        stack = [(root, (root,))]
        while stack:
            label, path = stack.pop()
            case_grounds(p, root, label, path, "builtin", {}, ground)
            for child in reversed(children(p.pool[label])):
                if below[child]:
                    stack.append((child, path + (child,)))


# ---------------------------------------------------------------------------------------------- screen


def bodies(d):
    """The roots of the live trees of a definition."""
    if d.rules is None:
        return [d.root]
    live = []
    for patterns, body in d.rules:
        live.append(body)
        if all(levels[0][0] == "var" for levels in patterns):
            break
    if len(live) < len(d.rules):
        tag("screen.body after an all-variable head is not live")
    return live


def below(d, site):
    node = d.sites[site]
    form = node[0]
    if form == "let":
        return [node[1], node[2]]
    if form == "call":
        return list(node[2])
    if form == "tuple":
        return list(node[1])
    if form == "case":
        return [node[3]]
    if form == "case_of":
        return [node[1]] + [body for _, body in node[3]] + ([node[4]] if node[4] is not None else [])
    if form == "prim":
        return list(dict.fromkeys(node[2]))
    if form == "length":
        return [node[1]]
    if form == "get":
        return [node[1], node[2]]
    return []


def screen(p):
    """B14: an analysis as an operand of a live primitive, straight or through let bodies."""
    reached, work, found = {p.entry}, [p.entry], []
    while work:
        d = p.definitions[work.pop()]
        stack = bodies(d)
        while stack:
            site = stack.pop()
            node = d.sites[site]
            if node[0] == "call" and node[1] not in reached:
                reached.add(node[1])
                work.append(node[1])
            operands = node[2] if node[0] == "prim" else node[1:] if node[0] in ("length", "get") else ()
            for position, operand in enumerate(operands):
                through = 0
                while d.sites[operand][0] == "let":
                    operand, through = d.sites[operand][2], through + 1
                if d.sites[operand][0] == "case_of":
                    name = node[1] if node[0] == "prim" else node[0]
                    found.append((d.name, site, position))
                    tag(f"screen.{name} operand {position + 1}", "screen." + ("through let" if through else "direct"))
                elif through:
                    tag("screen.let peeled, no analysis")
            stack.extend(below(d, site))
    if any(name not in reached for name in p.definitions):
        tag("screen.unreached definition")
    if found:
        raise Refused("screen", found)


# ------------------------------------------------------------------------------------------------- run


def bits(x):
    return x.bit_length() or 1


def h(v):
    return bits(v) if is_nat(v) else 1


class End(Exception):
    pass


class Run:
    def __init__(self, p, observer, limit):
        self.p, self.observer, self.limit = p, observer, limit
        self.w, self.c = p.grant["W"], p.grant["C"]
        self.paid = [0, 0]
        self.visits, self.events, self.sample = {}, [], None
        self.none = ("c", "option", 2, 0, ("t", ()))

    def stop(self, end, **what):
        self.end = {"end": end, **what}
        raise End()

    def event(self, row, d, o, w, c, measured=False):
        """One reached, priced step, in the order of S3 A09."""
        site = (d, o)
        visit = self.visits[site] = self.visits.get(site, 0) + 1
        if len(self.events) >= self.limit:
            raise TooLong()
        hook = self.p.stop[3] if self.p.stop and self.p.stop[:3] == (d, o, visit) else None
        if self.p.stop and self.p.stop[:3] == (d, o, visit):
            tag("stop.reached")
        record = [row, d, o, visit, "BeforeQuote", (0, 0)]
        self.events.append(record)
        family = row.split(".")[0]
        if hook == "before-quote":
            tag(f"stop.before-quote {family}")
            self.stop("interrupted", cause=self.p.stop[4])
        short = (max(0, w - self.w), max(0, c - self.c))
        if short[0]:
            tag(f"cut.work {row}")
            if short[1] and not measured and c:
                tag(f"cut.both {row}")
            if hook:
                tag("stop.preempted by a refusal")
            record[4] = "work"
            self.stop("cut", axis="work")
        if short[1]:
            tag(f"cut.construction {row}")
            if hook:
                tag("stop.preempted by a refusal")
            record[4] = "construction"
            self.stop("cut", axis="construction")
        if hook == "hold":
            tag(f"stop.hold {family}")
            record[4] = "hold"
            self.stop("interrupted", cause=self.p.stop[4])
        self.w -= w
        self.c -= c
        self.paid = [self.paid[0] + w, self.paid[1] + c]
        record[4], record[5] = "commit", (w, c)
        tag(f"paid.{row}")
        if self.w == 0 and w:
            tag(f"exact.work {family}")
        if self.c == 0 and c:
            tag(f"exact.construction {family}")
        if self.p.selection == (d, o, visit) and self.observer == "linked-exact":
            self.sample = ((w, c), (self.w, self.c))
        if hook == "commit":
            tag(f"stop.commit {family}")
            self.stop("interrupted", cause=self.p.stop[4])

    def start(self):
        p = self.p
        try:
            self.event("top.entry", p.entry, "entry", 1, 0)
            entry = p.definitions[p.entry]
            value = self.eval(entry, entry.root, {("p", entry.parameters[0]): p.values[p.admissions[p.offered]]})
            self.end = {"end": "returned", "value": value}
        except End:
            pass
        out = dict(self.end)
        if p.stop and not any((e[1], e[2], e[3]) == p.stop[:3] for e in self.events):
            tag("stop.never reached")
        out["paid"] = tuple(self.paid)
        if self.observer == "linked-exact":
            debit, available = self.sample or ((0, 0), (self.w, self.c))
            out["selected_debit"], out["available"] = debit, available
            seen = [e for e in self.events if (e[1], e[2], e[3]) == p.selection]
            tag("sample." + ("commit" if self.sample else "reached without a commit" if seen else "never reached"))
            if self.sample and p.selection[1] == "entry":
                tag("sample.entry")
        out["events"] = self.events
        return out

    def arguments(self, d, sites, env, where):
        values = []
        for i, site in enumerate(sites):
            try:
                values.append(self.eval(d, site, env))
            except End:
                if i:
                    tag(f"order.{self.end['end']} inside a later position of {where}")
                elif len(sites) > 1:
                    tag(f"order.{self.end['end']} inside the first position of {where}")
                raise
        return values

    def eval(self, d, site, env):
        """The value of a site. Calls and bodies in result position go round the loop."""
        tail = 0
        while True:
            node = d.sites[site]
            form = node[0]
            if form == "local":
                self.event("local.read", d.name, site, 1, 0)
                return env[d.binder[site]]
            if form == "literal":
                self.event("literal.read", d.name, site, 1, 0)
                return self.p.values[node[1]]
            if form == "let":
                value = self.arguments(d, (node[1],), env, "a let")[0]
                tag("let")
                env = {**env, ("l", site): value}
                site = node[2]
                continue
            if form == "call":
                values = self.arguments(d, node[2], env, "a call")
                target = self.p.definitions[node[1]]
                kind = "plain" if target.rules is None else "ruled"
                self.event("call.ordinary", d.name, site, 1, 0)
                tag(f"call.{kind}", f"call.arity {min(len(values), 3)}{'+' if len(values) > 2 else ''}")
                if target is d:
                    tag("call.self")
                    tail += 1
                    if tail > 1:
                        tag("call.loop")
                if target.rules is None:
                    env = {("p", name): value for name, value in zip(target.parameters, values)}
                    d, site = target, target.root
                    continue
                for r, (patterns, body) in enumerate(target.rules):
                    env = match(r, patterns, values)
                    if env is not None:
                        tag("match.first rule" if r == 0 else "match.later rule")
                        d, site = target, body
                        break
                else:
                    tag("match.unmatched")
                    self.stop("failed", definition=target.name, arguments=values)
                continue
            if form == "tuple":
                values = self.arguments(d, node[1], env, "a tuple")
                j = len(values)
                self.event("tuple.form", d.name, site, sum(map(h, values)) + j + 1, j + 1)
                tag("tuple.empty" if not j else "tuple.fields")
                for v in values:
                    tag("contribution.field " + kind_of(v))
                return ("t", tuple(values))
            if form == "case":
                value = self.arguments(d, (node[3],), env, "a case")[0]
                self.event("case.form", d.name, site, h(value) + 2, 2)
                tag("contribution.payload " + kind_of(value))
                return ("c", node[1], resolve(self.p, node[1]), node[2], value)
            if form == "case_of":
                try:
                    subject = self.eval(d, node[1], env)
                except End:
                    tag(f"analysis.{self.end['end']} inside the subject")
                    raise
                count = resolve(self.p, node[2])
                if is_nat(subject) or subject[0] == "t":
                    tag("analysis.outside " + kind_of(subject))
                    return self.none
                if subject[1] != node[2] or subject[2] != count:
                    tag("analysis.outside other choice")
                    return self.none
                for i, (number, body) in enumerate(node[3]):
                    if number == subject[3]:
                        tag("analysis.arm", "analysis.arm position differs from number" if i != number else "analysis.arm")
                        env = {**env, ("b", site, i): subject[4]}
                        site = body
                        break
                else:
                    tag("analysis.else")
                    site = node[4]
                continue
            if form == "length":
                value = self.arguments(d, (node[1],), env, "length")[0]
                if not is_nat(value) and value[0] == "t":
                    j = len(value[1])
                    self.event("length.tuple", d.name, site, 1 + bits(j), bits(j))
                    tag("length.of the empty tuple" if not j else "length.of fields")
                    return j
                self.event("length.wrong-kind", d.name, site, h(value) + 1, 0)
                tag("length.of a " + kind_of(value))
                return self.none
            if form == "get":
                t, i = self.arguments(d, (node[1], node[2]), env, "get")
                price = h(t) + h(i) + 1
                if is_nat(t) or t[0] != "t" or not is_nat(i):
                    self.event("get.wrong-kind", d.name, site, price, 0)
                    tag("get.subject " + kind_of(t) if is_nat(t) or t[0] != "t" else "get.index " + kind_of(i))
                    return self.none
                j = len(t[1])
                if i >= j:
                    self.event("get.outside", d.name, site, price, 0)
                    tag("get.outside of the empty tuple" if not j else
                        "get.outside by width" if bits(i) > bits(j) else "get.outside by value")
                    return self.none
                self.event("get.inside", d.name, site, price, 0)
                tag("get.inside first" if not i else "get.inside later")
                return t[1][i]
            assert form == "prim", form
            x, y = self.arguments(d, node[2], env, node[1])
            op = node[1]
            if not is_nat(x) or not is_nat(y):
                self.event(f"{op}.wrong-kind", d.name, site, h(x) + h(y) + 1, 0)
                tag(f"{op}.kinds {kind_of(x)} {kind_of(y)}")
                return self.none
            a, b = bits(x), bits(y)
            m, wide = max(a, b), bits(2 * (a + b + 2))
            if op == "add":
                tag("add.S equal widths" if a == b >= 2 else "add.S other widths",
                    "add.carry" if bits(x + y) > m else "add.no carry")
                self.event("add.natural", d.name, site, a + b + (m + 1) + 4 * wide + 2 * (m + 1), bits(x + y), True)
                return x + y
            if op == "sub":
                tag("sub.S " + ("a<b" if a < b else "a=b" if a == b else "a=b+1" if a == b + 1 else "a>=b+2"),
                    "sub.truncated" if x < y else "sub.zero" if x == y else "sub.positive")
                z = max(x - y, 0)
                self.event("sub.natural", d.name, site, a + b + a + 4 * wide + 2 * (m + 1), bits(z), True)
                return z
            if a == b:
                self.event("compare.same-width", d.name, site, a + b + 3 + 4 * wide + 1 + 2 * m, 2)
            else:
                self.event("compare.different-width", d.name, site, a + b + 3 + 4 * wide + 1, 2)
            tag("compare." + ("less" if x < y else "equal" if x == y else "greater")
                + (" same width" if a == b else " by width"))
            return ("c", "order", 3, 0 if x < y else 1 if x == y else 2, ("t", ()))


def kind_of(v):
    return "natural" if is_nat(v) else "tuple" if v[0] == "t" else "none" if is_none(v) else "case"


def is_none(v):
    return not is_nat(v) and v[0] == "c" and v[1] == "option" and v[3] == 0 and v[4] == ("t", ())


def match(rule, patterns, values):
    """The substitution of a whole head, or None."""
    env = {}
    for levels, value in zip(patterns, values):
        for level in levels:
            if level[0] == "var":
                env[("r", rule, level[1])] = value
                tag("match.variable")
                break
            _, name, number, held = level
            if is_nat(value) or value[0] != "c":
                tag("match.rejects a " + kind_of(value))
                return None
            if value[1] != name:
                tag("match.rejects another choice")
                return None
            if value[3] != number:
                tag("match.rejects another number")
                return None
            tag("match.constructor")
            value = value[4]
            if not held:
                if value != ("t", ()):
                    tag("match.rejects a payload that is not empty")
                    return None
                tag("match.constructor without a child")
            else:
                tag("match.constructor with a child")
    return env


# -------------------------------------------------------------------------------------------- printing


def text(value):
    """Decimal, ⟨v,…⟩ and name.j(v), written without recursion."""
    out, stack = [], [value]
    while stack:
        v = stack.pop()
        if isinstance(v, str):
            out.append(v)
        elif is_nat(v):
            out.append(str(v))
        elif v[0] == "t":
            out.append("⟨")
            stack.append("⟩")
            for i, field in reversed(list(enumerate(v[1]))):
                stack.append(field)
                if i:
                    stack.append(",")
        else:
            out.append(f"{v[1]}.{v[3]}(")
            stack.extend((")", v[4]))
    return "".join(out)


def size(value, memo=None):
    """The number of values in the full expansion, shared parts counted at every place."""
    memo = {} if memo is None else memo
    stack = [value]
    while stack:
        v = stack[-1]
        if id(v) in memo:
            stack.pop()
            continue
        parts = () if is_nat(v) else v[1] if v[0] == "t" else (v[4],)
        todo = [x for x in parts if id(x) not in memo]
        if todo:
            stack.extend(todo)
            continue
        memo[id(v)] = 1 + sum(memo[id(x)] for x in parts)
        stack.pop()
    return memo[id(value)]


def shown(value):
    return value if is_nat(value) else text(value)


# ------------------------------------------------------------------------------------------------ judge

MAX_SHOWN = 200_000


def judge(data, observer, limit=200_000):
    """The expected outcome of one purchase, in the one form that the comparison uses."""
    try:
        p = check(read(data))
        found = grounds(p, observer)
        unrooted(p)
        if len(found) > 1:
            tag("ground.several")
            raise Refused("grounds", len(found))
        if found:
            category, cause, locus, extras = found[0]
            tag("report." + cause)
            return {"end": "report", "report": {
                "category": category, "cause": cause, "detail": cause, "phase": "pre-entry", "locus": locus,
                "subject": {"kind": "program", "program": p.context["program"]}, **extras}}
        screen(p)
        out = Run(p, observer, limit).start()
    except Refused as refusal:
        return {"end": "refused", "kind": refusal.kind, "why": refusal.why}
    if out["end"] == "returned":
        value = out.pop("value")
        out["size"] = size(value)
        out["result"] = shown(value) if out["size"] <= MAX_SHOWN else None
        tag("result." + kind_of(value))
    elif out["end"] == "failed":
        values = out.pop("arguments")
        out["size"] = sum(map(size, values))
        out["failure"] = {"held": [], "payload": {"definition": out.pop("definition"), "arguments":
                          [shown(v) for v in values] if out["size"] <= MAX_SHOWN else None}}
    return out
