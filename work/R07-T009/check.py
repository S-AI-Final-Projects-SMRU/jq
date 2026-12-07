#!/usr/bin/env python3
"""R07-T009 check: the isolated pig-latin runner.

Run from the repo root:  python3 work/R07-T009/check.py

It never changes the working tree. Before and after EVERY run below, it
hashes every file in exercises/practice/pig-latin and checks they match.

  1. Read .meta/config.json for the stub, test and example paths; check the
     learner stub is still unsolved (in a temp copy).
  2. Run tools/course_checks/r07-t009.py in four situations and check its
     exit status, case counts and temp-dir cleanup:
        real reference         -> exit 0, executed == enabled cases (23), named cases pass
        failing reference      -> exit 1 (a mutant that appends "ya" instead of "ay")
        empty test selection   -> exit 2, executed 0 (bats --filter that matches nothing)
        interrupted (SIGINT,
        then SIGTERM)          -> non-zero exit, temp dir removed
  3. Run bin/validate_one_exercise on a temp copy of the exercise.
  4. Check docs/maintenance/pig-latin.md documents the command and tools.
  5. Save inputs, expected vs actual, hashes and tool versions to
     work/R07-T009/results.json. Exit 1 if any assertion fails.
"""

import hashlib
import json
import os
import re
import shutil
import signal
import subprocess
import sys
import tempfile
import time
import tomllib
from pathlib import Path

HERE = Path(__file__).resolve().parent
REPO = HERE.parents[1]
REL = "exercises/practice/pig-latin"
EXERCISE = REPO / REL
RUNNER = REPO / "tools/course_checks/r07-t009.py"
DOC = REPO / "docs/maintenance/pig-latin.md"
PREFIX = "ay is added to words that start with vowels:"
NAMED = [PREFIX + "word beginning with a", PREFIX + "word beginning with e", PREFIX + "word beginning with i"]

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


def hash_tree(root):
    return {str(p.relative_to(root)): hashlib.sha256(p.read_bytes()).hexdigest()
            for p in sorted(root.rglob("*")) if p.is_file()}


def run_runner(args, env):
    r = run([sys.executable, str(RUNNER), "--json", *args], REPO, env)
    try:
        report = json.loads(r.stdout)
    except json.JSONDecodeError:
        report = {"raw": r.stdout + r.stderr}
    return r.returncode, report


def interrupt_runner(sig, env):
    """Start the runner, wait until bats is running in its temp copy, send sig."""
    p = subprocess.Popen([sys.executable, str(RUNNER)], cwd=REPO, env=env, stdin=subprocess.DEVNULL,
                         stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True)
    first = p.stdout.readline().strip()           # "workdir: /tmp/r07-t009-..."
    workdir = Path(first.split("workdir: ", 1)[1]) if first.startswith("workdir: ") else None
    started = False
    if workdir is not None:
        stub_copy = workdir / "pig-latin" / "pig-latin.jq"
        for _ in range(200):                       # up to 10 s
            if stub_copy.is_file() and "halt_error" not in stub_copy.read_text(errors="ignore"):
                started = True                     # reference copied in: bats is starting
                break
            time.sleep(0.05)
        time.sleep(0.3)
    p.send_signal(sig)
    rest, _ = p.communicate(timeout=60)
    time.sleep(0.5)
    # No bats process may still be running on the (deleted) temp copy.
    ps = subprocess.run(["ps", "-axo", "pid=,command="], capture_output=True, text=True).stdout
    leftover = [l.strip() for l in ps.splitlines() if workdir is not None and str(workdir.name) in l]
    return {"signal": signal.Signals(sig).name, "exit": p.returncode, "workdir": str(workdir),
            "bats_started": started, "workdir_removed": workdir is not None and not workdir.exists(),
            "leftover_processes": leftover,
            "output": (first + "\n" + rest).strip().splitlines()[-4:]}


def main():
    jq, bash, bats, ggrep = (find_tool("jq", jq18), find_tool("bash", bash4),
                             find_tool("bats"), find_tool("ggrep"))
    for name, path in [("jq >= 1.8", jq), ("bash >= 4", bash), ("bats", bats), ("GNU grep (ggrep)", ggrep)]:
        check(path is not None, f"{name} is available")
    check(RUNNER.is_file(), f"runner exists: {RUNNER.relative_to(REPO)}")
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
    with open(EXERCISE / ".meta/tests.toml", "rb") as f:
        toml = tomllib.load(f)
    enabled = sum(1 for t in toml.values() if t.get("include", True))
    baseline = hash_tree(EXERCISE)
    hashes = {"baseline": baseline}

    def unchanged(label):
        same = hash_tree(EXERCISE) == baseline
        check(same, f"{label}: all {len(baseline)} exercise file hashes unchanged")
        hashes[label] = same

    results = {"task": "R07-T009", "tool_versions": versions,
               "tests_toml": {"entries": len(toml), "enabled": enabled}}

    with tempfile.TemporaryDirectory() as tmp:
        tmp = Path(tmp)
        copy = tmp / "pig-latin"
        shutil.copytree(EXERCISE, copy)
        stub_run = run([jq, "-r", "-f", stub], copy, env, stdin='{"phrase": "apple"}')
        check(stub_run.returncode != 0, "learner stub is still unsolved (exits non-zero)")

        v = run([bash, str(REPO / "bin/validate_one_exercise"), str(copy)], REPO, env)
        check(v.returncode == 0, f"bin/validate_one_exercise exit code 0 (got {v.returncode})")
        unchanged("after validate_one_exercise")

        # A failing reference: same code, but "ya" instead of "ay".
        reference = (EXERCISE / example).read_text()
        check(reference.count('+ "ay"') == 1, 'reference has one + "ay" to mutate')
        bad = tmp / "failing-reference.jq"
        bad.write_text(reference.replace('+ "ay"', '+ "ya"'))

        runs = {}

        # ---- real reference ----------------------------------------------------
        code, rep = run_runner([], env)
        check(code == 0, f"real reference: runner exits 0 (got {code})")
        check(rep.get("executed", 0) > 0, f"real reference: executed {rep.get('executed')} cases (a zero-test run fails)")
        check(rep.get("executed") == enabled, f"real reference: executed == enabled cases in tests.toml ({enabled})")
        check(rep.get("passed") == rep.get("executed") and not rep.get("failed"),
              f"real reference: {rep.get('passed')}/{rep.get('executed')} cases pass")
        cases_out = run([sys.executable, str(RUNNER), "--json", "--filter", "word beginning with [aei]$"], REPO, env)
        named_rep = json.loads(cases_out.stdout) if cases_out.returncode == 0 else {}
        check(named_rep.get("executed") == 3 and named_rep.get("passed") == 3,
              f"named cases (a, e, i) run and pass on their own ({named_rep.get('passed')}/{named_rep.get('executed')})")
        check(rep.get("workdir_removed") is True and not Path(rep.get("workdir", "/nonexistent-x")).exists(),
              "real reference: temp dir removed")
        unchanged("after real-reference run")
        runs["real_reference"] = {"expected_exit": 0, "exit": code, **{k: rep.get(k) for k in
                                  ("executed", "passed", "failed", "workdir", "workdir_removed", "files_unchanged")}}
        runs["named_cases_only"] = {"filter": "word beginning with [aei]$", "exit": cases_out.returncode,
                                    "executed": named_rep.get("executed"), "passed": named_rep.get("passed")}

        # ---- failing reference -------------------------------------------------
        code, rep = run_runner(["--reference", str(bad)], env)
        check(code == 1, f"failing reference: runner exits 1 (got {code})")
        check(rep.get("executed") == enabled and len(rep.get("failed", [])) > 0,
              f"failing reference: executed {rep.get('executed')}, failed {len(rep.get('failed', []))}")
        check(rep.get("workdir_removed") is True, "failing reference: temp dir removed")
        unchanged("after failing-reference run")
        runs["failing_reference"] = {"expected_exit": 1, "exit": code, "mutation": '+ "ay" -> + "ya"',
                                     **{k: rep.get(k) for k in ("executed", "passed", "failed", "workdir_removed")}}

        # ---- empty test selection ----------------------------------------------
        code, rep = run_runner(["--filter", "no test has this name"], env)
        check(code == 2, f"empty selection: runner exits 2 (got {code})")
        check(rep.get("executed") == 0, f"empty selection: executed {rep.get('executed')} cases")
        check(rep.get("workdir_removed") is True, "empty selection: temp dir removed")
        unchanged("after empty-selection run")
        runs["empty_selection"] = {"expected_exit": 2, "exit": code, "filter": "no test has this name",
                                   **{k: rep.get(k) for k in ("executed", "error", "workdir_removed")}}

        # ---- interrupted runs ----------------------------------------------------
        for sig in (signal.SIGINT, signal.SIGTERM):
            res = interrupt_runner(sig, env)
            name = res["signal"]
            check(res["bats_started"], f"{name}: signal sent while the runner was testing in its temp copy")
            check(res["exit"] not in (0, None), f"{name}: runner exits non-zero (got {res['exit']})")
            check(res["workdir_removed"], f"{name}: temp dir removed ({res['workdir']})")
            check(not res["leftover_processes"], f"{name}: no bats process left running ({res['leftover_processes']})")
            unchanged(f"after {name}")
            runs[f"interrupted_{name}"] = res

    # ---- the maintenance document --------------------------------------------
    doc = DOC.read_text() if DOC.is_file() else ""
    check(bool(doc), f"{DOC.relative_to(REPO)} exists")
    for needle in ("python3 tools/course_checks/r07-t009.py", "--reference", "--filter",
                   "jq", "bats", "Exit status"):
        check(needle in doc, f"doc mentions {needle}")

    results.update({"executed_cases": runs["real_reference"]["executed"], "runs": runs,
                    "learner_file_hashes": {"files": baseline,
                                            "unchanged_after": {k: v for k, v in hashes.items() if k != "baseline"}}})
    return finish(results, runs["real_reference"]["executed"] or 0)


def finish(results, executed=0):
    results["failures"] = failures
    (HERE / "results.json").write_text(json.dumps(results, indent=2) + "\n")
    print(f"\nExecuted {executed} cases; {len(failures)} failed assertion(s).")
    print(f"Evidence written to {HERE / 'results.json'}")
    return 1 if failures else 0


if __name__ == "__main__":
    sys.exit(main())
