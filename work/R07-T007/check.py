#!/usr/bin/env python3
"""R07-T007 check: raindrops jq-specific hint (stream cardinality).

Run from the repo root:  python3 work/R07-T007/check.py

It never changes the working tree. All work happens in temporary copies.

  1. Read .meta/config.json for the solution, test and example paths.
  2. Copy the exercise (dotfiles too) to a temp dir; check the learner stub
     is still unsolved; put the reference in its place and run every test
     with Bats (named cases included); run bin/validate_one_exercise.
  3. The construct the hint is about, `if ... then ... else . end`, is
     really in the reference (three "add a sound" steps plus the final one).
  4. Every micro-example in .docs/hints.md (a ```sh block with a jq command
     followed by a ```text block) is run, and its output must equal the
     published output exactly. There must be at least two (if vs select).
  5. The pitfall the hint describes is real in this exercise: replacing the
     Pling step (and then all three steps) of the reference with `select`
     gives empty output for exactly the inputs the hint lists, and the named
     tests fail.
  6. No jq snippet in the hint solves the exercise, and the manual links
     point at the jq 1.8 manual.
  7. Save inputs, expected vs actual and tool versions to
     work/R07-T007/results.json. Exit 1 if any assertion fails.
"""

import json
import re
import shlex
import shutil
import subprocess
import sys
import tempfile
import tomllib
from pathlib import Path

HERE = Path(__file__).resolve().parent
REPO = HERE.parents[1]
EXERCISE = REPO / "exercises/practice/raindrops"
NAMED = ["the sound for 1 is 1", "the sound for 3 is Pling", "the sound for 5 is Plang"]
STEP = re.compile(r'if \((\$n % \d == 0)\) then (\. \+ "\w+") else \. end')
PLING_STEP = 'if ($n % 3 == 0) then . + "Pling" else . end'
PROBE = [1, 3, 5, 15, 52, 105]
# What the hint says happens when steps use select instead of if/else:
HINT_EMPTY = {"one": {1, 5, 52}, "all": {1, 3, 5, 15, 52}}
MANUAL_LINKS = ["https://jqlang.org/manual/v1.8/#if-then-else-end",
                "https://jqlang.org/manual/v1.8/#select"]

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
    r = run([bats, "--tap", tests], cwd, {**env, "BATS_RUN_SKIPPED": "true"})
    cases = [{"name": m[2], "passed": m[1] == "ok"}
             for m in re.finditer(r"^(ok|not ok) \d+ (.*)$", r.stdout, re.M)]
    return r.returncode, cases


def micro_examples(hints):
    """(command, published output) for each ```sh block followed by a ```text block."""
    pattern = re.compile(r"```sh\n(.*?)\n```\s*```text\n(.*?)\n```", re.S)
    return [(m[1].strip(), m[2].strip()) for m in pattern.finditer(hints)]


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
    for rel in (stub, tests, example):
        check((EXERCISE / rel).is_file(), f"config.json path exists: {rel}")
    with open(EXERCISE / ".meta/tests.toml", "rb") as f:
        toml = tomllib.load(f)
    enabled = sum(1 for t in toml.values() if t.get("include", True))
    reference = (EXERCISE / example).read_text()

    # ---- the construct is really in the reference ------------------------------
    steps = STEP.findall(reference)
    check(len(steps) == 3, f"reference has 3 'if ... then . + sound else . end' steps (found {len(steps)})")
    check("else . end" in reference and "select(" not in reference,
          "reference uses if/else . (one output per step), not select")

    hints_path = EXERCISE / ".docs/hints.md"
    hints = hints_path.read_text() if hints_path.is_file() else ""
    check(bool(hints), "exercise has .docs/hints.md")
    check("if ... then ... else . end" in hints and "select" in hints,
          "hint names the construct used by the reference and the contrasting select")
    for link in MANUAL_LINKS:
        check(link in hints, f"hint links to the jq manual: {link}")

    results = {"task": "R07-T007", "tool_versions": versions,
               "tests_toml": {"entries": len(toml), "enabled": enabled},
               "construct": "if ... then ... else . end (exactly one output per pipeline step)"}

    with tempfile.TemporaryDirectory() as tmp:
        copy = Path(tmp) / "raindrops"
        shutil.copytree(EXERCISE, copy)  # includes .meta and .docs

        stub_run = run([jq, "-r", "-f", stub], copy, env, stdin='{"number": 1}')
        check(stub_run.returncode != 0, "learner stub is still unsolved (exits non-zero)")

        # ---- reference: full suite ------------------------------------------------
        (copy / stub).write_text(reference)
        code, cases = run_bats(bats, tests, copy, env)
        passed = sum(c["passed"] for c in cases)
        check(code == 0, f"bats exit code 0 (got {code})")
        check(len(cases) > 0, f"executed {len(cases)} cases (a zero-test run fails)")
        check(len(cases) == enabled, f"executed cases == enabled cases in tests.toml ({enabled})")
        check(passed == len(cases), f"{passed}/{len(cases)} cases pass against the reference")
        for name in NAMED:
            c = next((c for c in cases if c["name"] == name), None)
            check(c is not None and c["passed"], f"named case passes: {name}")
        v = run([bash, str(REPO / "bin/validate_one_exercise"), str(copy)], REPO, env)
        check(v.returncode == 0, f"bin/validate_one_exercise exit code 0 (got {v.returncode})")

        # ---- micro-examples: run them, compare with the published output -------
        examples = []
        found = micro_examples(hints)
        check(len(found) >= 2, f"hint has at least 2 runnable micro-examples (found {len(found)})")
        for command, published in found:
            argv = shlex.split(command)
            ok_shape = len(argv) == 3 and argv[0] == "jq" and argv[1].startswith("-")
            check(ok_shape, f"micro-example is a single jq command: {command}")
            if not ok_shape:
                continue
            r = run([jq, argv[1], argv[2]], copy, env)
            actual = r.stdout.strip()
            check(r.returncode == 0 and actual == published,
                  f"micro-example output: published {published}, actual {actual}")
            examples.append({"command": command, "published": published, "actual": actual,
                             "exit": r.returncode})
        if len(examples) >= 2:
            check(examples[0]["actual"] != examples[1]["actual"], "the two micro-examples give different results")

        # ---- the pitfall, on the real exercise ------------------------------------
        variants = {"one": reference.replace(PLING_STEP, 'select($n % 3 == 0) | . + "Pling"'),
                    "all": STEP.sub(r"select(\1) | \2", reference)}
        pitfall = {}
        for label, program in variants.items():
            check(program != reference and "select(" in program, f"select variant '{label}' was built")
            (copy / f"select_{label}.jq").write_text(program)
            outputs = {}
            for n in PROBE:
                r = run([jq, "-r", "-f", f"select_{label}.jq"], copy, env, stdin=json.dumps({"number": n}))
                outputs[n] = r.stdout.strip()
            empty = {n for n, out in outputs.items() if out == ""}
            check(empty == HINT_EMPTY[label],
                  f"select variant '{label}': empty output for {sorted(empty)} as the hint says")
            (copy / stub).write_text(program)
            code, vcases = run_bats(bats, tests, copy, env)
            failed = [c["name"] for c in vcases if not c["passed"]]
            check(code != 0 and "the sound for 1 is 1" in failed,
                  f"select variant '{label}': Bats fails, including 'the sound for 1 is 1' ({len(failed)} failed)")
            pitfall[label] = {"outputs": outputs, "empty_for": sorted(empty), "failed_tests": failed}

        # ---- no snippet in the hint solves the exercise --------------------------
        snippets = [shlex.split(c)[2] for c, _ in found if len(shlex.split(c)) == 3]
        snippets += re.findall(r"`([^`\n]{8,})`", hints)
        solving = []
        for s in snippets:
            (copy / stub).write_text(s)
            code, scases = run_bats(bats, tests, copy, env)
            if scases and all(c["passed"] for c in scases):
                solving.append(s)
        check(not solving, f"no snippet in hints.md solves the exercise ({len(snippets)} tried)")

    results.update({"executed_cases": len(cases), "passed_cases": passed, "cases": cases,
                    "micro_examples": examples, "select_pitfall": pitfall})
    return finish(results, len(cases))


def finish(results, executed=0):
    results["failures"] = failures
    (HERE / "results.json").write_text(json.dumps(results, indent=2) + "\n")
    print(f"\nExecuted {executed} cases; {len(failures)} failed assertion(s).")
    print(f"Evidence written to {HERE / 'results.json'}")
    return 1 if failures else 0


if __name__ == "__main__":
    sys.exit(main())
