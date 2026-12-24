"""changes.py list                     small changes of the code that writes the record, made by rule and not by thought
changes.py build [FIRST [COUNT]]     a program for each, in WORK/changes
changes.py judge [FIRST [COUNT]]     do the cases of ../compare/record.py notice it, and do the reviewer's documents?
changes.py count FAULT...            how many cases of ../compare/record.py notice a fault of faults.py?

faults.py has the faults that the reviewer thought of. Here every place of record.rs and record/ gets its turn: a
comparison, a logical or arithmetic sign, a number, true and false, a missing `!`, the two parts of a pair, min and
max, an iterator that runs the other way, and a statement that is left out. A change that rustc refuses is counted
and dropped. The cases are those that theirs.py and hunt.py have stored, so run `theirs.py cases` and `hunt.py check`
first. A planted program runs all of them in one process (HARNESS), until a record has another digest. If all are
right, two calls follow that have a record above 1 GiB: that of record.py and that of hunt.py."""

import collections
import concurrent.futures as cf
import os
import pickle
import re
import shutil
import struct
import subprocess
import sys
import time

import both
import faults
import hunt

WORK = both.WORK + "/changes"
FILES = ["record.rs"] + [f"record/{name}.rs" for name in ("ledger", "run", "sizing", "values", "run/between", "run/primitives", "run/rules", "lines")]
JOBS = 4

HARNESS = '''
fn whole_record(observer: Observer, text: &[u8]) -> Result<Vec<u8>, Failure> {
    let document = Document::read(text).map_err(Refusal::Reader)?;
    let start = Start::read(document.root())?;
    let decision = admission::decide(&start, observer == Observer::LinkedExact)?;
    let lines = match decision {
        Decision::Report(report) => record::report(&start, observer, &report)?,
        Decision::Enter(choices) => record::run(&start, &choices, observer)?,
    };
    Ok(lines)
}

/// Prints the number of the first document whose record has another digest, or `all`. With a
/// third argument it prints every digest.
fn pack(path: &str) {
    std::panic::set_hook(Box::new(|_| {}));
    let data = std::fs::read(path).unwrap();
    let (mut at, mut number) = (0, 0);
    while at < data.len() {
        let observer = if data[at] == 0 { Observer::Ordinary } else { Observer::LinkedExact };
        let word = |i: usize| u64::from_le_bytes(data[at + i..at + i + 8].try_into().unwrap());
        let (length, digest) = (word(1) as usize, word(9));
        let text = &data[at + 17..at + 17 + length];
        let found = std::panic::catch_unwind(|| match whole_record(observer, text) {
            Ok(record) => record.iter().fold(0xcbf29ce484222325, |x: u64, byte| {
                (x ^ u64::from(*byte)).wrapping_mul(0x100000001b3)
            }),
            Err(Failure::Refused(_)) => 2,
            Err(_) => 3,
        });
        if std::env::args().nth(3).is_some() {
            println!("{}", found.unwrap_or(4));
        } else if found.ok() != Some(digest) {
            println!("{number}");
            return;
        }
        at += 17 + length;
        number += 1;
    }
    println!("all");
}

fn main() -> ExitCode {
    if std::env::args().nth(1).as_deref() == Some("--pack") {
        pack(&std::env::args().nth(2).unwrap());
        return ExitCode::SUCCESS;
    }
'''


def masked(text):
    """The same text with comments, strings and characters blanked out, so that a rule finds code only."""
    blank = lambda m: re.sub(r"[^\n]", " ", m[0]) if m[0][0] == "/" else m[0][0] + " " * (len(m[0]) - 2) + m[0][-1]
    return re.sub(r'//[^\n]*|"(?:\\.|[^"\\])*"|\'(?:\\.|[^\'\\])\'', blank, text)


SIGNS = {"<": "<=", "<=": "<", ">": ">=", ">=": ">", "==": "!=", "!=": "==", "&&": "||", "||": "&&", "+": "-", "-": "+", "*": "+", "/": "*", "%": "/", "+=": "-=", "-=": "+=", "|": "&", "&": "|"}
WORDS = [(r"\btrue\b", "false"), (r"\bfalse\b", "true"), (r"\.is_some\(\)", ".is_none()"), (r"\.is_none\(\)", ".is_some()"), (r"\.min\(", ".max("), (r"\.max\(", ".min("), (r"\.rev\(\)", ""),
         (r"\.0\b(?!\.)", ".1"), (r"\.1\b(?!\.)", ".0"), (r"\.all\(", ".any("), (r"\.any\(", ".all("), (r"\.first\(\)", ".last()"), (r"\.last\(\)", ".first()"), (r"\.\.=", ".."), (r"\.next_commit\(\)", ".commits()"),
         (r"\.commits\(\)", ".next_commit()"), (r"\bSome\((?=[^()]*\)(?!\s*(?:=[^=]|\|)))[^()]*\)", "None"), (r"\bcontinue;", "break;"), (r"\bbreak;", "continue;")]


def statements(code):
    """(start, end) of every whole statement that is neither a let nor a return, with its semicolon."""
    for m in re.finditer(r"(?<=[;{}])\s*(?=[a-z*(])", code):
        start = m.end()
        if re.match(r"(let|return|use|mod|pub|fn|for|while|loop|if|match|impl|struct|enum|const|static|type|trait|unsafe|break|continue|else|in|where)\b", code[start:]):
            continue
        depth, i = 0, start
        while i < len(code):
            c = code[i]
            if c in "([{":
                depth += 1
            elif c in ")]}":
                depth -= 1
                if depth < 0:
                    break
            elif c == ";" and depth == 0:
                yield start, i + 1
                break
            i += 1


def changes():
    """(number, file, line, old text, new text, start, end)"""
    found = []
    for file in FILES:
        text = open(f"{both.CRATE}/src/{file}", encoding="utf-8").read()
        end = text.find("#[cfg(test)]")
        code = masked(text[:end] if end >= 0 else text)
        some = []
        for m in re.finditer(r"(?<= )(&&|\|\||[<>=!]=|[<>]|[-+]=|[-+*/%|&])(?= )", code):
            some.append((m.start(), m.end(), SIGNS[m[0]]))
        for m in re.finditer(r"(?<![\w.#])(\d+)(?=\b(?!\.\d))", code):
            n = int(m[1])
            some += [(m.start(), m.end(), str(k)) for k in ({n + 1, n - 1} if n else {1})]
        for m in re.finditer(r"!(?=[\w(])(?<!\w!)", code):
            some.append((m.start(), m.end(), ""))
        for m in re.finditer(r"(?<=\bif )(?!let\b)([^{}<>=&|!]+)(?= \{)", code):
            some.append((m.start(), m.end(), f"!({text[m.start():m.end()]})"))
        for pattern, new in WORDS:
            some += [(m.start(), m.end(), new) for m in re.finditer(pattern, code)]
        some += [(start, end, "") for start, end in statements(code)]
        for start, end, new in sorted(set(some)):
            found.append((len(found), file, text.count("\n", 0, start) + 1, text[start:end], new, start, end))
    return found


def show(change):
    number, file, line, old, new, *_ = change
    return f"{number} {file}:{line} {' '.join(old.split())[:70]!r} -> {new[:60]!r}"


def crate(slot):
    """A copy of the crate for one builder, with the main function that runs a pack."""
    folder = f"{WORK}/crate-{slot}"
    if not os.path.exists(folder):
        shutil.copytree(both.CRATE + "/src", folder + "/src")
        for name in ("Cargo.toml", "Cargo.lock"):
            shutil.copy(f"{both.CRATE}/{name}", folder)
        main = open(folder + "/src/main.rs", encoding="utf-8").read()
        assert main.count("fn main() -> ExitCode {\n") == 1
        open(folder + "/src/main.rs", "w", encoding="utf-8").write(main.replace("fn main() -> ExitCode {\n", HARNESS))
    return folder


def compile(slot, target):
    env = dict(os.environ, CARGO_INCREMENTAL="1", CARGO_PROFILE_RELEASE_LTO="off", CARGO_PROFILE_RELEASE_CODEGEN_UNITS="64", CARGO_PROFILE_RELEASE_OPT_LEVEL="1", CARGO_PROFILE_RELEASE_DEBUG="0")
    done = subprocess.run(["cargo", "build", "--release", "--offline", "--quiet"], cwd=crate(slot), env=env, capture_output=True, text=True)
    if done.returncode == 0:
        shutil.copy(f"{crate(slot)}/target/release/loom-e3", target)
    return done.returncode == 0


def build(job):
    slot, some = job
    out = []
    for number, file, _, _, new, start, end in some:
        path = f"{crate(slot)}/src/{file}"
        text = open(f"{both.CRATE}/src/{file}", encoding="utf-8").read()
        open(path, "w", encoding="utf-8").write(text[:start] + new + text[end:])
        out.append((number, compile(slot, f"{WORK}/{number}")))
        open(path, "w", encoding="utf-8").write(text)
    return out


def digest(record):
    x = 0xCBF29CE484222325
    for byte in record:
        x = (x ^ byte) * 0x100000001B3 & 0xFFFFFFFFFFFFFFFF
    return x


def packs():
    """The two sets of documents. The digests come from the evaluator as it is: theirs.py and hunt.py have compared
    its records with those of the reference, on every one of these documents."""
    plain = WORK + "/as-it-is"
    if not os.path.exists(plain):
        assert compile(0, plain)
    sets = {"theirs": [(c[1], c[2]) for c in pickle.load(open(both.WORK + "/theirs-cases.pickle", "rb")) if c[3] is None],
            "mine": [(c[2], c[3]) for c in pickle.load(open(both.WORK + "/hunt-documents.pickle", "rb"))]}
    for name, cases in sets.items():
        path = f"{WORK}/{name}.pack"
        if os.path.exists(path):
            continue
        cases.sort(key=lambda case: len(case[0]) > 100_000)  # the few long ones at the end
        def write(digests):
            with open(path, "wb") as file:
                for (document, observer), x in zip(cases, digests):
                    file.write(struct.pack("<BQQ", observer != "ordinary", len(document), x) + document)
        write([0] * len(cases))
        *found, last = subprocess.run([plain, "--pack", path, "all"], capture_output=True, text=True).stdout.split()
        assert last == "all" and len(found) == len(cases)
        write(map(int, found))
        print(name, len(cases), "documents", flush=True)


def judge(number):
    program = f"{WORK}/{number}"
    out = {}
    for name in ("theirs", "mine"):
        try:
            done = subprocess.run([program, "--pack", f"{WORK}/{name}.pack"], capture_output=True, text=True, timeout=300)
            out[name] = done.stdout.strip() or f"it ends with {done.returncode}"
        except subprocess.TimeoutExpired:
            out[name] = "no end within 300 s"
    return number, out


def long_calls(number):
    """Which of the two calls with a record above 1 GiB notices it? The programs still have their own main function."""
    program = f"{WORK}/{number}"
    call = "import sys; sys.path.insert(0, sys.argv[1]); import record; sys.exit(not record.leaves_out_a_long_record())"
    env = dict(os.environ, LOOM_RUST=program, LOOM_REFERENCE=both.REFERENCE)
    theirs = subprocess.run([sys.executable, "-B", "-c", call, both.CRATE + "/compare"], env=env, capture_output=True)
    assert theirs.returncode in (0, 1) and b"a record of more than 1024 MiB" in theirs.stdout, theirs.stderr[-300:]
    return [name for name, noticed in (("theirs", theirs.returncode), ("mine", hunt.last_calls(program))) if noticed]


def count(name):
    """All cases of record.py on one fault of faults.py, also after the first that notices it."""
    _, _, *parts = next(fault for fault in faults.FAULTS if fault[0] == name)
    saved = {}
    for file, old, new in [parts] if isinstance(parts[0], str) else parts[0]:
        path = f"{crate(0)}/src/{file}"
        text = open(path, encoding="utf-8").read()
        assert text.count(old) == 1
        saved.setdefault(path, text)
        open(path, "w", encoding="utf-8").write(text.replace(old, new))
    built = compile(0, f"{WORK}/{name}")
    for path, text in saved.items():
        open(path, "w", encoding="utf-8").write(text)
    assert built, name
    right = [run[9:17] for run in runs(f"{WORK}/theirs.pack")]
    *found, last = subprocess.run([f"{WORK}/{name}", "--pack", f"{WORK}/theirs.pack", "all"], capture_output=True, text=True).stdout.split()
    assert last == "all" and len(found) == len(right)
    print(name, sum(struct.pack("<Q", int(x)) != y for x, y in zip(found, right)), "of", len(right), flush=True)


def runs(path):
    """The runs in a pack."""
    data, at = open(path, "rb").read(), 0
    while at < len(data):
        end = at + 17 + struct.unpack("<Q", data[at + 1:at + 9])[0]
        yield data[at:end]
        at = end


def main():
    if sys.argv[1] == "count":
        packs()
        for name in sys.argv[2:]:
            count(name)
        return
    some = changes()
    if sys.argv[1] == "list":
        for change in some:
            print(show(change))
        return
    first = int(sys.argv[2]) if len(sys.argv) > 2 else 0
    some = some[first:first + int(sys.argv[3]) if len(sys.argv) > 3 else None]
    os.makedirs(WORK, exist_ok=True)
    begin = time.time()
    if sys.argv[1] == "build":
        with cf.ThreadPoolExecutor(JOBS) as pool:
            built = [x for part in pool.map(build, [(slot, some[slot::JOBS]) for slot in range(JOBS)]) for x in part]
        print(len(built), "changes,", sum(ok for _, ok in built), "programs,", f"{time.time() - begin:.0f} s")
        return
    packs()
    kinds = collections.Counter()
    some = [change for change in some if os.path.exists(f"{WORK}/{change[0]}")]
    with cf.ThreadPoolExecutor(JOBS) as pool:
        judged = list(pool.map(judge, [change[0] for change in some]))
    for change, (number, out) in zip(some, judged):
        by, how = [name for name in ("theirs", "mine") if out[name] != "all"], f"{out['theirs']} | {out['mine']}"
        if not by:
            by, how = long_calls(number), "only the calls with a record above 1 GiB can tell"
        verdict = "noticed by " + " and ".join(by) if by else "NOT NOTICED"
        kinds[verdict] += 1
        print(verdict, "|", show(change), "|", how, flush=True)
    print(dict(kinds), f"{time.time() - begin:.0f} s")


if __name__ == "__main__":
    main()
