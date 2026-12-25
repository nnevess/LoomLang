"""A small model of edition 4 of Loom (profile a4-pair), written from the pages,
with parts of recmodel.py and model.py of ../../../record-review.

    record(data: bytes, observer: str, limit: int = 100000) -> dict

        {"exit": 0, "lines": [bytes, ...]}      every line of the record without its line feed
        {"exit": 2, "lines": [], "kind": "reader" | "document" | "grounds" | "screen", "byte": int or None, "why": text}
        raises TooLong      more than limit lines, or one of the three bounds of this tool (TOOL BOUNDS, below)
        raises ValueError   another profile than a4-pair, or another observer than the two of the pages

The numbers in brackets are lines of the pages: [E4 118] EDITION.md of E4, [M 604] MEMBERS.md, [D 24] DIVISION-PRICE.md,
[E3 144] EDITION.md of E3, [ct 36] entry 36 of the contract in E3's descriptor, [PI 68] PROGRAM-INPUT.md.

Nothing here recurses on the input: sites, values and the pool are walked with lists as stacks.
"""

import json
import re
import sys

sys.set_int_max_str_digits(0)       # "however long it is" [M 5]

# ------------------------------------------------------------------------------------------------ CHOICES
#
# Every place where the pages left a choice. The value written here is the reading that was taken; the others are built
# in too. ../../READING.md gives the sentences, what each reading gives and a start that shows it.

CHOICES = {
    # [E4 61] "A document is one JSON object in strict UTF-8 ..." stands under *Text*, and [E4 68] lets INPUT fix the byte
    # of a breach of *Text*. [PI 18] lets the reader accept "objects, arrays, strings ..., naturals ..., and `null`".
    #   "text"      a first token other than "{" is a breach of the text: the message names its first byte
    #   "document"  the reader takes any one value; that it is no object is a document error, and no byte is fixed
    "top-not-an-object": "text",

    # [E4 61] "... of at most 8,000,000 bytes, white space included" stands under *Text* as well.
    #   "byte"      the message names the first byte too many, 8000000 counted from zero (or an earlier breach)
    #   "strict"    [PI 68] to the letter, "the first byte after which no suffix could make the document valid": what is
    #               still open has to be closed within the 8,000,000 bytes, so it can be an earlier byte
    #   "no-byte"   the length is refused as a whole, as by the driver of [PI 10], and no byte is named
    "too-long": "byte",

    # [E3 118] "Apply A04's three walk bounds", [ct 36] 100,000 visits, 100,000 labels, 100,000 grounds. [E3 89] counts the
    # walk limits to the document, and [E4 205] keeps E3-d. But [E4 61-68] list what makes a document error and don't have
    # them, and [E4 227] says that limits of a build are no rule of the edition.
    #   True        a start above one of them is a document error (exit 2)
    #   False       there is no such bound, and the start runs (a build that has one all the same is incomplete there)
    "walk-bounds": True,

    # [E3 118] "100,000 visits for the offered and literal roots together, with repetitions": no sentence says what one visit
    # is. It matters only for a start that is just at the bound.
    #   "label"     every label on every path is one, the root, the numbers and the empty tuples included
    #   "step"      every way from a value into a slot is one, so the roots themselves don't count
    #   "compound"  only the tuples and the cases on a path are visited; a number has nothing to be looked into
    "one-visit": "label",

    # [E3 108] rule-head-arity has the extras "expected, observed", and no sentence says which number is which. (In a match
    # expected is what the pattern says and observed what the value has [M 1175, 1176].)
    #   "parameters"  expected is the number of parameters, observed that of the patterns
    #   "patterns"    the other way round
    "arity-expected": "parameters",

    # [E4 64] "No two labels hold equal contents". Are ["case","a",2,0,"e"] and ["case","a",3,0,"e"] equal contents?
    #   "count"     no: a choice is its name with its count [ct 32: "Identity is (unique name, count)"]
    #   "no-count"  yes: both are a.0 of the same value, with the same text [M 1225], and [E4 12] stores the count beside
    #               the contents
    #   "payload"   [E4 12] to the letter: the header, with choice, count and alternative, stands beside the contents, so
    #               a.0(e) and a.1(e) have equal contents too. [E3 69] speaks against it: "a test ... for a none goes by
    #               contents"
    "equal-cases": "count",

    # [E3 116] "A dangling mapping is malformed." after "A missing offered mapping gives one handle ground.", and [E4 64]
    # "admissions maps handles to labels." Is that every handle, or the offered one?
    #   "every"     every handle of admissions has to lead to a label of the pool, else it is a document error
    #   "offered"   only the offered one; where the others lead is not looked at
    "dangling-admission": "every",

    # [E3 118] after the words on built-in and repeated declarations: "a name with no unique resolution ... gives no
    # missing-name or resolved-count fault", and [ct 36] "A duplicated declaration supplies no program count." But [E3 17]
    # "Resolve option/2, order/3, truth/2 then unique declarations". Which count has `option` if the start declares it too?
    # [PI 62] says outright that such a name "denotes no single choice: no ground that needs its count is established", but
    # [E4 27] lets that file name the byte of a refusal and nothing else ([ct 34] does cite its lines 57 to 65).
    #   "none"      it has no unique resolution, so nothing that uses it is checked against a count
    #   "built-in"  its own count holds, here 2, and only the declaration is at fault
    "redeclared-built-in": "none",
}

# TOOL BOUNDS. They are no rules: numbers are exact and a run is as long as it is. Above them record raises TooLong.
MOST_ACCESSES = 1_000_000           # items of private_projection_accesses
MOST_BYTES = 250_000_000            # all lines of one record together
MOST_DIGITS = 10_000_000            # binary digits of a number that shl forms

BUILTIN = {"option": 2, "order": 3, "truth": 2}             # [M 76]
ZERO = ["canonical", "natural-zero"]                        # [E4 185]
EMPTY_TUPLE = ["builtin", "empty-tuple"]                    # [E4 187]
BUILTIN_NONE = ["builtin", "none"]                          # [E4 188]
PRIMS = ("add", "sub", "compare", "mul", "divmod", "shl", "shr", "and", "or", "xor")       # [M 33]


class Refusal(Exception):
    """The start gets exit 2 and no line."""

    def __init__(self, kind, byte, why, missing=None):
        super().__init__(f"{kind}: {why}")
        self.kind, self.byte, self.why = kind, byte, why
        self.missing = missing                              # of an input that ends too soon: what it lacks at least


class TooLong(Exception):
    pass


# ================================================================================================ THE READER
#
# [E4 61, 62] with the byte of [PI 68]: "the first byte after which no suffix could make the document valid, or the end
# offset if input ended too soon. Coordinates count original bytes from zero."

MAX_BYTES = 8_000_000
MAX_OPEN = 64
SPACE = re.compile(rb"[ \t\n\r]*")
PLAIN = re.compile(rb'[^"\\\x00-\x1f]*')                    # what may stand in a string, up to its end
DIGITS = re.compile(rb"[0-9]+")
QUOTE, OPEN, CLOSE, OPEN_LIST, CLOSE_LIST, COMMA, COLON = b'"{}[],:'


def fault(byte, why):
    raise Refusal("reader", byte, why)


def ends(n, open_, missing):
    """The input ends too soon, with so many containers open and with this many bytes missing before they can close."""
    raise Refusal("reader", n, "the input ends too soon", missing + open_)


def bad_utf8(data, i, end):
    """The first byte of data[i:end] that can't stand there in strict UTF-8. If a character is cut off, it is end, and the
    second number says how many bytes it lacks."""
    while i < end:
        lead = data[i]
        if lead < 0x80:
            i += 1
            continue
        if 0xC2 <= lead <= 0xDF:
            more, low, high = 1, 0x80, 0xBF
        elif 0xE0 <= lead <= 0xEF:
            more, low, high = 2, 0xA0 if lead == 0xE0 else 0x80, 0x9F if lead == 0xED else 0xBF
        elif 0xF0 <= lead <= 0xF4:
            more, low, high = 3, 0x90 if lead == 0xF0 else 0x80, 0x8F if lead == 0xF4 else 0xBF
        else:
            return i, 0
        for lacking in range(more, 0, -1):
            i += 1
            if i == end:
                return end, lacking
            if not low <= data[i] <= high:
                return i, 0
            low, high = 0x80, 0xBF
        i += 1


def read_string(data, i, n, open_, names=None):
    """The text that starts at the quote data[i], and the place of its closing quote. names: those that it may not be, if it
    is the name of a member."""
    end = PLAIN.match(data, i + 1, n).end()
    colon_and_value = 0 if names is None else 2
    try:
        text = data[i + 1:end].decode("utf-8", "strict")
    except UnicodeDecodeError:
        place, lacking = bad_utf8(data, i + 1, end)
        if place == n:
            ends(n, open_, lacking + 1 + colon_and_value)
        fault(place, "no strict UTF-8")
    if end == n:
        ends(n, open_, (text in (names or ())) + 1 + colon_and_value)
    if data[end] != QUOTE:
        fault(end, "a backslash in a string" if data[end] == 0x5C else "a byte below 0x20 in a string")
    return text, end


def read(data):
    """The value of the text of a document, else Refusal("reader", ...) with the byte by CHOICES["too-long"]."""
    refusal, long = None, len(data) > MAX_BYTES
    if long and CHOICES["too-long"] == "no-byte":
        raise Refusal("reader", None, "more than 8,000,000 bytes")
    try:
        value = parse(data[:MAX_BYTES])
        if not long:
            return value
    except Refusal as other:
        refusal = other
    if long and (refusal is None or refusal.missing is not None):       # else it was hopeless before
        refusal = Refusal("reader", MAX_BYTES, "more than 8,000,000 bytes")
    if CHOICES["too-long"] == "strict" and refusal.byte > MAX_BYTES - 100:
        # What is missing at a place is never as much as 100 bytes. low bytes can be completed within the length, high can't.
        low, high = max(0, MAX_BYTES - 100), refusal.byte + 1
        while high - low > 1:
            k = (low + high) // 2
            try:
                parse(data[:k])
                low = k
            except Refusal as other:
                if k + other.missing <= MAX_BYTES:
                    low = k
                else:
                    high = k
        if high <= refusal.byte:
            fault(high - 1, "it can't be completed within 8,000,000 bytes")
    raise refusal


def parse(data):
    """The value of a text that keeps all rules but that of its length, else Refusal("reader", ...)."""
    n = len(data)
    whole = CHOICES["top-not-an-object"] == "document"      # then any one value will do here
    containers, names = [], []                              # the open ones, and the member that waits for its value
    i, state = 0, "value"
    while True:
        i = SPACE.match(data, i).end()
        if i == n:
            if state == "done":
                return value
            ends(n, len(containers), (1 if containers or whole else 2) if state == "value" else
                 0 if state != "name" else 5 if "" in containers[-1] else 4)
        c = data[i]
        if state == "done":
            fault(i, "something after the document")

        elif state == "after":                              # a value inside a container has just ended
            inside = containers[-1]
            if c == COMMA:
                state = "name" if isinstance(inside, dict) else "value"
                i += 1
                continue
            if c != (CLOSE if isinstance(inside, dict) else CLOSE_LIST):
                fault(i, "a comma or a closing bracket is missing")
            i += 1
            value = containers.pop()
            names.pop()

        elif state in ("name", "name or end"):
            if c == CLOSE and state == "name or end":
                i += 1
                value = containers.pop()
                names.pop()
            else:
                if c != QUOTE:
                    fault(i, "a member name is missing")
                name, i = read_string(data, i, n, len(containers), containers[-1])
                if name in containers[-1]:
                    fault(i, "a member twice")              # at its closing quote [PI 68]
                names[-1] = name
                i = SPACE.match(data, i + 1).end()
                if i == n:
                    ends(n, len(containers), 2)
                if data[i] != COLON:
                    fault(i, "a colon is missing")
                i, state = i + 1, "value"
                continue

        elif c == CLOSE_LIST and state == "value or end":
            i += 1
            value = containers.pop()
            names.pop()

        elif not containers and c != OPEN and not whole:
            fault(i, "the document is no object")
        elif c in (OPEN, OPEN_LIST):
            if len(containers) == MAX_OPEN:
                fault(i, "more than 64 open at one place")
            containers.append({} if c == OPEN else [])
            names.append(None)
            i, state = i + 1, "name or end" if c == OPEN else "value or end"
            continue
        elif c == QUOTE:
            value, i = read_string(data, i, n, len(containers))
            i += 1
        elif 0x30 <= c <= 0x39:
            end = i + 1 if c == 0x30 else DIGITS.match(data, i).end()
            if c == 0x30 and end < n and 0x30 <= data[end] <= 0x39:
                fault(end, "a leading zero")
            value, i = int(data[i:end]), end                # a sign, a point or an exponent fails as a delimiter
        elif c == 0x6E:
            for lacking, expected in zip((4, 3, 2, 1), b"null"):
                if i == n:
                    ends(n, len(containers), lacking)
                if data[i] != expected:
                    fault(i, "no value")
                i += 1
            value = None
        else:
            fault(i, "no value")

        # A value has ended. Put it where it belongs.
        if not containers:
            state = "done"
        else:
            if isinstance(containers[-1], dict):
                containers[-1][names[-1]] = value
            else:
                containers[-1].append(value)
            state = "after"


# ============================================================================================== THE DOCUMENT
#
# [E4 63-66], and what E3-a [E3 15-19] adds on values, forms and patterns. All of these are document errors: exit 2, and
# neither the place nor the words are fixed [E4 68].

TOP = ("batch", "start", "context", "pool", "admissions", "offered", "builtin_pool", "grant", "declarations", "program",
       "selection")
CONTEXT = ("admission", "admission_map", "build", "descriptors", "export", "program", "schedule", "scope")
MARKS = set(".(),⟨⟩")                                       # [E3 19]


def wrong(why):
    raise Refusal("document", None, why)


def need(condition, why):
    if not condition:
        wrong(why)


def is_text(x):
    return isinstance(x, str)


def is_number(x):
    return isinstance(x, int)                               # the reader gives no other int; true never occurs


def is_texts(x):
    return isinstance(x, list) and all(map(is_text, x))


def exactly(x, names, what):
    need(isinstance(x, dict), f"{what} is no object")
    for name in x:
        need(name in names, f"{what} has another member")
    for name in names:
        need(name in x, f"{what} lacks {name}")


def proper(name, what):
    need(name != "" and "." not in name, f"the name of {what} is empty or has a dot")       # [E4 65]


class Definition:
    """name, parameters, sites, root or None, rules or None ([(patterns, body), ...]), binder: local site -> binder."""


class Program:
    pass


def check(doc):
    """The document as a Program, or Refusal("document", ...)."""
    p = Program()
    p.doc = doc
    exactly(doc, TOP, "the document")
    need(is_text(doc["batch"]) and is_text(doc["start"]), "batch or start is no string")

    context = doc["context"]
    exactly(context, CONTEXT, "the context")
    for name in ("admission", "admission_map", "build", "export", "program", "scope"):
        need(is_text(context[name]), f"{name} is no string")
    descriptors = context["descriptors"]
    exactly(descriptors, ("canonical", "hash", "profile"), "descriptors")
    need(descriptors["canonical"] == "K0" and descriptors["hash"] == "H0", "canonical or hash")
    need(descriptors["profile"] == "a4-pair", "the profile")
    need(context["export"] == "b", "export")
    need(context["scope"] == "serial-root", "scope")
    p.context = context

    check_pool(p, doc["pool"])

    need(isinstance(doc["admissions"], dict), "admissions is no object")
    need(is_texts(list(doc["admissions"].values())), "an admission is no string")
    need(is_texts(doc["offered"]) and len(doc["offered"]) == 1, "offered is no list of one handle")
    p.admissions, p.handle = doc["admissions"], doc["offered"][0]
    for handle, label in p.admissions.items():              # [E3 116]
        need(label in p.pool or handle != p.handle and CHOICES["dangling-admission"] == "offered",
             "an admission leads to no label of the pool")
    need(is_texts(doc["builtin_pool"]), "builtin_pool is no list of labels")
    for label in doc["builtin_pool"]:
        need(label in p.pool, "builtin_pool names no label of the pool")
    p.reserved = doc["builtin_pool"]

    p.grant = doc["grant"]                                  # missing members are a ground [E4 63]
    need(isinstance(p.grant, dict), "the grant is no object")
    for name, amount in p.grant.items():
        need(name in ("W", "C") and is_number(amount), "the grant")

    declarations = doc["declarations"]                      # in the written order [E4 41]
    if isinstance(declarations, dict):
        p.declarations = list(declarations.items())
    else:
        need(isinstance(declarations, list), "declarations")
        for pair in declarations:
            need(isinstance(pair, list) and len(pair) == 2, "a declaration is no pair")
        p.declarations = [tuple(pair) for pair in declarations]
    for name, count in p.declarations:
        need(is_text(name) and is_number(count), "a declaration")
        need(not MARKS.intersection(name), "a declared choice name has a mark")

    p.selection = place_and_visit(doc["selection"], "selection")
    check_program(p, doc["program"])
    check_schedule(p, context["schedule"])
    return p


def place_and_visit(x, what):
    """[definition, occurrence, visit] [E4 64], for both observers [E3 15]."""
    need(isinstance(x, list) and len(x) == 3 and is_text(x[0]) and is_text(x[1]) and is_number(x[2]), what)
    return tuple(x)


# -------------------------------------------------------------------------------------------------- the pool


def parts(entry):
    """The labels inside an entry ("natural", number), ("tuple", labels) or ("case", choice, count, number, label)."""
    return entry[1] if entry[0] == "tuple" else entry[4:]


def check_pool(p, pool):
    """[E4 64], [E3 17]"""
    need(isinstance(pool, dict), "the pool is no object")
    p.pool = {}
    for label, x in pool.items():
        if is_number(x):
            p.pool[label] = ("natural", x)
            continue
        need(isinstance(x, list) and x and is_text(x[0]), "a value of the pool")
        if x[0] == "natural":
            need(len(x) == 3 and is_number(x[1]) and is_text(x[2]), "a natural of the pool")
            width, digits = x[1], x[2]
            need(width == len(digits) and digits and not digits.strip("01"), "the digits of a natural")
            need(digits[-1] == "1" or digits == "0", "the highest digit of a natural is 0")
            p.pool[label] = ("natural", int(digits[::-1], 2))                   # the lowest digit first
        elif x[0] == "tuple":
            need(len(x) == 2 and is_texts(x[1]), "a tuple of the pool")
            p.pool[label] = ("tuple", tuple(x[1]))
        elif x[0] == "case":
            need(len(x) == 5 and is_text(x[1]) and is_number(x[2]) and is_number(x[3]) and is_text(x[4]),
                 "a case of the pool")
            p.pool[label] = tuple(x)
        else:
            wrong("a value of the pool of another form")
    for entry in p.pool.values():
        for label in parts(entry) if entry[0] != "natural" else ():
            need(label in p.pool, "a value of the pool holds no label of it")

    # The parts before the whole: p.order. "no value contains itself".
    p.order, state = [], {}
    for first in p.pool:
        stack = [first]
        while stack:
            label = stack[-1]
            if state.get(label) == "done":
                stack.pop()
                continue
            inner = parts(p.pool[label]) if p.pool[label][0] != "natural" else ()
            if label in state:                              # its parts are done
                state[label] = "done"
                p.order.append(label)
                stack.pop()
                continue
            state[label] = "open"
            for child in inner:
                need(state.get(child) != "open", "a value of the pool contains itself")
                if child not in state:
                    stack.append(child)

    # "No two labels hold equal contents, in whatever spelling." As every label before this one holds other contents,
    # two values with parts are equal exactly if their parts have the same labels.
    contents = set()
    for label in p.order:
        entry = p.pool[label]
        if entry[0] == "case" and CHOICES["equal-cases"] != "count":
            entry = entry[:2] + entry[3:] if CHOICES["equal-cases"] == "no-count" else (entry[0], entry[4])
        need(entry not in contents, "two labels hold equal contents")
        contents.add(entry)


# ----------------------------------------------------------------------------------------------- the program


def check_program(p, program):
    exactly(program, ("entry", "definitions"), "the program")
    need(isinstance(program["definitions"], dict), "definitions is no object")
    p.definitions, p.entry = {}, program["entry"]
    for name, x in program["definitions"].items():
        proper(name, "a definition")
        need(isinstance(x, dict), "a definition is no object")
        need(("root" in x) != ("rules" in x), "a definition has either root or rules")
        exactly(x, ("parameters", "sites", "root" if "root" in x else "rules"), "a definition")
        d = p.definitions[name] = Definition()
        d.name, d.parameters, d.root, d.rules = name, x["parameters"], x.get("root"), None
        need(is_texts(d.parameters), "parameters is no list of names")
        for parameter in d.parameters:
            proper(parameter, "a parameter")
            need(parameter != "entry", "a parameter is called entry")
        need(len(set(d.parameters)) == len(d.parameters), "two parameters of one name")
        need(isinstance(x["sites"], dict), "sites is no object")
        d.sites = x["sites"]
        for occurrence, node in d.sites.items():
            proper(occurrence, "a site")
            need(occurrence != "entry", "a site is called entry")
            need(occurrence not in d.parameters, "a parameter has the name of a site")
            check_node(node)
        if "root" in x:
            need(is_text(d.root), "root is no site")
        else:
            need(isinstance(x["rules"], list), "rules is no list")
            d.rules = []
            for rule in x["rules"]:
                exactly(rule, ("patterns", "body"), "a rule")
                need(isinstance(rule["patterns"], list) and is_text(rule["body"]), "a rule")
                d.rules.append(([pattern(x) for x in rule["patterns"]], rule["body"]))
    need(is_text(p.entry) and p.entry in p.definitions, "the entry names no definition")
    entry = p.definitions[p.entry]
    need(entry.rules is None, "the entry has rules")        # "The entry has a root and exactly one parameter." [E4 66]
    need(len(entry.parameters) == 1, "the entry has not one parameter")
    for d in p.definitions.values():
        check_tree(p, d)


def check_node(node):
    """The forms of E3-a [E3 19] with the ten operations of prim [E4 42]."""
    need(isinstance(node, list) and node and is_text(node[0]), "a site has no form")
    form, rest = node[0], node[1:]
    if form in ("local", "literal", "length"):
        ok = len(rest) == 1 and is_text(rest[0])
    elif form in ("let", "get"):
        ok = len(rest) == 2 and is_texts(rest)
    elif form == "tuple":
        ok = len(rest) == 1 and is_texts(rest[0])
    elif form == "call":
        ok = len(rest) == 2 and is_text(rest[0]) and is_texts(rest[1])
        need(not ok or rest[1], "a call without arguments")                     # "at least one" [E4 66]
    elif form == "case":
        ok = len(rest) == 3 and is_text(rest[0]) and is_number(rest[1]) and is_text(rest[2])
    elif form == "case_of":
        ok = len(rest) == 4 and is_text(rest[0]) and is_text(rest[1]) and isinstance(rest[2], list) \
            and (rest[3] is None or is_text(rest[3])) \
            and all(isinstance(x, list) and len(x) == 2 and is_number(x[0]) and is_text(x[1]) for x in rest[2])
    elif form == "prim":
        ok = len(rest) == 2 and rest[0] in PRIMS and is_texts(rest[1]) and len(rest[1]) == 2
    else:
        ok = False
    need(ok, "a site of another form")


def pattern(x):
    """A pattern as the list of its levels from the outside in: ("con", choice, number) ..., then ("var", name) if the
    innermost constructor has a child [E3 19]."""
    levels = []
    while True:
        need(isinstance(x, list) and len(x) > 1 and is_text(x[0]) and is_text(x[1]), "a pattern")
        if x[0] == "var":
            need(len(x) == 2, "a pattern")
            proper(x[1], "a pattern variable")              # it may be called entry [E4 65]
            levels.append(("var", x[1]))
            return levels
        need(x[0] == "con" and len(x) == 4 and is_number(x[2]) and isinstance(x[3], list), "a pattern")
        need(len(x[3]) <= 1, "a constructor pattern with several children")
        levels.append(("con", x[1], x[2]))
        if not x[3]:
            return levels
        x = x[3][0]


def children(node):
    """The written children of a site in their order; both operands of a prim, also if they are one site."""
    form = node[0]
    if form in ("local", "literal"):
        return []
    if form == "tuple":
        return node[1]
    if form in ("call", "prim"):
        return node[2]
    if form == "case":
        return node[3:]
    if form == "case_of":
        return [node[1]] + [body for _, body in node[3]] + ([] if node[4] is None else [node[4]])
    return node[1:]                                         # let, length, get


def check_tree(p, d):
    """Each site at one place, each local with one binder in scope [E4 66]. Fills d.binder."""
    d.binder, seen, scope = {}, set(), {}                   # scope: written name -> the binders in scope that have it
    for r, (patterns, body) in enumerate(d.rules if d.rules is not None else [([], d.root)]):
        if d.rules is None:
            binders = [(f"{d.name}.{x}", ("parameter", x)) for x in d.parameters]
        else:                                               # a variable written twice in one head is one binder [E3 120]
            names = dict.fromkeys(levels[-1][1] for levels in patterns if levels[-1][0] == "var")
            binders = [(f"{d.name}.r{r}.{x}", ("variable", r, x)) for x in names]
        scope = {written: [binder] for written, binder in binders}
        stack = [body]                                      # sites, and (written name, binder or None) to open or close
        while stack:
            occurrence = stack.pop()
            if isinstance(occurrence, tuple):
                written, binder = occurrence
                if binder is None:
                    scope[written].pop()
                else:
                    scope.setdefault(written, []).append(binder)
                continue
            need(occurrence in d.sites, "a name of no site")
            need(occurrence not in seen, "a site at two places")
            seen.add(occurrence)
            node = d.sites[occurrence]
            form = node[0]
            if form == "local":
                found = scope.get(node[1], ())
                need(len(found) == 1, "a local that names no binder in scope, or two")
                d.binder[occurrence] = found[0]
            elif form == "literal":
                need(node[1] in p.pool, "a literal names no label of the pool")
            elif form == "let":
                written = f"{d.name}.{occurrence}"          # d.l, in scope in the body alone
                stack += [(written, None), node[2], (written, ("let", occurrence)), node[1]]
            elif form == "case_of":
                if node[4] is not None:
                    stack.append(node[4])
                for i, (_, arm) in enumerate(node[3]):
                    written = f"{d.name}.{occurrence}.b{i}"                      # d.s.b0
                    stack += [(written, None), arm, (written, ("branch", occurrence, i))]
                stack.append(node[1])
            else:
                if form == "call":
                    need(node[1] in p.definitions, "a call of no definition")
                    need(len(p.definitions[node[1]].parameters) == len(node[2]), "a call with a wrong number of arguments")
                written = children(node)
                stack += written[:1] if form == "prim" and written[0] == written[1] else written    # [E4 66]
    need(len(seen) == len(d.sites), "a site outside the trees")


def has_event(p, definition, occurrence):
    """Whether a site has an event, None if there is no such site [E3 116], [E4 223]."""
    d = p.definitions.get(definition)
    if d is None:
        return None
    if occurrence == "entry":
        return definition == p.entry                        # "Only the top entry is priced as entry."
    if occurrence not in d.sites:
        return None
    return d.sites[occurrence][0] not in ("let", "case_of")


def check_schedule(p, schedule):
    """[E4 215-223]"""
    p.stop = None
    if is_text(schedule):
        need(schedule == "no-external-interruption", "another schedule")
        return
    exactly(schedule, ("selection", "after", "cause"), "the schedule")
    target = place_and_visit(schedule["selection"], "the selection of the schedule")
    need(schedule["after"] in ("before-quote", "hold", "commit"), "after")
    need(is_text(schedule["cause"]), "the cause is no string")
    need(has_event(p, target[0], target[1]), "the schedule names no site with an event")
    need(target[2] > 0, "the schedule names a visit 0")
    p.stop = target, schedule["after"], schedule["cause"]


# =============================================================================================== THE GROUNDS
#
# Table E3-d [E3 93-112] with the counting rules of [E3 116-120]. a4-pair lacks no row [E4 32], so the last line of the
# table never comes.

BOUND = 100_000                                             # [ct 36]


def resolve(p, choice):
    """The count of a choice; None if it isn't declared; "many" if its name has no unique resolution [E3 118]."""
    counts = [count for name, count in p.declarations if name == choice]
    if choice in BUILTIN:
        return "many" if counts and CHOICES["redeclared-built-in"] == "none" else BUILTIN[choice]
    return None if not counts else counts[0] if len(counts) == 1 else "many"


def ground(category, cause, kind, locus, **extras):
    """Only the listed extras beside locus. detail is equal to cause [E3 91]."""
    return {"category": category, "cause": cause, "detail": cause, "phase": "pre-entry", "locus": {"kind": kind, **locus},
            **extras}


def grounds(p, observer):
    """All grounds: a list of them, and how many more there are under the roots. If there is one in all, it's in the list."""
    found = []
    if "W" not in p.grant or "C" not in p.grant:            # one or both missing count once
        found.append(ground("configuration", "missing-required-grant", "export", {"export": p.context["export"]}))
    if observer == "linked-exact":                          # "Ordinary ignores selection faults after syntax."
        where = {"selection": list(p.selection)}
        if p.selection[2] == 0:
            found.append(ground("configuration", "visit-zero", "selection", where))
        priced = has_event(p, p.selection[0], p.selection[1])
        if priced is None:
            found.append(ground("configuration", "unknown-occurrence", "selection", where))
        elif not priced:
            found.append(ground("admission", "structural-selection", "selection", where))
    if p.handle not in p.admissions:
        found.append(ground("admission", "unadmitted-handle", "handle",
                            {"admission_map": p.context["admission_map"], "offered": p.doc["offered"]}))
    earlier = set()
    for position, (name, _) in enumerate(p.declarations):   # one declaration can give two grounds
        where = {"declaration_position": position}
        if name in BUILTIN:
            found.append(ground("admission", "built-in-choice-redeclared", "declaration", where, choice=name))
        if name in earlier:
            found.append(ground("admission", "duplicate-choice-declaration", "declaration", where, choice=name))
        earlier.add(name)
    for d in p.definitions.values():
        grounds_of_definition(p, d, found)
    more = grounds_of_roots(p, found)
    return found, more


def grounds_of_definition(p, d, found):
    """Written cases, analyses and heads, "including dead ones" [E3 19], against the resolved count [E3 120]."""
    for occurrence, node in d.sites.items():
        where = {"definition": d.name, "occurrence": occurrence}
        if node[0] == "case":
            choice, number, count = node[1], node[2], resolve(p, node[1])
            if count is None:
                found.append(ground("admission", "undeclared-choice", "constructor", where, choice=choice,
                                    alternative=number))
            elif count != "many" and number >= count:
                found.append(ground("admission", "case-number-out-of-range", "constructor", where, choice=choice,
                                    alternative=number, count=count))
        elif node[0] == "case_of":
            choice, count = node[2], resolve(p, node[2])
            resolved = count is not None and count != "many"
            if count is None:
                found.append(ground("admission", "undeclared-analysis-choice", "occurrence", where, choice=choice))
            seen = set()
            for position, (number, _) in enumerate(node[3]):
                extras = {"choice": choice, "position": position, "alternative": number}
                if resolved:
                    extras["count"] = count                 # "count when resolved"
                if number in seen:
                    found.append(ground("admission", "duplicate-branch-number", "occurrence", where, **extras))
                if resolved and number >= count:            # "A repeated number is checked against the count again."
                    found.append(ground("admission", "branch-number-out-of-range", "occurrence", where, **extras))
                seen.add(number)
            if resolved and node[4] is None and sum(number < count for number in seen) < count:
                found.append(ground("admission", "incomplete-case-coverage", "occurrence", where))
    if d.rules is None:
        return
    if not d.rules:
        found.append(ground("admission", "empty-rule-definition", "definition", {"definition": d.name}))
    for r, (patterns, _) in enumerate(d.rules):
        if len(patterns) != len(d.parameters):
            counts = len(d.parameters), len(patterns)
            expected, observed = counts if CHOICES["arity-expected"] == "parameters" else counts[::-1]
            found.append(ground("admission", "rule-head-arity", "rule-head", {"definition": d.name, "rule": r},
                                expected=expected, observed=observed))
        variables = set()
        for position, levels in enumerate(patterns, 1):
            for depth, level in enumerate(levels):
                where = {"definition": d.name, "rule": r, "parameter_position": position, "payload_depth": depth}
                if level[0] == "var":
                    if level[1] in variables:
                        found.append(ground("admission", "duplicate-pattern-variable", "rule-head", where,
                                            variable=level[1]))
                    variables.add(level[1])
                    continue
                _, choice, number = level
                count = resolve(p, choice)
                if count is None:
                    found.append(ground("admission", "undeclared-pattern-choice", "rule-head", where, choice=choice))
                elif count != "many" and number >= count:
                    found.append(ground("admission", "pattern-alternative-out-of-range", "rule-head", where,
                                        choice=choice, alternative=number, count=count))


def grounds_of_roots(p, found):
    """The faulty cases on every path from the offered value, the literals and builtin_pool [E3 118], [ct 34, 36]. Gives
    their number, or puts the only one into found and gives 0 for it."""
    causes, visits, faults = {}, {}, {}
    for label in p.order:                                   # the parts of a value come before it
        entry = p.pool[label]
        causes[label] = []
        inner = ()
        if entry[0] == "case":
            _, choice, stored, number, _ = entry
            count = resolve(p, choice)
            if count is None or count != "many" and count != stored:
                causes[label].append("choice-descriptor-outside-program")
            if number >= stored:                            # "Independently test the ordinal against the stored count."
                causes[label].append("root-case-number-out-of-range")
        if entry[0] != "natural":
            inner = parts(entry)
        one = 0 if entry[0] == "natural" and CHOICES["one-visit"] == "compound" else 1
        visits[label] = min(BOUND + 2, one + sum(visits[x] for x in inner))
        faults[label] = min(BOUND + 1, len(causes[label]) + sum(faults[x] for x in inner))

    roots = []
    if p.handle in p.admissions:
        roots.append((p.admissions[p.handle], "input", {"handle": p.handle}))
    for d in p.definitions.values():
        for occurrence, node in d.sites.items():
            if node[0] == "literal":                        # each written site once, also in a repeated operand [E3 19]
                roots.append((node[1], "literal", {"definition": d.name, "occurrence": occurrence,
                                                   "site": f"{d.name}.{occurrence}"}))
    if CHOICES["walk-bounds"]:
        root_itself = 1 if CHOICES["one-visit"] == "step" else 0
        need(sum(visits[root] - root_itself for root, _, _ in roots) <= BOUND,
             "more than 100,000 visits of offered and literal roots")
        need(len(inside(p, p.reserved)) <= BOUND, "more than 100,000 labels under builtin_pool")
        need(sum(faults[root] for root in p.reserved) <= BOUND, "more than 100,000 grounds under builtin_pool")
    roots += [(root, "builtin", {}) for root in p.reserved]                     # each place is a root of its own [E3 15]
    total = sum(faults[root] for root, _, _ in roots)
    if total == 1:
        root, kind, locus = next(x for x in roots if faults[x[0]])
        path = [root]
        while not causes[path[-1]]:
            path.append(next(x for x in parts(p.pool[path[-1]]) if faults[x]))
        _, choice, stored, number, _ = p.pool[path[-1]]
        found.append(ground("admission", causes[path[-1]][0], kind, {**locus, "reference": root}, alternative=number,
                            catalogue_reference=path[-1], choice=choice, count=stored, path=path))
        return 0
    return total


def inside(p, labels):
    """These labels and all that stand inside their values, at any depth."""
    seen = set(labels)
    stack = list(seen)
    while stack:
        entry = p.pool[stack.pop()]
        for label in parts(entry) if entry[0] != "natural" else ():
            if label not in seen:
                seen.add(label)
                stack.append(label)
    return seen


# =============================================================================================== THE SCREEN


def only_variables(patterns):
    """A head without patterns counts too [M 94]. No two alike [E4 207]: a repeated variable was a ground before."""
    return all(levels[0][0] == "var" for levels in patterns)


def screen(p):
    """[E4 205, 207], [E3 126]: at a live site no operand of prim, length or get is an analysis, straight or through the
    bodies of lets."""
    reached = [p.entry]
    known = {p.entry}
    for name in reached:                                    # grows while it is walked
        d = p.definitions[name]
        if d.rules is None:
            stack = [d.root]
        else:
            stack = []
            for patterns, body in d.rules:
                stack.append(body)
                if only_variables(patterns):
                    break
        seen = set(stack)
        while stack:
            node = d.sites[stack.pop()]
            if node[0] == "call" and node[1] not in known:
                known.add(node[1])
                reached.append(node[1])
            if node[0] in ("prim", "length", "get"):
                for operand in children(node):
                    while d.sites[operand][0] == "let":
                        operand = d.sites[operand][2]
                    if d.sites[operand][0] == "case_of":
                        raise Refusal("screen", None, "an analysis as an operand at a live site")
            for child in children(node):
                if child not in seen:
                    seen.add(child)
                    stack.append(child)


# =================================================================================================== VALUES


class Value:
    """A value under its name [E4 181-191]. parts: the values in its slots; tag: [choice, count, alternative] of a case."""

    __slots__ = ("name", "kind", "number", "parts", "tag")

    def __init__(self, name, kind, number=None, parts=(), tag=None):
        self.name, self.kind, self.number, self.parts, self.tag = name, kind, number, parts, tag


def bits(n):
    return n.bit_length() or 1                              # bits(0) = 1 [E4 11]


def h(value):
    return bits(value.number) if value.kind == "natural" else 1


def header(value):
    """[M 845-861, 1076-1082]"""
    if value.kind == "natural":
        return {"kind": "natural"}
    if value.kind == "tuple":
        return {"arity": len(value.parts), "kind": "tuple"}
    choice, count, alternative = value.tag
    return {"alternative": alternative, "choice": choice, "count": count, "kind": "case"}


def digits(n):
    return format(n, "b")                                   # the highest first, zero is "0" [M 9]


def place(definition, occurrence):
    """[M 188-196]"""
    return {"definition": definition, "occurrence": occurrence, "site": f"{definition}.{occurrence}"}


def digit_range(position, value, first, last, sweep):
    """[M 733-743]"""
    return {"first": first, "last": last, "position": position, "reference": value.name, "sweep": sweep}


# ================================================================================================== THE ROWS
#
# One Plan is one row of table E3-b [E3 27-53] or E4-b [E4 87-99] for the operands of one event.


class Plan:
    # kind: "sized"; "headers", which is shr.natural far; "paired"; "work", the work only rows [E4 111-118]
    def __init__(self, kind, w, c, stage, quote=None):
        self.kind, self.w, self.c = kind, w, c              # w is None in a certified stop, c None until it is measured
        self.stage = stage                                  # called at the Commit: the value and the members of Stage
        self.quote = quote or {}                            # the members of Quote beside phase and requested
        self.measure = None                                 # sized: gives c and the members of SizePass
        self.possible = None                                # sized: S [E4 127-140]
        self.symbolic = None                                # sized: (operation for the expression, price_row, operands)
        self.certificate = None                             # certified: (a, b)
        self.position = None                                # get.inside and get.outside: the members of PositionCheck
        self.primitive = None                               # prim: the route and the kind of the result_source
        self.route_at_hold = "unreached"                    # add.natural and sub.natural keep theirs [M 962]


EXPRESSION = {                                              # [M 667-679]
    "add": "bits(left+right)", "sub": "bits(max(left-right,0))", "mul": "bits(left*right)",
    "divmod": "3+bits(quotient)+bits(remainder)", "shl": "bits(left<<right)", "shr": "bits(left>>right)",
    "and": "bits(left&right)", "or": "bits(left|right)", "xor": "bits(left^right)"}

RESULT_KIND = {                                             # [M 927]
    "add": "constructed-sum", "sub": "constructed-difference", "compare": "order-case", "mul": "constructed-product",
    "divmod": "formed-tuple", "shl": "constructed-shift", "shr": "constructed-shift", "and": "constructed-bits",
    "or": "constructed-bits", "xor": "constructed-bits"}


def as_set(*numbers):
    return "set", sorted(set(numbers))                      # "A set with equal members has them once." [E4 142]


def as_interval(lower, upper):
    return "interval", [lower, upper]


def possible_constructions(row, a, b):
    """The table of S [E4 129-140]. shl.natural and shr.natural have theirs where u and l are known."""
    m = max(a, b)
    if row == "add.natural":
        return as_set(a + 1) if a == b >= 2 else as_set(m, m + 1)
    if row == "sub.natural":
        if a < b:
            return as_interval(1, 1)
        if a == b:
            return as_interval(1, max(1, a - 1))
        if a == b + 1:
            return as_interval(1, a)
        return as_set(a - 1, a)
    if row == "mul.natural":
        return as_set(1, m) if min(a, b) == 1 else as_set(a + b - 1, a + b)
    if row == "divmod.funded":
        return as_interval(a + 4, a + 4) if b == 1 else as_interval(max(5, a - b + 4), a + 4)
    if row == "and.natural":
        return as_set(a) if a == b else as_interval(1, min(a, b))
    if row == "or.natural":
        return as_set(m)
    assert row == "xor.natural", row
    return as_set(m) if a != b else as_interval(1, max(1, a - 1))


def written_numbers(kind, members):
    """S and D as the record writes them [M 620-637]."""
    return {"kind": kind, "members": members} if kind == "set" else {"kind": kind, "lower": members[0],
                                                                     "upper": members[1]}


def width_evidence(possible, C, symbolic):
    """[M 604-618] by [E4 142-145]"""
    kind, members = possible
    image = [max(0, s - C) for s in members]
    if kind == "set":
        image = sorted(set(image))
    least, greatest = image[0], image[-1]
    return {"classification": "sufficient" if greatest == 0 else "short" if least > 0 else "undetermined",
            "deficit_image": written_numbers(kind, image),
            "exact_deficit": least if least == greatest else None,
            "exact_width": members[0] if members[0] == members[-1] else None,
            "minimum": least, "possible_widths": written_numbers(kind, members), "symbolic_deficit": symbolic}


def certified_evidence(a, b, C, symbolic):
    """The same for a certified stop of shl [E4 148-154], where 2^(b-1) and 2^b are not written out."""
    lower, upper = {"minus": 0, "plus": a, "power": b - 1}, {"minus": 1, "plus": a, "power": b}

    def image(end):
        if (1 << end["power"]) + end["plus"] <= end["minus"] + C:
            return 0
        return {**end, "minus": end["minus"] + C}

    least, greatest = image(lower), image(upper)            # lower < upper always, as b >= 3 here
    return {"classification": "sufficient" if greatest == 0 else "short" if least != 0 else "undetermined",
            "deficit_image": {"kind": "interval", "lower": least, "upper": greatest},
            "exact_deficit": 0 if greatest == 0 else None, "exact_width": None, "minimum": least,
            "possible_widths": {"kind": "interval", "lower": lower, "upper": upper}, "symbolic_deficit": symbolic}


# =================================================================================================== THE RUN


class Stopped(Exception):
    """The run ends at a refused or interrupted event; stop is the object of its terminal."""

    def __init__(self, stop, refused):
        super().__init__()
        self.stop, self.refused = stop, refused


class Unmatched(Exception):
    """No rule of the called definition fits."""

    def __init__(self, definition, arguments):
        super().__init__()
        self.definition, self.arguments = definition, arguments


class Result:
    """What a site gives. paid: the payment that supplied the value. A bare none has an origin besides, and paid is then
    the payment that supplied the subject of its analysis [M 215, 236, 255]."""

    __slots__ = ("value", "paid", "origin")

    def __init__(self, value, paid, origin=None):
        self.value, self.paid, self.origin = value, paid, origin

    def supplier(self):
        """[M 226-230]"""
        return self.origin or self.paid


class Activation:
    """env: binder -> its value and the members of `source` that a read of it writes [M 116-163]."""

    def __init__(self, d):
        self.d, self.number, self.env = d, None, {}


encode = json.JSONEncoder(ensure_ascii=False, sort_keys=True, separators=(",", ":"), check_circular=False).encode
# [M 5]. Sorting by code points is sorting by the bytes of UTF-8, and no text of a document has anything to escape.


class Frame:
    """A call, a tuple, a case, a prim, a length or a get whose children are being evaluated. item is what stands for it in
    pending_arguments, pending_construction or pending_primitives [M 259-305], and text the same as written in a line."""

    def __init__(self, act, occurrence, node):
        self.act, self.occurrence, self.node = act, occurrence, node
        self.event = node[1] if node[0] == "prim" else node[0]
        self.children, self.results = children(node), []
        self.completed, self.reads = [], []
        self.item = {**place(act.d.name, occurrence), "activation": act.number, "completed": self.completed}
        if self.event == "call":
            self.kind = "pending_arguments"
            self.item["target"] = node[1]
        else:
            self.item["event"] = self.event
            self.kind = "pending_primitives"
            if self.event in ("tuple", "case"):
                self.kind = "pending_construction"
                self.item["contribution_reads"] = self.reads

    def next(self):
        """The child to evaluate now, or None if all are obtained."""
        position = len(self.results)
        if position == len(self.children):
            return None
        self.item["position"], self.item["child"] = position + 1, self.children[position]
        self.text = encode(self.item)
        return self.children[position]

    def obtain(self, result):
        self.results.append(result)
        position = len(self.results)
        item = {"position": position, "reference": result.value.name}
        if result.origin:                                   # a bare none has origin alone here [M 238-257]
            item["origin"] = result.origin
        else:
            item["paid_event"] = result.paid
        if self.event != "call":
            item["site"] = place(self.act.d.name, self.children[position - 1])
        self.completed.append(item)
        if self.event in ("tuple", "case"):                 # [M 307-317]
            self.reads.append({"access": "argument-contribution", "contribution": h(result.value),
                               "phase": "OperandObtained", "position": position, "reference": result.value.name})


SAME = "\0"


class Run:
    def __init__(self, p, observer, limit):
        self.p, self.observer, self.limit = p, observer, limit
        self.lines, self.size = [], 0
        self.values_of_the_pool()
        self.context = self.start_context()
        self.texts = {"start_context": encode(self.context)}                         # see write
        self.initial = [p.grant["W"], p.grant["C"]]
        self.left, self.paid, self.latest = self.initial, [0, 0], [0, 0]
        self.commits = self.formed = self.activations = 0
        self.visits = {}
        self.sample = None                                  # of the selected event: its debit and what was left
        self.analyses = []                                  # entered and not yet selected
        self.pending = {"pending_arguments": [], "pending_construction": [], "pending_primitives": []}

    # --------------------------------------------------------------------------------- the start

    def values_of_the_pool(self):
        p, self.pool = self.p, {}
        for label in p.order:
            entry = p.pool[label]
            if entry[0] == "natural":                       # the number zero has one name under whatever label [E4 185]
                self.pool[label] = Value(label if entry[1] else ZERO, "natural", entry[1])
            elif entry[0] == "tuple":
                self.pool[label] = Value(label, "tuple", parts=tuple(self.pool[x] for x in entry[1]))
            else:
                self.pool[label] = Value(label, "case", parts=(self.pool[entry[4]],), tag=list(entry[1:4]))
        # "The start uses a value of the pool if it is offered, stands in builtin_pool, is the literal of any site, also in
        # a definition that nobody calls, or is inside such a value, at any depth." [E4 191]
        used = [p.admissions[p.handle], *p.reserved]
        used += [node[1] for d in p.definitions.values() for node in d.sites.values() if node[0] == "literal"]
        used = inside(p, used)
        self.empty, self.none, empty = Value(EMPTY_TUPLE, "tuple"), None, None
        for label in used:                                  # no two labels hold ⟨⟩, and no two option.0(⟨⟩)
            if p.pool[label] == ("tuple", ()):
                self.empty, empty = self.pool[label], label
        for label in used:
            if p.pool[label] == ("case", "option", 2, 0, empty):
                self.none = self.pool[label]
        if self.none is None:
            self.none = Value(BUILTIN_NONE, "case", parts=(self.empty,), tag=["option", 2, 0])
        self.zero = Value(ZERO, "natural", 0)               # the standing zero, also if the pool has none

    def start_context(self):
        """[M 63-95]"""
        p = self.p
        coverage = {d.name: "all-variable-head" if any(only_variables(patterns) for patterns, _ in d.rules)
                    else "coverage-unestablished" for d in p.definitions.values() if d.rules is not None}
        context = {**p.context, "admitted_input": self.pool[p.admissions[p.handle]].name,
                   "choices": {**dict(p.declarations), **BUILTIN}, "entry": p.entry, "grant": p.grant,
                   "meaning_manifest": {"head_coverage": coverage, "possible_effects":
                                        ["unmatched-call"] if "coverage-unestablished" in coverage.values() else []},
                   "offered": p.doc["offered"], "selection": p.doc["selection"]}
        if ("natural", 0) in p.pool.values():               # used or not
            context["canonical_zero"] = ZERO
        return context

    # --------------------------------------------------------------------------------- the lines

    def write(self, line):
        """start_context and the pending frames are the same in many lines. So their texts are kept, and SAME stands for
        them until the line is encoded. No text of a document has the byte 0."""
        line.update(batch=self.p.doc["batch"], start=self.p.doc["start"], observer=self.observer)
        line = encode(line)
        for name in ("start_context", *self.pending):
            if f'"{name}":"\\u0000"' in line:
                text = self.texts.get(name) or "[" + ",".join(x.text for x in self.pending[name]) + "]"
                line = line.replace(f'"{name}":"\\u0000"', f'"{name}":{text}', 1)
        line = line.encode("utf-8")
        self.size += len(line)
        if len(self.lines) >= self.limit or self.size > MOST_BYTES:
            raise TooLong()
        self.lines.append(line)

    def structure(self, transition, act, occurrence, members):
        """A line `private-structure` [M 1015]."""
        self.write({"kind": "private-structure", "start_context": SAME, "transition": transition,
                    "activation": act.number, "available": self.left, "committed_prefix": self.commits,
                    **place(act.d.name, occurrence), **members})

    def visit(self, definition, occurrence):
        """Events and analyses each count the visits of their own site; no site has both."""
        self.visits[definition, occurrence] = visit = self.visits.get((definition, occurrence), 0) + 1
        return visit

    # --------------------------------------------------------------------------------- one event

    def event(self, act, definition, occurrence, name, source, plan):
        """One reached event with its line [M 15-61] and its phases [E4 109-125]. Gives the Result of a Commit."""
        where, visit = place(definition, occurrence), self.visit(definition, occurrence)
        W, C = self.left
        w, c = plan.w, plan.c
        target, after, cause = self.p.stop or (None, None, None)
        if target != (definition, occurrence, visit):
            after = None
        sized = plan.kind in ("sized", "headers")
        before = self.commits
        fragments, reached, released = [], [], []           # fragments, holds_reached, holds_released
        requested = deficits = value = paid = debit = stop = None
        phase = "HostStop"
        route = "unreached"                                 # of `primitive`, if the event doesn't commit

        def refuse(axis, check, asked, lacking):
            nonlocal stop, phase, requested, deficits
            phase, requested, deficits = check, asked, lacking
            stop = {**where, "axis": axis, "limiting_scope": "serial-root", "phase": check, "visit": visit}     # [M 983]

        def interrupt(outstanding):                         # [M 995-1009]
            nonlocal stop
            stop = {**where, "after": after, "cause": cause, "committed_pair": self.paid, "committed_prefix": self.commits,
                    "outstanding_at_stop": outstanding, "phase": "HostStop", "visit": visit}
            if after != "before-quote":
                stop["scheduled_stage"] = "after_full_hold" if after == "hold" else "after_commit"

        if after == "before-quote":                         # before every refusal, and no phase is reached [E4 219, 223]
            interrupt([0, 0])
        else:
            asked = [w, None if sized else c]               # [E4 124]; both null in a certified stop, as w is None there
            fragments.append({"phase": "Quote", "requested": asked, **plan.quote})
            if plan.kind == "paired":                       # [M 515-521], each axis by itself
                fragments.append({"phase": "PairCheck", "work_affordable": w <= W, "construction_affordable": c <= C})
            else:
                fragments.append({"phase": "WorkCheck", "affordable": w is not None and w <= W})
            if w is None or w > W:                          # work first [E4 119]
                if sized:
                    evidence = self.evidence(plan, where, visit, W, C)
                    fragments[-1].update(size_pass="unreached", **evidence)                             # [M 530-538]
                    exact = evidence["width_evidence"]                                                  # [E4 122, 123]
                    refuse("work", "WorkCheck", [w, None if w is None else exact["exact_width"]],
                           [None if w is None else w - W, exact["exact_deficit"]])
                elif plan.kind == "paired":
                    refuse("work", "PairCheck", [w, c], [w - W, max(0, c - C)])
                else:
                    refuse("work", "WorkCheck", [w, c], [w - W, 0])
            elif plan.kind == "paired" and c > C:
                refuse("construction", "PairCheck", [w, c], [0, c - C])
            else:
                if sized:
                    reached.append([w, 0])
                    fragments.append({"phase": "WorkHold", "pair": [w, 0], "unreserved": [W - w, C]})
                    if plan.kind == "sized":                # the size pass runs also if C = 0 [E4 120]
                        c, members = plan.measure()
                        fragments.append({"phase": "SizePass", "construction": c, **members})
                    if c > C:
                        released.append([w, 0])
                        fragments += [{"phase": "ConstructionCheck", "affordable": False, "deficit": c - C},
                                      {"phase": "Release", "pair": [w, 0]}]
                        refuse("construction", "ConstructionCheck", [w, c], [0, c - C])
                if not stop:
                    requested, deficits = [w, c], [0, 0]
                    reached.append([w, c])
                    fragments.append({"phase": "FullHold", "pair": [w, c], "unreserved": [W - w, C - c]})
                    if sized:
                        fragments[-1]["replaces"] = [w, 0]
                    if after == "hold":                     # [E4 220]
                        released.append([w, c])
                        fragments += [{"phase": "HostStop", "after": "hold", "cause": cause, "outstanding": [w, c]},
                                      {"phase": "Release", "pair": [w, c]}]
                        interrupt([w, c])
                        route = plan.route_at_hold
                    else:
                        phase, self.commits = "Commit", self.commits + 1
                        value, stage = plan.stage()
                        paid = {**where, "activation": act.number if act else 1, "commit_ordinal": self.commits,
                                "visit": visit}             # [M 198-209]
                        debit = self.latest = [w, c]
                        self.left, self.paid = [W - w, C - c], [self.paid[0] + w, self.paid[1] + c]
                        if plan.position:
                            fragments.append({"phase": "PositionCheck", **plan.position})
                        fragments += [{"phase": "Stage", **stage},
                                      {"phase": "Commit", "debit": debit, "paid_event": paid, "publication": stage}]
                        if self.p.selection == (definition, occurrence, visit):
                            self.sample = debit, self.left
                        if after == "commit":               # [E4 221]
                            interrupt([0, 0])

        terminal = {}
        if paid:
            terminal["commit"] = paid
        if stop:
            terminal["stop"] = stop
        line = {**where, "activation": act.number if act else None, "attempted_debit": debit, "balances_before": [W, C],
                "committed_pair": self.paid, "committed_prefix_after": self.commits, "committed_prefix_before": before,
                "debit_attempted": debit is not None, "deficits": deficits, "event": name, "event_debit": debit or [0, 0],
                "fragments": fragments, "held_account": [], "holds_consumed": [debit] if debit else [],
                "holds_reached": reached, "holds_released": released, "initial": self.initial, "kind": "private-event",
                "latest_debit": self.latest, "outstanding": [0, 0], "pending_arguments": SAME, "phase": phase,
                "request_prefix": [], "requested": requested, "settled": self.left, "source": source, "start_context": SAME,
                "terminal": terminal, "trail_prefix": [], "visit": visit}
        for pending in ("pending_construction", "pending_primitives"):
            if self.pending[pending]:
                line[pending] = SAME
        if after == "before-quote":
            line["pending_loops"] = []
            line["pending_primitives"] = SAME
        elif plan.primitive:                                # [M 958-968]
            line["primitive"] = {"position_check": "unreached", "result_source": "unreached", "route": route}
            if paid:
                line["primitive"].update(route=plan.primitive[0],
                                         result_source={"kind": plan.primitive[1], "reference": value.name})
                if plan.primitive[0] == "natural-compare":
                    del line["primitive"]["position_check"]
        self.write(line)
        if stop:
            raise Stopped(stop, not after or "axis" in stop)
        return Result(value, paid)

    def evidence(self, plan, where, visit, W, C):
        """What a refused WorkCheck of a sized row writes besides: width_evidence and work_certificate [M 530-538]."""
        operation, price_row, operands = plan.symbolic
        symbolic = {**where, "C": C, "expression": f"max(0,{EXPRESSION[operation]}-C)", "operands": operands,
                    "price_row": price_row, "profile": self.p.context["descriptors"]["profile"], "visit": visit}
        if not plan.certificate:
            return {"width_evidence": width_evidence(plan.possible, C, symbolic)}
        a, b = plan.certificate
        work = {**where, "W": W, "expression": "a+b+R+T+gamma-W", "operands": operands, "price_row": price_row,
                "profile": symbolic["profile"], "visit": visit}                                         # [M 693-707]
        return {"width_evidence": certified_evidence(a, b, C, symbolic),
                "work_certificate": {"available": W, "power": b - 1, "row": "shl.natural", "symbolic_deficit": work,
                                     "width": b}}                                                       # [M 681-691]

    def form(self, kind, number=None, parts=(), tag=None):
        """Every value formed takes the next number, whatever its contents are [E4 189-199]."""
        self.formed += 1
        return Value(["formed", self.formed], kind, number, parts, tag)

    # --------------------------------------------------------------------------------- entry, reads, calls

    def read_only(self, act, occurrence, name, source, value):
        """literal.read and local.read: [1,0] [E3 45, 46]"""
        plan = Plan("work", 1, 0, lambda: (value, {"reference": value.name}))
        return self.event(act, act.d.name, occurrence, name, source, plan)

    def enter_definition(self, callee, values):
        """The Stage of the entry and of a call [M 751-757, 884-892]: the next activation, its parameters bound."""
        self.activations += 1
        callee.number, bindings = self.activations, []
        for parameter, value in zip(callee.d.parameters, values):
            binding = {"binder": f"{callee.d.name}.{parameter}", "bound_by_commit": self.commits, "reference": value.name}
            callee.env["parameter", parameter] = value, binding                 # the same three members [M 116-122]
            bindings.append(binding)
        return None, {"activation": callee.number, "bindings": bindings, "definition": callee.d.name}

    def call(self, frame):
        """call.ordinary and, for a definition with rules, its rule-selection. Gives the Commit of the call, the callee's
        activation and the body to run."""
        act, occurrence, results = frame.act, frame.occurrence, frame.results
        target = self.p.definitions[frame.node[1]]
        callee, values = Activation(target), [x.value for x in results]
        ready = []                                          # prepayment and ready_arguments [M 246-257]
        for position, x in enumerate(results, 1):
            ready.append({"paid_event": x.paid, "position": position, "reference": x.value.name})
            if x.origin:
                ready[-1]["origin"] = x.origin
        source = {"child_sites": frame.children, "formals": [f"{target.name}.{x}" for x in target.parameters],
                  "target": target.name}
        plan = Plan("work", 1, 0, lambda: self.enter_definition(callee, values), {"prepayment": ready})
        line = {"ready_arguments": ready, "target": target.name}
        try:
            paid = self.event(act, act.d.name, occurrence, "call", source, plan).paid
        except Stopped as end:
            if target.rules is not None and end.refused:    # an interrupted call has no such line [M 13]
                self.structure("rule-selection", act, occurrence,
                               {**line, "phase": "WorkCheck", "selection": "unreached", "visit": end.stop["visit"]})
            raise
        if target.rules is None:
            return paid, callee, target.root
        rejected = []
        line.update(call_commit_ordinal=paid["commit_ordinal"], callee_activation=callee.number, phase="RuleSelection",
                    rejected=rejected, visit=paid["visit"])
        for r, (patterns, body) in enumerate(target.rules):
            accesses, bindings, failure = self.try_head(callee, r, patterns, results, paid["commit_ordinal"])
            if not failure:
                line.update(selection="matched", selected={
                    "accesses": accesses, "body": place(target.name, body), "rule": r,
                    "substitution": [members for _, _, members in bindings]})                           # [M 1140-1149]
                self.structure("rule-selection", act, occurrence, line)
                for binder, value, members in bindings:
                    callee.env[binder] = value, members
                return paid, callee, body
            rejected.append({"accesses": accesses, "discarded_bindings": [members for _, _, members in bindings],
                             "rule": r, **failure})                                                     # [M 1151-1161]
        line.update(selection="unmatched", failure={
            "argument_references": [x.name for x in values], "definition": target.name, "held": []})    # [M 1196-1204]
        self.structure("rule-selection", act, occurrence, line)
        raise Unmatched(target.name, values)

    def try_head(self, callee, r, patterns, results, ordinal):
        """[M 1163-1194]: the accesses, the variables bound so far, and None or why the head doesn't fit."""
        accesses, bindings = [], []

        def access(name, depth, value, **members):
            accesses.append({"access": name, "parameter_position": position, "payload_depth": depth,
                             "phase": "RuleSelection", "reference": value.name, **members})

        def mismatch(depth, reason, **members):
            return accesses, bindings, {"failing_position": position,
                                        "failure": {"payload_depth": depth, "reason": reason, **members}}

        for position, (levels, argument) in enumerate(zip(patterns, results), 1):
            value = argument.value
            for depth, level in enumerate(levels):
                if level[0] == "var":                       # it makes no access
                    members = {"activation": callee.number, "argument_paid_event": argument.paid,
                               "argument_reference": argument.value.name,
                               "binder": f"{callee.d.name}.r{r}.{level[1]}", "bound_at_prefix": ordinal,
                               "parameter_position": position, "payload_depth": depth, "reference": value.name,
                               "rule": r}                                                               # [M 150-163]
                    if argument.origin:
                        members["argument_origin"] = argument.origin
                    bindings.append((("variable", r, level[1]), value, members))
                    break
                _, choice, number = level
                access("pattern-header", depth, value, header=header(value))
                if value.kind != "case":
                    return mismatch(depth, "non-case")
                expected = [choice, self.context["choices"][choice], number]
                if value.tag != expected:
                    return mismatch(depth, "different-tag", expected=expected, observed=value.tag)
                payload = value.parts[0]
                access("pattern-payload-reference", depth, value, obtained_reference=payload.name)
                value = payload
            else:                                           # the innermost constructor has no child
                access("empty-payload-header", depth + 1, value, header=header(value))
                if value.kind != "tuple" or value.parts:
                    return mismatch(depth + 1, "non-empty-payload")
        return accesses, bindings, None

    # --------------------------------------------------------------------------------- tuple, case, length, get, prim

    def operate(self, frame):
        """The event of a frame whose children are all obtained, but for a call."""
        values = [x.value for x in frame.results]
        source = {"operands": frame.completed}
        if frame.event in ("tuple", "case"):
            plan = self.plan_formation(frame, source, values)
        else:
            headers = []                                    # [M 412-427]
            for position, value in enumerate(values, 1):
                headers.append({"access": "operand-header", "contribution": h(value), "kind": value.kind,
                                "phase": "Quote", "position": position, "reference": value.name})
                if value.kind == "natural":
                    headers[-1]["width"] = h(value)
            if frame.event == "length":
                plan = self.plan_length(*values)
                if values[0].kind == "tuple":
                    headers[0]["arity"] = len(values[0].parts)
            elif frame.event == "get":
                plan = self.plan_get(*values)
            else:
                plan = self.plan_prim(frame.event, *values)
            plan.quote["operand_headers"] = headers
        return self.event(frame.act, frame.act.d.name, frame.occurrence, frame.event, source, plan)

    def plan_formation(self, frame, source, values):
        """tuple.form [s+j+1, j+1] and case.form [h+2, 2] [E3 33, 53]"""
        j, tag = len(values), None
        if frame.event == "case":
            _, choice, alternative, _ = frame.node
            tag = [choice, self.context["choices"][choice], alternative]
            source.update(alternative=alternative, choice=choice, count=tag[1])                         # [M 173-180]

        def stage():
            made = self.form(frame.event, parts=tuple(values), tag=tag)
            return made, {"header": header(made), "reference": made.name, "slots": [x.name for x in values]}

        return Plan("paired", sum(map(h, values)) + j + 1, j + 1, stage, {"arity": j, "contribution_reads": frame.reads})

    def handed_on(self, value, route, kind, accesses=()):
        """The Stage of get and of length.wrong-kind [M 784-791]."""
        return lambda: (value, {"accesses": list(accesses), "reference": value.name,
                                "result_source": {"kind": kind, "reference": value.name}, "route": route})

    def plan_length(self, value):
        """length.tuple [1+bits(j), bits(j)], length.wrong-kind [h+1, 0] [E3 42, 43]"""
        if value.kind != "tuple":
            return Plan("work", h(value) + 1, 0, self.handed_on(self.none, "wrong-kind", "admitted-none"))
        j = len(value.parts)

        def stage():
            made = self.form("natural", j)
            return made, {"accesses": [], "arity": j, "reference": made.name,
                          "result_source": {"kind": "arity", "reference": made.name}, "route": "tuple", "width": bits(j)}

        return Plan("paired", 1 + bits(j), bits(j), stage)

    def plan_get(self, subject, index):
        """[h(t)+h(i)+1, 0] in all three rows; inside, h(t) is 1 and h(i) is bits(i) [E3 39-41]"""
        w = h(subject) + h(index) + 1
        if subject.kind != "tuple" or index.kind != "natural":
            return Plan("work", w, 0, self.handed_on(self.none, "wrong-kind", "admitted-none"))
        i, j = index.number, len(subject.parts)
        if i < j:
            field = subject.parts[i]
            slot = {"access": "field-slot", "index": i, "obtained_reference": field.name, "phase": "Stage",
                    "position": 1, "reference": subject.name}                                           # [M 936-945]
            plan = Plan("work", w, 0, self.handed_on(field, "in-range", "field-slot", [slot]))
        else:
            plan = Plan("work", w, 0, self.handed_on(self.none, "out-of-range", "admitted-none"))
        accesses = []                                       # [M 565-574, 592-602]
        if j >= 1 and bits(i) <= bits(j):
            accesses.append({"access": "index-value", "phase": "PositionCheck", "position": 2, "reference": index.name,
                             "value": i})
        plan.position = {"accesses": accesses, "arity": j, "in_range": i < j, "index": index.name, "tuple": subject.name}
        return plan

    def plan_prim(self, op, left, right):
        if left.kind == right.kind == "natural":
            if op == "compare":
                return self.plan_compare(left, right)
            return self.plan_add_sub(op, left, right) if op in ("add", "sub") else self.plan_seven(op, left, right)
        # A wrong kind: w = h(x)+h(y)+1, nothing is formed, the admitted none is handed on [E4 83, 101].
        both = [h(left), h(right)]
        old = op in ("add", "sub", "compare")
        route = "wrong-kind" if old else f"{op}.wrong-kind"
        price = {"R": 0, "T": 0, "alpha": sum(both), "contributions": both, "gamma": 1, "route": route}     # [M 468-479]
        member = "b8_price" if op == "compare" else f"wrong_kind_{op}_price" if old else "e4_price"
        plan = Plan("work", sum(both) + 1, 0, lambda: (self.none, {"construction": 0, "reference": self.none.name}),
                    {member: price})
        plan.primitive = route, "admitted-none"
        return plan

    def plan_compare(self, left, right):
        """[a+b+3+4p+γ, 2], γ = 1, and 1+2m if a = b [E3 36, 37]"""
        x, y = left.number, right.number
        a, b = bits(x), bits(y)
        m, p = max(a, b), bits(2 * (a + b + 2))
        gamma = 1 + 2 * m if a == b else 1
        price = {"R": 3, "T": 4 * p, "a": a, "alpha": a + b, "b": b, "gamma": gamma, "m": m, "p": p,
                 "route": "natural-compare"}                                                            # [M 495-509]

        def stage():
            made = self.form("case", parts=(self.empty,), tag=["order", 3, 0 if x < y else 1 if x == y else 2])
            if a != b:                                      # [M 894-912], [E4 171, 172]
                witness = {"digit_ranges": [], "method": "width", "widths": [a, b]}
            else:
                differ = bits(x ^ y) - 1 if x != y else None
                last = differ or 0
                witness = {"digit_ranges": [digit_range(1, left, a - 1, last, "compare"),
                                            digit_range(2, right, a - 1, last, "compare")],
                           "first_difference": differ, "method": "digits"}
            return made, {"construction": 2, "header": header(made), "order_witness": witness,
                          "payload_source": {"kind": "admitted-empty-tuple", "reference": self.empty.name},
                          "reference": made.name, "slots": [self.empty.name]}                           # [M 803-812]

        plan = Plan("paired", a + b + 3 + 4 * p + gamma, 2, stage, {"b8_price": price})
        plan.primitive = "natural-compare", RESULT_KIND["compare"]
        return plan

    def number_stage(self, result, ranges):
        """The Stage of the natural rows that form one number, and of shl.zero [M 793-801]."""
        def stage():
            n = result()
            made = self.form("natural", n)
            return made, {"binary_digits": digits(n), "digit_ranges": ranges(n), "natural": n, "reference": made.name,
                          "width": bits(n)}
        return stage

    def plan_add_sub(self, op, left, right):
        """add [a+b+(m+1)+4p+2(m+1), bits(x+y)], sub [a+b+a+4p+2(m+1), bits(max(x-y,0))] [E3 29, 50]"""
        x, y = left.number, right.number
        a, b = bits(x), bits(y)
        m, p = max(a, b), bits(2 * (a + b + 2))
        R = m + 1 if op == "add" else a
        w = a + b + R + 4 * p + 2 * (m + 1)
        n = x + y if op == "add" else max(x - y, 0)
        price = {"R": R, "T": 4 * p, "left_width": a, "m": m, "p": p, "right_width": b, "work": w}      # [M 481-493]
        columns = [digit_range(1, left, 0, a - 1, "column"), digit_range(2, right, 0, b - 1, "column")]     # [E4 162]
        plan = Plan("sized", w, None, self.number_stage(lambda: n, lambda _: columns), {f"natural_{op}_price": price})
        plan.measure = lambda: (bits(n), {"digit_ranges": columns})
        plan.possible = possible_constructions(f"{op}.natural", a, b)
        plan.symbolic = op, op, [left.name, right.name]     # price_row is "add" or "sub" for these two [M 662]
        plan.primitive = f"natural-{op}", RESULT_KIND[op]
        plan.route_at_hold = f"natural-{op}"
        return plan

    def plan_seven(self, op, left, right):
        """Table E4-b [E4 85-99] with its digits [E4 158-175] and S [E4 127-140], for two numbers."""
        x, y = left.number, right.number
        a, b = bits(x), bits(y)
        m, W = max(a, b), self.left[0]
        u, l = 2 ** b - 1 if b < bits(W) + 2 else None, 2 ** (b - 1) if b > 1 else 0    # u is not used if certified
        p = bits(2 * (a + b + 2))                           # but the shifts have their own
        names = [left.name, right.name]
        price = {"a": a, "alpha": a + b, "b": b}

        def plan(row, kind, R, p, T, gamma, c, stage):
            price.update(R=R, T=T, gamma=gamma, p=p, route=row)                                         # [M 429-446]
            made = Plan(kind, a + b + R + T + gamma, c, stage, {"e4_price": price})
            made.symbolic = op, row, names
            made.primitive = row, RESULT_KIND[op]
            return made

        if op == "mul":
            R = a + b
            n = x * y
            columns = [digit_range(1, left, 0, a - 1, "column"), digit_range(2, right, 0, b - 1, "column")]
            made = plan("mul.natural", "sized", R, p, R + 8 * p, a * b + 2 * R, None,
                        self.number_stage(lambda: n, lambda _: []))
            made.measure = lambda: (bits(n), {"digit_ranges": columns})
            made.possible = possible_constructions("mul.natural", a, b)
            return made

        if op == "divmod":
            positive = b >= 2 or y > 0                      # at b = 1 the zero mark decides [E4 105]
            price["divisor_classification"] = {"classification": "positive" if positive else "zero", "method":
                                               "validated-width" if b >= 2 else "zero-mark", "reference": right.name}
            if not positive:
                return plan("divmod.zero", "paired", 3, p, 0, 1, 3, self.stage_division_by_zero(left))
            B, K, R = b + 1, max(1, a - b + 1), a + 4
            price["K"] = K
            q, r = divmod(x, y)
            widths = {"quotient": bits(q), "remainder": bits(r)}
            if a < b:
                ranges = [digit_range(1, left, a - 1, 0, "remainder-emission")]
                return plan("divmod.short", "paired", R, p, 8 * p, R, a + 4,
                            self.stage_division(q, r, a + 4, widths, ranges))
            c = 3 + bits(q) + bits(r)
            made = plan("divmod.funded", "sized", R, p, B + K + 8 * p, B + K * (B + 1) + b + R, None,
                        self.stage_division(q, r, c, widths, []))
            ranges = [digit_range(1, left, a - 1, 0, "dividend"), digit_range(2, right, 0, b - 1, "divisor")]
            made.measure = lambda: (c, {"digit_ranges": ranges, "widths": widths})
            made.possible = possible_constructions("divmod.funded", a, b)
            return made

        amount = [digit_range(2, right, b - 1, 0, "amount")]
        if op == "shl":
            if x == 0:                                      # whatever the amount and W are [E4 105]
                return plan("shl.zero", "paired", 1, bits(2 * (1 + 2)), 4 * bits(2 * (1 + 2)), 1, 1,
                            self.number_stage(lambda: 0, lambda _: []))
            if b >= bits(W) + 2:                            # the certified stop [E4 148-150]
                price["route"] = "shl.natural"
                made = Plan("sized", None, None, None, {"e4_price": price})
                made.symbolic, made.certificate = (op, "shl.natural", names), (a, b)
                made.primitive = "shl.natural", RESULT_KIND[op]
                return made
            R = a + u
            p = bits(2 * (R + 2))
            made = plan("shl.natural", "sized", R, p, 4 * p, b + R, None,
                        self.number_stage(lambda: shifted(x, y), lambda _: [digit_range(1, left, 0, a - 1, "copy")]))
            made.measure = lambda: (a + y, {"digit_ranges": amount})
            made.possible = as_interval(a + l, a + u)
            return made

        if op == "shr":
            p = bits(2 * (a + 2))
            copy = [digit_range(1, left, y, a - 1, "copy")] if y < a else []
            stage = self.number_stage(lambda: x >> y if y < a else 0, lambda _: copy)
            if b <= bits(a):                                # near
                R = max(1, a - l)
                made = plan("shr.natural", "sized", R, p, 4 * p, b + R, None, stage)
                made.measure = lambda: (max(1, a - y), {"digit_ranges": amount})
                made.possible = as_interval(max(1, a - u), max(1, a - l)) if u is not None else \
                    as_interval(max(1, a - (2 ** b - 1)), max(1, a - l))
                return made
            made = plan("shr.natural", "headers", 1, p, 4 * p, 1, 1, stage)                             # far
            made.quote["header_size"] = {"basis": "headers", "construction": 1, "size_pass": "unreached"}
            made.possible = as_interval(1, 1)
            return made

        R = t = min(a, b) if op == "and" else m
        n = x & y if op == "and" else x | y if op == "or" else x ^ y
        c = bits(n)
        size, emission = [], []
        for position, operand, v in ((1, left, a), (2, right, b)):                                      # [E4 170]
            if min(t, v) >= c:
                size.append(digit_range(position, operand, min(t, v) - 1, c - 1, "column"))
            emission.append(digit_range(position, operand, 0, min(c, v) - 1, "column"))
        made = plan(f"{op}.natural", "sized", R, p, 4 * p, R + 1, None, self.number_stage(lambda: n, lambda _: emission))
        made.measure = lambda: (c, {"digit_ranges": size})
        made.possible = possible_constructions(f"{op}.natural", a, b)
        return made

    def stage_division_by_zero(self, dividend):
        """⟨0, x⟩: one formed tuple over the standing zero and the dividend [E4 83, 199], [M 821-829, 875-882]"""
        def stage():
            made = self.form("tuple", parts=(self.zero, dividend))
            return made, {"construction": 3, "header": header(made), "reference": made.name,
                          "slot_origins": [{"reference": ZERO, "source": "descriptor-canonical-zero"},
                                           {"reference": dividend.name, "source": "obtained-dividend"}],
                          "slots": [ZERO, dividend.name]}
        return stage

    def stage_division(self, q, r, c, widths, ranges):
        """⟨q, r⟩: three formed values, the quotient, the remainder and the tuple [E4 195], [M 831-841, 863-873]"""
        def stage():
            quotient = self.form("natural", q)
            remainder = self.form("natural", r)
            made = self.form("tuple", parts=(quotient, remainder))
            stages = [{"binary_digits": digits(x.number), "natural": x.number, "reference": x.name, "role": role,
                       "width": bits(x.number)} for x, role in ((quotient, "quotient"), (remainder, "remainder"))]
            return made, {"construction": c, "digit_ranges": ranges, "header": header(made), "natural_stages": stages,
                          "reference": made.name, "slots": [quotient.name, remainder.name], "widths": widths}
        return stage

    # --------------------------------------------------------------------------------- let and analysis

    def extend(self, act, occurrence, result):
        """let-extension [M 1050-1059]; a read of the binder shows the same and the activation [M 124-134]."""
        members = {"binder": f"{act.d.name}.{occurrence}", "bound_at_prefix": self.commits,
                   "let_site": place(act.d.name, occurrence), "reference": result.value.name}
        if result.origin:
            members["initializer_origin"] = result.origin
        else:
            members["initializer_paid_event"] = result.paid
        self.structure("let-extension", act, occurrence, members)
        act.env["let", occurrence] = result.value, {"activation": act.number, **members}

    def enter_analysis(self, act, occurrence):
        """analysis-enter [M 1017-1024]"""
        _, subject, choice, _, _ = act.d.sites[occurrence]
        members = {"choice": [choice, self.context["choices"][choice]], "subject_prefix_before": self.commits,
                   "subject_site": place(act.d.name, subject), "visit": self.visit(act.d.name, occurrence)}
        self.structure("analysis-enter", act, occurrence, members)
        self.analyses.append((act, occurrence, members))

    def select(self, result):
        """analysis-select [M 1026-1038, 1084-1138]. Gives the site that runs next, or the bare none and no site."""
        act, occurrence, entered = self.analyses.pop()
        _, _, _, arms, otherwise = act.d.sites[occurrence]
        subject, where = result.value, place(act.d.name, occurrence)
        accesses = [{"access": "subject-header", "phase": "AnalysisSelection", "reference": subject.name}]
        following = none = None
        if subject.kind != "case" or subject.tag[:2] != entered["choice"]:
            selection = {"kind": "Q-CaseNone", "reference": self.none.name}
            none = Result(self.none, result.paid, {**where, "activation": act.number, "origin": "Q-CaseNone",
                                                   "visit": entered["visit"]})                          # [M 211-224]
        else:
            chosen = next((i for i, (number, _) in enumerate(arms) if number == subject.tag[2]), None)
            following = otherwise if chosen is None else arms[chosen][1]
            selection = {"body": place(act.d.name, following), "kind": "else"}
            if chosen is not None:
                payload = subject.parts[0]
                accesses.append({"access": "payload-reference", "obtained_reference": payload.name,
                                 "phase": "AnalysisSelection", "reference": subject.name})
                binding = {"activation": act.number, "analysis_site": where, "analysis_visit": entered["visit"],
                           "binder": f"{act.d.name}.{occurrence}.b{chosen}", "bound_at_prefix": self.commits,
                           "branch_position": chosen, "reference": payload.name, "subject_origin": result.supplier(),
                           "subject_reference": subject.name}                                           # [M 136-148]
                act.env["branch", occurrence, chosen] = payload, binding
                selection.update(binding=binding, kind="branch", position=chosen)
        self.structure("analysis-select", act, occurrence, {
            **entered, "accesses": accesses, "selection": selection, "subject_header": header(subject),
            "subject_origin": result.supplier(), "subject_reference": subject.name})
        return following, none

    # --------------------------------------------------------------------------------- the whole run

    def evaluate(self, act, occurrence):
        """The Result of a site. waiting holds what a value goes back to, the innermost last."""
        waiting, result = [], None
        while True:
            if result is None:                              # go down into the site
                node = act.d.sites[occurrence]
                if node[0] == "literal":
                    value = self.pool[node[1]]
                    result = self.read_only(act, occurrence, "literal", {"literal": node[1], "reference": value.name},
                                            value)
                elif node[0] == "local":
                    value, source = act.env[act.d.binder[occurrence]]
                    result = self.read_only(act, occurrence, "local", source, value)
                elif node[0] == "let":
                    waiting.append(("let", act, occurrence))
                    occurrence = node[1]
                elif node[0] == "case_of":
                    self.enter_analysis(act, occurrence)
                    waiting.append(("analysis", act, occurrence))
                    occurrence = node[1]
                else:
                    frame = Frame(act, occurrence, node)
                    occurrence = frame.next()
                    if occurrence is None:                  # only the empty tuple has no child
                        result = self.operate(frame)
                    else:
                        self.pending[frame.kind].append(frame)
                        waiting.append(("frame", act, frame))
                continue
            if not waiting:
                return result
            kind, owner, what = waiting.pop()
            if kind == "let":
                self.extend(owner, what, result)
                act, occurrence, result = owner, owner.d.sites[what][2], None
            elif kind == "analysis":
                act = owner
                occurrence, result = self.select(result)
            elif kind == "call":                            # the call's own Commit supplies the value, and no origin does
                result = Result(result.value, what)
            else:
                what.obtain(result)
                act, occurrence, result = owner, what.next(), None
                if occurrence is not None:
                    waiting.append((kind, owner, what))
                    continue
                self.pending[what.kind].pop()               # closed before its own event [M 46]
                if what.event == "call":
                    paid, act, occurrence = self.call(what)
                    waiting.append(("call", None, paid))
                else:
                    result = self.operate(what)

    def run(self):
        p, d = self.p, self.p.definitions[self.p.entry]
        value, first = self.pool[p.admissions[p.handle]], Activation(d)
        source = {"binder": f"{d.name}.{d.parameters[0]}", "handle": p.handle, "reference": value.name}     # [M 101-107]
        try:
            self.event(None, d.name, "entry", "entry", source,
                       Plan("work", 1, 0, lambda: self.enter_definition(first, [value])))
            answer = self.evaluate(first, d.root).value
        except Stopped as end:
            for act, occurrence, members in reversed(self.analyses):                                    # [M 1040-1048]
                self.structure("analysis-subject-cut", act, occurrence, {**members, "stop": end.stop})
            axis = "axis" if "axis" in end.stop else "cause"
            self.project({"stop": {axis: end.stop[axis]}}, [])
        except Unmatched as end:                            # no such lines: this is no stop [M 13]
            self.project({"failure": {"held": [], "payload": {"arguments": [shown(x) for x in end.arguments],
                                                              "definition": end.definition}}},
                         projection_accesses(end.arguments, self.observer, True))
        else:
            self.project({"result": shown(answer)}, projection_accesses([answer], self.observer, False))
        return self.lines

    def project(self, outcome, accesses):
        """public-projection [M 1206-1235]"""
        projection = {"later_readable_state": {}, "public_actions": [], **outcome}
        if self.observer == "linked-exact":
            projection["selected_debit"], projection["available"] = self.sample or ([0, 0], self.left)
        self.write({"kind": "public-projection", "private_projection_accesses": accesses, "projection": projection})


def shifted(x, y):
    if bits(x) + y > MOST_DIGITS:
        raise TooLong()
    return x << y


def projection_accesses(values, observer, failure):
    """[M 1271-1285]"""
    out = []
    for argument, value in enumerate(values, 1):
        always = {"observer": observer, "phase": "Projection"}
        if failure:
            always["failure_argument"] = argument
        stack = [value]                                     # values still to read, and finished items of slots
        while stack:
            x = stack.pop()
            if len(out) >= MOST_ACCESSES:
                raise TooLong()
            if isinstance(x, dict):
                out.append(x)
            elif x.kind == "natural":
                out.append({**always, "access": "natural-payload", "reference": x.name})
            else:
                out.append({**always, "access": "construction-header", "reference": x.name})
                for position in range(len(x.parts), 0, -1):
                    child = x.parts[position - 1]
                    stack += [child, {**always, "access": "construction-slot", "obtained_reference": child.name,
                                      "position": position, "reference": x.name}]
    return out


def shown(value):
    """A number as a JSON number, anything else as its text [M 1225]."""
    if value.kind == "natural":
        return value.number
    out, stack, count = [], [value], 0
    while stack:
        x = stack.pop()
        count += 1
        if count > 3 * MOST_ACCESSES:
            raise TooLong()
        if isinstance(x, str):
            out.append(x)
        elif x.kind == "natural":
            out.append(str(x.number))
        elif x.kind == "case":
            out.append(f"{x.tag[0]}.{x.tag[2]}(")
            stack += [")", x.parts[0]]
        else:
            out.append("⟨")
            stack.append("⟩")
            for i in range(len(x.parts) - 1, -1, -1):
                stack.append(x.parts[i])
                if i:
                    stack.append(",")
    return "".join(out)


# ================================================================================================== THE RECORD


def record(data, observer, limit=100000):
    if observer not in ("ordinary", "linked-exact"):
        raise ValueError(f"no observer: {observer}")
    try:
        doc = read(data)
        profile = doc
        for name in ("context", "descriptors", "profile"):
            profile = profile.get(name) if isinstance(profile, dict) else None
        if isinstance(profile, str) and profile != "a4-pair":
            raise ValueError(f"another profile: {profile}")
        p = check(doc)                                      # first the document, then the grounds, then the screen [E4 205]
        found, more = grounds(p, observer)
        if len(found) + more > 1:
            raise Refusal("grounds", None, f"{len(found) + more} grounds")
        if not found:
            screen(p)
    except Refusal as refusal:
        return {"exit": 2, "lines": [], "kind": refusal.kind, "byte": refusal.byte, "why": refusal.why}
    if found:                                               # exactly one: its report is the whole record [M 1287-1314]
        if limit < 1:
            raise TooLong()
        report = {**found[0], "subject": {"kind": "program", "program": p.context["program"]}}
        line = {"batch": doc["batch"], "kind": "pre-entry", "observer": observer, "report": report, "start": doc["start"]}
        return {"exit": 0, "lines": [json.dumps(line, ensure_ascii=False, sort_keys=True,
                                                separators=(",", ":")).encode("utf-8")]}
    return {"exit": 0, "lines": Run(p, observer, limit).run()}


if __name__ == "__main__":
    # python3 e4model.py FILE OBSERVER   prints the record of a start
    with open(sys.argv[1], "rb") as file:
        answer = record(file.read(), sys.argv[2] if len(sys.argv) > 2 else "ordinary")
    for line in answer["lines"]:
        sys.stdout.buffer.write(line + b"\n")
    if answer["exit"]:
        print(f"{answer['kind']}: {answer['why']} (byte {answer['byte']})", file=sys.stderr)
    sys.exit(answer["exit"])
