"""limited.py NAME N [--stack KIB] [--memory MIB] [--observer O] [--only new|reference] [--out FILE] [--program PATH]
Runs the record of a shape under limits. Prints exit code or signal, size and digest of the output, peak memory, seconds, message."""

import argparse
import hashlib
import json
import os
import resource
import subprocess
import sys
import tempfile
import threading
import time

import both
import shapes


def run(program, data, observer="ordinary", stack=None, memory=None, timeout=100, out=None, extra=()):
    """(status, bytes written, digest, peak memory, seconds, message). A negative status is a signal. The peak can't
    fall below what this script itself takes, about 20 MiB."""
    def limits():
        if stack:
            resource.setrlimit(resource.RLIMIT_STACK, (stack << 10, resource.RLIM_INFINITY))
        if memory:
            resource.setrlimit(resource.RLIMIT_AS, (int(memory * 1024) << 10,) * 2)
        resource.setrlimit(resource.RLIMIT_CORE, (0, 0))
    source = f"{both.WORK}/in-{os.getpid()}"
    target = out or f"{both.WORK}/out-{os.getpid()}"
    open(source, "wb").write(data)
    command = [program, both.key(data), observer, "program-stdin", str(len(data)), *extra]
    begin = time.time()
    with open(source, "rb") as i, open(target, "wb") as o, tempfile.TemporaryFile() as e:
        child = subprocess.Popen(command, stdin=i, stdout=o, stderr=e, preexec_fn=limits)
        clock = threading.Timer(timeout, child.kill)
        clock.start()
        _, status, used = os.wait4(child.pid, 0)
        seconds = time.time() - begin
        clock.cancel()
        child.returncode = os.waitstatus_to_exitcode(status)
        e.seek(0)
        message = e.read(300).decode("utf-8", "replace").strip()
    digest = hashlib.sha256()
    size = 0
    with open(target, "rb") as o:
        while chunk := o.read(1 << 20):
            digest.update(chunk)
            size += len(chunk)
    os.unlink(source)
    if not out:
        os.unlink(target)
    if seconds >= timeout:
        message = "(stopped after the time limit) " + message
    return child.returncode, size, digest.hexdigest()[:12], f"{used.ru_maxrss / 1024:.0f} MiB", round(seconds, 1), message


if __name__ == "__main__":
    p = argparse.ArgumentParser()
    p.add_argument("name"), p.add_argument("n", type=int), p.add_argument("--stack", type=int), p.add_argument("--memory", type=float)
    p.add_argument("--observer", default="ordinary"), p.add_argument("--only"), p.add_argument("--out"), p.add_argument("--program"), p.add_argument("--timeout", type=int, default=100)
    a = p.parse_args()
    data = json.dumps(shapes.shape(a.name, a.n)).encode()
    for who in [a.only] if a.only else ["new", "reference"]:
        program = a.program or (both.NEW if who == "new" else both.REFERENCE)
        print(a.name, a.n, who, *run(program, data, a.observer, a.stack if who == "new" else None, a.memory, a.timeout, a.out), sep=" | ")
