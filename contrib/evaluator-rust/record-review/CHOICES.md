# Choices made in recmodel.py

[n] is line n of EDITION.md of E3, "contract n" an entry of its descriptor.json, "PI n" a line of PROGRAM-INPUT.md. A *bare none* is the none that an analysis gives when its subject is no case of its choice.

This list was written with the model, before anything else was opened. What was found out afterwards stands behind *Later*.

Part 1 lists the open choices. Each except C8 has a start in `choices/` whose record comes out differently under the other reading. I planted the other reading in a copy of the model and ran both, so the line and the member named under "Shows" are measured. "Tests" counts the documents of `tests/documents` whose record also differs. Their recorded outputs, which I have not opened, can decide the choice at once.

**C2 is the only choice with a start that no test document decides.** For C2 the reference has to be asked.

*Later:* the reference was asked for all seven starts (`choices.py`). It takes the reading "Taken" each time, and so does the Rust evaluator. A second look at the pages found a sentence that settles C1 (PI 116, "Reuse the rooted empty tuple and option.0 of it wherever present"), C2 (PI 70), C3 (E3 261 itself), C4 (BYTE-CASES.md), C6 (E3 235 with E3 182) and C7 (PI 128). So only C5 is left to the recorded outputs.

## 1. Open: the page is silent or can be read in two ways

### C1 · Which pool entries give a constant its label

- Page: [65] "Reuse equal rooted constants first. Name other installed constants ["builtin","empty-tuple"] and ["builtin","none"]." The page does not say there what "rooted" covers.
- Taken: every entry that the offered input, a written literal or `builtin_pool` reaches, at any depth. A literal in a definition that is never called counts. Support: descriptor `names.seed`, "offered, literal and reserved compound closure", then "reuse rooted empty then none else install constants".
- Other reading: only an entry that is a root itself. PI 143: "a root that holds a constant's content is that constant".
- Shows: `choices/C1.json`, line 4, `slots` and `payload_source` of the Compare: `"e"` or `["builtin","empty-tuple"]`. Also the accesses of the projection.
- Tests: 5, such as `a-literal-in-an-uncalled-definition-roots-the-constants`.

### C2 · A head without patterns

- Page: [148] `head_coverage` maps to "all-variable-head" "if any head consists solely of variables, else "coverage-unestablished"". By [19] a definition other than the entry may have no parameters, so a rule may have `patterns` `[]`.
- Taken: the empty head counts as one of variables only. So the coverage is "all-variable-head" and `possible_effects` is `[]`. Support: PI 70, "An unconditional head has one variable pattern for each parameter", which holds for no parameters.
- Other reading: a head without a variable does not consist of variables. Then the values are "coverage-unestablished" and `["unmatched-call"]`.
- Shows: `choices/C2.json`, `start_context.meaning_manifest` of every private line. Nothing else can differ, because such a definition can't be called [19].
- Tests: none.

### C3 · The digits of a Sub whose size the headers already give

- Page: [261] "for each index from 0 up the left digit, then the right, where they exist". But by [59] S is {1} if a<b, so there the size is known without a digit.
- Taken: [261] as written. Every Add and Sub on two naturals lists all digits of both operands.
- Other reading: only the digits that the size needs, so none if a<b.
- Shows: `choices/C3.json`, line 4, `digit_reads` of the SizePass.
- Tests: 1, `wide-numbers-through-branches-and-calls-3`.

### C4 · `outstanding_at_stop` before the quote

- Page: [142] lists the member for all three stops. [144] "outstanding_at_stop is the reservation before any release." No sentence gives its value when nothing was reserved. *Later:* BYTE-CASES.md does, lines 56 to 65: `[0, 0]` for its four stops before the quote.
- Taken: `[0,0]`.
- Other reading: `null`, like `requested` and `deficits` on the same line [209].
- Shows: `choices/C4.json`, line 2, `terminal.stop`.
- Tests: 12, such as `a-stop-before-quote-precedes-refusal-and-closes-subjects`.

### C5 · `construction_affordable` when work fails

- Page: [136] "include `construction_affordable` in `PairCheck` even when work fails (E2 omits it then)". The value is not given.
- Taken: c ≤ C by itself, so it can be true beside a false `work_affordable`.
- Other reading: false, because work is tested first and has failed.
- Shows: `choices/C5.json`, line 3, the PairCheck.
- Tests: 2, such as `cut-of-work-in-a-case`.

### C6 · A tuple or case that is itself stopped before its quote

- Page, two sentences that pull apart: contract 92, "A formation instead retains the completed contribution reads even when no quote follows", and [235], "It is closed when the last child has returned, so an event never lists itself."
- Taken: [235], because [182] says that E3-h holds against the contract. The frame is closed and there is no Quote, so the reads of its own children stand nowhere in the record. Those of the formations still open around it do. In the same way the ready arguments of a call stopped before its quote stand nowhere.
- Other reading: its own frame stays in `pending_construction`, with its `contribution_reads`.
- Shows: `choices/C6.json`, line 4, `pending_construction`.
- Tests: 2, such as `stop-before-quote-at-case`.

### C7 · Which rule variables have `argument_origin`

- Page: [164] "A variable that is bound inside an argument that is a bare none has argument_origin beside argument_paid_event." [313] "and for a bare none also argument_origin".
- *Later:* PI 128 settles both: "a variable bound from it has `argument_origin` beside `argument_paid_event`".
- Taken: every variable of such an argument, at any depth. That is x in the pattern `x`, bound to the bare none itself, and x in `option.0(x)`, bound to its payload.
- Other readings: (a) only a variable strictly inside, so not in the pattern `x`; (b) only a variable whose own value is the bare none, so not in `option.0(x)`.
- Shows: `choices/C7.json`, lines 6 and 7 for (a), lines 12 and 13 for (b): the row of `substitution`, and `source` of the local that reads it.
- Tests: 2 for (a), such as `four-heads-fail-and-a-self-call-starts-at-the-first-again`; 1 for (b), `a-variable-inside-an-argument-that-is-a-bare-none`.

### C8 · When a record is too large

- Page: [134] "A tool that can't write the answer ends the run as incomplete." No size is given.
- Taken: `record` raises TooLong above `limit` lines, and also above 1,000,000 accesses in the projection or 2,000,000,000 bytes in all lines. The last two are mine.
- Other reading: none. Another tool simply has other bounds.

## 2. Settled, but by a sentence that stands elsewhere

I take these as decided. They are listed because a reader of one line alone could write something else.

| | Written | What could be written instead | Settled by |
|---|---|---|---|
| S1 | `position` of a chosen branch counts written places from zero | from one, like every other `position` of E3-h ([164] gives no base), or the number of the case | [120] "Count declaration_position, branch position, rule and payload_depth from zero"; contract 58 "Do not use a branch's ordinal as its position." |
| S2 | a stop after the last Commit inside a subject still gives an `analysis-subject-cut` line | none, because the subject has its value | contract 92 "An enter without its select is open."; [142] "Interrupt before normal drops or transfer." |
| S3 | `canonical_zero` also for a catalogue zero that no root reaches | only for a rooted zero | contract 44 "seed every catalogue natural, including unrooted ones" |
| S4 | the result of a call names the call's own Commit and has no origin, also if the body ends in a bare none | the origin of the bare none | [75], which replaces a sentence of contract 68 |
| S5 | the Quote of Add and Sub keeps `[w,null]` even where the event's `requested` has the width | the same pair in both places | [144] |
| S6 | an unpaid Compare on two naturals keeps `position_check`, and at a stop under the hold its `route` is "unreached" | without `position_check`; with the route, as for Add and Sub | [297] |
| S7 | a get stopped under the hold has no PositionCheck | with one, since [57] makes the test "under hold" | [253] "A stop under the hold ends with FullHold, HostStop and Release." |
| S8 | without an open frame, a stop before the quote writes `pending_primitives` as `[]` and leaves `pending_construction` out | both or neither | [224], [225] |
| S9 | `meaning_manifest` names every definition by rules, also one never called, and in a3b-pair it is there with an empty `head_coverage` if there is none | only those that a run can reach; no manifest | [130], [148] "unguarded meaning_manifest with head_coverage mapping ruled definitions" |
| S10 | a payload that should be the empty tuple fails one deeper than its constructor | at the constructor's depth | [120], [315] |
| S11 | a refused call by rules has a rule-selection line ("unreached"), an interrupted one has none | both or neither | [142], contract 94 |
| S12 | a literal of zero has its written label in `literal` and `["canonical","natural-zero"]` in `reference` | one name in both | [242], [65] |
| S13 | the payment of a bare none whose subject is a bare none is found by going down to the first subject that was paid | the origin alone | [193] |

## 3. Remarks

- The escaping rule of [124] can never apply. PI 18 admits no escape sequence and no byte below 0x20 in a string, so no string of an accepted document holds a quotation mark or a backslash.
- A pattern can't be nested deeper than 28 constructors. Each opens two containers, and PI 18 allows 64 in all.
- By contract 52 no operand of a primitive can have an origin. So `origin` in a completed operand occurs only at tuples and cases.
- [124] refers to BYTE-CASES.md and byte-cases.json. I did not open them then, because they may hold expected bytes. A rule that stands only there is missing here. *Later:* see C4.
- Everything before entry (reader, document check, grounds, screen) is imported from `model.py`. The one pre-entry line therefore depends on that file's reading of [93] to [122]. I checked its members against the table a second time, but its choices are not listed here.
