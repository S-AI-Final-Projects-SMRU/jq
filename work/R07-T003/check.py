#!/usr/bin/env python3
"""R07-T003 check: kindergarten-garden mutation test.

Run from the repo root:  python3 work/R07-T003/check.py

It never changes the working tree. All work happens in temporary copies.

  1. Read .meta/config.json for the solution, test and example paths.
  2. Copy the exercise (dotfiles too) to a temp dir; check the learner
     stub is still unsolved.
  3. ORIGINAL: put the reference in the stub's place, run every test with
     Bats. All must pass.
  4. MUTANT: make ONE semantic change to the reference (forget that each
     student owns 2 cups per row: `$offset * 2` -> `$offset`), run the same
     tests. The named case "partial garden:garden with two students"
     (c376fcc8) must fail. The mutant must differ in behaviour, not just
     formatting.
  5. Run original and mutant on the smallest rejecting input.
  6. Run bin/validate_one_exercise on the original copy.
  7. Save inputs, expected vs actual and tool versions to
     work/R07-T003/results.json. Exit 1 if any assertion fails.
"""

import json
import re
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path

HERE = Path(__file__).resolve().parent
REPO = HERE.parents[1]
EXERCISE = REPO / "exercises/practice/kindergarten-garden"

ORIGINAL_LINE = "map(.[$offset * 2:$offset * 2 + 2])"
MUTANT_LINE = "map(.[$offset:$offset + 2])"
NAMED = [
    "partial garden:garden with single student",
    "partial garden:different garden with single student",
    "partial garden:garden with two students",
]
REJECTING = "partial garden:garden with two students"   # uuid c376fcc8
SMALLEST = {"diagram": "VVCG\nVVRC", "student": "Bob"}  # 2 students = 4 cups per row
SMALLEST_EXPECTED = ["clover", "grass", "radishes", "clover"]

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


def run_bats(bats, tests, cwd, env):
    """Run the suite; return (exit code, list of {name, passed})."""
    r = run([bats, "--tap", tests], cwd, {**env, "BATS_RUN_SKIPPED": "true"})
    cases = []
    for line in r.stdout.splitlines():
        m = re.match(r"(ok|not ok) \d+ (.*)", line)
        if m:
            cases.append({"name": m[2], "passed": m[1] == "ok"})
    return r.returncode, cases


def main():
    jq, bash, bats, ggrep = (find_tool("jq", jq18), find_tool("bash", bash4),
                             find_tool("bats"), find_tool("ggrep"))
    for name, path in [("jq >= 1.8", jq), ("bash >= 4", bash), ("bats", bats), ("GNU grep (ggrep)", ggrep)]:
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

    config = json.loads((EXERCISE / ".meta/config.json").read_text())
    stub, tests, example = (config["files"][k][0] for k in ("solution", "test", "example"))
    reference = (EXERCISE / example).read_text()

    # ---- build the mutant ----------------------------------------------------
    check(reference.count(ORIGINAL_LINE) == 1, f"reference contains the mutation target: {ORIGINAL_LINE}")
    mutant = reference.replace(ORIGINAL_LINE, MUTANT_LINE)
    # A formatting-only change would be the same once whitespace is removed.
    check(re.sub(r"\s", "", mutant) != re.sub(r"\s", "", reference), "mutant is a real code change, not formatting")

    results = {"task": "R07-T003", "tool_versions": versions,
               "mutation": {"original": ORIGINAL_LINE, "mutant": MUTANT_LINE,
                            "assumption": "each student owns 1 column per row instead of 2"}}

    with tempfile.TemporaryDirectory() as tmp:
        copy = Path(tmp) / "kindergarten-garden"
        shutil.copytree(EXERCISE, copy)  # includes .meta and .docs

        stub_run = run([jq, "-c", "-f", stub], copy, env, stdin=json.dumps(SMALLEST))
        check(stub_run.returncode != 0, "learner stub is still unsolved (exits non-zero)")

        # ---- original --------------------------------------------------------
        (copy / stub).write_text(reference)
        code, orig_cases = run_bats(bats, tests, copy, env)
        passed = sum(c["passed"] for c in orig_cases)
        check(code == 0, f"original: bats exit code 0 (got {code})")
        check(len(orig_cases) > 0, f"original: executed {len(orig_cases)} cases (a zero-test run fails)")
        check(passed == len(orig_cases), f"original: {passed}/{len(orig_cases)} cases pass")
        for name in NAMED:
            c = next((c for c in orig_cases if c["name"] == name), None)
            check(c is not None and c["passed"], f"original passes named case: {name}")

        v = run([bash, str(REPO / "bin/validate_one_exercise"), str(copy)], REPO, env)
        check(v.returncode == 0, f"bin/validate_one_exercise exit code 0 (got {v.returncode})")

        orig_out = run([jq, "-c", "-f", stub], copy, env, stdin=json.dumps(SMALLEST)).stdout.strip()

        # ---- mutant ----------------------------------------------------------
        (copy / stub).write_text(mutant)
        code, mut_cases = run_bats(bats, tests, copy, env)
        killed = [c["name"] for c in mut_cases if not c["passed"]]
        check(code != 0, f"mutant: bats exits non-zero (got {code})")
        check(len(mut_cases) == len(orig_cases), f"mutant: same number of cases ran ({len(mut_cases)})")
        check(REJECTING in killed, f"mutant fails the named case: {REJECTING}")
        mut_out = run([jq, "-c", "-f", stub], copy, env, stdin=json.dumps(SMALLEST)).stdout.strip()

    # ---- smallest rejecting input -----------------------------------------
    expected = json.dumps(SMALLEST_EXPECTED, separators=(",", ":"))
    check(orig_out == expected, f"smallest input, original: expected {expected}, actual {orig_out}")
    check(mut_out != expected, f"smallest input, mutant: differs from expected (actual {mut_out})")

    results.update({
        "executed_cases": len(orig_cases),
        "original_passed": sum(c["passed"] for c in orig_cases),
        "mutant_failed_cases": killed,
        "mutant_survived_named_cases": [n for n in NAMED if n not in killed],
        "smallest_rejecting_input": {"test": REJECTING, "uuid": "c376fcc8-349c-446c-94b0-903947315757",
                                     "input": SMALLEST, "expected": expected,
                                     "original_actual": orig_out, "mutant_actual": mut_out},
    })
    return finish(results, len(orig_cases))


def finish(results, executed=0):
    results["failures"] = failures
    (HERE / "results.json").write_text(json.dumps(results, indent=2) + "\n")
    print(f"\nExecuted {executed} cases; {len(failures)} failed assertion(s).")
    print(f"Evidence written to {HERE / 'results.json'}")
    return 1 if failures else 0


if __name__ == "__main__":
    sys.exit(main())
