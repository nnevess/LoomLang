#!/usr/bin/env python3
"""A small model of Loom's edition 4 (profile a4-pair), written from its pages alone.

    record(data: bytes, observer: str, limit: int = 100000) -> dict

data is one start document, observer is "ordinary" or "linked-exact".

    {"exit": 0, "lines": [bytes, ...]}       the lines of the record, each without its line feed
    {"exit": 2, "lines": [], "kind": "reader" | "document" | "grounds" | "screen",
     "byte": int or None, "why": text}       a refusal

TooLong is raised if a run has more than `limit` lines, or needs a number or a projection that
this model can't hold. ValueError is raised for a profile other than a4-pair.

Where the pages leave a choice, CHOICES has the reading taken; a caller may change it.

How the pages are cited:
    [E4 118]   line 118 of E4/EDITION.md          [M 604]   line 604 of E4/MEMBERS.md
    [E3 144]   line 144 of E3/EDITION.md          [C 36]    entry 36 of the contract in E3/descriptor.json
    [D 24]     line 24 of E4/DIVISION-PRICE.md    [PI 68]   line 68 of reference/PROGRAM-INPUT.md
"""

import json
import re
import sys

if hasattr(sys, "set_int_max_str_digits"):
    sys.set_int_max_str_digits(0)       # a number is written out however long it is [M 5]

# ---------------------------------------------------------------------------------------------
# The places that the pages leave open. The value here is the reading that this model takes.
# ../../READING.md has for each of them the sentence, the readings and a start that shows it.
# ---------------------------------------------------------------------------------------------

CHOICES = {
    # reference/PROGRAM-INPUT.md 62: "A name that the program declares twice, or declares although it is built in,
    # denotes no single choice: no ground that needs its count is established."  But E4/EDITION.md 27 lets that file
    # count "only which byte a refusal of a wrong text names". What is left is
    # E3/EDITION.md 118: "A missing declaration and a name with no unique resolution differ. The latter gives no
    # missing-name or resolved-count fault."  and  E3/EDITION.md 17: "Resolve option/2, order/3, truth/2 then unique
    # declarations in UTF-8 byte order". Has option, order or truth still a count if the start declares it once more?
    #   "no-count"        no: it has no unique resolution. The only ground is the redeclaration itself, so such a
    #                     start gets its report and exit 0. Taken
    #   "built-in-count"  yes, that of the built-in choice, which is resolved first. A number that doesn't fit it, a
    #                     branch that is missing, a pool case with another count are grounds besides: exit 2
    "built-in-redeclared": "no-count",

    # E4/EDITION.md 64: "No two labels hold equal contents, in whatever spelling, and no value contains itself."
    # Two cases of the pool with the same choice name, number and payload, but another count: are they equal?
    #   "count-counts"    no: the count belongs to the contents, as in E3 contract 32 "Identity is (unique name, count)".
    #                     The start goes on; a used case with a wrong count is a ground. Taken
    #   "count-ignored"   yes, they print alike: a document error, also if neither is used
    "pool-equal-contents": "count-counts",

    # E3/EDITION.md 89: "Validate document first, including syntax, references, scope, arity and walk limits."  and
    # 118: "The bounds stand in contract 36: 100,000 visits for the offered and literal roots together, with
    # repetitions, and for the reserved roots 100,000 labels, each counted once, and separately 100,000 grounds."
    # E4-a has no such bound among its document errors, and E4/EDITION.md 227 says of the sizes that a build sets
    # "These limits are no rule of the edition."
    #   "document-error"  the three bounds hold for a4-pair: exit 2, before any ground. Taken
    #   "none"            they are no rule of edition 4: the start goes on to its grounds, the screen and the run
    "walk-bounds": "document-error",

    # E4/EDITION.md 61: "A document is one JSON object in strict UTF-8"  with 68: "For a breach of *Text* or *White
    # space* INPUT fixes which byte the message names"  against reference/PROGRAM-INPUT.md 18: "The reader accepts
    # objects, arrays, strings without escape sequences, naturals written as canonical decimal numerals, and `null`."
    # A text that is a whole JSON value but no object, such as [1]:
    #   "object-only"     the reader refuses it at the first byte that isn't white space. Taken
    #   "any-value"       the reader takes it, and it is a document error, which names no byte
    "reader-top-value": "object-only",

    # E4/EDITION.md 61: "of at most 8,000,000 bytes, white space included."  with reference/PROGRAM-INPUT.md 68: "A
    # reader refusal reports the first byte after which no suffix could make the document valid, or the end offset if
    # input ended too soon."  and 10, where more bytes are an error of the call and not of the reader.
    # Which byte is named if the text is too long and has no other fault before?
    #   "first-byte-too-many"  byte 8,000,000, counted from 0. Taken
    #   "shortest-completion"  the first byte after which even the shortest end of the text has no room any more. That
    #                          can be a few bytes sooner, and the same goes for a text just below the limit
    #   "no-byte"              none, INPUT doesn't say
    "reader-too-long": "first-byte-too-many",
}

# ---------------------------------------------------------------------------------------------
# Small things
# ---------------------------------------------------------------------------------------------

OBSERVERS = ("ordinary", "linked-exact")
MAX_BYTES = 8000000                     # [E4 61]
MAX_OPEN = 64                           # [E4 61]
MAX_WALK = 100000                       # [E3 118], [C 36]
ZERO_NAME = ["canonical", "natural-zero"]                   # [E4 185]
BUILT_IN = {"option": 2, "order": 3, "truth": 2}            # [M 76]
MARKS = ".(),\u27e8\u27e9"                                  # [E3 19]
NO_STOP = "no-external-interruption"                        # [E4 215]
OPERATIONS = ("add", "sub", "compare", "mul", "divmod", "shl", "shr", "and", "or", "xor")
BIGGEST_WIDTH = 40000000                # digits of one number that this model will form
BIGGEST_PROJECTION = 3000000            # accesses of one projection that this model will write


class TooLong(Exception):
    """The run is too long for the caller or for this model. It says nothing about the start."""


class Refused(Exception):
    """The start gets exit 2 and no line."""

    def __init__(self, kind, why, byte=None):
        Exception.__init__(self, why)
        self.kind, self.why, self.byte = kind, why, byte


def bits(x):
    """The count of binary digits, bits(0) = 1 [E4 11]."""
    return x.bit_length() or 1


def dump(line):
    """One line of the record [M 5]: members sorted by the bytes of their names, no space, UTF-8.
    The texts have no byte below 0x20 [E4 61], so json escapes only the quote and the backslash.
    Sorting by code points is sorting by UTF-8 bytes."""
    return json.dumps(line, sort_keys=True, ensure_ascii=False, separators=(",", ":")).encode("utf-8")


# ---------------------------------------------------------------------------------------------
# The reader: Text and White space [E4 61-62], and the byte that a refusal names [PI 68]
# ---------------------------------------------------------------------------------------------

_SPACE = re.compile(rb"[ \t\n\r]*")
_INSIDE = re.compile(rb'[^"\\\x00-\x1f]*')
_NUMERAL = re.compile(rb"0|[1-9][0-9]*")
_TAIL = (0x80, 0xBF)


class _Bad(Exception):
    """The text is broken at `byte`. If the input only ended too soon, byte is its length and
    `need` is the number of bytes of the shortest text that would complete it."""

    def __init__(self, byte, why, need=None):
        Exception.__init__(self, why)
        self.byte, self.why, self.need = byte, why, need


def _utf8_fault(data, i, stop):
    """data[i:stop] is the inside of a string. Gives None if it is strict UTF-8 [E4 61], [PI 18],
    else (byte, missing): the first byte after which no continuation is UTF-8; it can be data[stop].
    If the input ends within a character, byte is the end offset and missing counts its absent bytes."""
    n = len(data)
    while i < stop:
        c = data[i]
        if c < 0x80:
            i += 1
            continue
        if 0xC2 <= c <= 0xDF:
            rest = (_TAIL,)
        elif c == 0xE0:
            rest = ((0xA0, 0xBF), _TAIL)
        elif c == 0xED:
            rest = ((0x80, 0x9F), _TAIL)
        elif 0xE1 <= c <= 0xEF:
            rest = (_TAIL, _TAIL)
        elif c == 0xF0:
            rest = ((0x90, 0xBF), _TAIL, _TAIL)
        elif 0xF1 <= c <= 0xF3:
            rest = (_TAIL, _TAIL, _TAIL)
        elif c == 0xF4:
            rest = ((0x80, 0x8F), _TAIL, _TAIL)
        else:
            return i, 0
        for k, (low, high) in enumerate(rest, 1):
            if i + k >= n:
                return n, len(rest) - k + 1
            if not low <= data[i + k] <= high:
                return i + k, 0
        i += 1 + len(rest)
    return None


def _fresh(names, start=""):
    """The length of the shortest text that, put after `start`, gives a name not in `names`."""
    if start not in names:
        return 0
    size = 1
    letters = [chr(k) for k in range(0x20, 0x80) if chr(k) not in '"\\']
    todo = [start]
    while True:
        todo = [t + letter for t in todo for letter in letters]
        if any(t not in names for t in todo):
            return size
        size += 1


def _string(data, i, open_count, names):
    """The string whose opening quote is data[i]. names: the names already used in the object if
    this is the name of a member, else None. Gives the text and the place after the closing quote."""
    n = len(data)
    stop = _INSIDE.match(data, i + 1).end()
    after = open_count + (3 if names is not None else 1)    # `"` or `":0`, and the closers
    try:
        text = data[i + 1:stop].decode("utf-8")
    except UnicodeDecodeError:
        byte, missing = _utf8_fault(data, i + 1, stop)
        if byte >= n:
            raise _Bad(n, "the text ends within a string", missing + after)
        raise _Bad(byte, "a string isn't strict UTF-8")
    if stop >= n:
        extra = _fresh(names, text) if names is not None else 0
        raise _Bad(n, "the text ends within a string", extra + after)
    if data[stop] != 0x22:
        raise _Bad(stop, "a string has a backslash or a byte below 0x20")
    if names is not None and text in names:
        raise _Bad(stop, "an object has a member twice")    # the closing quote [PI 68]
    return text, stop + 1


def _parse(data, object_only=True):
    """The value that the text writes. Objects are dicts in written order, arrays lists, null None."""
    n = len(data)
    i = 0
    result = None
    stack = []              # the open arrays and objects, the outermost first
    pending = []            # for each of them the name of the member whose value comes next, or None
    state = "value"         # value, first (just after an opener), name (after a comma), after
    while True:
        i = _SPACE.match(data, i).end()
        if i >= n:
            deep = len(stack)
            if state == "after":
                if not deep:
                    return result
                raise _Bad(n, "the text ends too soon", deep)
            if state == "first":
                raise _Bad(n, "the text ends too soon", deep)
            if state == "name":
                raise _Bad(n, "the text ends too soon", _fresh(stack[-1]) + 4 + deep)
            raise _Bad(n, "the text ends too soon", 1 + deep if deep else 2)
        c = data[i]
        if state == "after":
            if not stack:
                raise _Bad(i, "something stands after the document")
            top = stack[-1]
            if c == 0x2C:                                           # ,
                state = "name" if isinstance(top, dict) else "value"
                i += 1
                continue
            if c == (0x7D if isinstance(top, dict) else 0x5D):      # } or ]
                stack.pop()
                pending.pop()
                i += 1
                continue
            raise _Bad(i, "a comma or the end of an array or object is due")
        if state == "first":
            top = stack[-1]
            if c == (0x7D if isinstance(top, dict) else 0x5D):
                stack.pop()
                pending.pop()
                state = "after"
                i += 1
                continue
            state = "name" if isinstance(top, dict) else "value"
        if state == "name":
            if c != 0x22:
                raise _Bad(i, "the name of a member is due")
            name, i = _string(data, i, len(stack), stack[-1])
            i = _SPACE.match(data, i).end()
            if i >= n:
                raise _Bad(n, "the text ends too soon", 2 + len(stack))
            if data[i] != 0x3A:                                     # :
                raise _Bad(i, "a colon is due")
            pending[-1] = name
            state = "value"
            i += 1
            continue
        # a value
        if not stack and c != 0x7B and object_only:
            raise _Bad(i, "the document isn't an object")
        if c == 0x7B or c == 0x5B:
            if len(stack) >= MAX_OPEN:
                raise _Bad(i, "more than 64 arrays and objects are open")
            value = {} if c == 0x7B else []
        elif c == 0x22:
            value, i = _string(data, i, len(stack), None)
        elif 0x30 <= c <= 0x39:
            m = _NUMERAL.match(data, i)
            value, i = int(m.group()), m.end()
        elif c == 0x6E:                                             # null
            for k, letter in enumerate(b"null"):
                if i + k >= n:
                    raise _Bad(n, "the text ends too soon", 4 - k + len(stack))
                if data[i + k] != letter:
                    raise _Bad(i + k, "a word other than null")
            value = None
            i += 4
        else:
            raise _Bad(i, "no value begins with this byte")
        if stack:
            top = stack[-1]
            if isinstance(top, dict):
                top[pending[-1]] = value
            else:
                top.append(value)
        else:
            result = value
        if c == 0x7B or c == 0x5B:
            stack.append(value)
            pending.append(None)
            state = "first"
            i += 1
        else:
            state = "after"


def _no_room(data, object_only, broken):
    """The byte named if the shortest end counts; see "reader-too-long" in CHOICES. broken is the
    place where the text is broken or ends."""
    def dead(i):
        # Can nothing after byte i make the document valid, the length of the document included?
        try:
            _parse(data[:i + 1], object_only)
            return i + 1 > MAX_BYTES
        except _Bad as bad:
            return bad.need is None or i + 1 + bad.need > MAX_BYTES

    low, high = max(0, min(broken, MAX_BYTES) - 400), broken    # the shortest end has far less than 400 bytes
    while low < high:                                           # a byte after a dead one is dead too
        middle = (low + high) // 2
        if dead(middle):
            high = middle
        else:
            low = middle + 1
    return high


def read_text(data):
    """The document as Python values, or a refusal of the reader with the byte that it names."""
    object_only = CHOICES["reader-top-value"] == "object-only"
    long = len(data) > MAX_BYTES                                # [E4 61]
    try:
        value = _parse(data[:MAX_BYTES] if long else data, object_only)
        if not long:
            return value
        bad = _Bad(MAX_BYTES, "", 0)
    except _Bad as fault:
        bad = fault
    if long and bad.need is not None:                           # no fault within the first 8,000,000 bytes
        bad = _Bad(None if CHOICES["reader-too-long"] == "no-byte" else MAX_BYTES,
                   "the document has more than 8,000,000 bytes")
    if CHOICES["reader-too-long"] == "shortest-completion" and len(data) + 400 > MAX_BYTES:
        bad = _Bad(_no_room(data, object_only, bad.byte), bad.why)
    raise Refused("reader", bad.why, bad.byte)


# ---------------------------------------------------------------------------------------------
# The document errors [E4 63-68], [E3 15-19]
# ---------------------------------------------------------------------------------------------

def need(condition, why):
    if not condition:
        raise Refused("document", why)


def is_number(x):
    return isinstance(x, int)           # the reader makes no other numbers and no truth values


def is_text(x):
    return isinstance(x, str)


def members(x, names, where):
    """An object with exactly these members."""
    need(isinstance(x, dict), where + " isn't an object")
    need(x.keys() == set(names), where + " has a member that isn't known, or lacks one")


def good_name(x, where):
    """The name of a definition, a site, a parameter or a pattern variable [E4 65]."""
    need(is_text(x) and x != "" and "." not in x, "a name isn't allowed: " + where)


class Entry:
    """One label of the pool. kids are labels, content is its place in the store of contents."""
    __slots__ = ("label", "kind", "n", "choice", "count", "alt", "kids", "visits", "faults", "own")

    def __init__(self, label, kind):
        self.label, self.kind, self.kids = label, kind, ()
        self.n = self.choice = self.count = self.alt = None
        self.visits = self.faults = 0
        self.own = ()


class Node:
    """One site. kids are its children in written order; for a let the initializer and the body,
    for an analysis the subject alone (its branches and its else stand beside it)."""
    __slots__ = ("form", "op", "d", "o", "site", "place", "kids", "label", "binder", "key", "target",
                 "choice", "alt", "branches", "other", "count")

    def __init__(self, form, d, o):
        self.form, self.d, self.o = form, d, o
        self.site = d + "." + o
        self.place = {"definition": d, "occurrence": o, "site": self.site}
        self.kids = ()
        self.op = self.label = self.binder = self.key = self.target = None
        self.choice = self.alt = self.branches = self.other = self.count = None


class Pattern:
    """["con",c,j,[["con",...]]] as the list of its constructors from the outside in, and the
    variable at the inner end, or None if the innermost constructor has no child."""
    __slots__ = ("cons", "var")

    def __init__(self, cons, var):
        self.cons, self.var = cons, var


class Definition:
    __slots__ = ("name", "params", "sites", "root", "rules")

    def __init__(self, name):
        self.name, self.params, self.sites, self.root, self.rules = name, [], {}, None, None


def read_pattern(x):
    """["var",x] or ["con",name,j,children] with at most one child [E3 19]."""
    cons = []
    while True:
        need(isinstance(x, list) and x, "a pattern isn't a list")
        if x[0] == "var":
            need(len(x) == 2, "a variable pattern has another form")
            good_name(x[1], "a pattern variable")
            return Pattern(cons, x[1])
        need(x[0] == "con" and len(x) == 4, "an unknown form of pattern")
        need(is_text(x[1]) and is_number(x[2]) and isinstance(x[3], list), "a constructor pattern has another form")
        need(len(x[3]) <= 1, "a constructor pattern has more than one child")
        cons.append((x[1], x[2]))
        if not x[3]:
            return Pattern(cons, None)
        x = x[3][0]


class Start:
    """A document that passed the document check, resolved."""

    def __init__(self, doc):
        need(isinstance(doc, dict), "the document isn't an object")
        context = doc.get("context")
        if isinstance(context, dict) and isinstance(context.get("descriptors"), dict):
            profile = context["descriptors"].get("profile")
            if is_text(profile) and profile != "a4-pair":
                raise ValueError("only the profile a4-pair is modelled, not " + profile)
        members(doc, ("batch", "start", "context", "pool", "admissions", "offered", "builtin_pool", "grant",
                      "declarations", "program", "selection"), "the document")          # [E4 63]
        self.doc = doc
        self.batch, self.start = doc["batch"], doc["start"]
        need(is_text(self.batch) and is_text(self.start), "batch or start isn't a string")
        self.read_context(doc["context"])
        self.read_pool(doc["pool"])
        self.read_offer(doc)
        self.read_declarations(doc["declarations"])
        self.read_program(doc["program"])
        selection = doc["selection"]                                                    # [E4 64]
        need(isinstance(selection, list) and len(selection) == 3 and is_text(selection[0])
             and is_text(selection[1]) and is_number(selection[2]), "the selection has another form")
        self.selection = selection
        self.read_schedule()
        self.walk_roots()

    # --- context, offer, declarations

    def read_context(self, context):
        members(context, ("admission", "admission_map", "build", "descriptors", "export", "program",
                          "schedule", "scope"), "the context")
        for name in ("admission", "admission_map", "build", "export", "program", "scope"):
            need(is_text(context[name]), "a label of the context isn't a string: " + name)
        need(context["export"] == "b", "another export than b")
        need(context["scope"] == "serial-root", "another scope than serial-root")
        members(context["descriptors"], ("canonical", "hash", "profile"), "the descriptors")
        for name in ("canonical", "hash", "profile"):
            need(is_text(context["descriptors"][name]), "a descriptor isn't a string: " + name)
        need(context["descriptors"]["canonical"] == "K0", "another canonical than K0")
        need(context["descriptors"]["hash"] == "H0", "another hash than H0")
        self.context = context

    def read_offer(self, doc):
        admissions = doc["admissions"]
        need(isinstance(admissions, dict), "admissions isn't an object")
        for label in admissions.values():
            need(is_text(label) and label in self.pool, "a handle maps to no label of the pool")   # [E3 116]
        offered = doc["offered"]
        need(isinstance(offered, list) and len(offered) == 1 and is_text(offered[0]), "offered isn't a list of one handle")
        self.offered, self.handle = offered, offered[0]
        self.input = admissions.get(self.handle)                # None if the handle isn't admitted
        reserved = doc["builtin_pool"]
        need(isinstance(reserved, list), "builtin_pool isn't a list")
        for label in reserved:
            need(is_text(label) and label in self.pool, "builtin_pool names no label of the pool")
        self.reserved = reserved
        grant = doc["grant"]
        need(isinstance(grant, dict) and grant.keys() <= {"W", "C"}, "the grant has another member")
        for number in grant.values():
            need(is_number(number), "the grant has something other than a number")
        self.grant = grant

    def read_declarations(self, declarations):
        if isinstance(declarations, dict):
            pairs = list(declarations.items())
        else:
            need(isinstance(declarations, list), "declarations is neither an object nor a list")
            pairs = declarations
            for pair in pairs:
                need(isinstance(pair, list) and len(pair) == 2, "a declaration isn't a pair")
        for name, count in pairs:
            need(is_text(name) and is_number(count), "a declaration isn't a name with a count")
            need(not any(mark in name for mark in MARKS), "a declared choice name has a mark")      # [E3 19]
        self.declarations = [(name, count) for name, count in pairs]
        times = {}
        for name, count in list(BUILT_IN.items()) + self.declarations:
            times.setdefault(name, []).append(count)
        # The count of each name that is declared once in all, the built-in three included;
        # None for a name without a single declaration [E3 118], [C 36].
        self.choices = {name: (counts[0] if len(counts) == 1 else None) for name, counts in times.items()}
        if CHOICES["built-in-redeclared"] != "no-count":
            self.choices.update(BUILT_IN)

    # --- the pool

    def read_pool(self, pool):
        need(isinstance(pool, dict), "the pool isn't an object")
        entries = {}
        for label, x in pool.items():                                                   # [E4 64]
            if is_number(x):
                e = Entry(label, "natural")
                e.n = x
            else:
                need(isinstance(x, list) and x, "a value of the pool has another form")
                if x[0] == "natural":
                    need(len(x) == 3 and is_number(x[1]) and is_text(x[2]), "a natural of the pool has another form")
                    digits = x[2]
                    need(digits != "" and len(digits) == x[1] and not digits.strip("01"),
                         "a natural of the pool hasn't w binary digits")
                    need(digits[-1] == "1" or digits == "0", "the highest digit of a natural isn't 1")
                    e = Entry(label, "natural")
                    e.n = int(digits[::-1], 2)
                elif x[0] == "tuple":
                    need(len(x) == 2 and isinstance(x[1], list), "a tuple of the pool has another form")
                    e = Entry(label, "tuple")
                    e.kids = x[1]
                else:
                    need(x[0] == "case" and len(x) == 5, "an unknown form of value in the pool")
                    need(is_text(x[1]) and is_number(x[2]) and is_number(x[3]), "a case of the pool has another form")
                    e = Entry(label, "case")
                    e.choice, e.count, e.alt = x[1], x[2], x[3]
                    e.kids = [x[4]]
            for kid in e.kids:
                need(is_text(kid) and kid in pool, "a value of the pool names no label of the pool")
            entries[label] = e
        self.pool = entries
        # Children before parents, and no value within itself.
        order, state = [], {}
        for label in entries:
            if label in state:
                continue
            state[label] = 1
            todo = [(label, iter(entries[label].kids))]
            while todo:
                here, rest = todo[-1]
                for kid in rest:
                    seen = state.get(kid)
                    need(seen != 1, "a value of the pool contains itself")
                    if seen is None:
                        state[kid] = 1
                        todo.append((kid, iter(entries[kid].kids)))
                        break
                else:
                    state[here] = 2
                    order.append(here)
                    todo.pop()
        self.pool_order = order
        # No two labels with equal contents, in whatever spelling.
        contents, number = {}, {}
        for label in order:
            e = entries[label]
            if e.kind == "natural":
                key = ("natural", e.n)
            elif e.kind == "tuple":
                key = ("tuple",) + tuple(number[kid] for kid in e.kids)
            elif CHOICES["pool-equal-contents"] == "count-counts":
                key = ("case", e.choice, e.count, e.alt, number[e.kids[0]])
            else:
                key = ("case", e.choice, e.alt, number[e.kids[0]])
            need(key not in contents, "two labels of the pool hold equal contents")
            contents[key] = number[label] = len(contents)
        self.zero_label = next((k for k, e in entries.items() if e.kind == "natural" and e.n == 0), None)

    # --- the program

    def read_program(self, program):
        members(program, ("entry", "definitions"), "the program")
        written = program["definitions"]
        need(isinstance(written, dict), "definitions isn't an object")
        self.definitions = {}
        for name, x in written.items():
            good_name(name, "a definition")
            need(isinstance(x, dict), "a definition isn't an object")
            ruled = "rules" in x
            members(x, ("parameters", "sites", "rules" if ruled else "root"), "a definition")
            d = Definition(name)
            need(isinstance(x["parameters"], list), "parameters isn't a list")
            for p in x["parameters"]:
                good_name(p, "a parameter")
                need(p != "entry", "a parameter is called entry")
            need(len(set(x["parameters"])) == len(x["parameters"]), "two parameters have one name")
            d.params = x["parameters"]
            need(isinstance(x["sites"], dict), "sites isn't an object")
            for o in x["sites"]:
                good_name(o, "a site")
                need(o != "entry", "a site is called entry")
                need(o not in d.params, "a parameter has the name of a site")
            self.definitions[name] = d
        entry = program["entry"]
        need(is_text(entry), "entry isn't a string")
        need(entry in self.definitions, "entry names no definition")
        self.entry = self.definitions[entry]
        for name, x in written.items():
            d = self.definitions[name]
            for o in x["sites"]:
                d.sites[o] = Node(None, name, o)
            for o, node in x["sites"].items():
                self.read_node(d, d.sites[o], node)
            if "root" in x:
                d.root = self.child(d, x["root"])
            else:
                need(isinstance(x["rules"], list), "rules isn't a list")
                d.rules = []
                for rule in x["rules"]:
                    members(rule, ("patterns", "body"), "a rule")
                    need(isinstance(rule["patterns"], list), "patterns isn't a list")
                    d.rules.append(([read_pattern(p) for p in rule["patterns"]], self.child(d, rule["body"])))
        need(self.entry.root is not None and len(self.entry.params) == 1,
             "the entry has no root, or not one parameter")                             # [E4 66]
        for d in self.definitions.values():
            self.check_tree(d)

    def child(self, d, o):
        need(is_text(o) and o in d.sites, "a site is named that the definition doesn't have")
        return d.sites[o]

    def read_node(self, d, node, x):
        """The forms of [E3 19] and [E4 42]."""
        need(isinstance(x, list) and x and is_text(x[0]), "a site has another form")
        form = node.form = x[0]
        if form == "local":
            need(len(x) == 2 and is_text(x[1]), "a local has another form")
            node.binder = x[1]
        elif form == "literal":
            need(len(x) == 2 and is_text(x[1]), "a literal has another form")
            need(x[1] in self.pool, "a literal names no label of the pool")
            node.label = x[1]
        elif form == "let":
            need(len(x) == 3, "a let has another form")
            node.kids = (self.child(d, x[1]), self.child(d, x[2]))
        elif form == "call":
            need(len(x) == 3 and is_text(x[1]) and isinstance(x[2], list), "a call has another form")
            need(x[1] in self.definitions, "a call names no definition")
            node.target = self.definitions[x[1]]
            node.kids = tuple(self.child(d, o) for o in x[2])
            need(len(node.kids) >= 1 and len(node.kids) == len(node.target.params),
                 "a call hasn't as many arguments as its definition has parameters, or none")
        elif form == "tuple":
            need(len(x) == 2 and isinstance(x[1], list), "a tuple has another form")
            node.kids = tuple(self.child(d, o) for o in x[1])
        elif form == "case":
            need(len(x) == 4 and is_text(x[1]) and is_number(x[2]), "a case has another form")
            node.choice, node.alt = x[1], x[2]
            node.kids = (self.child(d, x[3]),)
        elif form == "case_of":
            need(len(x) == 5 and is_text(x[2]) and isinstance(x[3], list), "an analysis has another form")
            node.kids = (self.child(d, x[1]),)
            node.choice = x[2]
            node.branches = []
            for branch in x[3]:
                need(isinstance(branch, list) and len(branch) == 2 and is_number(branch[0]), "a branch has another form")
                node.branches.append((branch[0], self.child(d, branch[1])))
            node.other = None if x[4] is None else self.child(d, x[4])
        elif form == "prim":
            need(len(x) == 3 and is_text(x[1]) and x[1] in OPERATIONS, "an unknown operation")
            need(isinstance(x[2], list) and len(x[2]) == 2, "an operation hasn't two operands")
            node.op = x[1]
            node.kids = (self.child(d, x[2][0]), self.child(d, x[2][1]))
        elif form == "length":
            need(len(x) == 2, "a length has another form")
            node.kids = (self.child(d, x[1]),)
        elif form == "get":
            need(len(x) == 3, "a get has another form")
            node.kids = (self.child(d, x[1]), self.child(d, x[2]))
        else:
            need(False, "an unknown form of site")

    def check_tree(self, d):
        """Each site at one place, and each local with exactly one binder in scope [E4 66]."""
        seen = set()
        scope = {}                      # written name -> the binders in scope that have it
        name = d.name
        if d.root is not None:
            roots = [([(name + "." + p, ("parameter", p)) for p in d.params], d.root)]
        else:
            roots = []
            for i, (patterns, body) in enumerate(d.rules):      # parameters are hidden here [E3 19]
                variables = []
                for p in patterns:
                    if p.var is not None and p.var not in variables:
                        variables.append(p.var)
                roots.append(([("%s.r%d.%s" % (name, i, x), ("rule", i, x)) for x in variables], body))
        for binders, body in roots:
            todo = [("out", b) for b in binders]
            todo.append(("site", body))
            todo.extend(("in", b) for b in binders)
            while todo:
                what, x = todo.pop()
                if what == "in":
                    scope.setdefault(x[0], []).append(x[1])
                    continue
                if what == "out":
                    scope[x[0]].remove(x[1])
                    continue
                need(x.o not in seen, "a site is written at two places")
                seen.add(x.o)
                if x.form == "local":
                    found = scope.get(x.binder) or ()
                    need(len(found) == 1, "a local names no binder in scope, or two")
                    x.key = found[0]
                elif x.form == "let":
                    b = (x.site, ("let", x.o))
                    todo += [("out", b), ("site", x.kids[1]), ("in", b), ("site", x.kids[0])]
                elif x.form == "case_of":
                    if x.other is not None:
                        todo.append(("site", x.other))
                    for i in range(len(x.branches) - 1, -1, -1):
                        b = ("%s.b%d" % (x.site, i), ("branch", x.o, i))
                        todo += [("out", b), ("site", x.branches[i][1]), ("in", b)]
                    todo.append(("site", x.kids[0]))
                else:
                    for kid in reversed(own_kids(x)):
                        todo.append(("site", kid))
        need(len(seen) == len(d.sites), "a site stands on no path from a root or a rule's body")

    def read_schedule(self):
        """[E4 215], [E4 223]: a wrong target is a document error, for both observers."""
        schedule = self.context["schedule"]
        self.hook = None
        if is_text(schedule):
            need(schedule == NO_STOP, "an unknown schedule")
            return
        members(schedule, ("selection", "after", "cause"), "the schedule")
        need(is_text(schedule["cause"]), "the cause isn't a string")
        need(is_text(schedule["after"]) and schedule["after"] in ("before-quote", "hold", "commit"),
             "an unknown phase of the schedule")
        s = schedule["selection"]
        need(isinstance(s, list) and len(s) == 3 and is_text(s[0]) and is_text(s[1]) and is_number(s[2]),
             "the selection of the schedule has another form")
        need(self.target(s) == "priced", "the schedule names no site with an event")
        need(s[2] > 0, "the schedule names the visit 0")
        self.hook = (s[0], s[1], s[2], schedule["after"], schedule["cause"])

    def target(self, selection):
        """Has this place an event? priced, structural or unknown [E3 116]."""
        d = self.definitions.get(selection[0])
        if d is None:
            return "unknown"
        if selection[1] == "entry":
            return "priced" if d is self.entry else "structural"
        node = d.sites.get(selection[1])
        if node is None:
            return "unknown"
        return "structural" if node.form in ("let", "case_of") else "priced"

    def walk_roots(self):
        """Visits and choice faults of every label with all that is under it, and the bounds of the
        walks [E3 118], [C 36]."""
        most = 10 * MAX_WALK                    # a sum above it stays there; all bounds are far below
        for label in self.pool_order:
            e = self.pool[label]
            if e.kind == "case":
                e.own = []
                known = self.choices.get(e.choice, "missing")
                if known == "missing" or (known is not None and known != e.count):
                    e.own.append("choice-descriptor-outside-program")
                if e.alt >= e.count:
                    e.own.append("root-case-number-out-of-range")
            e.visits = min(most, 1 + sum(self.pool[kid].visits for kid in e.kids))
            e.faults = min(most, len(e.own) + sum(self.pool[kid].faults for kid in e.kids))
        self.literals = [node for d in self.definitions.values() for node in d.sites.values() if node.form == "literal"]
        if CHOICES["walk-bounds"] != "document-error":
            return
        roots = [node.label for node in self.literals]
        if self.input is not None:
            roots.append(self.input)
        need(sum(self.pool[r].visits for r in roots) <= MAX_WALK,
             "the walk from the offered value and the literals has more than 100,000 visits")
        need(len(self.below(self.reserved)) <= MAX_WALK, "the walk from builtin_pool meets more than 100,000 labels")
        need(sum(self.pool[r].faults for r in self.reserved) <= MAX_WALK,
             "the walk from builtin_pool finds more than 100,000 grounds")

    def below(self, roots):
        """The labels at or under these."""
        seen = set(roots)
        todo = list(seen)
        while todo:
            for kid in self.pool[todo.pop()].kids:
                if kid not in seen:
                    seen.add(kid)
                    todo.append(kid)
        return seen

    # -----------------------------------------------------------------------------------------
    # The grounds [E3 89-122], [E4 63], [E4 205]
    # -----------------------------------------------------------------------------------------

    def grounds(self, observer):
        """None if there is no ground, the report's line if there is exactly one, a refusal if there
        are several."""
        found = []                              # (category, cause, locus, extras)

        def add(category, cause, locus, **extras):
            found.append((category, cause, locus, extras))

        context = self.context
        if len(self.grant) < 2:                 # W, C or both missing count once [E3 116]
            add("configuration", "missing-required-grant", {"kind": "export", "export": context["export"]})
        if observer == "linked-exact":          # ordinary ignores selection faults [E3 116]
            locus = {"kind": "selection", "selection": self.selection}
            if self.selection[2] == 0:
                add("configuration", "visit-zero", locus)
            target = self.target(self.selection)
            if target == "unknown":
                add("configuration", "unknown-occurrence", locus)
            elif target == "structural":
                add("admission", "structural-selection", locus)
        if self.input is None:
            add("admission", "unadmitted-handle",
                {"kind": "handle", "admission_map": context["admission_map"], "offered": self.offered})
        earlier = set()
        for i, (name, count) in enumerate(self.declarations):                           # [E3 118]
            locus = {"kind": "declaration", "declaration_position": i}
            if name in BUILT_IN:
                add("admission", "built-in-choice-redeclared", locus, choice=name)
            if name in earlier:
                add("admission", "duplicate-choice-declaration", locus, choice=name)
            earlier.add(name)
        for d in self.definitions.values():
            for node in d.sites.values():
                self.site_grounds(node, add)
            if d.rules is not None:
                self.head_grounds(d, add)
        # The roots: every path from every root counts [E3 118].
        roots = []
        if self.input is not None:
            roots.append(({"kind": "input", "handle": self.handle, "reference": self.input}, self.input))
        for node in self.literals:
            roots.append(({"kind": "literal", "definition": node.d, "occurrence": node.o,
                           "reference": node.label, "site": node.site}, node.label))
        for label in self.reserved:
            roots.append(({"kind": "builtin", "reference": label}, label))
        total = len(found) + sum(self.pool[label].faults for locus, label in roots)
        if total == 0:
            return None
        if total > 1:
            raise Refused("grounds", "%d independent grounds" % total)
        if not found:
            for locus, label in roots:
                if self.pool[label].faults:
                    path = [label]
                    while not self.pool[path[-1]].own:
                        path.append(next(k for k in self.pool[path[-1]].kids if self.pool[k].faults))
                    e = self.pool[path[-1]]
                    add("admission", e.own[0], locus, alternative=e.alt, catalogue_reference=e.label,
                        choice=e.choice, count=e.count, path=path)
        category, cause, locus, extras = found[0]
        report = {"category": category, "cause": cause, "detail": cause, "locus": locus, "phase": "pre-entry",
                  "subject": {"kind": "program", "program": context["program"]}}         # [M 1301-1314]
        report.update(extras)
        return dump({"batch": self.batch, "kind": "pre-entry", "observer": observer, "report": report,
                     "start": self.start})                                              # [M 1289-1299]

    def site_grounds(self, node, add):
        """Written cases and analyses [E3 102-106], [E3 120]."""
        if node.form == "case":
            locus = {"kind": "constructor", "definition": node.d, "occurrence": node.o}
            known = self.choices.get(node.choice, "missing")
            if known == "missing":
                add("admission", "undeclared-choice", locus, choice=node.choice, alternative=node.alt)
            elif known is not None and node.alt >= known:
                add("admission", "case-number-out-of-range", locus, choice=node.choice, alternative=node.alt,
                    count=known)
        elif node.form == "case_of":
            locus = {"kind": "occurrence", "definition": node.d, "occurrence": node.o}
            known = self.choices.get(node.choice, "missing")
            if known == "missing":
                add("admission", "undeclared-analysis-choice", locus, choice=node.choice)
                known = None
            numbers = set()
            for i, (alt, body) in enumerate(node.branches):
                extras = {"choice": node.choice, "position": i, "alternative": alt}
                if known is not None:
                    extras["count"] = known
                if alt in numbers:
                    add("admission", "duplicate-branch-number", locus, **extras)
                if known is not None and alt >= known:
                    add("admission", "branch-number-out-of-range", locus, **extras)
                numbers.add(alt)
            if known is not None and node.other is None and sum(1 for alt in numbers if alt < known) < known:
                add("admission", "incomplete-case-coverage", locus)

    def head_grounds(self, d, add):
        """The heads of a definition with rules [E3 107-111], [E3 120]."""
        if not d.rules:
            add("admission", "empty-rule-definition", {"kind": "definition", "definition": d.name})
        for i, (patterns, body) in enumerate(d.rules):
            if len(patterns) != len(d.params):
                add("admission", "rule-head-arity", {"kind": "rule-head", "definition": d.name, "rule": i},
                    expected=len(d.params), observed=len(patterns))
            earlier = set()
            for position, p in enumerate(patterns, 1):
                def locus(depth):
                    return {"kind": "rule-head", "definition": d.name, "rule": i, "parameter_position": position,
                            "payload_depth": depth}
                for depth, (choice, alt) in enumerate(p.cons):
                    known = self.choices.get(choice, "missing")
                    if known == "missing":
                        add("admission", "undeclared-pattern-choice", locus(depth), choice=choice)
                    elif known is not None and alt >= known:
                        add("admission", "pattern-alternative-out-of-range", locus(depth), choice=choice,
                            alternative=alt, count=known)
                if p.var is not None:
                    if p.var in earlier:
                        add("admission", "duplicate-pattern-variable", locus(len(p.cons)), variable=p.var)
                    earlier.add(p.var)

    # -----------------------------------------------------------------------------------------
    # The screen [E4 205-207], [E3 126], [C 132]
    # -----------------------------------------------------------------------------------------

    def screen(self):
        """An operand of a live operation may not be an analysis, nor a let that ends in one."""
        reached = {self.entry.name}
        todo = [self.entry]
        while todo:
            d = todo.pop()
            if d.root is not None:
                bodies = [d.root]
            else:
                bodies = []
                for patterns, body in d.rules:
                    bodies.append(body)
                    if covers_all(patterns):
                        break
            while bodies:
                node = bodies.pop()
                bodies.extend(own_kids(node))
                if node.form == "case_of":
                    bodies.extend(body for alt, body in node.branches)
                    if node.other is not None:
                        bodies.append(node.other)
                elif node.form == "call":
                    if node.target.name not in reached:
                        reached.add(node.target.name)
                        todo.append(node.target)
                elif node.form in ("prim", "length", "get"):
                    for operand in node.kids:
                        while operand.form == "let":
                            operand = operand.kids[1]
                        if operand.form == "case_of":
                            raise Refused("screen", "the operand %s of %s is an analysis" % (operand.site, node.site))


def own_kids(node):
    """The children of a site, a repeated operand of a prim once: it is one written site [E4 66]."""
    kids = node.kids
    return kids[:1] if node.form == "prim" and kids[0] is kids[1] else kids


def covers_all(patterns):
    """Are all patterns of this head variables, no two of them alike? [E4 207]"""
    variables = [p.var for p in patterns if not p.cons]
    return len(variables) == len(patterns) and len(set(variables)) == len(variables)


# ---------------------------------------------------------------------------------------------
# The rows and their prices: E3-b for the 25 old ones, E4-b for the seventeen new ones
# ---------------------------------------------------------------------------------------------

class Value:
    """A value of the run. h is the contribution: the width of a number, 1 for a tuple or a case."""
    __slots__ = ("kind", "name", "n", "h", "kids", "choice", "count", "alt")

    def __init__(self, kind, name, h=1, n=None, kids=(), choice=None, count=None, alt=None):
        self.kind, self.name, self.h, self.n, self.kids = kind, name, h, n, kids
        self.choice, self.count, self.alt = choice, count, alt

    def header(self):
        """[M 845-861], [M 1078-1082]"""
        if self.kind == "natural":
            return {"kind": "natural"}
        if self.kind == "tuple":
            return {"arity": len(self.kids), "kind": "tuple"}
        return {"alternative": self.alt, "choice": self.choice, "count": self.count, "kind": "case"}


class Got:
    """A value as a child obtained it, with the payment that supplied it. For a bare none, origin
    names the analysis, and paid is the payment that goes with its subject [M 236-257]."""
    __slots__ = ("value", "paid", "origin")

    def __init__(self, value, paid, origin=None):
        self.value, self.paid, self.origin = value, paid, origin

    def supplier(self):
        """origin for a bare none, else paid_event [M 230]"""
        return self.paid if self.origin is None else self.origin


WORK_ONLY, PAIRED, SIZED, BY_HEADERS = "work only", "paired", "sized", "sized by its headers"    # [E4 111-116]


class Row:
    """What one event asks for. The step functions of the kinds are in Run.event."""

    def __init__(self, name, kind, w, c, stage, quote=None):
        self.name, self.kind = name, kind
        self.w = w                      # None in a certified stop
        self.c = c                      # a number, or a function that finds it in the size pass
        self.stage = stage              # makes (the value or None, the members of Stage)
        self.quote = quote or {}        # the members of Quote beside phase and requested
        self.certified = False
        self.S = None                   # ("set", numbers) or ("interval", lower, upper)
        self.size_ranges = None
        self.widths = None              # of a division, a function
        self.position_check = None      # of a get of a tuple by a number
        self.expression = None          # E of the table at [M 667]
        self.price_row = None           # [M 662]
        self.operands = None            # the two names
        self.primitive = None           # (kind of result_source, route) of a committed prim
        self.hold_route = "unreached"   # [M 962]
        self.a = self.b = None


def digit_range(position, value, first, last, sweep):
    return {"first": first, "last": last, "position": position, "reference": value.name, "sweep": sweep}


def operand_headers(gots, arity_too=False):
    """[M 412-427]"""
    out = []
    for position, got in enumerate(gots, 1):
        v = got.value
        header = {"access": "operand-header", "contribution": v.h, "kind": v.kind, "phase": "Quote",
                  "position": position, "reference": v.name}
        if v.kind == "natural":
            header["width"] = v.h
        if arity_too and v.kind == "tuple":
            header["arity"] = len(v.kids)
        out.append(header)
    return out


def possible(name, a, b):
    """S of the table [E4 129-140]."""
    m = max(a, b)
    if name == "add.natural":
        return ("set", [a + 1]) if a == b >= 2 else ("set", [m, m + 1])
    if name == "sub.natural":
        if a < b:
            return ("interval", 1, 1)
        if a == b:
            return ("interval", 1, max(1, a - 1))
        if a == b + 1:
            return ("interval", 1, a)
        return ("set", [a - 1, a])
    if name == "mul.natural":
        return ("set", sorted({1, m})) if min(a, b) == 1 else ("set", [a + b - 1, a + b])
    if name == "divmod.funded":
        return ("interval", a + 4, a + 4) if b == 1 else ("interval", max(5, a - b + 4), a + 4)
    if name == "shl.natural":
        return ("interval", a + least(b), a + greatest(b))
    if name == "shr.natural":
        if b > bits(a):
            return ("interval", 1, 1)
        return ("interval", max(1, a - greatest(b)), max(1, a - least(b)))
    if name == "and.natural":
        return ("set", [a]) if a == b else ("interval", 1, min(a, b))
    if name == "or.natural":
        return ("set", [m])
    if name == "xor.natural":
        return ("set", [m]) if a != b else ("interval", 1, max(1, a - 1))
    raise AssertionError(name)


def least(b):
    """l [E4 85]"""
    return 0 if b == 1 else 1 << (b - 1)


def greatest(b):
    """u [E4 85]"""
    return (1 << b) - 1


def width_evidence(row, C, symbolic):
    """S and D of a refused WorkCheck [E4 127-156], [M 604-679]. Gives the member and, for the
    line, the one number of S and that of D, or None."""
    if row.certified:
        # The two ends aren't written out [E4 152-154].
        a, b = row.a, row.b
        ends = [{"minus": 0, "plus": a, "power": b - 1}, {"minus": 1, "plus": a, "power": b}]
        image = []
        for end in ends:
            room = end["minus"] + C - end["plus"]               # is 2^power <= room ?
            if room > 0 and bits(room) > end["power"]:
                image.append(0)
            else:
                image.append({"minus": end["minus"] + C, "plus": end["plus"], "power": end["power"]})
        S = {"kind": "interval", "lower": ends[0], "upper": ends[1]}
        D = {"kind": "interval", "lower": image[0], "upper": image[1]}
        s, d = None, (0 if image[1] == 0 else None)
        minimum = image[0]
        greatest_is_0, least_is_0 = image[1] == 0, image[0] == 0
    elif row.S[0] == "set":
        numbers = sorted(set(row.S[1]))
        images = sorted({max(0, x - C) for x in numbers})
        S = {"kind": "set", "members": numbers}
        D = {"kind": "set", "members": images}
        s = numbers[0] if len(numbers) == 1 else None
        d = images[0] if len(images) == 1 else None
        minimum = images[0]
        greatest_is_0, least_is_0 = images[-1] == 0, images[0] == 0
    else:
        lower, upper = row.S[1], row.S[2]
        low, high = max(0, lower - C), max(0, upper - C)
        S = {"kind": "interval", "lower": lower, "upper": upper}
        D = {"kind": "interval", "lower": low, "upper": high}
        s = lower if lower == upper else None
        d = low if low == high else None
        minimum = low
        greatest_is_0, least_is_0 = high == 0, low == 0
    evidence = {
        "classification": "sufficient" if greatest_is_0 else "undetermined" if least_is_0 else "short",
        "deficit_image": D, "exact_deficit": d, "exact_width": s, "minimum": minimum, "possible_widths": S,
        "symbolic_deficit": symbolic}
    return evidence, s, d


def binary_row(op, x, y, W, run):
    """The row of an operation of prim with the operands x and y, both obtained. W is what is left
    of the work: the quote of shl may use it [E4 105]."""
    if x.kind != "natural" or y.kind != "natural":
        # A wrong kind: w = h(x)+h(y)+1, c = 0 [E3 30], [E4 99-101], [M 468-479]
        old = op in ("add", "sub", "compare")
        name = op + ".wrong-kind"
        price = {"R": 0, "T": 0, "alpha": x.h + y.h, "contributions": [x.h, y.h], "gamma": 1,
                 "route": "wrong-kind" if old else name}
        member = {"add": "wrong_kind_add_price", "sub": "wrong_kind_sub_price", "compare": "b8_price"}
        row = Row(name, WORK_ONLY, x.h + y.h + 1, 0,
                  lambda: (run.none, {"construction": 0, "reference": run.none.name}),      # [M 814-819]
                  {member.get(op, "e4_price"): price})
        row.primitive = ("admitted-none", price["route"])
        return row
    a, b = x.h, y.h
    row = globals()["row_" + op](x, y, a, b, max(a, b), W, run)
    row.a, row.b = a, b
    row.operands = [x.name, y.name]
    if row.kind in (SIZED, BY_HEADERS):
        row.S = None if row.certified else possible(row.name, a, b)
        row.price_row = op if op in ("add", "sub") else row.name                            # [M 662]
        row.expression = {                                                                  # [M 667-679]
            "add": "bits(left+right)", "sub": "bits(max(left-right,0))", "mul": "bits(left*right)",
            "divmod": "3+bits(quotient)+bits(remainder)", "shl": "bits(left<<right)", "shr": "bits(left>>right)",
            "and": "bits(left&right)", "or": "bits(left|right)", "xor": "bits(left^right)"}[op]
    return row


def scratch(a, b):
    """p = bits(2(a+b+2)) [E3 23], [E4 89]"""
    return bits(2 * (a + b + 2))


def natural_stage(run, make, ranges):
    """The Stage of a formed number [M 793-801]. make gives the number: it is formed only here."""
    def stage():
        v = run.form_natural(make())
        return v, {"binary_digits": format(v.n, "b"), "digit_ranges": ranges, "natural": v.n,
                   "reference": v.name, "width": v.h}
    return stage


def both_columns(x, y, a, b):
    """[E4 162]"""
    return [digit_range(1, x, 0, a - 1, "column"), digit_range(2, y, 0, b - 1, "column")]


def row_add(x, y, a, b, m, W, run):
    """[E3 29]: R = m+1, T = 4p"""
    p = scratch(a, b)
    w = a + b + (m + 1) + 4 * p + 2 * (m + 1)
    ranges = both_columns(x, y, a, b)
    row = Row("add.natural", SIZED, w, lambda: bits(x.n + y.n), natural_stage(run, lambda: x.n + y.n, ranges),
              {"natural_add_price": {"R": m + 1, "T": 4 * p, "left_width": a, "m": m, "p": p, "right_width": b,
                                     "work": w}})                                           # [M 481-493]
    row.size_ranges = ranges
    row.primitive, row.hold_route = ("constructed-sum", "natural-add"), "natural-add"
    return row


def row_sub(x, y, a, b, m, W, run):
    """[E3 50]: R = a, T = 4p, the difference cut off at 0"""
    p = scratch(a, b)
    w = a + b + a + 4 * p + 2 * (m + 1)
    ranges = both_columns(x, y, a, b)
    row = Row("sub.natural", SIZED, w, lambda: bits(max(x.n - y.n, 0)),
              natural_stage(run, lambda: max(x.n - y.n, 0), ranges),
              {"natural_sub_price": {"R": a, "T": 4 * p, "left_width": a, "m": m, "p": p, "right_width": b,
                                     "work": w}})
    row.size_ranges = ranges
    row.primitive, row.hold_route = ("constructed-difference", "natural-sub"), "natural-sub"
    return row


def row_compare(x, y, a, b, m, W, run):
    """[E3 36-37], [M 495-509], [M 803-812], [M 894-921]"""
    p = scratch(a, b)
    gamma = 1 + 2 * m if a == b else 1
    name = "compare.same-width" if a == b else "compare.different-width"

    def stage():
        if a != b:
            witness = {"digit_ranges": [], "method": "width", "widths": [a, b]}
        else:
            different = x.n ^ y.n
            place = different.bit_length() - 1 if different else None
            last = 0 if place is None else place                                            # [E4 171]
            witness = {"digit_ranges": [digit_range(1, x, a - 1, last, "compare"),
                                        digit_range(2, y, a - 1, last, "compare")],
                       "first_difference": place, "method": "digits"}
        alt = 0 if x.n < y.n else 1 if x.n == y.n else 2
        v = run.form_case("order", 3, alt, run.empty)
        return v, {"construction": 2, "header": v.header(), "order_witness": witness,
                   "payload_source": {"kind": "admitted-empty-tuple", "reference": run.empty.name},
                   "reference": v.name, "slots": [run.empty.name]}

    row = Row(name, PAIRED, a + b + 3 + 4 * p + gamma, 2, stage,
              {"b8_price": {"R": 3, "T": 4 * p, "a": a, "alpha": a + b, "b": b, "gamma": gamma, "m": m, "p": p,
                            "route": "natural-compare"}})
    row.primitive = ("order-case", "natural-compare")
    return row


def e4_price(name, a, b, R, p, T, gamma, **more):
    """w = a+b+R+T+gamma [E4 85], and the member e4_price [M 429-446]"""
    price = {"R": R, "T": T, "a": a, "alpha": a + b, "b": b, "gamma": gamma, "p": p, "route": name}
    price.update(more)
    return a + b + R + T + gamma, {"e4_price": price}


def row_mul(x, y, a, b, m, W, run):
    """[E4 89]"""
    R, p = a + b, scratch(a, b)
    w, quote = e4_price("mul.natural", a, b, R, p, R + 8 * p, a * b + 2 * R)
    row = Row("mul.natural", SIZED, w, lambda: bits(x.n * y.n), natural_stage(run, lambda: x.n * y.n, []), quote)
    row.size_ranges = both_columns(x, y, a, b)                                              # [E4 163]
    row.primitive = ("constructed-product", row.name)
    return row


def row_divmod(x, y, a, b, m, W, run):
    """[E4 90-92], [E4 105], [D 20-27]"""
    p = scratch(a, b)
    zero = b == 1 and y.n == 0                                  # the zero mark decides at b = 1
    classified = {"classification": "zero" if zero else "positive",
                  "method": "validated-width" if b >= 2 else "zero-mark", "reference": y.name}     # [M 450-456]
    pair = {"arity": 2, "kind": "tuple"}
    if zero:
        w, quote = e4_price("divmod.zero", a, b, 3, p, 0, 1, divisor_classification=classified)

        def stage():
            v = run.form_tuple([run.zero, x])
            names = [run.zero.name, x.name]
            return v, {"construction": 3, "header": pair, "reference": v.name, "slots": names,
                       "slot_origins": [{"reference": names[0], "source": "descriptor-canonical-zero"},
                                        {"reference": names[1], "source": "obtained-dividend"}]}   # [M 821-829]

        row = Row("divmod.zero", PAIRED, w, 3, stage, quote)
        row.primitive = ("formed-tuple", row.name)
        return row
    R, K = a + 4, max(1, a - b + 1)
    if a < b:
        name, T, gamma = "divmod.short", 8 * p, R
        emission = [digit_range(1, x, a - 1, 0, "remainder-emission")]                      # [E4 165]
    else:
        B = b + 1
        name, T, gamma = "divmod.funded", B + K + 8 * p, B + K * (B + 1) + b + R
        emission = []                                                                       # [E4 164]
    w, quote = e4_price(name, a, b, R, p, T, gamma, K=K, divisor_classification=classified)
    answer = []

    def divide():
        if not answer:
            answer.extend(divmod(x.n, y.n))
        return answer

    def widths():
        q, r = divide()
        return {"quotient": bits(q), "remainder": bits(r)}                                  # [M 722-731]

    def construction():
        q, r = divide()
        return 3 + bits(q) + bits(r)

    def stage():
        q = run.form_natural(divide()[0])                       # quotient, remainder, tuple [E4 195]
        r = run.form_natural(divide()[1])
        v = run.form_tuple([q, r])
        numbers = [{"binary_digits": format(n.n, "b"), "natural": n.n, "reference": n.name, "role": role,
                    "width": n.h} for n, role in ((q, "quotient"), (r, "remainder"))]
        return v, {"construction": 3 + q.h + r.h, "digit_ranges": emission, "header": pair,
                   "natural_stages": numbers, "reference": v.name, "slots": [q.name, r.name],
                   "widths": widths()}                                                      # [M 831-841]

    if name == "divmod.short":
        row = Row(name, PAIRED, w, a + 4, stage, quote)
    else:
        row = Row(name, SIZED, w, construction, stage, quote)
        row.size_ranges = [digit_range(1, x, a - 1, 0, "dividend"), digit_range(2, y, 0, b - 1, "divisor")]
        row.widths = widths
    row.primitive = ("formed-tuple", name)
    return row


def row_shl(x, y, a, b, m, W, run):
    """[E4 93-94], [E4 105], [E4 148-156]"""
    if a == 1 and x.n == 0:                                     # before a certified stop is thought of
        R, p = 1, bits(2 * (1 + 2))
        w, quote = e4_price("shl.zero", a, b, R, p, 4 * p, 1)
        row = Row("shl.zero", PAIRED, w, 1, natural_stage(run, lambda: 0, []), quote)       # [E4 167]
        row.primitive = ("constructed-shift", row.name)
        return row
    c = a + y.n
    stage = natural_stage(run, lambda: shifted(x.n, y.n, c), [digit_range(1, x, 0, a - 1, "copy")])
    if b >= bits(W) + 2:
        # The certified stop: neither 2^b nor w is formed [E4 148-150]
        row = Row("shl.natural", SIZED, None, None, stage,
                  {"e4_price": {"a": a, "alpha": a + b, "b": b, "route": "shl.natural"}})
        row.certified = True
    else:
        R = a + greatest(b)
        p = bits(2 * (R + 2))
        w, quote = e4_price("shl.natural", a, b, R, p, 4 * p, b + R)
        row = Row("shl.natural", SIZED, w, c, stage, quote)
    row.size_ranges = [digit_range(2, y, b - 1, 0, "amount")]                               # [E4 168]
    row.primitive = ("constructed-shift", row.name)
    return row


def shifted(x, y, c):
    if c > BIGGEST_WIDTH:
        raise TooLong("a number of %d digits is too long for this model" % c)
    return x << y


def row_shr(x, y, a, b, m, W, run):
    """[E4 95-96]"""
    p = bits(2 * (a + 2))
    near = b <= bits(a)
    R = max(1, a - least(b)) if near else 1
    w, quote = e4_price("shr.natural", a, b, R, p, 4 * p, b + R if near else 1)
    emission = [digit_range(1, x, y.n, a - 1, "copy")] if y.n < a else []                   # [E4 169]
    row = Row("shr.natural", SIZED if near else BY_HEADERS, w, max(1, a - y.n),
              natural_stage(run, lambda: x.n >> y.n if y.n < a else 0, emission), quote)
    if near:
        row.size_ranges = [digit_range(2, y, b - 1, 0, "amount")]
    else:
        quote["header_size"] = {"basis": "headers", "construction": 1, "size_pass": "unreached"}   # [M 458-466]
    row.primitive = ("constructed-shift", row.name)
    return row


def bitwise_row(name, x, y, a, b, t, result, run):
    """[E4 97-98], [E4 170]. t is min(a,b) for and, m for the others; it is R too."""
    p = scratch(a, b)
    w, quote = e4_price(name, a, b, t, p, 4 * p, t + 1)
    c = bits(result)
    size = [digit_range(i, v, min(t, v.h) - 1, c - 1, "column") for i, v in ((1, x), (2, y)) if min(t, v.h) >= c]
    emission = [digit_range(i, v, 0, min(c, v.h) - 1, "column") for i, v in ((1, x), (2, y))]
    row = Row(name, SIZED, w, c, natural_stage(run, lambda: result, emission), quote)
    row.size_ranges = size
    row.primitive = ("constructed-bits", name)
    return row


def row_and(x, y, a, b, m, W, run):
    return bitwise_row("and.natural", x, y, a, b, min(a, b), x.n & y.n, run)


def row_or(x, y, a, b, m, W, run):
    return bitwise_row("or.natural", x, y, a, b, m, x.n | y.n, run)


def row_xor(x, y, a, b, m, W, run):
    return bitwise_row("xor.natural", x, y, a, b, m, x.n ^ y.n, run)


# ---------------------------------------------------------------------------------------------
# The run
# ---------------------------------------------------------------------------------------------

class Activation:
    """One invocation. env: binder key -> (value, the members of `source` for a read of it)."""
    __slots__ = ("number", "env")

    def __init__(self, number):
        self.number, self.env = number, {}


class Ended(Exception):
    """The run is over: by a stop (the member `stop` of terminal, and that of the projection) or by
    a call that no rule fits (failure)."""

    def __init__(self, stop=None, public=None, failure=None):
        Exception.__init__(self)
        self.stop, self.public, self.failure = stop, public, failure


class Run:
    def __init__(self, start, observer, limit):
        self.start, self.observer, self.limit = start, observer, limit
        self.lines = []
        self.initial = [start.grant["W"], start.grant["C"]]
        self.W, self.C = self.initial
        self.paid_W = self.paid_C = 0           # the sum of the debits
        self.commits = 0
        self.latest = [0, 0]
        self.formed = 0
        self.activations = 0
        self.visits = {}
        self.pending_arguments, self.pending_primitives, self.pending_construction = [], [], []
        self.open = []                          # the analyses entered and not yet selected
        self.sample = None                      # debit and rest right after the selected event's Commit
        self.seed()
        self.start_context = self.context_member()

    # --- the values that the run starts with, and their names [E4 179-191]

    def seed(self):
        start = self.start
        pool = start.pool
        used = set(start.reserved)
        used.update(node.label for node in start.literals)
        if start.input is not None:
            used.add(start.input)
        used = start.below(used)
        self.pool = {}
        self.empty = self.none = None
        for label in start.pool_order:                          # children before parents
            e = pool[label]
            if e.kind == "natural":
                name = ZERO_NAME if e.n == 0 else label         # the zero of the pool, used or not
                v = Value("natural", name, bits(e.n), n=e.n)
            elif label not in used:
                continue                                        # nothing can come to it
            elif e.kind == "tuple":
                v = Value("tuple", label, kids=[self.pool[k] for k in e.kids])
                if not e.kids:
                    self.empty = v
            else:
                v = Value("case", label, kids=[self.pool[e.kids[0]]], choice=e.choice, count=e.count, alt=e.alt)
            self.pool[label] = v
        if self.empty is None:
            self.empty = Value("tuple", ["builtin", "empty-tuple"])
        for v in self.pool.values():
            if v.kind == "case" and v.choice == "option" and v.alt == 0 and v.kids[0] is self.empty:
                self.none = v
        if self.none is None:
            self.none = Value("case", ["builtin", "none"], kids=[self.empty], choice="option", count=2, alt=0)
        self.zero = Value("natural", ZERO_NAME, 1, n=0)         # the standing zero [E4 185]

    def next_name(self):
        self.formed += 1
        return ["formed", self.formed]                          # [E4 189]

    def form_natural(self, n):
        return Value("natural", self.next_name(), bits(n), n=n)

    def form_tuple(self, kids):
        return Value("tuple", self.next_name(), kids=kids)

    def form_case(self, choice, count, alt, payload):
        return Value("case", self.next_name(), kids=[payload], choice=choice, count=count, alt=alt)

    def context_member(self):
        """[M 63-95]"""
        start = self.start
        member = dict(start.context)
        coverage = {}
        for d in start.definitions.values():
            if d.rules is not None:
                full = any(covers_all(patterns) for patterns, body in d.rules)
                coverage[d.name] = "all-variable-head" if full else "coverage-unestablished"
        effects = ["unmatched-call"] if "coverage-unestablished" in coverage.values() else []
        member.update({
            "admitted_input": self.pool[start.input].name, "choices": start.choices, "entry": start.entry.name,
            "grant": start.grant, "meaning_manifest": {"head_coverage": coverage, "possible_effects": effects},
            "offered": start.offered, "selection": start.selection})
        if start.zero_label is not None:
            member["canonical_zero"] = ZERO_NAME
        return member

    # --- lines

    def write(self, line):
        if len(self.lines) >= self.limit:
            raise TooLong("more than %d lines" % self.limit)
        self.lines.append(dump(line))

    def structure(self, transition, node, activation, **more):
        """A private-structure line [M 1011-1074]."""
        line = {"activation": activation, "available": [self.W, self.C], "batch": self.start.batch,
                "committed_prefix": self.commits, "definition": node.d, "kind": "private-structure",
                "observer": self.observer, "occurrence": node.o, "site": node.site, "start": self.start.start,
                "start_context": self.start_context, "transition": transition}
        line.update(more)
        self.write(line)

    # --- one priced event

    def event(self, d, o, activation, name, source, row_of):
        """One private-event line [M 15-61] with its phases [E4 109-125]. activation is the number of
        the running one, null for the entry. row_of() gives the Row; it isn't called at a stop before
        the quote. Gives the value and the payment, or raises Ended after the line."""
        site = d + "." + o
        visit = self.visits[site] = self.visits.get(site, 0) + 1
        W, C = self.W, self.C
        hook = self.start.hook                                  # [E4 215-223]
        after = hook[3] if hook is not None and hook[0] == d and hook[1] == o and hook[2] == visit else None
        line = {
            "activation": activation, "attempted_debit": None, "balances_before": [W, C],
            "batch": self.start.batch, "committed_prefix_before": self.commits, "debit_attempted": False,
            "definition": d, "event": name, "event_debit": [0, 0], "held_account": [], "holds_consumed": [],
            "initial": self.initial, "kind": "private-event", "observer": self.observer, "occurrence": o,
            "outstanding": [0, 0], "pending_arguments": self.pending_arguments, "request_prefix": [],
            "site": site, "source": source, "start": self.start.start, "start_context": self.start_context,
            "trail_prefix": [], "visit": visit}
        if self.pending_construction:
            line["pending_construction"] = self.pending_construction
        if self.pending_primitives:
            line["pending_primitives"] = self.pending_primitives
        reached, released, fragments = [], [], []
        value = paid = stop = public = None
        prim = name in OPERATIONS
        requested = deficits = None
        unreached = {"position_check": "unreached", "result_source": "unreached", "route": "unreached"}

        if after == "before-quote":                             # [E4 219]
            line["pending_loops"] = []
            line["pending_primitives"] = self.pending_primitives
            phase = "HostStop"
            stop, public = self.interruption(d, o, visit, after, [0, 0])
        else:
            row = row_of()
            w, c = row.w, row.c
            quote = dict(row.quote)
            quote["phase"] = "Quote"
            sized = row.kind in (SIZED, BY_HEADERS)
            quote["requested"] = [w, None] if sized else [w, c]                             # [E4 124]
            fragments.append(quote)
            refusal = None                                      # (axis, phase)
            if sized:
                if row.certified or w > W:                      # refused for work
                    evidence, s, deficit = width_evidence(row, C, {
                        "C": C, "definition": d, "expression": "max(0,%s-C)" % row.expression, "occurrence": o,
                        "operands": row.operands, "price_row": row.price_row,
                        "profile": self.start.context["descriptors"]["profile"], "site": site, "visit": visit})
                    check = {"affordable": False, "phase": "WorkCheck", "size_pass": "unreached",
                             "width_evidence": evidence}
                    if row.certified:
                        check["work_certificate"] = {                                       # [M 681-707]
                            "available": W, "power": row.b - 1, "row": "shl.natural", "width": row.b,
                            "symbolic_deficit": {
                                "W": W, "definition": d, "expression": "a+b+R+T+gamma-W", "occurrence": o,
                                "operands": row.operands, "price_row": "shl.natural",
                                "profile": self.start.context["descriptors"]["profile"], "site": site,
                                "visit": visit}}
                        requested, deficits = [None, None], [None, deficit]                 # [E4 122-123]
                    else:
                        requested, deficits = [w, s], [w - W, deficit]
                    fragments.append(check)
                    refusal = ("work", "WorkCheck")
                else:
                    fragments.append({"affordable": True, "phase": "WorkCheck"})
                    fragments.append({"pair": [w, 0], "phase": "WorkHold", "unreserved": [W - w, C]})
                    reached.append([w, 0])
                    if callable(c):
                        c = c()
                    if row.kind == SIZED:
                        size = {"construction": c, "digit_ranges": row.size_ranges, "phase": "SizePass"}
                        if row.widths is not None:
                            size["widths"] = row.widths()
                        fragments.append(size)
                    requested = [w, c]
                    if c > C:
                        fragments.append({"affordable": False, "deficit": c - C, "phase": "ConstructionCheck"})
                        fragments.append({"pair": [w, 0], "phase": "Release"})
                        released.append([w, 0])
                        deficits = [0, c - C]
                        refusal = ("construction", "ConstructionCheck")
            elif row.kind == PAIRED:
                requested = [w, c]
                fragments.append({"construction_affordable": c <= C, "phase": "PairCheck", "work_affordable": w <= W})
                if w > W or c > C:
                    deficits = [max(0, w - W), max(0, c - C)]
                    refusal = ("work" if w > W else "construction", "PairCheck")
            else:
                requested = [w, c]
                fragments.append({"affordable": w <= W, "phase": "WorkCheck"})
                if w > W:
                    deficits = [w - W, 0]
                    refusal = ("work", "WorkCheck")
            if refusal is not None:
                axis, phase = refusal
                stop = {"axis": axis, "definition": d, "limiting_scope": self.start.context["scope"],
                        "occurrence": o, "phase": phase, "site": site, "visit": visit}      # [M 983-993]
                public = {"axis": axis}
                if prim:
                    line["primitive"] = unreached
            else:
                deficits = [0, 0]
                full = {"pair": [w, c], "phase": "FullHold", "unreserved": [W - w, C - c]}
                if sized:
                    full["replaces"] = [w, 0]
                fragments.append(full)
                reached.append([w, c])
                if after == "hold":                             # [E4 220]
                    phase = "HostStop"
                    fragments.append({"after": "hold", "cause": hook[4], "outstanding": [w, c], "phase": "HostStop"})
                    fragments.append({"pair": [w, c], "phase": "Release"})
                    released.append([w, c])
                    stop, public = self.interruption(d, o, visit, after, [w, c])
                    if prim:
                        line["primitive"] = dict(unreached, route=row.hold_route)           # [M 962]
                else:
                    phase = "Commit"
                    if row.position_check is not None:
                        fragments.append(row.position_check)
                    value, publication = row.stage()
                    fragments.append(dict(publication, phase="Stage"))
                    self.W, self.C = W - w, C - c
                    self.commits += 1
                    self.paid_W += w
                    self.paid_C += c
                    self.latest = [w, c]
                    paid = {"activation": 1 if activation is None else activation,          # [E3 146]
                            "commit_ordinal": self.commits, "definition": d, "occurrence": o, "site": site,
                            "visit": visit}
                    fragments.append({"debit": [w, c], "paid_event": paid, "phase": "Commit",
                                      "publication": publication})
                    line["attempted_debit"] = line["event_debit"] = [w, c]
                    line["debit_attempted"] = True
                    line["holds_consumed"] = [[w, c]]
                    if prim:
                        kind, route = row.primitive
                        line["primitive"] = {"position_check": "unreached", "route": route,
                                             "result_source": {"kind": kind, "reference": value.name}}
                        if route == "natural-compare":                                      # [M 966]
                            del line["primitive"]["position_check"]
                    if self.start.selection == [d, o, visit]:
                        self.sample = ([w, c], [self.W, self.C])                            # [M 1229], [M 1234]
                    if after == "commit":                       # [E4 221]
                        stop, public = self.interruption(d, o, visit, after, [0, 0])
        terminal = {}
        if paid is not None:
            terminal["commit"] = paid
        if stop is not None:
            terminal["stop"] = stop
        line.update({
            "committed_pair": [self.paid_W, self.paid_C], "committed_prefix_after": self.commits,
            "deficits": deficits, "fragments": fragments, "holds_reached": reached, "holds_released": released,
            "latest_debit": self.latest, "phase": phase, "requested": requested, "settled": [self.W, self.C],
            "terminal": terminal})
        self.write(line)
        if stop is not None:
            raise Ended(stop, public)
        return value, paid

    def interruption(self, d, o, visit, after, held):
        """[M 995-1009], [M 1247-1251]"""
        cause = self.start.hook[4]
        stop = {"after": after, "cause": cause, "committed_pair": [self.paid_W, self.paid_C],
                "committed_prefix": self.commits, "definition": d, "occurrence": o, "outstanding_at_stop": held,
                "phase": "HostStop", "site": d + "." + o, "visit": visit}
        if after != "before-quote":
            stop["scheduled_stage"] = {"hold": "after_full_hold", "commit": "after_commit"}[after]
        return stop, {"cause": cause}

    # --- the events by their form

    def enter(self):
        """The entry [M 101-107], [M 751-757]."""
        start = self.start
        d = start.entry
        v = self.pool[start.input]
        binder = d.name + "." + d.params[0]

        def stage():
            return v, {"activation": 1, "definition": d.name,
                       "bindings": [{"binder": binder, "bound_by_commit": self.commits + 1, "reference": v.name}]}

        source = {"binder": binder, "handle": start.handle, "reference": v.name}
        value, paid = self.event(d.name, "entry", None, "entry", source, lambda: Row("top.entry", WORK_ONLY, 1, 0, stage))
        self.activations = 1
        a = Activation(1)
        a.env[("parameter", d.params[0])] = (v, {"binder": binder, "bound_by_commit": paid["commit_ordinal"],
                                                 "reference": v.name})
        return a

    def read(self, node, a):
        """A literal or a local [M 109-163], [M 759-763]."""
        if node.form == "literal":
            v = self.pool[node.label]
            source = {"literal": node.label, "reference": v.name}
        else:
            v, source = a.env[node.key]
        value, paid = self.event(node.d, node.o, a.number, node.form, source,
                                 lambda: Row(node.form + ".read", WORK_ONLY, 1, 0, lambda: (v, {"reference": v.name})))
        return Got(v, paid)

    def call(self, node, a, gots):
        """[M 165-171], [M 330-336], [M 751-757], then the rules. Gives the body to run and its activation."""
        target = node.target
        ready = [argument(i, got, True) for i, got in enumerate(gots, 1)]
        formals = [target.name + "." + p for p in target.params]
        number = self.activations + 1

        def stage():
            bound = self.commits + 1
            return None, {"activation": number, "definition": target.name,
                          "bindings": [{"binder": binder, "bound_by_commit": bound, "reference": got.value.name}
                                       for binder, got in zip(formals, gots)]}

        source = {"child_sites": [kid.o for kid in node.kids], "formals": formals, "target": target.name}
        try:
            value, paid = self.event(node.d, node.o, a.number, "call", source,
                                     lambda: Row("call.ordinary", WORK_ONLY, 1, 0, stage, {"prepayment": ready}))
        except Ended as end:
            if target.rules is not None and "axis" in end.stop:                             # [M 13], [E4 225]
                self.structure("rule-selection", node, a.number, phase="WorkCheck", ready_arguments=ready,
                               selection="unreached", target=target.name, visit=self.visits[node.site])
            raise
        self.activations = number
        new = Activation(number)
        if target.rules is None:
            for p, binder, got in zip(target.params, formals, gots):
                new.env[("parameter", p)] = (got.value, {"binder": binder, "bound_by_commit": self.commits,
                                                         "reference": got.value.name})
            return target.root, new, paid
        return self.select_rule(node, a, gots, ready, new), new, paid

    def select_rule(self, node, a, gots, ready, new):
        """The line rule-selection [M 1061-1074] and its parts [M 1140-1204]."""
        f = node.target
        rejected = []
        common = dict(call_commit_ordinal=self.commits, callee_activation=new.number, phase="RuleSelection",
                      ready_arguments=ready, rejected=rejected, target=f.name, visit=self.visits[node.site])
        for i, (patterns, body) in enumerate(f.rules):
            accesses, bindings, failure = [], [], None
            for position, (p, got) in enumerate(zip(patterns, gots), 1):
                def access(what, depth, v, **more):             # [M 1180-1194]
                    accesses.append(dict(more, access=what, parameter_position=position, payload_depth=depth,
                                         phase="RuleSelection", reference=v.name))
                v = got.value
                for depth, (choice, alt) in enumerate(p.cons):
                    access("pattern-header", depth, v, header=v.header())
                    if v.kind != "case":
                        failure = {"payload_depth": depth, "reason": "non-case"}
                        break
                    expected = [choice, self.start.choices[choice], alt]
                    observed = [v.choice, v.count, v.alt]
                    if expected != observed:
                        failure = {"expected": expected, "observed": observed, "payload_depth": depth,
                                   "reason": "different-tag"}
                        break
                    access("pattern-payload-reference", depth, v, obtained_reference=v.kids[0].name)
                    v = v.kids[0]
                if failure is None and p.var is None:
                    access("empty-payload-header", len(p.cons), v, header=v.header())
                    if v.kind != "tuple" or v.kids:
                        failure = {"payload_depth": len(p.cons), "reason": "non-empty-payload"}
                if failure is not None:
                    rejected.append({"accesses": accesses, "discarded_bindings": [b for x, v, b in bindings],
                                     "failing_position": position, "failure": failure, "rule": i})
                    break
                if p.var is not None:                           # [M 150-163]
                    binding = {"activation": new.number, "argument_paid_event": got.paid,
                               "argument_reference": got.value.name, "binder": "%s.r%d.%s" % (f.name, i, p.var),
                               "bound_at_prefix": self.commits, "parameter_position": position,
                               "payload_depth": len(p.cons), "reference": v.name, "rule": i}
                    if got.origin is not None:
                        binding["argument_origin"] = got.origin
                    bindings.append((p.var, v, binding))
            if failure is None:
                self.structure("rule-selection", node, a.number, selection="matched",
                               selected={"accesses": accesses, "body": body.place, "rule": i,
                                         "substitution": [b for x, v, b in bindings]}, **common)
                for x, v, b in bindings:
                    new.env[("rule", i, x)] = (v, b)
                return body
        names = [got.value.name for got in gots]
        self.structure("rule-selection", node, a.number, selection="unmatched",
                       failure={"argument_references": names, "definition": f.name, "held": []}, **common)
        raise Ended(failure=(f.name, [got.value for got in gots]))

    def operation(self, node, a, gots):
        """tuple, case, length, get and prim, with their children obtained."""
        operands = [operand(i, got, kid) for i, (got, kid) in enumerate(zip(gots, node.kids), 1)]
        source = {"operands": operands}
        values = [got.value for got in gots]
        form = name = node.form
        if form == "case":
            count = self.start.choices[node.choice]
            source.update({"alternative": node.alt, "choice": node.choice, "count": count})     # [M 173-180]
        if form in ("tuple", "case"):
            row_of = lambda: self.formation(node, values)
        elif form == "length":
            row_of = lambda: self.length_row(gots)
        elif form == "get":
            row_of = lambda: self.get_row(gots)
        else:
            name = node.op

            def row_of():
                row = binary_row(node.op, values[0], values[1], self.W, self)
                row.quote["operand_headers"] = operand_headers(gots)
                return row
        value, paid = self.event(node.d, node.o, a.number, name, source, row_of)
        return Got(value, paid)

    def formation(self, node, values):
        """[E3 33], [E3 53], [M 338-345], [M 765-771]"""
        def stage():
            if node.form == "tuple":
                v = self.form_tuple(values)
            else:
                v = self.form_case(node.choice, self.start.choices[node.choice], node.alt, values[0])
            return v, {"header": v.header(), "reference": v.name, "slots": [x.name for x in values]}

        total, j = sum(v.h for v in values), len(values)
        w, c = (total + j + 1, j + 1) if node.form == "tuple" else (total + 2, 2)
        return Row(node.form + ".form", PAIRED, w, c, stage,
                   {"arity": j, "contribution_reads": [contribution(i, v) for i, v in enumerate(values, 1)]})

    def length_row(self, gots):
        """[E3 42-43], [M 347-353], [M 773-791]"""
        t = gots[0].value
        quote = {"operand_headers": operand_headers(gots, True)}
        if t.kind != "tuple":
            return Row("length.wrong-kind", WORK_ONLY, t.h + 1, 0, lambda: self.selected_none("wrong-kind"), quote)
        j = len(t.kids)

        def stage():
            v = self.form_natural(j)
            return v, {"accesses": [], "arity": j, "reference": v.name, "route": "tuple", "width": v.h,
                       "result_source": {"kind": "arity", "reference": v.name}}

        return Row("length.tuple", PAIRED, 1 + bits(j), bits(j), stage, quote)

    def selected_none(self, route):
        return self.none, {"accesses": [], "reference": self.none.name, "route": route,
                           "result_source": {"kind": "admitted-none", "reference": self.none.name}}

    def get_row(self, gots):
        """[E3 39-41], [M 565-602], [M 784-791], [M 934-945]"""
        t, i = gots[0].value, gots[1].value
        quote = {"operand_headers": operand_headers(gots)}
        if t.kind != "tuple" or i.kind != "natural":
            return Row("get.wrong-kind", WORK_ONLY, t.h + i.h + 1, 0, lambda: self.selected_none("wrong-kind"), quote)
        j = len(t.kids)
        inside = i.n < j

        def stage():
            if not inside:
                return self.selected_none("out-of-range")
            v = t.kids[i.n]
            return v, {"accesses": [{"access": "field-slot", "index": i.n, "obtained_reference": v.name,
                                     "phase": "Stage", "position": 1, "reference": t.name}],
                       "reference": v.name, "route": "in-range",
                       "result_source": {"kind": "field-slot", "reference": v.name}}

        row = Row("get.inside" if inside else "get.outside", WORK_ONLY, t.h + i.h + 1, 0, stage, quote)
        looked = [{"access": "index-value", "phase": "PositionCheck", "position": 2, "reference": i.name,
                   "value": i.n}] if j >= 1 and i.h <= bits(j) else []
        row.position_check = {"accesses": looked, "arity": j, "in_range": inside, "index": i.name,
                              "phase": "PositionCheck", "tuple": t.name}
        return row

    # --- the steps between the events

    def enter_analysis(self, node, a):
        """[M 1017-1024]"""
        visit = self.visits[node.site] = self.visits.get(node.site, 0) + 1
        four = {"choice": [node.choice, self.start.choices[node.choice]], "subject_prefix_before": self.commits,
                "subject_site": node.kids[0].place, "visit": visit}
        self.structure("analysis-enter", node, a.number, **four)
        self.open.append((node, a.number, four))

    def select(self, node, a, got):
        """[M 1026-1038], [M 1084-1138]. Gives the body to run, or the bare none."""
        four = self.open.pop()[2]
        v = got.value
        accesses = [{"access": "subject-header", "phase": "AnalysisSelection", "reference": v.name}]
        more = dict(four, accesses=accesses, subject_header=v.header(), subject_origin=got.supplier(),
                    subject_reference=v.name)
        if v.kind != "case" or [v.choice, v.count] != four["choice"]:
            self.structure("analysis-select", node, a.number,
                           selection={"kind": "Q-CaseNone", "reference": self.none.name}, **more)
            origin = {"activation": a.number, "definition": node.d, "occurrence": node.o, "origin": "Q-CaseNone",
                      "site": node.site, "visit": four["visit"]}                            # [M 211-224]
            return None, Got(self.none, got.paid, origin)
        for i, (alt, body) in enumerate(node.branches):
            if alt == v.alt:
                payload = v.kids[0]
                accesses.append({"access": "payload-reference", "obtained_reference": payload.name,
                                 "phase": "AnalysisSelection", "reference": v.name})
                binding = {"activation": a.number, "analysis_site": node.place, "analysis_visit": four["visit"],
                           "binder": "%s.b%d" % (node.site, i), "bound_at_prefix": self.commits,
                           "branch_position": i, "reference": payload.name, "subject_origin": got.supplier(),
                           "subject_reference": v.name}                                     # [M 136-148]
                self.structure("analysis-select", node, a.number,
                               selection={"binding": binding, "body": body.place, "kind": "branch", "position": i},
                               **more)
                a.env[("branch", node.o, i)] = (payload, binding)
                return body, None
        self.structure("analysis-select", node, a.number, selection={"body": node.other.place, "kind": "else"}, **more)
        return node.other, None

    def extend(self, node, a, got):
        """let-extension [M 1050-1059], and the source of a read of the binder [M 124-134]"""
        more = {"binder": node.site, "bound_at_prefix": self.commits, "let_site": node.place,
                "reference": got.value.name}
        if got.origin is None:
            more["initializer_paid_event"] = got.paid
        else:
            more["initializer_origin"] = got.origin
        self.structure("let-extension", node, a.number, **more)
        a.env[("let", node.o)] = (got.value, dict(more, activation=a.number))

    # --- frames of the calls and operations whose children are being evaluated [M 259-317]

    def open_frame(self, node, a):
        frame = {"activation": a.number, "child": None, "completed": [], "definition": node.d,
                 "occurrence": node.o, "position": 0, "site": node.site}
        if node.form == "call":
            frame["target"] = node.target.name
            self.pending_arguments.append(frame)
        elif node.form in ("tuple", "case"):
            frame["event"] = node.form
            frame["contribution_reads"] = []
            self.pending_construction.append(frame)
        else:
            frame["event"] = node.op or node.form
            self.pending_primitives.append(frame)
        return frame

    def close_frame(self, node):
        if node.form == "call":
            self.pending_arguments.pop()
        elif node.form in ("tuple", "case"):
            self.pending_construction.pop()
        else:
            self.pending_primitives.pop()

    def go(self):
        """The whole run: the lines."""
        result = stop = failure = None
        try:
            result = self.evaluate(self.start.entry.root, self.enter())
        except Ended as end:
            if end.failure is not None:
                failure = end.failure
            else:
                for node, activation, four in reversed(self.open):                          # [M 1040-1048]
                    self.structure("analysis-subject-cut", node, activation, stop=end.stop, **four)
                stop = end.public
        self.project(result, stop, failure)
        return self.lines

    def evaluate(self, node, a):
        """Runs a body to its value. The stack holds what is left to do; its items are
        ("children", node, a, gots, frame), ("let", node, a), ("analysis", node, a) and
        ("return", paid): the value of a body goes to its caller with the call's own payment."""
        stack = []
        got = None
        while True:
            if node is not None:
                form = node.form
                if form == "local" or form == "literal":
                    got, node = self.read(node, a), None
                elif form == "let":
                    stack.append(("let", node, a))
                    node = node.kids[0]
                elif form == "case_of":
                    self.enter_analysis(node, a)
                    stack.append(("analysis", node, a))
                    node = node.kids[0]
                elif not node.kids:
                    got, node = self.operation(node, a, []), None                           # the empty tuple
                else:
                    frame = self.open_frame(node, a)
                    frame["child"], frame["position"] = node.kids[0].o, 1
                    stack.append(("children", node, a, [], frame))
                    node = node.kids[0]
                continue
            if not stack:
                return got.value
            top = stack[-1]
            what = top[0]
            if what == "children":
                what, parent, a, gots, frame = top
                gots.append(got)
                k = len(gots)
                if k < len(parent.kids):
                    if parent.form == "call":
                        frame["completed"].append(argument(k, got, False))
                    else:
                        frame["completed"].append(operand(k, got, parent.kids[k - 1]))
                        if parent.form in ("tuple", "case"):
                            frame["contribution_reads"].append(contribution(k, got.value))
                    node = parent.kids[k]
                    frame["child"], frame["position"] = node.o, k + 1
                    continue
                stack.pop()
                self.close_frame(parent)
                if parent.form != "call":
                    got = self.operation(parent, a, gots)
                    continue
                node, a, paid = self.call(parent, a, gots)
                if not stack or stack[-1][0] != "return":       # else the outer return names its own call
                    stack.append(("return", paid))
            elif what == "let":
                stack.pop()
                what, let, a = top
                self.extend(let, a, got)
                node = let.kids[1]
            elif what == "analysis":
                stack.pop()
                what, analysis, a = top
                node, got = self.select(analysis, a, got)
            else:
                stack.pop()
                got = Got(got.value, top[1])

    # --- the projection [M 1206-1285]

    def project(self, result, stop, failure):
        shown = {"later_readable_state": {}, "public_actions": []}
        accesses = []
        if self.observer == "linked-exact":
            debit, rest = self.sample or ([0, 0], [self.W, self.C])
            shown["available"], shown["selected_debit"] = rest, debit
        if stop is not None:
            shown["stop"] = stop
        elif failure is not None:
            name, values = failure
            arguments = []
            for i, v in enumerate(values, 1):
                arguments.append(self.show(v, accesses, {"failure_argument": i}))
            shown["failure"] = {"held": [], "payload": {"arguments": arguments, "definition": name}}
        else:
            shown["result"] = self.show(result, accesses, {})
        self.write({"batch": self.start.batch, "kind": "public-projection", "observer": self.observer,
                    "private_projection_accesses": accesses, "projection": shown, "start": self.start.start})

    def show(self, value, accesses, more):
        """The text of a value and the accesses to it, both from the top [M 1225], [M 1275]."""
        if value.kind == "natural":
            accesses.append(dict(more, access="natural-payload", observer=self.observer, phase="Projection",
                                 reference=value.name))
            return value.n
        text = []
        todo = [value]                      # values, pieces of text, and slots as (parent, position)
        while todo:
            x = todo.pop()
            if isinstance(x, str):
                text.append(x)
                continue
            if len(accesses) > BIGGEST_PROJECTION:
                raise TooLong("the projection is too long for this model")
            if isinstance(x, tuple):
                parent, position = x
                child = parent.kids[position - 1]
                accesses.append(dict(more, access="construction-slot", obtained_reference=child.name,
                                     observer=self.observer, phase="Projection", position=position,
                                     reference=parent.name))
                todo.append(child)
                continue
            if x.kind == "natural":
                accesses.append(dict(more, access="natural-payload", observer=self.observer, phase="Projection",
                                     reference=x.name))
                text.append(str(x.n))
                continue
            accesses.append(dict(more, access="construction-header", observer=self.observer, phase="Projection",
                                 reference=x.name))
            if x.kind == "tuple":
                text.append("\u27e8")
                todo.append("\u27e9")
            else:
                text.append("%s.%d(" % (x.choice, x.alt))
                todo.append(")")
            for position in range(len(x.kids), 0, -1):
                todo.append((x, position))
                if position > 1:
                    todo.append(",")
        return "".join(text)


def operand(position, got, site):
    """An item of operands, and of completed in the frames of operations and formations [M 232-244]"""
    item = {"position": position, "reference": got.value.name, "site": site.place}
    if got.origin is None:
        item["paid_event"] = got.paid
    else:
        item["origin"] = got.origin
    return item


def argument(position, got, ready):
    """An item of prepayment and ready_arguments (ready), or of completed in the frame of a call [M 246-257]"""
    item = {"position": position, "reference": got.value.name}
    if got.origin is not None:
        item["origin"] = got.origin
    if ready or got.origin is None:
        item["paid_event"] = got.paid
    return item


def contribution(position, v):
    """[M 307-317]"""
    return {"access": "argument-contribution", "contribution": v.h, "phase": "OperandObtained",
            "position": position, "reference": v.name}


# ---------------------------------------------------------------------------------------------

def record(data, observer, limit=100000):
    """What a run of the start document `data` writes for this observer; see the top of the file."""
    if observer not in OBSERVERS:
        raise ValueError("the observer is ordinary or linked-exact")
    try:
        start = Start(read_text(bytes(data)))                   # the document first [E3 89]
        report = start.grounds(observer)                        # then the grounds
        if report is not None:
            return {"exit": 0, "lines": [report]}
        start.screen()                                          # then the screen
    except Refused as r:
        return {"exit": 2, "lines": [], "kind": r.kind, "byte": r.byte, "why": r.why}
    return {"exit": 0, "lines": Run(start, observer, limit).go()}


if __name__ == "__main__":
    got = record(open(sys.argv[1], "rb").read(), sys.argv[2] if len(sys.argv) > 2 else "ordinary")
    for one in got["lines"]:
        sys.stdout.buffer.write(one + b"\n")
    if got["exit"]:
        sys.stderr.write("refused: %s %s %s\n" % (got["kind"], got["byte"], got["why"]))
    sys.exit(got["exit"])
