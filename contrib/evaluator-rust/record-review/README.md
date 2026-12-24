# Scripts of the record review

These programs were used for [`../RECORD-REVIEW.md`](../RECORD-REVIEW.md). They compare whole event records of the
Rust evaluator with those of the OCaml reference, byte by byte, and look for what `../compare/record.py` leaves out.

`generate.py` and `model.py` are those of the first review (branch `review-tools`). `recgen.py` and `recmodel.py` were
written from the rules, without a look at `../compare/record.py`.

## Before the first run

You need Linux, Python 3.12 or newer without extra packages, Rust, and the reference. Build the reference outside the
repository, with `../compare/build_reference.py` as `../REPORT.md` says, or with `reference/ocaml/linux-quickstart.py`.
The first never shows what the compiler prints, which can quote the sources. Then, in this folder:

```
(cd .. && cargo build --release)
export LOOM_REFERENCE=<the full path of the executable of the reference>
export LOOM_WORK=<an empty folder for results and copies>      # default: record-review in the system's temp folder
```

`LOOM_RUST` names another evaluator to judge. `LOOM_OLD` names the evaluator of commit `8ca32ea`, for `plainrun.py` and
`speed.py`. Run every script with `python3 -B`. The times are for 4 processors.

## Random programs

| Command | What it compares | Time |
|---|---|---|
| `campaign.py record 20000 120` | programs by `recgen.py`, each ended at up to six events in up to six ways | 1 min |
| `campaign.py spread 9100000 30` | the same with `generate.py`, which also makes refused documents | 1 min |
| `campaign.py plain 9000000 1500` | the programs of `generate.py` as they come | 1 min |
| `names.py 50000 40` | odd names: other scripts, control characters, dots, brackets | 10 s |
| `grants.py 61000 40` | grants near 2^64, 2^128 and far above, and visits near 2^64 and of 10^40 | 10 s |
| `three.py record 71000 40` | evaluator, reference and the model `recmodel.py` together | 1 min |

The first number is the first seed, the second the number of seeds. Each seed gives a program for each profile, and it
always gives the same one. The report names the seeds that it is based on.

## Directed programs

| Command | What it does | Time |
|---|---|---|
| `directed.py` | 17 groups of cases, such as heads of 7 to 28 levels, long naturals, `get` far to the right; `directed.py NAME` runs one group | 6 min |
| `choices.py` | the seven starts of `choices/`, one for each open choice of `CHOICES.md` except C8 | 1 s |
| `calls.py` | odd command lines of the record form; the report says why 19 of the 39 may differ | 5 s |
| `wide_index.py PROGRAM` | `get` with an index from 2^32 on, for a build for 32 bits | 1 s |
| `both.py FILE` | one document, with the first difference | |

## Memory and stack

`limited.py NAME N` runs one shape of `shapes.py`, a long or a deep start. `--memory MIB` limits the address space,
`--stack KIB` the stack of the Rust evaluator, `--only new` or `--only reference` leaves the other out, and
`--program PATH` takes another program.

```
python3 -B limited.py endless 500000 --memory 1024 --only new      # ends with signal 6: the status -6
python3 -B limited.py subjects 3000 --stack 1024                   # 3,000 analyses open at once, 1 MB of stack
python3 -B sweep.py                                                # 248 runs, from far too little memory to enough
python3 -B limited.py sums 1 --memory 263.9 --only reference       # the reference ends with 2 for lack of memory
python3 -B limited.py endless 750000 --only reference              # a start of 685 bytes, a record above 1 GiB
python3 -B allocations.py                                          # requests for memory refused in turn: 2 min
```

`allocations.py` tries every request of the short documents and 4,000 of each long one (`--most` changes that). It
needs a C compiler, and it is the only script whose exit code says whether something is wrong.

## The patches

`memory-1.patch` belongs to commit `22c0fe1`, and `memory-2.patch` comes after it. At the root of the repository:

```
git apply contrib/evaluator-rust/record-review/memory-1.patch
git apply contrib/evaluator-rust/record-review/memory-2.patch
```

Before that, keep a copy of the program without the patches and name it in `LOOM_RUST`: `hunt.py` takes the right records
from there, and would else compare the patched program with itself. Then `sweep.py PROGRAM`, `allocations.py PROGRAM`,
`hunt.py program PROGRAM` and `limited.py endless 500000 --memory 1024 --only new --program PROGRAM` repeat what the
report says about them.

## The run without a record

`plainrun.py documents 0 0`, `plainrun.py random 80000 300`, `plainrun.py bytes 0 5000` and `plainrun.py lines 0 0`
compare it with the evaluator of `8ca32ea`. `speed.py` compares the times.

## Planted faults

```
python3 -B faults.py build      # 98 faults that the reviewer thought of, a program for each: 4 min
python3 -B hunt.py check        # the reviewer's documents, evaluator against reference: 3 min
python3 -B hunt.py              # which of the faults they notice: 20 min
python3 -B theirs.py cases      # the cases of ../compare/record.py, 4 GB in LOOM_WORK and in memory: 2 min
python3 -B theirs.py            # which of the faults those cases notice: 10 min
python3 -B changes.py build     # 449 changes made by rule, a program for each: 2 min
python3 -B changes.py judge     # which of the changes both sets of documents notice: 20 min
python3 -B changes.py count row-depth formed-1000 index-32      # how many cases of record.py notice them: 4 min
```

`hunt.py program PROGRAM` runs the reviewer's documents on any other program, for example on a trial fix.

## For the questions

`stored.py` counts in the stored records of the edition what `../RECORD-QUESTIONS.md` counts. `CHOICES.md` lists the
places where the model had to choose a reading.

## Reading the results

The first line of a campaign has the number of differences, and up to five of them follow. The other scripts write a
word in capital letters where something is wrong, such as `DIFFERENT`, `NOT NOTICED`, `WRONG` or `A PART`. Except for `allocations.py`, a script ends with exit code 0 also when something differs.
`campaign.py`, `names.py` and `directed.py` leave the document in `LOOM_WORK`. What the programs of a campaign contain
is counted with `features.py` and stored there too. A time-out of the reference counts as a difference too, so repeat
such a document alone with `both.py`.
