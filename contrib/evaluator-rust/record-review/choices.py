"""choices.py     the seven starts of choices/ on both evaluators and on the model of the page (recmodel.py).

Each start has another record if an open choice of the page is taken the other way; CHOICES.md says which. C2 is the
one that no document of the edition's tests decides."""

import glob
import json
import os

import both
import recmodel

for path in sorted(glob.glob(both.HERE + "/choices/*.json")):
    data = open(path, "rb").read().rstrip(b"\n")
    for observer in both.OBSERVERS:
        same, new, reference = both.compare(data, observer)
        model = b"".join(line + b"\n" for line in recmodel.record(data, observer)["lines"])
        print(os.path.basename(path)[:2], observer, "both the same" if same else "BOTH DIFFERENT", "| the model too" if (0, model) == new[:2] else "| THE MODEL DIFFERS")
        if path.endswith("C2.json") and observer == "ordinary":
            print("   ", json.loads(reference[1].split(b"\n")[0])["start_context"]["meaning_manifest"])
