#!/usr/bin/env python3
"""R07-T009: isolated test runner for the pig-latin reference.

Usage (from anywhere):
    python3 tools/course_checks/r07-t009.py [--exercise DIR] [--reference FILE]
                                            [--filter REGEX] [--json]

What it does:
  1. Reads DIR/.meta/config.json for the solution (stub), test and example
     (reference) paths. DIR defaults to exercises/practice/pig-latin.
  2. Hashes every file in the exercise directory (SHA-256).
  3. Copies the whole exercise, dotfiles included, into a new temporary
     directory, and copies the reference over the stub *in that copy only*.
  4. Runs `bats --tap` there with BATS_RUN_SKIPPED=true, so skipped tests
     run too, and counts the `ok` / `not ok` lines.
  5. Deletes the temporary directory (also on failure, Ctrl-C or SIGTERM),
     hashes the exercise again and checks that nothing changed.

--reference FILE  test another implementation instead of the one in config.json
--filter REGEX    pass `--filter REGEX` to bats, to run only matching tests

Exit status:
  0  every selected test passed, at least one ran, exercise files unchanged
  1  at least one test failed, or bats exited non-zero
  2  zero tests ran (for example a filter that matches nothing)
  3  setup problem (missing tool or file, unreadable config, or the
     exercise files changed)
  130 / 143  interrupted by SIGINT / SIGTERM (temp dir still removed)

Requires: Python 3.9+, jq, bats (bats-core) on PATH.
"""

import argparse
import hashlib
import json
import os
import re
import shutil
import signal
import subprocess
import sys
import tempfile
from pathlib import Path

REPO = Path(__file__).resolve().parents[2]
DEFAULT = REPO / "exercises/practice/pig-latin"

EXIT_OK, EXIT_FAILED, EXIT_NO_TESTS, EXIT_SETUP = 0, 1, 2, 3


def hash_tree(root: Path) -> dict:
    """SHA-256 of every regular file under root, keyed by relative path."""
    out = {}
    for p in sorted(root.rglob("*")):
        if p.is_file():
            out[str(p.relative_to(root))] = hashlib.sha256(p.read_bytes()).hexdigest()
    return out


def _raise_on_term(signum, frame):
    # Turn SIGTERM into an exception so `with TemporaryDirectory()` cleans up.
    raise SystemExit(128 + signum)


def run(exercise: Path, reference=None, bats_filter=None, log=print) -> dict:
    exercise = exercise.resolve()
    report = {"exercise": str(exercise), "reference": None, "filter": bats_filter,
              "workdir": None, "workdir_removed": None, "executed": 0, "passed": 0,
              "failed": [], "bats_exit": None, "files_unchanged": None,
              "status": None, "error": None}

    def done(status, error=None):
        report["status"], report["error"] = status, error
        return report

    for tool in ("jq", "bats"):
        if shutil.which(tool) is None:
            return done(EXIT_SETUP, f"{tool} not found on PATH")
    try:
        config = json.loads((exercise / ".meta/config.json").read_text())
        stub = config["files"]["solution"][0]
        tests = config["files"]["test"][0]
        example = config["files"]["example"][0]
    except (OSError, ValueError, KeyError, IndexError, TypeError) as e:
        return done(EXIT_SETUP, f"cannot read files from .meta/config.json: {e!r}")

    ref = Path(reference).resolve() if reference else exercise / example
    report["reference"] = str(ref)
    if not ref.is_file():
        return done(EXIT_SETUP, f"reference not found: {ref}")
    if not (exercise / tests).is_file():
        return done(EXIT_SETUP, f"test file not found: {exercise / tests}")

    before = hash_tree(exercise)
    old_term = signal.signal(signal.SIGTERM, _raise_on_term)
    workdir = None
    try:
        with tempfile.TemporaryDirectory(prefix="r07-t009-") as tmp:
            workdir = Path(tmp)
            report["workdir"] = tmp
            log(f"workdir: {tmp}")
            copy = workdir / exercise.name
            shutil.copytree(exercise, copy)          # includes .meta and .docs
            shutil.copyfile(ref, copy / stub)        # reference replaces the stub in the copy only

            cmd = ["bats", "--tap", tests]
            if bats_filter is not None:
                cmd[1:1] = ["--filter", bats_filter]
            env = {**os.environ, "BATS_RUN_SKIPPED": "true"}
            # bats starts helper processes of its own. Put them all in a new
            # process group so an interrupt can stop every one of them.
            proc = subprocess.Popen(cmd, cwd=copy, env=env, stdin=subprocess.DEVNULL,
                                    stdout=subprocess.PIPE, stderr=subprocess.PIPE,
                                    text=True, start_new_session=True)
            try:
                stdout, stderr = proc.communicate()
            except BaseException:          # Ctrl-C, SIGTERM, anything else
                os.killpg(proc.pid, signal.SIGKILL)
                proc.wait()
                raise
            report["bats_exit"] = proc.returncode
            for m in re.finditer(r"^(ok|not ok) \d+ (.*)$", stdout, re.M):
                report["executed"] += 1
                if m[1] == "ok":
                    report["passed"] += 1
                else:
                    report["failed"].append(m[2])
            report["bats_output_tail"] = (stdout + stderr).splitlines()[-15:]
    finally:
        signal.signal(signal.SIGTERM, old_term)
        if workdir is not None:
            report["workdir_removed"] = not workdir.exists()
        report["files_unchanged"] = hash_tree(exercise) == before

    if not report["files_unchanged"]:
        return done(EXIT_SETUP, "exercise files changed during the run")
    if report["executed"] == 0:
        return done(EXIT_NO_TESTS, "zero tests ran")
    if report["failed"] or report["bats_exit"] != 0:
        return done(EXIT_FAILED, f"{len(report['failed'])} test(s) failed")
    return done(EXIT_OK)


def main(argv=None):
    ap = argparse.ArgumentParser(description="Run an exercise's tests against its reference in a temp copy.")
    ap.add_argument("--exercise", type=Path, default=DEFAULT)
    ap.add_argument("--reference", type=Path, help="implementation to test instead of files.example")
    ap.add_argument("--filter", dest="bats_filter", help="only run tests whose name matches this regex")
    ap.add_argument("--json", action="store_true", help="print the report as JSON on stdout")
    args = ap.parse_args(argv)

    log = (lambda s: print(s, file=sys.stderr, flush=True)) if args.json else (lambda s: print(s, flush=True))
    try:
        report = run(args.exercise, args.reference, args.bats_filter, log)
    except KeyboardInterrupt:
        print("interrupted", file=sys.stderr)
        return 130
    except SystemExit as e:  # SIGTERM, raised by _raise_on_term
        print("terminated", file=sys.stderr)
        return int(e.code)

    if args.json:
        print(json.dumps(report, indent=2))
    else:
        for name in report["failed"]:
            print(f"not ok  {name}")
        print(f"executed {report['executed']}, passed {report['passed']}, failed {len(report['failed'])}")
        print(f"exercise files unchanged: {report['files_unchanged']}; temp dir removed: {report['workdir_removed']}")
        if report["error"]:
            print(f"error: {report['error']}")
    return report["status"]


if __name__ == "__main__":
    sys.exit(main())
