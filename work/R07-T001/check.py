#!/usr/bin/env python3
"""R07-T001 check: all-your-base canonical cases.

Run from the repo root:  python3 work/R07-T001/check.py

What it does (without changing any file in the working tree):
  1. Reads .meta/config.json to find the solution, test and example files.
  2. Parses .meta/tests.toml and records included/excluded counts.
  3. Checks the 3 selected UUIDs exist and each has a `comment` rationale.
  4. Copies the whole exercise (dotfiles too) into a temp directory.
  5. In that copy only: checks the learner stub is still unsolved, then puts
     the reference (.meta/example.jq) in place of the stub and runs every
     test with Bats, counting passed cases.
  6. Runs bin/validate_one_exercise on the copy.
  7. Writes inputs, expected vs actual and tool versions to
     work/R07-T001/results.json. Exits 1 if any assertion fails.
"""

import json
import re
import shutil
import subprocess
import sys
import tempfile
import tomllib
from pathlib import Path

HERE = Path(__file__).resolve().parent          # work/R07-T001
REPO = HERE.parents[1]                          # repo root
EXERCISE = REPO / "exercises/practice/all-your-base"
VALIDATOR = REPO / "bin/validate_one_exercise"

SELECTED = {
    "5ce422f9-7a4b-4f44-ad29-49c67cb32d2c": "single bit one to decimal",
    "0cc3fea8-bb79-46ac-a2ab-5a2c93051033": "binary to single decimal",
    "f12db0f9-0d3d-42c2-b3ba-e38cb375a2b8": "single decimal to binary",
}
EXPECTED_INCLUDED = 21
EXPECTED_EXCLUDED = 0

failures = []


def check(condition, message):
    """Record a failed assertion instead of stopping at the first one."""
    print(("PASS  " if condition else "FAIL  ") + message)
    if not condition:
        failures.append(message)


def run(cmd, cwd, env=None, stdin=""):
    # Always pass stdin, otherwise jq would sit waiting for keyboard input.
    return subprocess.run(cmd, cwd=cwd, env=env, input=stdin, capture_output=True, text=True)


def find_tool(names, version_ok=None):
    """Return the first tool on PATH (or in Homebrew) that passes version_ok."""
    for name in names:
        for candidate in (shutil.which(name), f"/opt/homebrew/bin/{name}"):
            if candidate and Path(candidate).exists():
                if version_ok is None or version_ok(candidate):
                    return candidate
    return None


def bash_is_4_plus(path):
    out = run([path, "-c", "echo ${BASH_VERSINFO[0]}"], cwd=REPO).stdout.strip()
    return out.isdigit() and int(out) >= 4


def jq_is_1_8_plus(path):
    m = re.search(r"jq-(\d+)\.(\d+)", run([path, "--version"], cwd=REPO).stdout)
    return bool(m) and (int(m[1]), int(m[2])) >= (1, 8)


def main():
    # ---- tools -------------------------------------------------------------
    jq = find_tool(["jq"], jq_is_1_8_plus)
    bash = find_tool(["bash"], bash_is_4_plus)
    bats = find_tool(["bats"])
    ggrep = find_tool(["ggrep"])
    check(jq is not None, "jq >= 1.8 is available")
    check(bash is not None, "bash >= 4 is available (validator uses readarray)")
    check(bats is not None, "bats is available")
    check(ggrep is not None, "GNU grep (ggrep) is available")
    if failures:
        return finish({}, {}, [])

    # Put the right jq/ggrep/bats first on PATH for every child process.
    tool_dirs = {str(Path(t).parent) for t in (jq, bash, bats, ggrep)}
    env = {"PATH": ":".join(sorted(tool_dirs)) + ":/usr/bin:/bin", "HOME": str(Path.home())}
    versions = {
        "jq": run([jq, "--version"], REPO).stdout.strip(),
        "bash": run([bash, "-c", "echo $BASH_VERSION"], REPO).stdout.strip(),
        "bats": run([bats, "--version"], REPO).stdout.strip(),
        "ggrep": run([ggrep, "--version"], REPO).stdout.splitlines()[0],
        "python": sys.version.split()[0],
    }

    # ---- config.json -------------------------------------------------------
    config = json.loads((EXERCISE / ".meta/config.json").read_text())
    stub = config["files"]["solution"][0]
    tests = config["files"]["test"][0]
    example = config["files"]["example"][0]
    for rel in (stub, tests, example):
        check((EXERCISE / rel).is_file(), f"config.json path exists: {rel}")

    # ---- tests.toml --------------------------------------------------------
    try:
        with open(EXERCISE / ".meta/tests.toml", "rb") as f:
            toml = tomllib.load(f)
    except tomllib.TOMLDecodeError as e:
        check(False, f"tests.toml parses as TOML ({e})")
        return finish(versions, {}, [])
    check(True, "tests.toml parses as TOML")
    included = [u for u, c in toml.items() if c.get("include", True)]
    excluded = [u for u, c in toml.items() if not c.get("include", True)]
    counts = {"included": len(included), "excluded": len(excluded)}
    check(len(included) == EXPECTED_INCLUDED, f"included cases = {len(included)} (expected {EXPECTED_INCLUDED})")
    check(len(excluded) == EXPECTED_EXCLUDED, f"excluded cases = {len(excluded)} (expected {EXPECTED_EXCLUDED})")
    for uuid, name in SELECTED.items():
        case = toml.get(uuid, {})
        check(case.get("description") == name, f"{uuid[:8]} is '{name}'")
        check(len(case.get("comment", "")) > 20, f"{uuid[:8]} has a rationale comment")

    # ---- run tests in a temporary copy -------------------------------------
    cases = []
    with tempfile.TemporaryDirectory() as tmp:
        copy = Path(tmp) / "exercises/practice/all-your-base"
        shutil.copytree(EXERCISE, copy)  # copytree includes dotfiles (.meta, .docs)

        # The learner stub must still be unsolved: first test should fail.
        sample = '{"inputBase": 2, "digits": [1], "outputBase": 10}'
        stub_run = run([jq, "-c", "-f", stub], copy, env, stdin=sample)
        check(stub_run.returncode != 0, "learner stub is still unsolved (exits non-zero)")

        # Substitute the reference only in the copy.
        shutil.copy(copy / example, copy / stub)
        bats_run = run([bats, "--tap", tests], copy, {**env, "BATS_RUN_SKIPPED": "true"})
        print(bats_run.stdout)
        for line in bats_run.stdout.splitlines():
            m = re.match(r"(ok|not ok) \d+ (.*)", line)
            if m:
                cases.append({"name": m[2], "passed": m[1] == "ok"})
        passed = sum(c["passed"] for c in cases)
        check(bats_run.returncode == 0, f"bats exit code is 0 (got {bats_run.returncode})")
        check(len(cases) > 0, f"executed {len(cases)} cases (zero-test run fails)")
        check(len(cases) == len(included), f"executed cases ({len(cases)}) == included cases ({len(included)})")
        check(passed == len(cases), f"{passed}/{len(cases)} cases passed against the reference")

        # The 3 selected cases: record input, expected and actual output.
        for uuid, name in SELECTED.items():
            entry = next((c for c in cases if c["name"] == name), None)
            check(entry is not None and entry["passed"], f"selected case passed: {name}")
        details = selected_details(jq, copy / stub, env)

        # The track's own validator, run on the copy (it makes its own temp copy too).
        val = run([bash, str(VALIDATOR), str(copy)], REPO, env)
        print(val.stdout + val.stderr)
        check(val.returncode == 0, f"bin/validate_one_exercise exit code is 0 (got {val.returncode})")

    return finish(versions, counts, cases, details)


def selected_details(jq, solution, env):
    """Run the reference on the 3 selected inputs and compare to expected."""
    samples = {
        "single bit one to decimal": ({"inputBase": 2, "digits": [1], "outputBase": 10}, [1]),
        "binary to single decimal": ({"inputBase": 2, "digits": [1, 0, 1], "outputBase": 10}, [5]),
        "single decimal to binary": ({"inputBase": 10, "digits": [5], "outputBase": 2}, [1, 0, 1]),
    }
    out = []
    for name, (inp, expected) in samples.items():
        r = subprocess.run([jq, "-c", "-f", str(solution)], input=json.dumps(inp),
                           capture_output=True, text=True, env=env)
        actual = json.loads(r.stdout) if r.returncode == 0 else r.stderr.strip()
        check(actual == expected, f"{name}: expected {expected}, actual {actual}")
        out.append({"case": name, "input": inp, "expected": expected, "actual": actual})
    return out


def finish(versions, counts, cases, details=None):
    results = {
        "task": "R07-T001",
        "tool_versions": versions,
        "toml_counts_before_and_after": {"before": {"included": 21, "excluded": 0}, "after": counts},
        "executed_cases": len(cases),
        "passed_cases": sum(c["passed"] for c in cases),
        "selected_cases": details or [],
        "failures": failures,
    }
    (HERE / "results.json").write_text(json.dumps(results, indent=2) + "\n")
    print(f"\nExecuted {len(cases)} cases; {len(failures)} failed assertion(s).")
    print(f"Evidence written to {HERE / 'results.json'}")
    return 1 if failures else 0


if __name__ == "__main__":
    sys.exit(main())
