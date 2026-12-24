"""Programs whose record is long or deep, one for each thing that grows. shape(name, n) -> document."""

import json
import sys

from directed import plain, start

BIG = 10 ** 30


def shape(name, n):
    one = {"i": 0, "one": 1, "n": n}
    test = {"t0": ["case_of", "t1", "order", [[2, "t4"]], "t9"], "t1": ["prim", "compare", ["t2", "t3"]], "t2": ["local", "f.p"], "t3": ["literal", "i"],
            "t9": ["local", "f.q"], "s0": ["prim", "sub", ["s1", "s2"]], "s1": ["local", "f.p"], "s2": ["literal", "one"], "z": ["local", "f.q"]}
    main = plain(["i"], "n0", {"n0": ["call", "f", ["n1", "n2"]], "n1": ["literal", "n"], "n2": ["local", "d.i"]})
    if name == "endless":  # a jump that nothing ends but the grant W = n
        f = plain(["p"], "n0", {"n0": ["call", "f", ["n1"]], "n1": ["local", "f.p"]})
        return start({"d": plain(["i"], "n0", {"n0": ["call", "f", ["n1"]], "n1": ["local", "d.i"]}), "f": f}, {"i": 0}, profile="a3a-pair", W=n, C=0)
    if name == "loop":  # n jumps with a counter
        f = plain(["p", "q"], "t0", {**test, "t4": ["call", "f", ["s0", "z"]]})
        return start({"d": main, "f": f}, one, W=BIG, C=BIG)
    if name == "frames":  # n open frames of a tuple at once
        f = plain(["p", "q"], "t0", {**test, "t4": ["tuple", ["z", "u"]], "u": ["call", "f", ["s0", "v"]], "v": ["local", "f.q"]})
        return start({"d": main, "f": f}, one, W=BIG, C=BIG)
    if name == "subjects":  # n analyses open at once, each in the subject of the one before
        f = plain(["p", "q"], "t0", {**test, "t4": ["case_of", "u", "a", [[0, "w"]], "v"], "u": ["call", "f", ["s0", "z"]], "v": ["local", "f.q"], "w": ["literal", "one"]})
        return start({"d": main, "f": f}, one, W=BIG, C=BIG, declarations=[("a", 2)])
    if name == "lets":  # n nested lets, written out
        sites = {f"l{i}": ["let", f"i{i}", f"l{i + 1}" if i + 1 < n else "e"] for i in range(n)}
        sites.update({f"i{i}": ["local", f"d.l{i - 1}" if i else "d.i"] for i in range(n)})
        sites["e"] = ["local", f"d.l{n - 1}"]
        return start({"d": plain(["i"], "l0", sites)}, {"i": 0}, profile="a3a-pair", W=BIG, C=BIG)
    if name == "sums":  # an expression of n nested sums, written out
        sites = {f"a{i}": ["prim", "add", [f"a{i + 1}" if i + 1 < n else "e", f"o{i}"]] for i in range(n)}
        sites.update({f"o{i}": ["literal", "one"] for i in range(n)})
        sites["e"] = ["local", "d.i"]
        return start({"d": plain(["i"], "a0", sites)}, {"i": 0, "one": 1}, profile="a3a-pair", W=BIG, C=BIG)
    if name == "wide":  # a tuple of n fields
        sites = {"n0": ["tuple", [f"m{i}" for i in range(n)]], **{f"m{i}": ["literal", "i"] for i in range(n)}}
        return start({"d": plain(["i"], "n0", sites)}, {"i": 0}, profile="a3a-pair", W=BIG, C=BIG)
    if name == "doubling":  # n pairs that hold the one before twice: the text has 2^n parts
        sites = {f"l{i}": ["let", f"t{i}", f"l{i + 1}" if i + 1 < n else "e"] for i in range(n)}
        for i in range(n):
            before = f"d.l{i - 1}" if i else "d.i"
            sites.update({f"t{i}": ["tuple", [f"x{i}", f"y{i}"]], f"x{i}": ["local", before], f"y{i}": ["local", before]})
        sites["e"] = ["local", f"d.l{n - 1}"]
        return start({"d": plain(["i"], "l0", sites)}, {"i": 0}, profile="a3a-pair", W=BIG, C=BIG)
    if name == "chain":  # a value of n levels that the loop builds and the last line writes out
        f = plain(["p", "q"], "t0", {**test, "t4": ["call", "f", ["s0", "u"]], "u": ["tuple", ["z"]]})
        return start({"d": main, "f": f}, one, W=BIG, C=BIG)
    if name == "pool":  # a value of n levels in the catalogue
        pool = {"v0": ["tuple", []]}
        for i in range(1, n):
            pool[f"v{i}"] = ["tuple", [f"v{i - 1}"]] if i % 2 else ["case", "a", 2, 1, f"v{i - 1}"]
        return start({"d": plain(["i"], "n0", {"n0": ["local", "d.i"]})}, pool, profile="a3a-pair", offered=f"v{n - 1}", declarations=[("a", 2)], W=BIG, C=BIG)
    if name == "square":  # squaring by repeated doubling: a natural of n binary digits
        f = plain(["p", "q"], "t0", {**test, "t4": ["call", "f", ["s0", "u"]], "u": ["prim", "add", ["z", "v"]], "v": ["local", "f.q"]})
        doc = start({"d": main, "f": f}, {**one}, W=BIG, C=BIG)
        doc["program"]["definitions"]["d"]["sites"]["n2"] = ["literal", "one"]
        return doc
    raise ValueError(name)


NAMES = ["endless", "loop", "frames", "subjects", "lets", "sums", "wide", "doubling", "chain", "pool", "square"]

if __name__ == "__main__":
    sys.stdout.buffer.write(json.dumps(shape(sys.argv[1], int(sys.argv[2]))).encode())
