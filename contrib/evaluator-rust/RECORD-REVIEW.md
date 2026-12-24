# Review of the event record of the Rust evaluator for edition 3

**INCOMPLETE: a second part, saved on 2026-12-24 03:19 UTC while the review goes on.**

Subject: branch `event-record`, commit `22c0fe1e6e9c2d5470d59076e0f1bd7acc011c9e`. Nothing of it was changed.
The rules are [`EDITION.md`](../../compiler/m2/editions/E3/EDITION.md), above all E3-h. The OCaml reference was built and
run; nobody read its source.

A **record** is the list of JSON lines that a run gives. An **event** is a step that has a price. To **refuse** an event is to
stop the run there because too little work or construction is left.

## So far

On a 64-bit processor no record was found that differs from the reference or from E3-h.

| Point of the request | State |
|---|---|
| 1. `src/record.rs` and `src/record/` against E3-h | read in full by the reviewer and, area by area, by five more readers; three of them have finished. No deviation from the page |
| 2. Random programs, two generators of the reviewer | about 240,000 comparisons of whole records, both observers, all equal. In 7,300 of them a model that was written from the page alone gave the same bytes too |
| 3. Deeper and longer cases | heads of 7 to 28 levels, naturals of up to 10,000 decimal digits, `get` up to field 300, a stack of 1 MB and down to 64 KiB: all equal. On a 32-bit build: finding 2 |
| 4. Memory | confirmed, see finding 1 |
| 5. The run without a record against `8ca32ea` | 6,894 documents with five sets of options: the same output, messages and exit codes, and the same speed. Only the usage text differs |
| 6. Planted faults | 79 faults are built, and the reviewer's own scripts notice all of them. `compare/record.py` has not been tried yet |
| 7. `RECORD-QUESTIONS.md` | not opened yet, on purpose: first the reading of point 1 has to be finished |

## Findings so far

**1. Too little memory ends the run by a signal, without a message of its own (medium).**
`src/record/lines.rs:45-49` lets one list of bytes grow by doubling up to 1 GiB. With 1 GiB of address space (`ulimit -v 1048576`)
a loop whose record has more than 512 MiB ends with signal 6 and "memory allocation of 1073741824 bytes failed". Under a real
limit of 1 GiB (a control group) the system ends it with signal 9 and there is no message at all. In both cases standard output
stays empty and the exit code is neither 0 nor 2.
*Proposed, and tried in copies outside the repository:* (a) `try_reserve` before the list grows, and exit code 3 when it fails: one
line, and the same loop then ends with exit code 3; or better (b) tell the run twice, first into a counter and then to
standard output. That needs no list at all: a record of 977,001,678 bytes took 59 MiB instead of 991 MiB, and 18 s instead of 10 s.
Both copies gave the same records as the original in 5,266 comparisons.

**2. On a 32-bit build `get` takes a wrong field when the index is 2^32 or more (medium there, no effect on 64 bits).**
`src/record/run/primitives.rs:180` writes `fields.get(i as usize)`, which drops the upper half of the index. The run without a
record is careful at the same place: `src/machine.rs:345` has `usize::try_from(i).ok()?`. Seen on a build for
`i686-unknown-linux-musl`: field 2^32 of the tuple `(1,2)` gives `1` with exit code 0, and the right answer is `option.0(⟨⟩)`.
*Proposed, and tried in a copy:* the same `usize::try_from(i).ok()?`. After that 5,616 comparisons on 32 bits were all equal.

**3. A record that nobody receives can end with exit code 0 (low).** `src/main.rs:126-128`. If standard output is closed
(`>&-`), the start-up code of Rust opens `/dev/null` in its place, and if it is open for reading only (`1</dev/null`), Rust's
`Stdout` hides the error of the write. Nothing arrives and the exit code is 0. The reference gives 3. The run without a record does
the same, also at `8ca32ea`.

**4. Standard input is read to its end before BYTES is looked at (low).** `src/main.rs:114-119`. With 1 GiB of input and
BYTES 100 the evaluator takes 1,026 MiB before it refuses; the reference stops after 100 bytes with 4 MiB.
