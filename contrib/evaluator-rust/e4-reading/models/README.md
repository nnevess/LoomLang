# The models behind the list

Three small models of a4-pair in Python, written from the pages, and the scripts that compare them. They show whether a reading fits together. They are no authority on what the pages mean.

| Folder | Written by | From |
|---|---|---|
| `one/` | one agent | nothing |
| `two/` | another agent | parts of `recmodel.py` and `model.py` of `../../record-review`, which are models of E3 |
| `three/` | the agent that wrote the list | nothing, to decide between the other two |

No model saw another one before the comparison. For a text that is too long all three name byte 8,000,000 as they stand, which isn't the byte that the words of INPUT give (S12). Each has `record(data, observer, limit)`, which gives the exit, the lines and, for a refusal, its kind and its byte. In `one/` and `two/` the table `CHOICES` at the head names each doubtful place with its readings, so another reading can be switched on. `../READING.md` tells what each of them is.

You need Linux and Python 3.12 or newer without extra packages. Run everything with `python3 -B`, in this folder.

| Command | What it does | Time |
|---|---|---|
| `measure.py ../starts/*.json` | what the three models give for these starts | 1 s |
| `other.py redeclared ../starts/built-in-declared-again.json` | plants the other reading of a place in a copy of `three/` and shows each member that changes. The places are `arity` (P1), `redeclared` (S1), `activation` (S2) and `contents` (S3). `CHOICES` of `two/` has the other readings of S4 (`walk-bounds`, `one-visit`) and S6 (`dangling-admission`) | 1 s |
| `toolong.py` | makes two starts of 8,000,001 bytes and shows which byte each model names under each reading (S12) | 2 s |
| `compare.py run 2000 70` | random programs, each ended at some of its events in several ways | 30 s |
| `compare.py small 5000 400` | small programs around the edges of the seven operations, rules and analyses | 30 s |
| `compare.py fault 8000 500` | starts with a wrong text, a document error, grounds, or an operand that the screen refuses | 10 s |
| `sweep.py 0 4 12` | a quarter of all pairs below 12 for all ten operations, at each grant next to an edge. It starts from `../starts/example.json`, the start in line 263 of EDITION.md | 20 s |
| `directed4.py 0 6 90` | a sixth of the directed starts of `../../record-review/directed.py`, as they are and with the new operations in place of the old | 40 s |
| `odd.py 0 8` | an eighth of: every node of two documents, replaced by every odd value | 10 s |
| `walks.py` | the three bounds of contract 36, one below, at and above each | 40 s |
| `power.py 0 4` | a quarter of 33 wrong readings, planted one by one: do the random starts see them, 20 s for each | 1 min |
| `power.py 0 1 90 15` | number 15 needs more time | 90 s |
| `on_tests.py` | the three models on the test set of E4. `TESTS` names its folder, `compiler/m2/editions/E4/tests` of `main` | 2 s |
| `on_tests.py seen` | the same with other readings planted: which of them does the set see | 25 s |

`compare.py` takes its two models from `MODEL_ONE` and `MODEL_TWO` (folders; default `one` and `two`), the others all three from `MODELS`. The first number is the first seed, the second the number of seeds. What meets a bound of lines (6,000), time (4 s) or memory (3 GB) is counted as capped and never as equal. `compare.py` and `power.py` write into the folder `out`, or into the one that `OUT` names.

`evaluator.py` makes an evaluator of one model, for the runner of that set: `python3 run.py --set large --jobs 4 --cmd "python3 -B <this folder>/evaluator.py two {observer}"`. The 14 starts of older profiles come out as incomplete there.

The examples that stand in the pages: put the pages into a folder with `E4/`, `E3/` and `reference/PROGRAM-INPUT.md`, then `PAGES=<that folder> python3 -B one/check_examples.py`, and the same for `two/` and `three/`.
