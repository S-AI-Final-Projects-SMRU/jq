#!/usr/bin/env python3
"""R07-T005 check: largest-series-product cost of assert.

Run from the repo root:  python3 work/R07-T005/check.py

It never changes the working tree. All work happens in temporary copies.

  1. Read .meta/config.json for the solution, test and example paths.
  2. Copy the exercise (dotfiles too) to a temp dir; check the learner stub
     is still unsolved; put the reference in its place and run every test
     with Bats (named cases included); run bin/validate_one_exercise.
  3. Check the reference: a comment sits directly above the asserts, and
     the code (comments removed) is identical to the version before this
     task (commit BEFORE_COMMIT), so only documentation changed.
  4. Input size = n, the number of digits in .digits (span k = 13 fixed).
     For n = 1,000 / 10,000 / 100,000 build a valid input (ASCII digits
     only, 0 <= k <= n) from a fixed random seed.
  5. CORRECTNESS FIRST: for every input the reference must print the same
     answer as a plain Python implementation, and an instrumented copy must
     report exactly n - k + 1 windows and (n - k + 1) * k multiplications.
  6. TIMING: 7 runs of 3 programs on the same input file, interleaved, and
     the median of each:
        startup  `.span`                  start jq, compile, read + parse JSON
        guards   the 3 asserts | .span    startup + validation
        full     the reference            startup + validation + main work
     guards - startup = validation work; full - guards = main work.
  7. Save inputs, expected vs actual, counts, timings and tool versions to
     work/R07-T005/. Exit 1 if any assertion fails.
"""

import hashlib
import json
import platform
import random
import re
import shutil
import statistics
import subprocess
import sys
import tempfile
import time
import tomllib
from pathlib import Path

HERE = Path(__file__).resolve().parent
REPO = HERE.parents[1]
REL = "exercises/practice/largest-series-product"
EXERCISE = REPO / REL
BEFORE_COMMIT = "9b918b8"  # upstream main before R07-T005
NAMED = [
    "finds the largest product if span equals length",
    "can find the largest product of 2 with numbers in order",
    "can find the largest product of 2",
]
FIRST_ASSERT = "  assert(.span >= 0;"
MAIN_START = "\n\n| .span as $span"
PRODUCT_TAIL = "| product\n  ]\n| max"
SIZES = [1_000, 10_000, 100_000]
SPAN = 13
SEED = 5
REPS = 7

failures = []


def check(ok, msg):
    print(("PASS  " if ok else "FAIL  ") + msg)
    if not ok:
        failures.append(msg)
    return ok


def run(cmd, cwd, env=None, stdin=""):
    # Always pass stdin so jq never waits for keyboard input.
    return subprocess.run(cmd, cwd=cwd, env=env, input=stdin, capture_output=True, text=True)


def find_tool(name, ok=None):
    for c in (shutil.which(name), f"/opt/homebrew/bin/{name}"):
        if c and Path(c).exists() and (ok is None or ok(c)):
            return c
    return None


def bash4(path):
    v = run([path, "-c", "echo ${BASH_VERSINFO[0]}"], REPO).stdout.strip()
    return v.isdigit() and int(v) >= 4


def jq18(path):
    m = re.search(r"jq-(\d+)\.(\d+)", run([path, "--version"], REPO).stdout)
    return bool(m) and (int(m[1]), int(m[2])) >= (1, 8)


def code_only(program):
    """The program without comment lines, for a before/after code comparison."""
    return "\n".join(l for l in program.splitlines() if not l.lstrip().startswith("#"))


def largest_product(digits, span):
    best = 0
    for i in range(len(digits) - span + 1):
        p = 1
        for ch in digits[i:i + span]:
            p *= int(ch)
        best = max(best, p)
    return best


def make_input(n):
    rng = random.Random(SEED)
    return {"digits": "".join(rng.choice("0123456789") for _ in range(n)), "span": SPAN}


def main():
    jq, bash, bats, ggrep, git = (find_tool("jq", jq18), find_tool("bash", bash4),
                                  find_tool("bats"), find_tool("ggrep"), find_tool("git"))
    for name, path in [("jq >= 1.8", jq), ("bash >= 4", bash), ("bats", bats),
                       ("GNU grep (ggrep)", ggrep), ("git", git)]:
        check(path is not None, f"{name} is available")
    if failures:
        return finish({})

    env = {"PATH": ":".join(sorted({str(Path(p).parent) for p in (jq, bash, bats, ggrep)})) + ":/usr/bin:/bin",
           "HOME": str(Path.home())}
    versions = {"python": sys.version.split()[0],
                "jq": run([jq, "--version"], REPO).stdout.strip(),
                "bash": run([bash, "-c", "echo $BASH_VERSION"], REPO).stdout.strip(),
                "bats": run([bats, "--version"], REPO).stdout.strip(),
                "ggrep": run([ggrep, "--version"], REPO).stdout.splitlines()[0],
                "machine": f"{platform.system()} {platform.release()} {platform.machine()}"}

    # ---- config.json and tests.toml -------------------------------------------
    config = json.loads((EXERCISE / ".meta/config.json").read_text())
    stub, tests, example = (config["files"][k][0] for k in ("solution", "test", "example"))
    for rel in (stub, tests, example):
        check((EXERCISE / rel).is_file(), f"config.json path exists: {rel}")
    with open(EXERCISE / ".meta/tests.toml", "rb") as f:
        toml = tomllib.load(f)
    enabled = sum(1 for t in toml.values() if t.get("include", True))

    # ---- the reference: comment present, code unchanged -----------------------
    ref = (EXERCISE / example).read_text()
    lines = ref.splitlines()
    i = next((i for i, l in enumerate(lines) if l.startswith(FIRST_ASSERT)), None)
    check(i is not None and i > 0 and lines[i - 1].startswith("#"),
          "a comment sits directly above the first assert")
    block = []
    while i and lines[i - 1].startswith("#"):
        i -= 1
        block.insert(0, lines[i])
    comment = "\n".join(block)
    for needle in ("O(1)", "O(n)", "(n - k + 1)", "Invariant"):
        check(needle in comment, f"comment mentions {needle}")
    b = run([git, "show", f"{BEFORE_COMMIT}:{REL}/{example}"], REPO)
    check(b.returncode == 0, f"before version found at commit {BEFORE_COMMIT}")
    check(code_only(b.stdout) == code_only(ref), "code is unchanged apart from comments")

    results = {"task": "R07-T005", "tool_versions": versions,
               "tests_toml": {"entries": len(toml), "enabled": enabled}, "comment": comment}

    with tempfile.TemporaryDirectory() as tmp:
        copy = Path(tmp) / "largest-series-product"
        shutil.copytree(EXERCISE, copy)  # includes .meta and .docs

        stub_run = run([jq, "-r", "-f", stub], copy, env, stdin='{"digits": "29", "span": 2}')
        check(stub_run.returncode != 0, "learner stub is still unsolved (exits non-zero)")

        # ---- full test suite ---------------------------------------------------
        (copy / stub).write_text(ref)
        r = run([bats, "--tap", tests], copy, {**env, "BATS_RUN_SKIPPED": "true"})
        cases = [{"name": m[2], "passed": m[1] == "ok"}
                 for m in re.finditer(r"^(ok|not ok) \d+ (.*)$", r.stdout, re.M)]
        passed = sum(c["passed"] for c in cases)
        check(r.returncode == 0, f"bats exit code 0 (got {r.returncode})")
        check(len(cases) > 0, f"executed {len(cases)} cases (a zero-test run fails)")
        check(len(cases) == enabled, f"executed cases == enabled cases in tests.toml ({enabled})")
        check(passed == len(cases), f"{passed}/{len(cases)} cases pass against the reference")
        for name in NAMED:
            c = next((c for c in cases if c["name"] == name), None)
            check(c is not None and c["passed"], f"named case passes: {name}")

        v = run([bash, str(REPO / "bin/validate_one_exercise"), str(copy)], REPO, env)
        check(v.returncode == 0, f"bin/validate_one_exercise exit code 0 (got {v.returncode})")

        # ---- the three programs that are timed ---------------------------------
        check(ref.count(MAIN_START) == 1, "reference splits into guards and main work")
        check(ref.count(PRODUCT_TAIL) == 1, "reference has one product/max tail to instrument")
        programs = {"startup": ".span",
                    "guards": ref.split(MAIN_START)[0] + "\n| .span",
                    "full": ref}
        for name, text in programs.items():
            (copy / f"{name}.jq").write_text(text)
        (copy / "count.jq").write_text(ref.replace(
            PRODUCT_TAIL, "| length\n  ]\n| {windows: length, multiplications: add}"))

        measurements = []
        for n in SIZES:
            inp = make_input(n)
            path = copy / f"input-{n}.json"
            path.write_text(json.dumps(inp))
            row = {"n": n, "k": SPAN, "seed": SEED,
                   "sha256": hashlib.sha256(path.read_bytes()).hexdigest()}

            # The input must satisfy the specification.
            valid = re.fullmatch(r"[0-9]*", inp["digits"]) is not None and 0 <= SPAN <= n
            check(valid, f"n={n}: input is valid (ASCII digits only, 0 <= k <= n)")

            # Correctness is asserted before any timing.
            expected = largest_product(inp["digits"], SPAN)
            out = run([jq, "-r", "-f", "full.jq", path.name], copy, env)
            actual = out.stdout.strip()
            check(out.returncode == 0 and actual == str(expected),
                  f"n={n}: expected {expected}, actual {actual}")
            g = run([jq, "-r", "-f", "guards.jq", path.name], copy, env)
            check(g.returncode == 0 and g.stdout.strip() == str(SPAN), f"n={n}: guards pass on the input")

            cnt = run([jq, "-c", "-f", "count.jq", path.name], copy, env)
            counts = json.loads(cnt.stdout) if cnt.returncode == 0 else {}
            want = {"windows": n - SPAN + 1, "multiplications": (n - SPAN + 1) * SPAN}
            check(counts == want, f"n={n}: operation counts {counts} == {want}")
            row.update({"expected": expected, "actual": actual, "operations": counts})

            # Timing: interleave the three programs, REPS runs each, take medians.
            times = {name: [] for name in programs}
            for _ in range(REPS):
                for name in programs:
                    t0 = time.perf_counter()
                    p = subprocess.run([jq, "-r", "-f", f"{name}.jq", path.name], cwd=copy, env=env,
                                       stdin=subprocess.DEVNULL, capture_output=True)
                    times[name].append((time.perf_counter() - t0) * 1000)
                    if p.returncode != 0:
                        check(False, f"n={n}: timed run of {name} exits 0 (got {p.returncode})")
            med = {name: round(statistics.median(t), 2) for name, t in times.items()}
            row.update({"runs_ms": {k: [round(x, 2) for x in t] for k, t in times.items()},
                        "median_ms": med,
                        "validation_ms": round(med["guards"] - med["startup"], 2),
                        "main_work_ms": round(med["full"] - med["guards"], 2)})
            measurements.append(row)
            if n == SIZES[0]:
                inputs_dir = HERE / "inputs"
                inputs_dir.mkdir(exist_ok=True)
                shutil.copy(path, inputs_dir / path.name)

    check(len(measurements) == 3 and all(len(m["runs_ms"]["full"]) >= 5 for m in measurements),
          f"3 input sizes measured, {REPS} runs each (at least 5)")
    check(measurements[-1]["main_work_ms"] > measurements[0]["main_work_ms"],
          "main work grows from n=1,000 to n=100,000")

    print("\n     n   startup    guards      full   validation   main work   (median ms)")
    for m in measurements:
        d = m["median_ms"]
        print(f"{m['n']:>6} {d['startup']:>9} {d['guards']:>9} {d['full']:>9} "
              f"{m['validation_ms']:>12} {m['main_work_ms']:>11}")

    results.update({"executed_cases": len(cases), "passed_cases": passed, "cases": cases,
                    "input_size": "n = number of characters in .digits; k = .span = 13",
                    "repetitions": REPS, "measurements": measurements})
    return finish(results, len(cases))


def finish(results, executed=0):
    results["failures"] = failures
    (HERE / "results.json").write_text(json.dumps(results, indent=2) + "\n")
    print(f"\nExecuted {executed} cases; {len(failures)} failed assertion(s).")
    print(f"Evidence written to {HERE / 'results.json'}")
    return 1 if failures else 0


if __name__ == "__main__":
    sys.exit(main())
