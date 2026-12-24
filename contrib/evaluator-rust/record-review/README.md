# Scripts of the record review

These programs were used for [`../RECORD-REVIEW.md`](../RECORD-REVIEW.md). They compare whole event records of the
Rust evaluator with those of the OCaml reference, byte by byte, and look for what `../compare/record.py` leaves out.

`generate.py`, `model.py`, `recgen.py` and `recmodel.py` were written from the rules, before the reviewer opened
`../compare/`. `generate.py` and `model.py` are the ones of the earlier review (branch `review-tools`).

## Before the first run

You need Linux, Python 3.12 or newer without extra packages, Rust, and the reference. Build the reference outside the
repository with `reference/ocaml/linux-quickstart.py`, or as `../NOTES.md` says. Then, in this folder:

```
(cd .. && cargo build --release)
export LOOM_REFERENCE=<the full path of evaluator.exe>
export LOOM_WORK=<an empty folder for results and copies>      # default: record-review in the system's temp folder
```

`LOOM_RUST` names another evaluator to judge. `LOOM_OLD` names the evaluator of commit `8ca32ea`, for `plainrun.py` and
`speed.py`. Run every script with `python3 -B`. The times are for 4 processors.

## Random programs

| Command | What it compares | Time |
|---|---|---|
| `campaign.py record 20000 120` | 120 programs for each profile by `recgen.py`, each ended at up to six events in up to six ways | 1 min |
| `campaign.py spread 9100000 300` | the same with `generate.py`, which also makes refused documents | 1 min |
| `names.py 50000 60` | odd names: other scripts, control characters, dots, brackets | 1 min |
| `grants.py 60000 60` | huge grants, counts and visits, near 2^64 and 2^128 too | 1 min |
| `three.py record 71000 40` | evaluator, reference and the model `recmodel.py` together | 1 min |

The first number is the first seed, the second the number of seeds. A program comes back from its seed alone.

## Directed programs

| Command | What it does | Time |
|---|---|---|
| `directed.py` | 16 groups of cases, such as heads of 7 to 28 levels, long naturals, `get` far to the right; `directed.py NAME` runs one group | 6 min |
| `choices.py` | the seven starts of `choices/`, one for each open choice of the page (`CHOICES.md`) | 1 s |
| `calls.py` | odd command lines of the record form | 5 s |
| `wide_index.py PROGRAM` | `get` with an index from 2^32 on, for a build for 32 bits | 1 s |
| `both.py FILE` | one document, with the first difference | |

## Memory and stack

`limited.py NAME N` runs one shape of `shapes.py`. `--memory MIB` limits the address space, `--stack KIB` the stack of
the Rust evaluator, `--only new` leaves the reference out, and `--program PATH` takes another program.

```
python3 -B limited.py endless 500000 --memory 1024 --only new      # ends with signal 6: the status -6
python3 -B limited.py subjects 3000 --stack 1024
python3 -B sweep.py                                                # 248 runs, from far too little memory to enough
```

## The run without a record

`plainrun.py documents 0 0`, `plainrun.py random 80000 300`, `plainrun.py bytes 0 5000` and `plainrun.py lines 0 0`
compare it with the evaluator of `8ca32ea`. `speed.py` compares the times.

## Planted faults

```
python3 -B faults.py build      # 98 faults that the reviewer thought of, a program for each: 4 min
python3 -B hunt.py              # which of them the reviewer's documents notice: 20 min
python3 -B theirs.py cases      # the cases of ../compare/record.py, 4 GB in LOOM_WORK: 3 min
python3 -B theirs.py            # which of them those cases notice: 11 min
python3 -B changes.py build     # 441 changes made by rule, one at every place: 2 min
python3 -B changes.py judge     # who notices them
```

`hunt.py program PROGRAM` runs the reviewer's documents on any other program, for example on a trial fix.

## For the questions

`stored.py` counts in the stored records of the edition what `RECORD-QUESTIONS.md` counts.

## Reading the results

A line with `DIFFERENT` names a difference, and the last line of a campaign has their number. `LOOM_WORK` then has the
document. A time-out of the reference counts as a difference too, so repeat such a document alone with `both.py`.
