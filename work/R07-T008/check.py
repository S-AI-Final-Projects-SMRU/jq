#!/usr/bin/env python3
"""R07-T008 check: pascals-triangle config.json paths.

Run from the repo root:  python3 work/R07-T008/check.py

It never changes the working tree. All work happens in temporary copies.

  1. Run tools/course_checks/r07-t008.py on the real exercise: it must pass,
     and list solution, test and example.
  2. Copy the exercise (dotfiles too) to a temp dir; check the learner stub
     is still unsolved; put the reference in its place and run every test
     with Bats (named cases included); run bin/validate_one_exercise.
  3. Build three broken copies, each with one deliberate metadata fault, and
     check the checker rejects each FOR THE INTENDED REASON (its problem
     code and the role/path it names), not just with exit 1:
        missing-reference  .meta/example.jq deleted           -> missing-file, example
        missing-test       test-pascals-triangle.bats deleted -> missing-file, test
        outside-exercise   example = ../hello-world/...      -> outside-exercise, example
     In each copy also run bin/validate_one_exercise and record what it does.
  4. Check docs/maintenance/pascals-triangle.md names the real stub,
     reference and test paths, marks the test file as generated, and gives
     the validation command.
  5. Save inputs, expected vs actual and tool versions to
     work/R07-T008/results.json. Exit 1 if any assertion fails.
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
REL = "exercises/practice/pascals-triangle"
EXERCISE = REPO / REL
CHECKER = REPO / "tools/course_checks/r07-t008.py"
DOC = REPO / "docs/maintenance/pascals-triangle.md"
NAMED = ["zero rows", "single row", "two rows"]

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


def run_checker(exercise, env):
    r = run([sys.executable, str(CHECKER), str(exercise), "--json"], REPO, env)
    try:
        report = json.loads(r.stdout)
    except json.JSONDecodeError:
        report = {"ok": None, "files": [], "problems": [], "raw": r.stdout + r.stderr}
    return r.returncode, report


def main():
    jq, bash, bats, ggrep = (find_tool("jq", jq18), find_tool("bash", bash4),
                             find_tool("bats"), find_tool("ggrep"))
    for name, path in [("jq >= 1.8", jq), ("bash >= 4", bash), ("bats", bats), ("GNU grep (ggrep)", ggrep)]:
        check(path is not None, f"{name} is available")
    check(CHECKER.is_file(), f"checker exists: {CHECKER.relative_to(REPO)}")
    if failures:
        return finish({})

    env = {"PATH": ":".join(sorted({str(Path(p).parent) for p in (jq, bash, bats, ggrep)})) + ":/usr/bin:/bin",
           "HOME": str(Path.home())}
    versions = {"python": sys.version.split()[0],
                "jq": run([jq, "--version"], REPO).stdout.strip(),
                "bash": run([bash, "-c", "echo $BASH_VERSION"], REPO).stdout.strip(),
                "bats": run([bats, "--version"], REPO).stdout.strip(),
                "ggrep": run([ggrep, "--version"], REPO).stdout.splitlines()[0]}

    # ---- 1. the real config ----------------------------------------------------
    code, real = run_checker(EXERCISE, env)
    check(code == 0 and real["ok"] is True, f"real config passes the checker (exit {code}, problems {real['problems']})")
    roles = {f["role"] for f in real["files"] if f["ok"]}
    check({"solution", "test", "example"} <= roles, f"checker resolved solution, test and example ({sorted(roles)})")

    config = json.loads((EXERCISE / ".meta/config.json").read_text())
    stub, tests, example = (config["files"][k][0] for k in ("solution", "test", "example"))
    with open(EXERCISE / ".meta/tests.toml", "rb") as f:
        toml = tomllib.load(f)
    enabled = sum(1 for t in toml.values() if t.get("include", True))

    results = {"task": "R07-T008", "tool_versions": versions,
               "real_config": {"files": config["files"], "checker_exit": code, "report": real}}

    with tempfile.TemporaryDirectory() as tmp:
        tmp = Path(tmp)

        # ---- 2. reference against the tests -------------------------------------
        copy = tmp / "real" / "pascals-triangle"
        shutil.copytree(EXERCISE, copy)  # includes .meta and .docs
        stub_run = run([jq, "-c", "-f", stub], copy, env, stdin='{"count": 0}')
        check(stub_run.returncode != 0, "learner stub is still unsolved (exits non-zero)")
        v = run([bash, str(REPO / "bin/validate_one_exercise"), str(copy)], REPO, env)
        check(v.returncode == 0, f"bin/validate_one_exercise exit code 0 (got {v.returncode})")
        (copy / stub).write_text((EXERCISE / example).read_text())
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

        # ---- 3. three deliberately broken copies --------------------------------
        def missing_reference(d):
            (d / example).unlink()

        def missing_test(d):
            (d / tests).unlink()

        def outside_exercise(d):
            # A real file next to the exercise, so the only fault is the location.
            sibling = d.parent / "hello-world"
            sibling.mkdir()
            shutil.copy(d / example, sibling / "hello-world.jq")
            cfg = json.loads((d / ".meta/config.json").read_text())
            cfg["files"]["example"] = ["../hello-world/hello-world.jq"]
            (d / ".meta/config.json").write_text(json.dumps(cfg, indent=2) + "\n")

        fixtures = [
            ("missing-reference", missing_reference, "missing-file", "example", example),
            ("missing-test", missing_test, "missing-file", "test", tests),
            ("outside-exercise", outside_exercise, "outside-exercise", "example", "../hello-world/hello-world.jq"),
        ]
        fixture_results = []
        for name, breaker, want_code, want_role, want_path in fixtures:
            d = tmp / name / "pascals-triangle"
            shutil.copytree(EXERCISE, d)
            breaker(d)
            code, report = run_checker(d, env)
            got = [(p["code"], p["role"], p["path"]) for p in report["problems"]]
            check(code == 1, f"{name}: checker exits 1 (got {code})")
            check(got == [(want_code, want_role, want_path)],
                  f"{name}: rejected for the intended reason {want_code} {want_role} {want_path} (got {got})")
            val = run([bash, str(REPO / "bin/validate_one_exercise"), str(d)], REPO, env)
            last = (val.stderr.strip() or val.stdout.strip()).splitlines()[-1:] or [""]
            fixture_results.append({"fixture": name, "expected": [want_code, want_role, want_path],
                                    "checker_exit": code, "checker_problems": report["problems"],
                                    "validate_one_exercise_exit": val.returncode,
                                    "validate_one_exercise_last_line": last[0]})
            print(f"      bin/validate_one_exercise on {name}: exit {val.returncode} ({last[0]})")

        # What the track validator does with the same faults (documented, not graded):
        by = {f["fixture"]: f for f in fixture_results}
        check(by["missing-reference"]["validate_one_exercise_exit"] != 0
              and by["missing-test"]["validate_one_exercise_exit"] != 0,
              "bin/validate_one_exercise also rejects the two missing-file fixtures")
        check(by["outside-exercise"]["validate_one_exercise_exit"] == 0,
              "bin/validate_one_exercise accepts the outside-exercise fixture (the gap the checker closes)")

    # ---- 4. the maintenance document --------------------------------------------
    doc = DOC.read_text() if DOC.is_file() else ""
    check(bool(doc), f"{DOC.relative_to(REPO)} exists")
    for path in (f"{REL}/{stub}", f"{REL}/{example}", f"{REL}/{tests}", f"{REL}/.meta/config.json"):
        check(path in doc, f"doc names {path}")
    check(re.search(r"test-pascals-triangle\.bats`.*[Gg]enerated", doc) is not None,
          "doc marks the test file as generated")
    check("python3 tools/course_checks/r07-t008.py" in doc and "bin/validate_one_exercise" in doc,
          "doc gives the validation commands")

    results.update({"executed_cases": len(cases), "passed_cases": passed, "cases": cases,
                    "fixtures": fixture_results})
    return finish(results, len(cases))


def finish(results, executed=0):
    results["failures"] = failures
    (HERE / "results.json").write_text(json.dumps(results, indent=2) + "\n")
    print(f"\nExecuted {executed} cases; {len(failures)} failed assertion(s).")
    print(f"Evidence written to {HERE / 'results.json'}")
    return 1 if failures else 0


if __name__ == "__main__":
    sys.exit(main())
