# Edition 4: places that can be read in two ways

A blind reading of the pages of E4, asked for by the owner, at commit `e2c7b8b8788e181c22b5c64bac4867cfd2c03094` of `main` in Gregory-Cross/LoomLang. No test, patch or evaluator was opened before this list was pushed (part 5).

## What came out

- Ten places are open. **Only P1 changes a record of an evaluator that has all 42 rows: two numbers in one pre-entry report.** No place changes a line of a run that has entered, a result, or an exit code of such an evaluator.
- P2 shows only in a build that lacks a row, P3 to P6 only in a compiled program, P7 only in the words of a message, and P8 to P10 only in what a judge says. P2 to P4 decide whether such a build or program writes any line at all.
- Thirteen more places looked open and are settled, mostly by a sentence in another file (part 2). A reader who misses it can write another record.
- Files that I didn't open may settle P1, P3, P4, P8 and P10 (part 5).

## 1. Open places

[n] is line n of `compiler/m2/editions/E4/EDITION.md`, [M n] of MEMBERS.md beside it, [E3 n] of E3's EDITION.md, and [PI n] of PROGRAM-INPUT.md as `git show c1f40aeb40467b6e77f950908966bce31647fa67` prints it. [K n] is entry n of `contract` in E3's descriptor.json (a file of one line).

*Page* has the words of the pages (SOURCE). *A* and *B* are the readings, and *Gives* says what follows from each (INFERENCE). *Wording* is a text that leaves only A, the reading that I would take (PROPOSED). P3, P7 and P10 have one for B too.

### P1 · Which number is `expected` in the report `rule-head-arity`

- Page: [E3 108] gives this report "expected, observed". No sentence says which number is which. The rule that is broken is "exactly one pattern per formal at each head" [K 74].
- A: `expected` is the number of parameters and `observed` that of the patterns, since the head is what is tested.
- B: the other way round. The only lines that explain the two names, [M 1175] and [M 1176] on a rejected rule, give `expected` to the pattern and `observed` to the value that meets it.
- Gives: `starts/head-with-two-patterns.json` has a definition with one parameter and a head with two patterns. One line and exit 0 in both. A: `"expected":1,"observed":2`. B: `"expected":2,"observed":1`.
- Shows in every build.
- Wording, at the end of [205]: "In the report `rule-head-arity`, `expected` is the number of parameters of the definition and `observed` the number of patterns in the head."

### P2 · A build that lacks a row, and a start that would not enter anyway

- Page: [237] "A build that lacks some of the 42 rows doesn't start a program with an operation that needs one of them. It writes no line, its exit is neither 0 nor 2, and such a run is incomplete." But [205] keeps the order "first the document, then the grounds, then the screen of B14" and says nothing of such a build.
- A: the missing row counts only where the start would enter. A report or a refusal that is due comes first, as in every build.
- B: it comes before the grounds and the screen. Only a document error comes first, by [E3 15] "Resolve both profiles' entire documents before checking rows."
- Gives: a build without `mul.natural` gets `starts/missing-row.json`, which has a `mul` and a grant without W. A: the line `pre-entry` with the cause `missing-required-grant`, exit 0. B: no line, and an exit such as 3.
- Shows only in a build that lacks a row.
- Wording, in [237] after these two sentences: "This holds only for a start that would enter: a report or a refusal that is due comes first, as in every build."

### P3 · What a compiled program reads

- Page: [E3 15] gives an image "nonempty UTF-8 JSON followed by LF and EOF", in the paragraph on the start document. But the same line says "The image offer keeps its own framing and fields.", and [E3 130] has "source, exact offer, conversion". [62] calls it "another matter" and sends the reader to E3-a.
- A: an image reads the start document itself, then one LF.
- B: it may read an *offer* instead, another JSON object, made from the start document. E3's descriptor, kept by [38], has a member `offer` with `"format":"M2-offer-1"`, and a start "has no member `format`" [E3 15]. No page that I opened gives an offer whole.
- Gives: the input is `starts/image-input.json`, a start and one LF. A: 3 lines and exit 0. B: an image that reads offers finds none, so there is no line, and no sentence gives the exit.
- Shows only in a compiled program. No page that I opened says how an image is told the observer: [PI 6] is about the reference alone. P4 to P6 and their wordings take A here.
- Wording, at the end of [62]: "An image gets the start document itself, byte for byte, in the framing of E3-a. If it needs an offer (E3-a), the program that makes the offer is judged as part of the image. How an image is told the observer is for its maker to say." If B is meant: "Whether an image reads the document or an offer made from it, and how it is told the observer, is for its maker to say."

### P4 · White space after the document, in the input of a compiled program

- Page: [62] "Spaces, tabs, LF and CR may stand before the document, between its tokens and after it." But [E3 15] has for an image "trailing data is invalid (2)", and allows white space after the document only for "The reference evaluator".
- A: only the last LF, right before the end of the input, belongs to the framing. White space before it belongs to the document.
- B: after the last brace come one LF and the end. A blank or a second LF there is trailing data.
- Gives: `starts/image-framing.json` ends with two LFs, the file's own and that of the framing. A: 3 lines and exit 0. B: no line and exit 2.
- Shows only in a compiled program.
- Wording, at the end of [62], after that of P3: "Only the last LF, right before the end of the input, belongs to the framing. All bytes before it are read like the text that an evaluator gets, white space included."

### P5 · Is an error in the program refused by the image or by the compiler?

- Page: [E3 89] "The image handles this before entry, never at compilation." The paragraph begins with "Validate document first", but the sentences next to this one speak of grounds. [K 38] "No compile stage refuses a program for its profile or for a missing row." names only two reasons.
- A: no compiler refuses a program for what is wrong in the document. The image checks all of it when it runs.
- B: the sentence is about grounds alone. A program with an error in its text can't be compiled, so the compiler refuses it.
- Gives: in `starts/no-such-binder.json` a local names no binder. A: exit 2, no line on standard output, and a line such as `document: no such binder` on standard error. B: no image, so nothing to judge.
- Shows only in a compiled program.
- Wording, in [205] after its first sentence: "An image whose input keeps the framing and the limit of E3-a gives the same reports and refusals as an evaluator, also for an error in the program. No compiler refuses a document for an error, a ground or the screen."

### P6 · The line on standard error when the framing of the input is broken

- Page: [E3 15] "Empty, missing LF within bounds or trailing data is invalid (2)." and [227] "A build that refuses a document by a rule of this page writes such a line, and with exit 2 it writes none for any other reason." Such a line begins with `refused:`, `program:`, `document:` or `reader:`.
- A: a broken framing is a fault of whoever starts the image. No document is refused, so there is no such line.
- B: the framing is a rule of E3-a, which holds for a4-pair. So its breach is refused like any other, with such a line.
- Gives: `starts/image-no-lf.json` is a start without the LF of the framing. Exit 2 and no line on standard output in both. A: the run is incomplete, and with a line `reader: …` it is a difference, by [233] "A refusal where the page allows the document is a difference." B: that line is due, and with it the run is a match.
- Shows only in a compiled program.
- Wording, in [227] after "What stands after the colon is its own.", or after the text of P7 in its place: "If the input of an image is too long for E3-a (exit 3) or else has no LF at its end (exit 2), no document is refused, and no line on standard error begins with one of the four words."

### P7 · Must a message name the byte and the number of grounds?

- Page: [68] "For a breach of *Text* or *White space* INPUT fixes which byte the message names, as in E3-d." and [E3 89] "Several produce an exact-count diagnostic". But [227] says "What stands after the colon is its own."
- A: the message may leave out the byte and the number. If it gives one, that has to be right.
- B: the message has to name the byte that INPUT fixes, and the number of grounds.
- Gives: `starts/byte.json` has the number `01`, and `starts/two-grounds.json` has two grounds. Both starts give exit 2 and no line on standard output. A: `reader: bad number` and `refused: more than one ground` are enough. B: the first must name byte 250, counted from 0, and the second the number 2.
- Shows on standard error only. No judge looks at it [233].
- Wording, in [227] in place of "What stands after the colon is its own.": "What stands after the colon is its own. It may leave out the byte that INPUT fixes and the exact count of E3-d, but it names no other in their place." If B is meant: "The words after the colon are its own. But for a breach of *Text* or *White space* the message names the byte that INPUT fixes, and for several grounds their exact number."

### P8 · Where a judge accepts a `stack guard` stop

- Page: [227] calls it a difference if the stop and the lines after it "are not exactly those of such a stop there". [229] "The bound on open calls is met only at a call." doesn't say at which one. But [K 102] has "Only counted activations can affect permission for a stack stop", by [K 114] "the stack guard fires only at a funded ordinary call at caller depth D", and at a call that is handed over "the depth isn't tested" [49].
- A: the judge looks at the bytes, and whether the call commits in the expected record [229] and is no self tail call (S9). It doesn't count open calls.
- B: it counts them. Below the bound that the build names, and at a call that is handed over, there is no "such a stop".
- Gives: a compiled program with the bound 64 writes this stop at the call of `starts/one-open-call.json`, whose caller has depth 1. A: incomplete. B: a difference.
- Shows only in what a judge says of a compiled program.
- Wording, in [233] after "Otherwise the run is incomplete and never a match, even with a whole projection.": "A judge doesn't ask how many calls were open or what the manifest lists: a `stack guard` stop of the build can stand at any call that commits in the expected record, except a self tail call (E3-g)."

### P9 · May a judge call a difference incomplete?

- Page: [233] "A judge may claim less than this section, never more: it may name kinds of run that it doesn't judge, or call a match incomplete."
- A: only the two things after the colon are allowed. A judge that finds a difference has to say so.
- B: they are examples. "Incomplete" claims less than "difference", so a judge may say that too.
- Gives: a run of `starts/image-input.json` writes its first line with a wrong number in `settled` and breaks off with exit 3. A: a difference. B: incomplete is allowed.
- Shows only in what a judge says.
- Wording, added at the end of this sentence: ", but it never calls a difference incomplete".

### P10 · Does "a stop, ordered or not" include a refusal?

- Page: [233] "a run that ends in a stop, ordered or not, is never agreement for them", said of the two comparers of compiled programs in the repository.
- A: only an interruption is meant, by the schedule or by the build itself. [M 19] keeps the two apart: an event is "*refused* by a check (E4-b), or is *stopped* by the schedule of the start or by one of two limits of the build".
- B: a refusal for work or construction is meant too. [148] says of one "It stops for work", and the projection of a refused run has the member `stop`.
- Gives: a right run of `starts/refused.json` asks for 85 work with 17 left and ends with `"stop":{"axis":"work"}`. A: the two comparers can say match. B: never.
- Shows only in what these two judges say.
- Wording, in place of these words: "a run that is interrupted, by the schedule or by a stop of the build, is never agreement for them (one that ends in a refusal for work or construction can be)". If B is meant: "a run whose projection has `stop`, also a refused one, is never agreement for them".

## 2. Settled, but by a sentence that stands elsewhere

S1 to S8 would change the record or the exit, the others a message or what a judge says.

| | Written | What could be written instead | Settled by |
|---|---|---|---|
| S1 | a built-in choice that the program declares again has no count, so a number too high for it is no second ground: one report, exit 0 (`starts/built-in-declared-again.json`) | it keeps its count: two grounds, exit 2 | [PI 62], which [K 34] cites: a name that the program "declares although it is built in, denotes no single choice: no ground that needs its count is established". So also [E3 118] |
| S2 | the line of a call has the caller's number as `activation` (`starts/one-call.json`, line 3: 1) | the number that the call takes when it commits: 2 | [M 23] "the number of the running activation": the caller runs until the "transfer", which comes after the Commit [K 78]. E3-h had "for a call the caller's" [E3 204]; these words would help here too |
| S3 | two cases of the pool that differ only in the written count are two values, so the run enters (`starts/two-counts.json`) | equal contents, a document error: the count is stored "beside its contents" [12] | [K 32] "Identity is (unique name, count)." So these are cases of two choices, and a rule tells them apart [M 1184] |
| S4 | the bounds on the walks over the pool hold, and a number is a visit too: more than 100,000 visits are a document error (`starts/long-walk.json`) | no such bound, since E4-a names none; or a number is no visit. In both 4 lines and exit 0 | [K 38] counts "walk excess" among the document errors, and [E3 118] gives the bounds. [PI 68], which [K 34] cites, has "at most 100,000 entries. Each visit counts" |
| S5 | an offered name that `admissions` doesn't map is a ground: a report, exit 0 (`starts/not-mapped.json`) | a document error: [64] wants "a list of one handle", and a handle is mapped [7] | [E3 116] "A missing offered mapping gives one handle ground.", kept by [205] |
| S6 | a handle that isn't offered and leads to no label of the pool is a document error (`starts/dangling-handle.json`) | nothing reads such a handle, so 3 lines and exit 0 | [E3 116] "A dangling mapping is malformed.", offered or not, and [64] "`admissions` maps handles to labels." |
| S7 | `position` in an item of `pending_construction` counts from 1 (`starts/one-open-call.json`, lines 2 to 4) | from 0, as [M 1118] does for a branch: the cell [M 304] is empty | [57] "Apart from this table, the names of E4-c and MEMBERS nothing changes for an old operation.", and E3 has "position from one" for all frames [E3 235]. The words "of the child, from 1" [M 270] would help here too |
| S8 | a build that has only a4-pair is incomplete on a start of a3b-pair | it refuses the document with exit 2 | [32] "their starts and records don't change", so no rule of the page refuses this one, and only such a rule gives a refusal [227] |
| S9 | a `stack guard` stop of the build at a self tail call is a difference (`starts/self-call.json`) | incomplete, since the line has the right form | [E3 178] "A self tail call never meets the limit." |
| S10 | several grounds and the screen also need a line that begins with one of the four words of [227] (`starts/two-grounds.json`) | none, since only a document error is a refusal "of the document" [233] | [K 132] says of both "The image gives the same answer.", and the only answer with exit 2 in [233] is a refusal |
| S11 | `[1]` breaks *Text* at byte 0 (`starts/top-value.json`) | no byte is fixed, since INPUT's own reader takes arrays [PI 18] | [61] "A document is one JSON object" with [68]; by [41] E4's rules stand in place of that reader's |
| S12 | for a text that is too long the message names the first byte after which the text can't be completed as JSON within 8,000,000 bytes: 7,999,997, counted from 0, for the long `batch` of `models/toolong.py` | byte 8,000,000, the first one too many, as all three models do; or none, since [PI 10] refuses such a text by its length | [PI 68] "the first byte after which no suffix could make the document valid". By [61] the limit is part of *Text*, and by [68] INPUT fixes the byte for that |
| S13 | a run that ends with exit 2 and `refused: …` after a right line is incomplete | a refusal where the page allows the document, so a difference | [233] "Any other exit 2 gives none either, whatever words stand on standard error." |

These spots made a reader stop too, and each has its sentence: the visit numbers of a site that is reached again inside its own operands [E3 3] · the payment of a bare none from a chosen body [M 215] and [M 255] · `activation` in the payment of a call [M 204] · the pending lists in the line of an event that pays a child [M 46], also at a stop at `commit` [E3 55] · the `position` of branches that aren't written in the order of their numbers [K 58] · a `selection` that names nothing [E3 116] · a variable twice in one head [E3 120] · one faulty site at both places of a `prim` [E3 19] · a label twice in `builtin_pool` [E3 15].

## 3. Where two files differ

[30] says which file holds where two differ, and asks for a report all the same.

- **INPUT.** [27] lets it count for "only which byte a refusal of a wrong text names". But [K 34] cites it for rules, by the lines of an older version [E3 13]: "PI 23–30,53,57–65,90,126–130 apply with the stated deltas." By [E3 9] "A rule that this edition or its contract cites counts as its own." So those that [41] doesn't replace hold, and S1 and S4 need that. Wording for [27] (3 and 53 come from comparing the contents): "which byte a refusal of a wrong text names, and the rules that E3 or its contract cites and E4-a doesn't replace. Their line numbers are those of an older version: add 3 up to PI 70, and 53 from PI 90 on".
- **A `tuple` or `case` stopped before its quote.** [K 92] "A formation instead retains the completed contribution reads even when no quote follows." By [M 46] the event is "never among them", so these reads stand nowhere. MEMBERS holds.
- **Exit 2 after some lines.** [K 38] "Exit 2 voids the prefix." By [233] the bytes written "must agree with the beginning of the expected record" also then. E4-f holds.
- **The place of an analysis in a report.** [K 38] "occurrence locus with definition and site". The table has `occurrence(definition,occurrence)` [E3 104]. It holds by [M 1312].
- **Other profiles.** [32] "A program with one of the seven operations under another profile stays a document error." But `b8-pair` has `divmod` [PI 181], and by [237] "The starts and records of all earlier editions stay as they are." Wording, added at the end of this sentence: ", unless that profile has the operation itself, as `b8-pair` has `divmod`".

## 4. How the list was made

- **Readers.** Fifteen agents read the pages sentence by sentence, each alone. For each place two others, apart from each other, looked for the sentence that settles it, and a third decided where these two disagreed (P1, P9, S2). For P1 it held that B can't be meant, but found no sentence that says so. Two last readers, one in MEMBERS.md row by row, one in all the rest, looked for what is missing here. They found S12 and nothing that stayed open.
- **Models.** Two agents each wrote a model of a4-pair in Python, one from the pages alone, the other from the pages with parts of `recmodel.py` and `model.py` of `../record-review`. They agree byte for byte on all 177,606 comparisons of one start for one observer: random programs, each also stopped and refused at some of its events, small programs around the edges of the new operations, starts with faults, all pairs below 12 for each operation, and the directed starts of `../record-review`. Models that agree can still share a wrong reading. A wrong reading in one model alone does show: of 33 that I planted in a third model, mine, one at a time, the random starts find 32, and the last can't show in a record. The other readings of P1, S1 to S4, S6 and S12 were tried in a model too, so what they give is measured.
- **The first list** (commit `2f28b2eb2d157ffbe720165dfe693c220f56d765`) had two wrong details. The grant of `missing-row.json` lacks W, not C. In its start for white space the LF stood between two tokens, where both readings agree.

`models/README.md` says how to run this again.

## 5. What was not checked

- No evaluator, compiled program or judge was run. What this list says of them follows from the words alone.
- Files that the pages cite and that I didn't open. These may settle a place: REF and BYTE-CASES.md (P1), the page of E2 on the framing (P3, P4), CONFORMANCE.md (P8) and the two comparers of [233] (P10). Others are `docs/spec`, `docs/design`, FREEZE.md, the older PROGRAM-INPUT.md, `a1_compare.py` [E3 13], and the files beside E3's page, such as mixed/MixA.json, its example of a start [E3 15].
- The tests of E4. What they decide comes later as part 6, and the list isn't changed then.
- The proposed wordings were read against the pages by another agent, but nobody has built anything from them.

## 6. What the tests changed

Added after the list was pushed (commit `3d8042fafcfe69520fbd006a200a08f894232d19`). Parts 1 to 5 stand as they were. *The set* is `compiler/m2/editions/E4/tests` at the commit of `main` named at the top. It is no rule of the edition. It shows how its makers read the pages.

**The models.** Both models, and mine, give the expected bytes and exit in all 1,762 runs of a4-pair (881 starts, two observers): 1,425 records and 337 refusals. Nothing in a model was changed for it. The other 14 starts have one of the seven operations under an older profile, which the models don't have. The set wants exit 2 for them, as [32] does. So S8 is only about programs without the seven.

**What the set shows**

- **P1: the set has A.** `report-head-arity` has one parameter and two patterns, and its record says `"expected":1,"observed":2`. The pages still don't say it, so the wording is still needed.
- **S2, S5, S6 and S7** are confirmed by 56, 2, 1 and 80 starts, which would get another answer with the other reading. `run.py`, the runner of the set, judges S10 and S13 as part 2 does.
- **Part 3** is confirmed for a `tuple` or `case` stopped before its quote (3 starts), for the place of an analysis (5 starts) and, by `run.py`, for exit 2 after some lines.

**Where it leans to A, but the place stays open**

- **P3 and P4.** The README gives "an evaluator in any language or a compiled program" the same start document with one LF, and `reads-white-space` has blanks after the last brace. But `run.py` speaks of "a compiled program behind a launcher", and a launcher may change the text. So the set doesn't show what the image itself reads.
- **P7.** The README says of the line on standard error "What follows is yours", and `run.py` looks only for the four words.
- **P8.** `run.py` accepts a `stack guard` stop at a call and doesn't count the open ones.

**Where `run.py` differs from the pages**

- It says "incomplete" to two kinds of run that are a difference by the pages: a `stack guard` stop at a self tail call (S9), and a stop of the build at an event that the start stops at `hold`, since the ordered stop comes first [229]. The set has starts for both, such as `64-open-and-a-call-in-last-place` and `64-open-and-a-hold-at-one-more`. The run fails under both words, but only B of P9 allows this one. In the example of P9 `run.py` says "different", as A does. So either `own_stop` in `run.py` has to leave out both kinds, or B holds (PROPOSED).

**What the set doesn't show**

- P2, P5, P6, P10, S1, S3, S4, S11 and S12. The starts that part 2 names for S1, S3 and S4 could be added to it (PROPOSED).
- Six rules, since no start has a case that would show a program that breaks them: the name of a pool value that is used only inside another one, such as an empty tuple beside a comparison [191]; a bare none from a chosen body [M 215]; `argument_origin` where a variable stands for a value inside a bare none [M 155]; an unmatched call inside an open analysis, which gives no `analysis-subject-cut` line [M 13]; branches that aren't written in the order of their numbers [K 58]; one faulty site at both places of a `prim` [E3 19].

Of the 33 wrong readings of part 4 the set sees 26. The other seven are S3, the first four of these rules, and two that change only a message.

I didn't open the tests of E3, which the README recommends as well, nor `compiler/m2/development/a4_texts.py`, which tries wrong texts. They may show some of this.
