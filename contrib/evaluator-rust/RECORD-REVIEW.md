# Review of the event record of the Rust evaluator for edition 3

Subject: `contrib/evaluator-rust` on branch `event-record`, commit
`22c0fe1e6e9c2d5470d59076e0f1bd7acc011c9e`. Nothing of it was changed. This branch adds only this
report and [`record-review/`](record-review/), the scripts behind it. Everything ran on Linux x86-64
with 4 processors, Rust 1.97.0 and Python 3.13.

The reference was built and run, but nobody read `reference/ocaml/src`, a copy of it, or a file that
quotes it. An empty folder covered it during the whole review, and a search of all commands of the
session and its agents found none that shows a line of it.

**Your rule** for this review: an unfinished record never leaves anything on the output, and never
ends with exit code 0 or 2.

**Words.** A *record* is the list of JSON lines that a run gives for one of the two *observers*,
`ordinary` and `linked-exact`. The *record form* is the call `loom-e3 KEY OBSERVER program-stdin
BYTES`, which prints it. An *event* is a step that has a price. A *comparison* is one document under
one observer: the whole record and the exit code of this evaluator against those of the reference,
byte by byte. A *planted fault* is a change that makes a copy of the evaluator wrong on purpose, to
see whether a test notices. The *stored records* are the expected answers in the tests of the
edition. An *allocation* is one request of the program for memory.

**Places.** *E3* is `compiler/m2/editions/E3/EDITION.md`, *PI* is
`reference/ocaml/PROGRAM-INPUT.md`, and the number after them is the line. *Contract n* is the entry
n of `contract` in E3's `descriptor.json`. Code lines are lines of `src/`.

**Labels.** What has no label was run or read (SOURCE). INFERENCE is a conclusion, PROPOSED a
suggestion.

## In short

- **No wrong record was found on a 64-bit processor.** 244,084 comparisons with programs of my own
  gave no difference. I read the code against E3-h member by member, and five other agents did the
  same for one area each. Nobody found a deviation.
- **Memory: confirmed.** With 1 GiB of address space (`ulimit -v`) a long loop ends with signal 6.
  No run that ended for lack of memory left a byte on the output, and none ended with 0 or 2. Two
  small patches are ready: with the first such a run ends with exit code 3 and a message, and with
  the second the same loop gives its whole record (finding 1).
- **Your rule is broken by three calls that have nothing to do with memory** (finding 2). With
  standard output closed, or open for reading only, the record is lost and the exit code is 0. A
  full disk keeps the part that had room, with exit code 1.
- **`compare/record.py` notices 95 of my 98 planted faults.** The other three are what your request
  names: heads that fail deeper than its cases do, `get` far to the right, and naturals of thousands
  of digits (finding 3).
- **Without a record nothing changed** against `8ca32ea`, except the usage text and the record form
  itself.
- **`RECORD-QUESTIONS.md`:** the pages answer six of its eight points. For three of them the file
  says so itself. Two other points are missing (finding 6).

**For you to decide** (PROPOSED in brackets):

1. Do you take the first patch or both (both), and with which exit code (3, as in the patch)?
2. May a part stay on the output when a write fails midway (yes: no program can take back what a
   pipe has got)?
3. Which points does `RECORD-QUESTIONS.md` keep (the exit code of 4, the first half of 8, and the
   two that are missing)?

## Findings

*Medium*: a right call ends without an answer in a way that the usage text does not name, or your
rule is broken. *Low*: it takes a wrong call or a machine that `REPORT.md` does not claim, or it
concerns the tests or the questions. *Note*: a text that no longer fits.

| # | Finding | Place | Severity |
|---|---|---|---|
| 1 | Too little memory for the record ends the run by a signal | `record/lines.rs:48`, `main.rs:113-129` | medium |
| 2 | Three calls break your rule without lack of memory | `main.rs:126-128` | medium |
| 3 | `compare/record.py` misses three planted faults | `compare/record.py:454`, `compare/generate.py:67`, `:100`, `:195` | low |
| 4 | On a 32-bit build `get` can give a wrong field | `record/run/primitives.rs:180` | low |
| 5 | Standard input is read without a bound | `main.rs:114-119` | low |
| 6 | Questions that a page answers, sentences that do not hold, and two points that are missing | `RECORD-QUESTIONS.md` | low |
| 7 | The report describes the evaluator before the record | `REPORT.md` | note |
| 8 | Comments that do not hold | see there | note |

### 1. Too little memory for the record ends the run by a signal (medium)

The record is kept in one list of bytes, which doubles when it is full (`record/lines.rs:48`). After
512 MiB the next step asks for 1 GiB at once. If the system refuses, Rust ends the program: "memory
allocation of 1073741824 bytes failed", signal 6.

| Case | Now | With both patches |
|---|---|---|
| 1 GiB of address space, `endless 500000` and `doubling 20`: records of 977,001,678 bytes in many lines and of 555,929,039 bytes nearly in one | signal 6, 0 bytes | exit 0, the whole record |
| 1 GiB of address space, `endless 1000000`, `frames 700`, `doubling 22`: records above 1 GiB | signal 6, 0 bytes | exit 3, 0 bytes, a message |
| 3 to 87 MiB of address space, 248 runs of eight long or deep starts | 153 whole with exit 0, 87 signal 6 with 0 bytes, 8 did not start | 182 whole with exit 0, 58 exit 3 with 0 bytes, 8 did not start |
| Allocations refused in turn, alone or with all later ones: every one for three short documents, and 4,000 of 166,000 to 210,000 for three long ones | 30,938 runs: 30,904 signal 6 and 10 exit 1, all with 0 bytes; the other 24 end as with enough memory | 30,944 runs: 30,794 exit 3 and 126 signal 6, all with 0 bytes; the other 24 as before. The 126 are refused while the program starts, reads its arguments and opens its output |
| 1 GiB in a control group (cgroup) of Linux, `endless 550000`: a record just above 1 GiB | signal 9, 0 bytes, no message | the same, since no program can catch this signal. `endless 500000` has its whole record there already now |

So your rule holds here: no part of a record was printed, and no run that lost its record ended with
0 or 2.

**Repeat,** in `record-review/`: `limited.py endless 500000 --memory 1024 --only new`, `sweep.py`,
`allocations.py`. With a patch, give the last two the path of the program, and the first `--program
PATH`.

**PROPOSED:** two patches for `22c0fe1`, not applied.

1. [`memory-1.patch`](record-review/memory-1.patch), 27 lines added and 6 removed. In the record
   form a refused allocation ends the program with exit code 3 and "no record: there is not enough
   memory for it". This is done in the program's allocator (`memory.rs`), so it holds for every
   allocation from the moment when standard output is open. `try_reserve` on the list alone would
   not be enough, because the document, the values and the tree from which a line is written need
   memory too. Standard output has to be opened first, because the exit uses its buffer. My first
   version did not do that and hung when just that allocation was refused.
2. [`memory-2.patch`](record-review/memory-2.patch), on top of the first, 60 lines added and 23
   removed. The record is kept in parts of 1 MiB, which may end inside a line, and a full part never
   moves. So a record needs little more than its own size, not up to twice as much, also when it is
   nearly all one line.

Tried after each of the two: the 21 unit tests pass, the edition's runner says PASS and PASS,
renamed, the 15,556 comparisons of `hunt.py program` are all equal, and `allocations.py` finds no
run that breaks your rule or hangs. The second patch does not move the limit of a record: 22,988
runs with limits and parts of many sizes end as without it. The run without a record is as before,
except for the usage text. A record takes 3 to 4 % more instructions, all of them from the first
patch. With both patches a build for 32 bits differs only as finding 4 says, and a build for
Windows, run with Wine, gives all 15,556 comparisons right.

The number 3 already stands for the evaluator's own limits. The reference has 4 for storage that
runs out and 3 for a failed delivery (PI 232).

| Another way | Good | Bad |
|---|---|---|
| A smaller `LONGEST` (`record/lines.rs:9`), for example 256 MiB | one number, and with 1 GiB the five starts above end with 3 and the message that exists already | longer records are no longer printed, and with still less memory signal 6 stays |
| A limit that the caller sets, as `--memory-limit` is without a record | helps in a control group, if the caller knows its size | the record form has no place for it, except a variable of the environment |
| Run twice: count first, then print each line at once | 59 MiB instead of 991, so it helps in a control group too | twice the time, and it prints during the whole second run, so a stop leaves a part more easily |

### 2. Three calls break your rule without lack of memory (medium)

| Call | This evaluator | Reference |
|---|---|---|
| standard output closed, `>&-` | exit 0, no message, no record | exit 3 |
| standard output open for reading only, `1</dev/null` | exit 0, no message, no record | exit 3 |
| a write that fails midway: a full disk, a pipe that closes | exit 1, a message, and the part that was sent | the part that was sent, with exit 3 for the disk and signal 13 for the pipe |

In the first, the start-up code of Rust opens `/dev/null` in place of the closed output. In the
second, Rust's `Stdout` hides this one error. The run without a record does the same
(`main.rs:263-268`), also at `8ca32ea`.

**Repeat,** at the root of the repository: `loom-e3 E3/MixA ordinary program-stdin 715 <
compiler/m2/editions/E3/mixed/MixA.json >&-; echo $?`, and the same with `1</dev/null` and with
`>/dev/full`.

**PROPOSED:** for the second, write through
`File::from(io::stdout().as_fd().try_clone_to_owned()?)`, which does report the error. Tried: exit 1
and "Bad file descriptor". It needs one version for Unix and one for Windows, and with
`memory-1.patch` it has to stand before `end_when_exhausted()`. For the first I know no clean way,
so say in the usage text that standard output has to be open. The third can't be helped, since what
is sent can't be taken back, and the same holds for a signal from outside while it prints. E3 152
and PI 232 allow such a part, so your rule needs this exception.

### 3. `compare/record.py` misses three planted faults (low)

I planted 98 faults in copies of the evaluator, chosen before I opened `compare/record.py`. It
notices 95 of them: its 32,132 cases 93, and its check of a record above 1 GiB two more. These are
the other three. Your request names all three gaps, so they are confirmed here rather than
discovered.

| Fault | Place | How far the cases of `record.py` go | PROPOSED cases |
|---|---|---|---|
| a head that fails deeper than payload depth 6 is said to fail at 6 | `record/run/rules.rs:123` | failures at depth 5 at most: "different-tag" at 5, "non-empty-payload" at 3, "non-case" at 2 | heads of 8 and of 28 levels, for each of the three reasons |
| `get` says "outside" from index 64 on (counted from zero) | `record/run/primitives.rs:180` | no field read above index 4 | the last index and the next one, in tuples of 10, 64, 65 and 300 fields |
| the binary digits of a natural stop at 4,096 | `nat.rs:56-58` | no number of more than 151 decimal digits | add and sub of naturals of 1,300 and 5,000 decimal digits |

The code is right in all three places. But if a later change breaks them, no test shows it. The new
cases belong into `special()` (`compare/record.py:454`). The random programs stay narrow because
`compare/generate.py` draws at most 500 binary digits (line 67), tuples of at most 5 fields (lines
100 and 199) and mostly an index of 0 to 3 (line 195).

Three more faults hang on few cases: `payload_depth` of a row that stops at 6 (2 cases notice it),
the number of a formed value that stops at 1,000 (4), and an index that loses its upper half (8).

**My own documents** are not better by nature: on the first try they missed 10 of the first 79
faults, and I added cases for those. Now `hunt.py` notices all 98.

**A second search, by rule.** `changes.py` changes each comparison, sign, number and statement in
the code of the record, one at a time: 449 changes, of which 423 compile. `record.py` and `hunt.py`
notice the same 416. Of the other seven, five are no gap: four of them change nothing that is ever
read or shown, and the fifth swaps the observers, which only the fast way of running them can't
show. The last two concern the limit of 1 GiB (`record/lines.rs:9` and `:45`): with 512 MiB in its
place, or with a record of exactly 1 GiB refused, neither script notices anything.

INFERENCE: for the content of a record the script is a strong test, and what it lacks is depth,
width and length. It does not try little memory, a closed output or a long input (findings 1, 2 and
5).

**Repeat,** in `record-review/`: `faults.py build`, `theirs.py cases` (it says how far the cases
go), `theirs.py`, `hunt.py check`, `hunt.py`, `changes.py build`, `changes.py judge`, `changes.py
count row-depth formed-1000 index-32`.

### 4. On a 32-bit build `get` can give a wrong field (low)

`record/run/primitives.rs:180` has `fields.get(i as usize)`, which drops the upper half of a 64-bit
index. The run without a record is careful at the same place: `machine.rs:345` has
`usize::try_from(i).ok()?`. Built for `i686-unknown-linux-musl`, `get` of index 2^32 of ⟨7,1⟩ gives
7 with exit code 0. The right answer is `option.0(⟨⟩)`. On 64 bits nothing is wrong, and `REPORT.md`
claims only x86-64 (line 260). It is the only conversion in the code of the record that can lose a
part of a number.

**Repeat:** `cargo build --release --target i686-unknown-linux-musl`, then `wide_index.py PROGRAM`,
and `directed.py far_fields` with `LOOM_RUST` set to that program. **PROPOSED:** the words of
`machine.rs:345`, so `.and_then(|i| fields.get(usize::try_from(i).ok()?))`. In a copy with them, all
350 comparisons of `far_fields` are equal on 32 bits. Without them 58 are not.

Also on 32 bits, but older than the record: `4096 << 20` is 0 there (`main.rs:134`), so a run
without a record ends at once with the memory limit, unless `--memory-limit` gives less than 4096.
Line 148 cuts a larger number: 5000 means 904 MiB.

### 5. Standard input is read without a bound (low)

`main.rs:114-119` reads to the end and only then compares the length with BYTES. With 1 GiB on the
input and BYTES 100 it takes 1,026 MiB. With less memory, or with an input that never ends, it gives
exit code 1 and "out of memory", but the usage text promises 2 for a wrong number of bytes
(`main.rs:45-46`). The reference stops after the stated bytes and gives 2. The run without a record
reads in the same way (`main.rs:164`), also at `8ca32ea`.

**Repeat:** `head -c 1G /dev/zero | (ulimit -v 1048576; loom-e3 x/x ordinary program-stdin 100);
echo $?`

**PROPOSED:** read BYTES as a number, refuse it with 2 if it is not written as that number is
(`0100`, `+100`), and take at most BYTES + 1 bytes from the input (tried). It belongs together with
`memory-1.patch`, which turns the 1 into a 3 with a message about the record.

### 6. `RECORD-QUESTIONS.md` (low)

Six agents checked every sentence against all pages, the stored records and both evaluators. New are
the answers to 1, 6 and 7, and a half of 4.

| Point, line | Is it true? | Does a page answer it? | PROPOSED |
|---|---|---|---|
| Introduction, 3 | "These are the places where the pages left me a choice": only 4 and 8 are. "The whole record of every start": not above 1 GiB, as question 4 says | | Say which points are open |
| 1 `admitted_input`, 16 | Yes, but "that sentence does not help here" is too strict. Before entry each content has exactly one name, because the pool has "unique content" (E3 17) | **Yes:** E3 65 "Use pool labels", contract 44 "translate its label to that name in every view", PI 116 | Drop it, or call it a wish for clearer words |
| 2 `canonical_zero`, 28 | Yes | **Yes,** as the file says. Clearer than E3 65: contract 44 "including unrooted ones" | The same. In the proposed sentence "only if" is missing: E3 130 has "only for" |
| 3 `meaning_manifest`, 38 | Yes | **Yes,** as the file says. PI 126 goes on "with an empty `head_coverage` when no definition has rules" | The same |
| 4 incomplete run, 54 | Partly, see below | **Half:** what may stand on the output, yes. The exit code of another evaluator, no | Ask only for the exit code |
| 5 rooted constants, 73 | Yes. It is 14 records in events that pay, and 15 with the analyses | **Yes,** as the file says. Also `names.seed` in the descriptor, "offered, literal and reserved compound closure" | The same. Ask about PI 143 instead, see below |
| 6 accesses of a cut, 89 | "No page says it for a cut" is false | **Yes:** PI 230 "On a controlled cut or interruption … project the axis or cause once without traversing a value" | Drop it |
| 7 position of a branch, 99 | "In the other 19 places … it counts from one" is false, it is 18. `report.position` of a fault in a branch counts from zero | **Yes:** contract 58 "Number written branches and rules from zero in maps, resolved binders, diagnostics and records" | Drop it |
| 8 words of a refusal, 112 | Yes, but what one run of this evaluator shows is not SOURCE as the file defines it | No | Keep only the first half. These refusals are the only ones that the runner can count, so without them the count is always 0 |
| The guide, 123 | Yes, all three remarks | | In the proposed sentence say which runs: those that end with a result, a cut, a failure or a stop (E3 132) |

**Question 4** has one mistake. "It does not say … whether lines of the record may stand on standard
output by then": E3 152 does, "Only proven output failure permits a strict prefix, always
incomplete", and so does contract 72, "Keep actual bytes". Three more lines belong there:

- PI 68: "Consume a program purchase only after exit 0 and its complete projection or pre-entry
  report." So any other exit is no answer, whichever it is.
- PI 232 allows the reference to end with 2 when storage runs out, and it does: with 263.9 MiB of
  address space an addition ends with 2 and "Out_of_memory". So the sentence has to say "an
  evaluator other than the reference".
- `FREEZE.md`, line 32: the edition claims no limit "on the size of a record or an answer". So the
  limit of 1 GiB is this evaluator's own.

**Every proposed sentence needs the owner.** E3, the descriptor and the README of the tests are
frozen: "Any other change, also a note, needs the owner's yes and a new record of the freeze"
(`FREEZE.md`, line 25). `PROGRAM-INPUT.md` goes on, but for edition 3 its old bytes count (line 26).
The file should say so.

**Two points are missing in the file.**

1. A definition with rules but without parameters has a head without patterns. Is its
   `head_coverage` "all-variable-head" or "coverage-unestablished"? E3 148 has "if any head consists
   solely of variables", and PI 147 the like, which can be read either way. PI 70 answers it: an
   unconditional head "has one variable pattern for each parameter", so with no parameter it has
   none. Both evaluators give "all-variable-head", but no document of the tests has the case. The
   start is `record-review/choices/C2.json`. PROPOSED for E3 148: "A head without patterns counts as
   one."
2. PI 143 can be read against E3 65, and E3 9 asks to report that. PI 143 has "a root that holds a
   constant's content is that constant, and otherwise the constant has its reserved reference", and
   by PI 14 only the input, a literal or an entry of `builtin_pool` is a root. So an empty tuple
   that is only a field of the input would be `["builtin","empty-tuple"]`. E3 65 has "the rooted
   compound closure", PI 116 "Reuse the rooted empty tuple and option.0 of it wherever present", and
   the stored records and both evaluators give it its label in the pool. PROPOSED for PI 143: "an
   entry that a root reaches and that has a constant's content is that constant".

[`CHOICES.md`](record-review/CHOICES.md) has five more places where one line of E3 alone leaves a
choice (C3 to C7). The evaluator has all of them right.

**Repeat,** in `record-review/`: `stored.py` counts in the stored records, `choices.py` runs the
starts of `choices/`, and `limited.py sums 1 --memory 263.9 --only reference` shows the 2 of the
reference.

### 7. `REPORT.md` describes the evaluator before the record (note)

Lines 5-7 name the commit of the results, `e3556c19a1cc`, but nothing says that the record came
later. Line 47 has "about 3,900 lines of Rust"; there are 6,309 now, 2,267 of them for the record.
Lines 69-79 do not name the second form of the command, and lines 113-121 do not name `record.py`.
Lines 169-170, 267-269 and 341-342 say that this evaluator writes no event record. The memory limit
of lines 355-359 does not hold for the record. PROPOSED: correct these places, or add one sentence
to lines 5-7.

### 8. Comments that do not hold (note)

| Place | It says | Right is |
|---|---|---|
| `record.rs:3` | a start that is not entered has a single line | only a start with exactly one ground has it; a refused one has no record |
| `record/ledger.rs:161` | the context is the same in every line | the last line has none |
| `record/ledger.rs:172` | how often each event was reached | it counts priced sites, analyses and the entry |
| `record/ledger.rs:351` | the size pass has settled the route before the full hold | E3 297 is the reason: a sum refused for its construction has had its size pass too, but has no route |
| `record/values.rs:18` | the none that a wrong kind gives | a `get` outside the tuple and an analysis without a case of its choice give it too |
| `memory.rs:3-4` | the evaluator checks the memory at every event and stops by itself | only the run without a record does |
| `main.rs:112` | all of it or nothing | a failed write can leave a part (finding 2) |

## The seven points of the request

**1. The code against E3-h.** I read `record.rs` and all of `record/` against the page and wrote my
reading down before I opened `RECORD-QUESTIONS.md` and `compare/`. Five other agents did the same
for one area each, with programs of their own: about 350,000 more comparisons without a difference.
I also wrote a model of the record in Python from the written rules alone (E3, the descriptor, PI
and `docs/spec/evaluator`). Evaluator, reference and model give the same bytes in 5,016 comparisons
(`three.py record 71000 40`, `three.py spread 9300000 40`, `three.py directed 7 40`).

**2. Random programs,** with both observers and both profiles. No difference.

| Script | Programs | Seeds | Comparisons |
|---|---|---|---|
| `campaign.py record` | my generator for the record, each program ended early, in the middle and late, by work, by construction or by a stop | 1000-1149, 10000-10199, 20000-22399 | 212,642 |
| `campaign.py spread` | the same with my generator of the first review, which also makes refused documents | 9100000-9100059, 9101000-9101059 | 6,582 |
| `campaign.py plain` | the programs of that generator as they come | 9000000-9001499 | 6,000 |
| `names.py` | odd names | 50000-50039, 53000-53001 | 3,494 |
| `grants.py` | grants near 2^64, 2^128 and far above, visits near 2^64 and of 10^40 | 61000-61039, 63000-63001 | 4,968 |

The two campaigns with cuts and stops ended in 125,208 stops, 64,232 refusals for work, 18,304 for
construction, 11,000 results and failures with the full grant, and 480 other endings, such as
reports and refused documents. 4,456 of their programs end at event 100 or later, and 2,241 have ten
or more analyses open at once.

**3. What was missing** (`directed.py`): 10,398 comparisons in 17 groups, no difference. Among them
are heads of 7 to 28 levels, naturals of up to 10,000 decimal digits, `get` up to field 300, calls
that no rule fits while analyses are open, arguments that are the none of an analysis, loops that
are cut at each of their events, and more than a hundred rules, branches, parameters, fields,
definitions and lets.

With 1 MB of stack eleven long or deep shapes (`shapes.py`), such as 3,000 analyses open at once,
gave the same record as the reference, and on Linux with 64 KiB too. I also built the evaluator for
Windows, with the usual 1 MB of stack, and ran it with Wine: the edition's runner finds no
difference in the 434 documents (it can't say PASS there, because a script starts the program), and
the 15,556 comparisons of `hunt.py program` are all equal, as are three long shapes. In an earlier
run one of 14,502 comparisons failed while Wine was starting, and never again.

**4. Memory:** findings 1, 2 and 5.

**5. Without a record,** the output, the messages and the exit codes are the same as at `8ca32ea`:
for 694 files and 1,200 random programs with five sets of options each, for 5,000 damaged documents
with the same five, and for 45 odd command lines, where only the usage text and the new form differ
(`plainrun.py`). It takes 0.94 to 1.03 times as long (`speed.py`). I also read what changed in the
seven files. Four strings of the document are now kept, two equal loops became `Start::reached`,
`pair` moved, and the rest only adds.

The record form itself has 19 calls of 39 that end in another way than the reference's (`calls.py`).
None of them breaks your rule. A wrong KEY is ignored (5), which the README of the tests allows
(line 53). Another observer, another third argument, or three or five arguments give the usage text
and 1, not 2 (12). The form `program` with hexadecimal does not exist here (1). And 8,000,001 bytes
are read, since that limit belongs to the tool of the reference (1).

**6. Planted faults:** finding 3. The author's own script, run whole with its 500 programs, passes:
PASS and PASS, renamed, all 32,132 cases right, and each of the 108 faults that it plants itself is
found.

**7. The questions:** finding 6.

## Supposed, not checked

- Native Windows behaves as Wine does.
- The second patch helps on Windows and macOS as it does on Linux.
- Where the evaluator, the reference, my model and the readers agree, the page was understood
  rightly. All could be wrong alike.

## NOT RUN, NOT COMPARED

- Native Windows, macOS and ARM: NOT RUN, neither with the patches nor without.
- Records above 1 GiB: NOT COMPARED, since this evaluator does not print them.
- A machine that is really short of memory: NOT RUN. Only limits of address space, single refused
  allocations and a control group were tried.
- The compiled programs of edition 3: NOT RUN.
- How long a record takes: not judged.

[`record-review/README.md`](record-review/README.md) has the commands. The programs of the other
agents, the Windows build, the runs in a control group and the trial of the second patch with other
limits are not in that folder.
