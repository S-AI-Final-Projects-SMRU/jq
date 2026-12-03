#!/usr/bin/env python3
"""R07-T004 check: armstrong-numbers ipow refactor.

Run from the repo root:  python3 work/R07-T004/check.py

It never changes the working tree. All work happens in temporary copies.

  1. Read .meta/config.json for the solution, test and example paths.
  2. Copy the exercise (dotfiles too) to a temp dir; check the learner stub
     is still unsolved.
  3. AFTER (the refactored reference): put it in the stub's place, run every
     test with Bats. All must pass, including the three named cases, and the
     number of executed cases must equal the enabled cases in tests.toml.
  4. Run bin/validate_one_exercise on that copy.
  5. BEFORE vs AFTER: take the reference from the pinned commit before the
     refactor (git show BEFORE_COMMIT:...). Run both on every enabled case
     input from the test file; outputs must be equal and match the expected
     value. Then run ipow alone from both on digits 0-9 and powers 0-10;
     results must be equal to each other and to digit ** power.
  6. Check the public interface did not change: same top-level defs, same
     main expression.
  7. Save inputs, expected vs actual and tool versions to
     work/R07-T004/results.json (plus before.jq). Exit 1 if any assertion
     fails.
"""

import json
import re
import shutil
import subprocess
import sys
import tempfile
import tomllib
from pathlib import Path

HERE = Path(__file__).resolve().parent
REPO = HERE.parents[1]
REL = "exercises/practice/armstrong-numbers"
EXERCISE = REPO / REL
BEFORE_COMMIT = "9b918b8"  # upstream main before R07-T004
NAMED = [
    "Zero is an Armstrong number",
    "Single-digit numbers are Armstrong numbers",
    "There are no two-digit Armstrong numbers",
]
MAIN_EXPR = ".number | armstrong_sum == ."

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


def bats_cases(text):
    """(name, input JSON text, expected output) for every @test in the file."""
    pattern = re.compile(r"@test '(.*?)' \{.*?<< 'END_INPUT'\n(.*?)\nEND_INPUT.*?expected=(\S+)", re.S)
    return [(m[1], m[2], m[3]) for m in pattern.finditer(text)]


def defs(program):
    return re.findall(r"^def (\w+)", program, re.M)


def without_main(program):
    """The reference with its main expression removed, so ipow can be called alone."""
    return program.replace(MAIN_EXPR, "")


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
                "ggrep": run([ggrep, "--version"], REPO).stdout.splitlines()[0]}

    # ---- config.json and tests.toml -------------------------------------------
    config = json.loads((EXERCISE / ".meta/config.json").read_text())
    stub, tests, example = (config["files"][k][0] for k in ("solution", "test", "example"))
    for rel in (stub, tests, example):
        check((EXERCISE / rel).is_file(), f"config.json path exists: {rel}")
    with open(EXERCISE / ".meta/tests.toml", "rb") as f:
        toml = tomllib.load(f)
    enabled = sum(1 for t in toml.values() if t.get("include", True))

    after = (EXERCISE / example).read_text()
    b = run([git, "show", f"{BEFORE_COMMIT}:{REL}/{example}"], REPO)
    check(b.returncode == 0, f"before version found at commit {BEFORE_COMMIT}")
    before = b.stdout
    (HERE / "before.jq").write_text(before)
    check(before != after, "the reference has been changed (before != after)")

    # ---- interface ---------------------------------------------------------------
    check(defs(before) == defs(after), f"same top-level defs before and after: {defs(after)}")
    check(after.count(MAIN_EXPR) == 1 and after.rstrip().endswith(MAIN_EXPR),
          f"main expression unchanged: {MAIN_EXPR}")

    results = {"task": "R07-T004", "tool_versions": versions, "before_commit": BEFORE_COMMIT,
               "tests_toml": {"entries": len(toml), "enabled": enabled}}

    with tempfile.TemporaryDirectory() as tmp:
        copy = Path(tmp) / "armstrong-numbers"
        shutil.copytree(EXERCISE, copy)  # includes .meta and .docs

        stub_run = run([jq, "-r", "-f", stub], copy, env, stdin='{"number": 0}')
        check(stub_run.returncode != 0, "learner stub is still unsolved (exits non-zero)")

        # ---- after: full test suite -------------------------------------------
        (copy / stub).write_text(after)
        r = run([bats, "--tap", tests], copy, {**env, "BATS_RUN_SKIPPED": "true"})
        cases = [{"name": m[2], "passed": m[1] == "ok"}
                 for m in re.finditer(r"^(ok|not ok) \d+ (.*)$", r.stdout, re.M)]
        passed = sum(c["passed"] for c in cases)
        check(r.returncode == 0, f"bats exit code 0 (got {r.returncode})")
        check(len(cases) > 0, f"executed {len(cases)} cases (a zero-test run fails)")
        check(len(cases) == enabled, f"executed cases == enabled cases in tests.toml ({enabled})")
        check(passed == len(cases), f"{passed}/{len(cases)} cases pass against the refactored reference")
        for name in NAMED:
            c = next((c for c in cases if c["name"] == name), None)
            check(c is not None and c["passed"], f"named case passes: {name}")

        v = run([bash, str(REPO / "bin/validate_one_exercise"), str(copy)], REPO, env)
        check(v.returncode == 0, f"bin/validate_one_exercise exit code 0 (got {v.returncode})")

        # ---- before vs after on every enabled case ------------------------------
        (copy / "before.jq").write_text(before)
        (copy / "after.jq").write_text(after)
        comparison = []
        for name, inp, expected in bats_cases((copy / tests).read_text()):
            out = {}
            for label in ("before", "after"):
                p = run([jq, "-r", "-f", f"{label}.jq"], copy, env, stdin=inp)
                out[label] = p.stdout.strip() if p.returncode == 0 else f"exit {p.returncode}: {p.stderr.strip()}"
            same = out["before"] == out["after"] == expected
            check(same, f"{name}: expected {expected}, before {out['before']}, after {out['after']}")
            comparison.append({"case": name, "input": json.loads(inp), "expected": expected, **out})
        check(len(comparison) == len(cases), f"compared {len(comparison)} cases before vs after")

        # ---- ipow alone: digits 0-9, powers 0-10 -------------------------------
        grid = "[range(0;10) as $d | range(0;11) as $p | ipow($d; $p)]"
        expected_grid = [d ** p for d in range(10) for p in range(11)]
        grids = {}
        for label, program in (("before", before), ("after", after)):
            p = run([jq, "-c", "-n", without_main(program) + grid], copy, env)
            grids[label] = json.loads(p.stdout) if p.returncode == 0 else None
            check(grids[label] == expected_grid, f"ipow {label}: digit ** power for digits 0-9, powers 0-10")
        check(grids["before"] == grids["after"], "ipow before == ipow after on all 110 inputs")

    results.update({"executed_cases": len(cases), "passed_cases": passed, "cases": cases,
                    "before_vs_after": comparison,
                    "ipow_grid": {"digits": "0-9", "powers": "0-10", "inputs": len(expected_grid),
                                  "before_equals_after": grids["before"] == grids["after"],
                                  "examples": {"ipow(5;1)": expected_grid[5 * 11 + 1],
                                               "ipow(1;2)": expected_grid[1 * 11 + 2],
                                               "ipow(9;7)": expected_grid[9 * 11 + 7]}}})
    return finish(results, len(cases))


def finish(results, executed=0):
    results["failures"] = failures
    (HERE / "results.json").write_text(json.dumps(results, indent=2) + "\n")
    print(f"\nExecuted {executed} cases; {len(failures)} failed assertion(s).")
    print(f"Evidence written to {HERE / 'results.json'}")
    return 1 if failures else 0


if __name__ == "__main__":
    sys.exit(main())
