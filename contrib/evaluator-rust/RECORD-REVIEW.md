# Review of the event record of the Rust evaluator for edition 3

**INCOMPLETE: saved on 2026-12-24 04:21 UTC. Still being measured: the places marked so in finding 2.**

Subject: `contrib/evaluator-rust` on branch `event-record`, commit `22c0fe1e6e9c2d5470d59076e0f1bd7acc011c9e`. No file of
that commit was changed. This branch adds only this report and [`record-review/`](record-review/), the scripts behind it.
Nobody read `reference/ocaml/src`, a copy of it, or a file that quotes it. The reference was built and run.

**Words.** A *record* is the list of JSON lines that a run gives, for one of the two *observers*, `ordinary` and `linked-exact`.
An *event* is a step that has a price. A *bare none* is the none that an analysis gives when its subject is no case of its
choice. A *planted fault* is a change that makes a copy of the evaluator wrong on purpose, to see whether a test notices.
A *comparison* is one document under one observer, the whole record of both evaluators, byte by byte, with the exit code.

**Places.** *E3* is `compiler/m2/editions/E3/EDITION.md`, *PI* is `reference/ocaml/PROGRAM-INPUT.md`, and the number is the line.
*Contract n* is the entry n of `contract` in E3's `descriptor.json`. *README* and `run.py` are those of E3's `tests`. Code lines
are lines of `src/`.

**Labels.** What has no label was run or read (SOURCE). INFERENCE is a conclusion, PROPOSED a suggestion.

## In short

- **No wrong record on a 64-bit processor.** 244,030 comparisons with programs of my own gave no difference. Six readers, I among
  them, compared the code with E3-h member by member and found no deviation.
- **Memory: confirmed.** With 1 GiB a long loop ends with signal 6. In no run did an unfinished record leave a byte on the
  output or end with 0 or 2. A patch is ready: the same loop then gives its whole record, and larger ones end with 3 (finding 1).
- **One case breaks your rule about exit code 0**: if standard output is closed, the record is lost and the exit code is 0 (finding 4).
- **`compare/record.py` notices 95 of my 98 planted faults.** It misses three: heads deeper than six, fields from the tenth on, and
  naturals of more than about 1,150 decimal digits (finding 2).
- **Without a record nothing changed** against `8ca32ea`, except the usage text and the new form with four arguments.
- **`RECORD-QUESTIONS.md`:** only questions 4 and 8 are open, and one that is missing should be added (finding 6).

## Findings

*Medium*: a valid start gets no answer, or the end breaks a rule that you named. *Low*: it needs an unusual call or machine, or it
concerns tests and questions. *Note*: a text that no longer fits.

| # | Finding | Place | Severity |
|---|---|---|---|
| 1 | Too little memory for the record ends the run by a signal | `record/lines.rs:48`, `main.rs:113-129` | medium |
| 2 | `compare/record.py` misses three planted faults | `compare/record.py` | low |
| 3 | On a 32-bit build `get` can give a wrong field | `record/run/primitives.rs:180` | low |
| 4 | Exit code 0 although nobody received the record | `main.rs:126-128` | low |
| 5 | Standard input is read without a bound | `main.rs:114-119` | low |
| 6 | `RECORD-QUESTIONS.md`: six of eight points are answered, some sentences are wrong, one question is missing | `RECORD-QUESTIONS.md` | low |
| 7 | `REPORT.md` describes the evaluator before the record | `REPORT.md` | note |
| 8 | Comments that do not hold | see there | note |

### 1. Too little memory for the record ends the run by a signal (medium)

**What happens.** The record is kept in one list of bytes, which doubles when it is full (`record/lines.rs:48`). Above 512 MiB the
next step asks for 1 GiB at once, and above 0.75 GiB of text for 1.5 GiB.

| Address space | Start | Record | Now | With the patch |
|---|---|---|---|---|
| 1,024 MiB | `endless 500000` | 977,001,678 bytes | signal 6, 0 bytes | exit 0, whole |
| 1,024 MiB | `endless 1000000` | above the limit of 1 GiB | signal 6, 0 bytes | exit 3, 0 bytes, a message |
| 1,024 MiB | `frames 700` | the same | signal 6, 0 bytes | exit 3, 0 bytes, a message |
| 1,024 MiB | `doubling 22` | the same | signal 6, 0 bytes | exit 3, 0 bytes, a message |

The message of signal 6 is "memory allocation of 1073741824 bytes failed". If a control group of Linux limits the memory to 1 GiB, the
system kills the process with signal 9, without a message and with 0 bytes on the output. No program can catch that.

**Your rule holds here.** I ran eight shapes of start with 248 limits from 3 MiB up: 153 runs gave the whole record and exit code 0, 87
ended with signal 6 and 0 bytes, and 8 did not start. None gave a part, and none ended with 2.

**Repeat.** `python3 -B record-review/limited.py endless 500000 --memory 1024 --only new`, and `python3 -B record-review/sweep.py`.

**PROPOSED: [`record-review/memory.patch`](record-review/memory.patch)**, 82 changed lines, made for `22c0fe1`. It does two things:

1. In the record form a failed allocation ends the program with exit code 3 and "no record: there is not enough memory for it".
   The place is the program's own allocator in `memory.rs`, so it holds for every allocation, not only for the list of bytes. That matters:
   a line is first built as a tree of about four times its size, so `try_reserve` on the list alone would not do.
2. The record is kept in blocks of 1 MiB instead of one list. So it needs its own size and no more.

Checked with the patch: the edition's runner says PASS and PASS, renamed; 15,278 documents of mine give the same record, message and exit code as the reference, and the plain
run gives the same as before. A refused document still ends with 2, a full disk with 1.

| Other way | Good | Bad |
|---|---|---|
| Only part 1 of the patch, 24 changed lines | smallest change | `endless 500000` ends with 3 although 1 GiB would do |
| A limit chosen by the user, as `--memory-limit` | also helps under a control group | the form with four arguments has no place for it, and the count is not exact |
| Run twice: first count, then print each line at once | 59 MiB instead of 991 | twice the time, and a run that is killed while it prints leaves a part. Your rule forbids that |

### 2. `compare/record.py` misses three planted faults (low)

I planted 98 faults in copies of the evaluator, chosen before I opened `compare/`. My documents notice all of them. The 32,132 cases of
`record.py` notice 95. The missing ones:

| Fault | Place | Why it is not seen | PROPOSED case |
|---|---|---|---|
| a head that fails deeper than six levels is reported at level six | `record/run/rules.rs:116`, `123` | (being measured) | heads of 7 and 28 levels that fail at the last one, for each of the three reasons |
| `get` from field 64 on says "outside" | `record/run/primitives.rs:180` | (being measured) | `get` of the last field and of the next one, for tuples of 10, 64, 65 and 300 fields |
| the binary digits of a natural are cut at 4,096 | `nat.rs`, `to_binary` | (being measured) | add, sub and compare of naturals of 1,300 and 5,000 decimal digits, equal ones too |

Three more faults are noticed by very few cases: rows that go wrong from depth 1,000 on (2 of 15,552 cases), a wrong depth in one row (2 of
8,836) and a wrong comparison of BYTES (1). If one of these cases is dropped one day, nobody will notice.

**Repeat.** `record-review/faults.py build`, then `record-review/theirs.py` and `record-review/hunt.py`. (being measured)

### 3. On a 32-bit build `get` can give a wrong field (low)

`record/run/primitives.rs:180` has `fields.get(i as usize)`, which drops the upper half of a 64-bit index. The run without a record is
careful at the same place: `machine.rs:345` has `usize::try_from(i).ok()?`. Built for `i686-unknown-linux-musl`, `get` of field 2^32 of ⟨7,1⟩ gives 7
with exit code 0. The right answer is `option.0(⟨⟩)`. On 64 bits nothing is wrong, and `REPORT.md:260` claims only x86-64.
It is the only conversion in the code of the record that can lose a part of a number.

**Repeat.** `record-review/wide_index.py PROGRAM` with a 32-bit build. **PROPOSED:** the words of `machine.rs:345`. With them 350 comparisons of
`get` that had 58 differences have none.

Also on 32 bits, and older than the record: `4096 << 20` is 0 there (`main.rs:134`, `148`), so every plain run ends with the memory limit.

### 4. Exit code 0 although nobody received the record (low)

Your rule is that an unfinished record never ends with 0. Two calls break it:

| Call | This evaluator | Reference |
|---|---|---|
| standard output closed, `>&-` | exit 0, no message | exit 3 |
| standard output open for reading only, `1</dev/null` | exit 0, no message | exit 3 |

In the first, the start-up code of Rust opens `/dev/null` in place of the closed output. In the second, Rust's `Stdout` hides this one
error. The plain run does the same (`main.rs:263-268`), also at `8ca32ea`.

**PROPOSED:** for the second, write through a `File` made from a copy of the descriptor; it does report the error (tried). For the first there
is no clean way after the start, so say in the usage text that standard output has to be open.

Other failed writes end with 1 and a message: a full disk leaves the part that had room, as with the reference (exit 3 there). E3 152 and PI 232
allow such a part, since what is sent can't be taken back. But then "all of it or nothing" (`main.rs:112`) is not true.

### 5. Standard input is read without a bound (low)

`main.rs:114-119` reads to the end and then compares the length with BYTES. With 1 GiB on the input and BYTES 100 it takes 1,026 MiB, and with
too little memory or an endless input it ends with exit code 1, "out of memory". The usage text promises 2 for a wrong number of bytes
(`main.rs:45-46`). The reference stops after 100 bytes, with 4 MiB, and gives 2.

**PROPOSED:** read BYTES as a number and take at most BYTES + 1 bytes from the input. Tried in a copy.

### 6. `RECORD-QUESTIONS.md` (low)

All eight points were checked against every page, the stored records and both evaluators, by five readers, and their verdicts by a sixth.
The counts of stored records are all right.

| Point | True? | Already answered? | What to change |
|---|---|---|---|
| Introduction | "the places where the pages left me a choice" does not hold for 1, 2, 3, 5, 6 and 7. "Writes the whole record of every start" is false above 1 GiB, as question 4 says itself | | say which are open. Say too that E3, the descriptor and the tests are frozen: "Any other change, also a note, needs the owner's yes" (`FREEZE.md:25`) |
| 1 `admitted_input` | yes, but "that sentence does not help here" does not follow: E3 69 keeps "Equal names prove equal contents" | **yes**: E3 65 "Use pool labels", contract 44 "translate its label to that name in every view", PI 116 | drop it, or move it to a list of wishes for clearer words |
| 2 `canonical_zero` | yes | **yes**: E3 65, contract 44 "including unrooted ones", E3 170 | the same. "Exactly if" would be better than "if" |
| 3 `meaning_manifest` | yes | **yes**: PI 126 goes on "with an empty `head_coverage` when no definition has rules", and PI 147 | the same |
| 4 incomplete run | in part, see below | **half**: whether lines may stand there, yes; the exit code of another evaluator, no | keep the exit code only |
| 5 rooted constants | yes. 14 is right for events that pay; with the analyses it is 15 | **yes**: descriptor, `names.seed` "offered, literal and reserved compound closure" and `offer.roots`; contract 34 | the same, and add PI 143, see below |
| 6 accesses of a cut | "No page says it for a cut" is false | **yes**: PI 230 "Only a returned result or the arguments of an uncaught failure permit value traversal" | drop it |
| 7 position of a branch | "in the other 19 places it counts from one" is false: 18 do, and `report.position` of a branch fault counts from zero | **yes**: contract 58 "Number written branches and rules from zero in maps, resolved binders, diagnostics and records" | drop it |
| 8 words of a refusal | yes. SOURCE is not the right label for the result of a run | no | the second proposal can't be done: nothing but these refusals is ever counted, so without them the count is always 0 |
| The guide beside E3 | yes, only that title differs | | "is the last line of a run" is too wide: an incomplete run has none (E3 134) |

**Question 4.** Three things are wrong in it.

- "It does not say … whether lines of the record may stand on standard output by then": E3 152 says "Only proven output failure permits
  a strict prefix, always incomplete", and contract 72 "Keep actual bytes".
- The proposed sentence, "ends with another exit than 0 and 2", is false for the reference. An add of 5 to itself with about 270 MiB of
  address space ends with 2 and "Out_of_memory", and PI 232 allows that.
- "Counts for nothing" goes against E3 152: a wrong line in the part that did arrive still shows an error.

PROPOSED instead, in PI after line 232, since the README of the tests is frozen: "An evaluator other than the reference ends an incomplete run with
another exit than 0 and, where it chooses the exit, than 2. What stands on standard output by then is never taken for a whole record."
Short documents have records that are too long as well: a loop of 508 bytes with W 750000 has a record of 1,394,251,677 bytes.

**One question is missing.** A definition with rules and without parameters has a head without patterns. Is its `head_coverage`
"all-variable-head" or "coverage-unestablished"? E3 148 has "if any head consists solely of variables", which fits either way, and no
document of the tests decides it. Both evaluators say "all-variable-head", and PI 70 supports that. The start is `record-review/choices/C2.json`.

**A place where two pages can be read against each other** (E3 9 asks to report these). PI 143 has "a root that holds a constant's content is that constant, and
otherwise the constant has its reserved reference". Read by the word, an empty tuple that is only a field of the input would be
`["builtin","empty-tuple"]`. E3 65 seeds "the rooted compound closure", and both evaluators and the stored records give it its label in the pool. INFERENCE: PI
143 means the closure too and only says it badly.

Five more choices that the page leaves open are decided by the tests alone (C3 to C7 in [`record-review/CHOICES.md`](record-review/CHOICES.md)). The evaluator
has all of them right.

### 7. `REPORT.md` describes the evaluator before the record (note)

Line 47 has "about 3,900 lines of Rust", and there are 6,309 now, 2,267 of them for the record. Lines 69-79 don't name the second form of the
command. Lines 169-170, 267-269 and 341-342 say that this evaluator writes no event record.
PROPOSED: correct these places, or say at the top that the report is about the commit before the record.

### 8. Comments that do not hold (note)

| Place | What it says | What is right |
|---|---|---|
| `record.rs:3` | a start that is not entered has a single line | only with exactly one ground. A refused start has no record |
| `record/ledger.rs:161` | the context is the same in every line | the last line has none |
| `record/ledger.rs:172` | how often each event was reached | each priced site, each analysis and the entry. A let has no count |
| `record/ledger.rs:351` | a sum has settled its route before the full hold | E3 297 fixes the route at a stop under the hold. A sum that is refused for its construction has had its size pass too, and has no route |
| `memory.rs:3-4` | the evaluator checks the memory at every event and stops by itself | only the plain run does |
| `main.rs:112` | all of it or nothing | a failed write leaves a part, see finding 4 |

## The seven points of the request

**1. The code against E3-h.** I read `record.rs` and all of `record/` against the page, wrote down my reading, and only then opened
`RECORD-QUESTIONS.md` and `compare/`. Five more readers did the same, each for one area, with programs of their own. I also wrote a
model of the record in Python from the page alone (`record-review/recmodel.py`). Evaluator, reference and model gave the same bytes in all 5,010
comparisons of its last version. No deviation.

**2. Random programs.** All with both observers and with both profiles. No difference.

| Programs | Comparisons |
|---|---|
| `campaign.py record`: my generator for the record; each program is also ended at early, middle and late events by the work, the construction or a stop | 219,224 |
| `campaign.py spread`: my generator of the first review, with refused documents | 6,000 |
| `names.py`: odd names | 3,494 |
| `grants.py`: grants, counts and visits near 2^64, 2^128 and far above | 4,968 |

The readers of point 1 compared about 330,000 more with their own programs, also without a difference.

**3. What was missing.** 10,344 comparisons in 17 groups, no difference. Among them: heads of 7 to 28 levels, naturals of up to about 10,000 decimal digits, `get` up to
field 300, more than ten frames, failures inside open subjects, arguments whose none comes from an analysis, refusals at late events.
With a stack of 1 MB every shape gave the record of the reference, and on Linux even with 64 KiB.
I also built it for Windows with the usual 1 MB of stack and ran it under Wine: the edition's 434 documents and 14,502 comparisons.
One differed at the very start of Wine and did not again in seven repeats, so I count it as Wine's.

**4. Memory.** Findings 1, 4 and 5.

**5. Without a record.** The same output, messages and exit codes as at `8ca32ea` for 694 documents and 1,200 random programs with five
sets of options each, and for 25,000 damaged documents. 45 odd command lines: only the usage text and the new form differ. The
speed is 0.94 to 1.03 times that of `8ca32ea`.

**6. Planted faults.** Finding 2.

**7. The questions.** Finding 6.

## What I suppose

- That native Windows behaves as Wine does.
- That the one difference under Wine was Wine's.
- What PI 143 means (finding 6).

## NOT RUN, NOT COMPARED

- Native Windows, macOS and ARM: NOT RUN.
- `compare/record.py` as a whole: (being measured).
- Records above 1 GiB: NOT COMPARED, since this evaluator doesn't print them. Records above about 100 MB: few.
- Memory: only Linux with a limit of address space or a control group. A machine that is really short of memory: NOT RUN.
- The compiled programs of edition 3: NOT RUN.
- The time that a long record takes was not judged.

## Repeating

[`record-review/README.md`](record-review/README.md) has a command for each number above.
