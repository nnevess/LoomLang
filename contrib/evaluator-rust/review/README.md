# Review tools

These programs were used for the review in [`../REVIEW.md`](../REVIEW.md). They compare the Rust
evaluator for edition 3 with the OCaml reference, and both with a third opinion: a model in Python.

The model, the generator and the list of rules were written from the written rules alone, before the
reviewer opened `src/` or `compare/`. They are unchanged since then. In the other files only the paths,
the exit codes and the help texts were changed for this folder.
`REVIEW.md` says that these files are not in the repository; that was so when it was written.

| File | What it does |
|---|---|
| `model.py` | says what a start document should give, by the rules |
| `generate.py` | makes a random start document from a seed |
| `rules.py` | lists the 457 points of the rules that a program can meet |
| `harness.py` | runs one document on the model, the evaluator and the reference, and compares |
| `campaign.py` | compares many random programs, from this generator or from `compare/generate.py` |
| `author.py` | lets `campaign.py` use `compare/generate.py` |
| `tables.py` | adds up the results of `campaign.py`, and lists the points that no program reached |
| `grid.py` | interrupts the edition's own programs at many events |
| `bytes.py` | damages bytes of two documents of the edition |
| `branches.py` | one document for each refusal that random programs did not show |
| `walks.py` | the limits of the walks, at 100,000 and one above |
| `wide.py` | counts, visits and grants near 2^64, 2^128 and 10^30 |
| `big.py` | naturals with thousands of digits |

## Before the first run

You need Linux, Python 3.11 or newer without extra packages, Rust, and the reference.
[`../NOTES.md`](../NOTES.md), "Rebuilding the reference", says how to build the reference outside the
repository. Then, in `contrib/evaluator-rust`:

```
cargo build --release
export LOOM_REFERENCE=<the full path that build_reference.py prints>
```

`LOOM_RUST` names another evaluator to test, for example a copy with a fault planted in it. Without it
the scripts use `target/release/loom-e3`.

## Random programs

```
python3 -B review/campaign.py mine a3b-pair 32000000 1000
```

The arguments are the generator (`mine` or `author`), the profile (`a3a-pair` or `a3b-pair`), the first
seed and the number of programs. This takes 10 to 25 seconds with 4 processes; `REVIEW_JOBS` sets
another number. A program comes back from its seed alone, so to repeat one, give its seed and the
number 1.

The 100,000 programs of the review, in parts of 1,000, and their tables:

```
mkdir -p /tmp/campaign
for job in "mine a3a-pair 31" "mine a3b-pair 32" "author a3a-pair 33" "author a3b-pair 34"; do
  set -- $job
  for part in $(seq -w 0 24); do
    first=${3}0${part}000
    python3 -B review/campaign.py $1 $2 $first 1000 /tmp/campaign/$1-$2-$first.json
  done
done
python3 -B review/tables.py /tmp/campaign
```

## Directed tests

```
python3 -B review/grid.py 0 1 8            # part 0 of 1, up to 8 events of each program
python3 -B review/bytes.py 0 1 4000        # part 0 of 1, 4,000 documents
python3 -B review/branches.py
python3 -B review/walks.py
python3 -B review/wide.py
python3 -B review/big.py 41000000 300 2500        # first seed, programs, digits
python3 -B review/big.py 41002000 40 40000 rust   # without the reference, which is too slow here
```

## Reading the results

Every script but `tables.py` ends with exit code 0 only if there was no difference. A line that starts
with `DIFF` names the document, the two sides that differ (`model/rust`, `model/reference` or
`rust/reference`) and what differs.

- `known {'nesting limit': n}` counts documents with more than 64 open arrays and objects. The reference
  refuses them and this evaluator runs them. That is finding 2 of the review, not a new difference.
- `exit timeout` means that the reference took more than 60 seconds. Repeat that seed alone before you
  call it a difference.
- The model is one reading of the rules, not an authority. Where it differs from an evaluator, look the
  rule up.

Not here: the planted faults, the measurements of time and memory, and the programs of the findings.
The appendix of `REVIEW.md` has a script that writes the last.
