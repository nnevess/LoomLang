"""limited.py NAME N [--stack KIB] [--memory MIB] [--observer O] [--only new|reference] [--out FILE] [--program PATH]
Runs the record of a shape under limits. Prints exit code or signal, size and digest of the output, peak memory, seconds, message."""

import argparse
import hashlib
import json
import os
import resource
import subprocess
import sys
import time

import both
import shapes


def run(program, data, observer="ordinary", stack=None, memory=None, timeout=100, out=None, extra=()):
    """(status, bytes written, digest, peak MiB, seconds, message). A negative status is a signal."""
    def limits():
        if stack:
            resource.setrlimit(resource.RLIMIT_STACK, (stack << 10, resource.RLIM_INFINITY))
        if memory:
            resource.setrlimit(resource.RLIMIT_AS, (memory << 20, memory << 20))
        resource.setrlimit(resource.RLIMIT_CORE, (0, 0))
    source = f"{both.WORK}/in-{os.getpid()}"
    target = out or f"{both.WORK}/out-{os.getpid()}"
    open(source, "wb").write(data)
    command = [program, both.key(data), observer, "program-stdin", str(len(data)), *extra]
    begin = time.time()
    with open(source, "rb") as i, open(target, "wb") as o:
        child = subprocess.Popen(command, stdin=i, stdout=o, stderr=subprocess.PIPE, preexec_fn=limits)
        try:
            message = child.communicate(timeout=timeout)[1]
        except subprocess.TimeoutExpired:
            child.kill()
            message = b"(timeout) " + child.communicate()[1]
    seconds = time.time() - begin
    digest = hashlib.sha256()
    size = 0
    with open(target, "rb") as o:
        while chunk := o.read(1 << 20):
            digest.update(chunk)
            size += len(chunk)
    os.unlink(source)
    if not out:
        os.unlink(target)
    return child.returncode, size, digest.hexdigest()[:12], seconds, message[:300].decode("utf-8", "replace").strip()


if __name__ == "__main__":
    p = argparse.ArgumentParser()
    p.add_argument("name"), p.add_argument("n", type=int), p.add_argument("--stack", type=int), p.add_argument("--memory", type=int)
    p.add_argument("--observer", default="ordinary"), p.add_argument("--only"), p.add_argument("--out"), p.add_argument("--program"), p.add_argument("--timeout", type=int, default=100)
    a = p.parse_args()
    data = json.dumps(shapes.shape(a.name, a.n)).encode()
    for who in [a.only] if a.only else ["new", "reference"]:
        program = a.program or (both.NEW if who == "new" else both.REFERENCE)
        print(a.name, a.n, who, *run(program, data, a.observer, a.stack if who == "new" else None, a.memory, a.timeout, a.out), sep=" | ")
