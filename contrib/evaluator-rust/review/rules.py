"""The rules that a program can exercise, as the tags of model.py, each with its written source."""
ROWS = """top.entry local.read literal.read call.ordinary tuple.form case.form add.natural add.wrong-kind sub.natural sub.wrong-kind
compare.same-width compare.different-width compare.wrong-kind get.inside get.outside get.wrong-kind length.tuple length.wrong-kind""".split()
BUILDS = "tuple.form case.form add.natural sub.natural compare.same-width compare.different-width length.tuple".split()
FAMILY = "top local literal call tuple case add sub compare get length".split()
SORTS = ["natural", "tuple", "none", "case"]
R = {}
def rule(source, *tags):
    for t in tags: R[t] = source
P, B09, B12, B14 = "EDITION E3-b prices", "S3 B09-B10", "S3 B12, EDITION E3-d", "S3 B14, EDITION E3-d"
rule(P, *[f"paid.{r}" for r in ROWS])
rule("S3 A09 work first", *[f"cut.work {r}" for r in ROWS])
rule("S3 A09 construction", *[f"cut.construction {r}" for r in BUILDS])
rule("S3 A09 both short names work", *[f"cut.both {r}" for r in BUILDS if r not in ("add.natural", "sub.natural")])
rule("S3 A09 an exact grant passes", *[f"exact.work {f}" for f in FAMILY], *[f"exact.construction {f}" for f in "tuple case add sub compare length".split()])
rule("EDITION E3-e interruption", *[f"stop.{p} {f}" for p in ("before-quote", "hold", "commit") for f in FAMILY], "stop.reached",
     "stop.preempted by a refusal", "stop.never reached")
rule("EDITION E3-e linked sample", "sample.commit", "sample.reached without a commit", "sample.never reached", "sample.entry")
rule("S3 A03 arguments.order", *[f"order.{e} inside {w} position of {f}" for e in ("cut", "interrupted", "failed") for w in ("the first", "a later")
     for f in ("a call", "a tuple", "add", "sub", "compare", "get")])
rule("S3 B05-B06 analysis", "analysis.outside natural", "analysis.outside tuple", "analysis.outside other choice", "analysis.arm",
     "analysis.arm position differs from number", "analysis.else", *[f"analysis.{e} inside the subject" for e in ("cut", "interrupted", "failed")])
rule("EDITION E3-b contributions", *[f"contribution.{w} {s}" for w in ("field", "payload") for s in SORTS], "tuple.empty", "tuple.fields")
rule("S3 A03, B07 let and call", "let", "call.plain", "call.ruled", "call.arity 1", "call.arity 2", "call.arity 3+", "call.self", "call.loop")
rule("S3 B07-B08 heads", "match.first rule", "match.later rule", "match.unmatched", "match.variable", "match.rejects a natural", "match.rejects a tuple",
     "match.rejects another choice", "match.rejects another number", "match.constructor", "match.constructor without a child",
     "match.constructor with a child", "match.rejects a payload that is not empty")
rule("GET.md, LENGTH.md, EDITION E3-b", "length.of the empty tuple", "length.of fields", "length.of a natural", "length.of a none", "length.of a case",
     "get.subject natural", "get.subject none", "get.subject case", "get.index tuple", "get.index none", "get.index case",
     "get.outside of the empty tuple", "get.outside by width", "get.outside by value", "get.inside first", "get.inside later")
rule("S3 B03-B04 wrong kinds", *[f"{op}.kinds {a} {b}" for op in ("add", "sub", "compare") for a in SORTS for b in SORTS if (a, b) != ("natural", "natural")])
rule("descriptor S and compare", "add.S equal widths", "add.S other widths", "add.carry", "add.no carry", "sub.S a<b", "sub.S a=b", "sub.S a=b+1", "sub.S a>=b+2",
     "sub.truncated", "sub.zero", "sub.positive", "compare.less same width", "compare.equal same width", "compare.greater same width",
     "compare.less by width", "compare.greater by width")
rule("EDITION E3-e results", *[f"result.{s}" for s in SORTS])
CAUSES = """missing-required-grant visit-zero unknown-occurrence structural-selection unadmitted-handle built-in-choice-redeclared duplicate-choice-declaration
choice-descriptor-outside-program root-case-number-out-of-range undeclared-choice case-number-out-of-range undeclared-analysis-choice duplicate-branch-number
branch-number-out-of-range incomplete-case-coverage missing-operation-row empty-rule-definition rule-head-arity duplicate-pattern-variable
undeclared-pattern-choice pattern-alternative-out-of-range""".split()
rule(B12, *[f"ground.{c}" for c in CAUSES], *[f"report.{c}" for c in CAUSES], "ground.missing W", "ground.missing C", "ground.missing WC",
     *[f"ground.descriptor at {k}" for k in ("input", "literal", "builtin")], *[f"ground.root number at {k}" for k in ("input", "literal", "builtin")],
     "ground.descriptor missing", "ground.descriptor count", "ground.descriptor unavailable", "ground.nested root fault", "ground.missing row analysis",
     "ground.missing row rule-selection", "ground.empty analysis of an empty choice is covered", "ground.several")
rule(B14, *[f"screen.{op} operand {i}" for op in ("add", "sub", "compare", "get") for i in (1, 2)], "screen.length operand 1", "screen.direct", "screen.through let",
     "screen.let peeled, no analysis", "screen.unreached definition", "screen.body after an all-variable head is not live")
rule("PROGRAM-INPUT walk bounds, descriptor offer.bounds", "walk.offered and literal visits", "walk.reserved labels", "walk.reserved grounds")
rule("EDITION E3-a scopes", "scope.parameter", "scope.let", "scope.arm", "scope.rule variable", "scope.repeated position")
rule("PROGRAM-INPUT, descriptor offer", "pool.binary natural", "doc.declarations as an object", "pool.faulty entry under no root")
import re, os
_text = open(os.path.join(os.path.dirname(os.path.abspath(__file__)), "model.py")).read()
_shapes = {"document": 3, "context": 3, "descriptors": 3, "program": 3, "grant": 3, "definition": 3, "rule": 3, "schedule": 3}
rule("EDITION E3-a, PROGRAM-INPUT document refusals", *["doc." + w for w in re.findall(r'document_error\("([^"]+)"\)', _text)],
     *[f"doc.{w}{e}" for w in _shapes for e in (" is not an object", " has another member", " lacks a member") if (w, e) != ("grant", " lacks a member")],
     *[f"doc.{w}{e}" for w in ("definition name", "site name", "parameter", "pattern variable") for e in (" is empty", " has a dot")],
     *[f"doc.{w} is not a string" for w in ("parameter", "pattern variable")])
rule("PROGRAM-INPUT reader", *["reader." + w for w in re.findall(r'fail\("([^"]+)"\)', _text)], "reader.utf-8", "reader.64 open containers accepted")
if __name__ == "__main__":
    print(len(R))
