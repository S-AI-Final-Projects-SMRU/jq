#!/usr/bin/env python3
"""R07-T002: pangram test-generation round trip check.

Run from anywhere:   python3 tools/course_checks/r07-t002.py [--out DIR]

It never changes the working tree. All work happens in temporary copies.

Steps
  1. Read .meta/config.json for the solution, test and example paths.
  2. From canonical-data.json + .meta/tests.toml, work out which cases the
     generator SHOULD emit (included, not replaced by a `reimplements` case).
  3. Regenerate test-pangram.bats in two fresh temporary copies with
     bin/test-generator, normalise the "# generated on <timestamp>" line,
     and compare: generation 1 vs generation 2, and generation 1 vs the
     committed file. Any other difference is a failure.
  4. Check every expected case appears in the generated file (nothing is
     silently dropped) and nothing extra appears.
  5. In another temporary copy: check the learner stub is still unsolved,
     substitute the reference, run all tests with Bats and count them.
  6. Run bin/validate_one_exercise on that copy.
  7. Write results.json (inputs, expected vs actual, versions) to --out.
Exits 1 if any assertion fails.

Requirements: Python 3.11+ with jinja2, jq 1.8+, bats, bash 4+, GNU grep,
and exercism/problem-specifications in
$XDG_CACHE_HOME/exercism/configlet/problem-specifications
(default ~/.cache/...), which is where bin/test-generator looks.
"""

import argparse
import difflib
import json
import os
import re
import shutil
import subprocess
import sys
import tempfile
import tomllib
from pathlib import Path

REPO = Path(__file__).resolve().parents[2]
NAME = "pangram"
REL = Path("exercises/practice") / NAME
EXERCISE = REPO / REL
NAMED = ["empty sentence", "perfect lower case", "only lower case"]
TIMESTAMP_RE = re.compile(r"^# generated on \S+$", re.MULTILINE)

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


def specs_dir():
    # Same lookup as bin/test-generator's problem_spec_dir().
    cache = os.getenv("XDG_CACHE_HOME", str(Path.home() / ".cache"))
    return Path(cache) / "exercism/configlet/problem-specifications"


def flatten(cases):
    for c in cases:
        if "cases" in c:
            yield from flatten(c["cases"])
        else:
            yield c


def expected_cases(specs):
    """Which canonical cases should end up in the generated test file, in order."""
    canonical = json.loads((specs / "exercises" / NAME / "canonical-data.json").read_text())
    with open(EXERCISE / ".meta/tests.toml", "rb") as f:
        toml = tomllib.load(f)
    replaced = {t["reimplements"] for t in toml.values()
                if t.get("include", True) and "reimplements" in t}
    rows, emitted = [], []
    for case in flatten(canonical["cases"]):
        uuid = case["uuid"]
        if uuid not in toml:
            status = "not listed in tests.toml"
        elif not toml[uuid].get("include", True):
            status = "excluded (include = false)"
        elif uuid in replaced:
            status = "replaced by a reimplements case"
        else:
            status = "generated"
            emitted.append(case)
        rows.append({"uuid": uuid, "description": case["description"], "status": status})
    included = sum(1 for t in toml.values() if t.get("include", True))
    return rows, emitted, {"toml_entries": len(toml), "toml_included": included,
                           "toml_excluded": len(toml) - included}


def generate(specs_cache, env):
    """Regenerate the test file in a fresh temp copy; return its text."""
    with tempfile.TemporaryDirectory() as tmp:
        root = Path(tmp)
        (root / "bin").mkdir()
        shutil.copy(REPO / "bin/test-generator", root / "bin")
        shutil.copytree(EXERCISE, root / REL)  # includes .meta and .docs
        config = json.loads((root / REL / ".meta/config.json").read_text())
        test_file = root / REL / config["files"]["test"][0]
        # The generator skips writing when only the timestamp would change,
        # so delete the copy's test file to force a real generation.
        test_file.unlink()
        r = run([sys.executable, "bin/test-generator", "--no-pull", NAME], root,
                {**env, "XDG_CACHE_HOME": str(specs_cache)})
        check(r.returncode == 0, f"bin/test-generator exit code 0 (got {r.returncode}) {r.stderr.strip()[-300:]}")
        return test_file.read_text() if test_file.exists() else ""


def normalise(text):
    return TIMESTAMP_RE.sub("# generated on <TIMESTAMP>", text)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--out", type=Path, help="directory for results.json and generated files")
    args = ap.parse_args()

    # ---- tools ---------------------------------------------------------------
    try:
        import jinja2
        jinja_version = jinja2.__version__
    except ImportError:
        jinja_version = None
    check(jinja_version is not None, "Python module jinja2 is installed (bin/test-generator needs it)")
    specs = specs_dir()
    check(specs.exists(), f"problem-specifications found at {specs}")
    jq, bash, bats, ggrep = (find_tool("jq", jq18), find_tool("bash", bash4),
                             find_tool("bats"), find_tool("ggrep"))
    for name, path in [("jq >= 1.8", jq), ("bash >= 4", bash), ("bats", bats), ("GNU grep (ggrep)", ggrep)]:
        check(path is not None, f"{name} is available")
    if failures:
        return finish(args.out, {})

    env = {"PATH": ":".join(sorted({str(Path(p).parent) for p in (jq, bash, bats, ggrep)})) + ":/usr/bin:/bin",
           "HOME": str(Path.home())}
    specs_commit = run(["git", "log", "-1", "--format=%H %cs"], specs).stdout.strip()
    versions = {"python": sys.version.split()[0], "jinja2": jinja_version,
                "jq": run([jq, "--version"], REPO).stdout.strip(),
                "bash": run([bash, "-c", "echo $BASH_VERSION"], REPO).stdout.strip(),
                "bats": run([bats, "--version"], REPO).stdout.strip(),
                "ggrep": run([ggrep, "--version"], REPO).stdout.splitlines()[0],
                "problem_specifications_commit": specs_commit or "unknown (not a git checkout)"}

    # ---- config.json ---------------------------------------------------------
    config = json.loads((EXERCISE / ".meta/config.json").read_text())
    stub, tests, example = (config["files"][k][0] for k in ("solution", "test", "example"))
    for rel in (stub, tests, example, ".meta/template.j2", ".meta/tests.toml"):
        check((EXERCISE / rel).is_file(), f"file exists: {REL / rel}")

    # ---- what should be generated -------------------------------------------
    mapping, emitted, counts = expected_cases(specs)
    expected_names = [c["description"] for c in emitted]

    # ---- two regenerations ---------------------------------------------------
    gen1 = generate(specs.parents[2], env)
    gen2 = generate(specs.parents[2], env)
    committed = (EXERCISE / tests).read_text()
    check(len(TIMESTAMP_RE.findall(gen1)) == 1, "generated file has exactly one '# generated on' line")
    check(normalise(gen1) == normalise(gen2), "generation 1 == generation 2 after timestamp normalisation")
    same_as_committed = normalise(gen1) == normalise(committed)
    check(same_as_committed, "generation == committed test-pangram.bats after timestamp normalisation")
    diff = [] if same_as_committed else list(difflib.unified_diff(
        normalise(committed).splitlines(), normalise(gen1).splitlines(), "committed", "generated", lineterm=""))
    for line in diff[:40]:
        print("      " + line)

    # ---- no case silently dropped -------------------------------------------
    generated_names = re.findall(r'^@test "(.*)" \{$', gen1, re.MULTILINE)
    check(generated_names == expected_names,
          f"generated @test names match expected cases in order ({len(generated_names)} vs {len(expected_names)})")
    for name in NAMED:
        check(name in generated_names, f"named case is generated: {name}")

    # ---- run the reference in a temp copy -----------------------------------
    cases, details = [], []
    with tempfile.TemporaryDirectory() as tmp:
        copy = Path(tmp) / REL
        shutil.copytree(EXERCISE, copy)
        stub_run = run([jq, "-r", "-f", stub], copy, env, stdin='{"sentence": ""}')
        check(stub_run.returncode != 0, "learner stub is still unsolved (exits non-zero)")

        shutil.copy(copy / example, copy / stub)
        b = run([bats, "--tap", tests], copy, {**env, "BATS_RUN_SKIPPED": "true"})
        for line in b.stdout.splitlines():
            m = re.match(r"(ok|not ok) \d+ (.*)", line)
            if m:
                cases.append({"name": m[2], "passed": m[1] == "ok"})
        passed = sum(c["passed"] for c in cases)
        check(b.returncode == 0, f"bats exit code 0 (got {b.returncode})")
        check(len(cases) > 0, f"executed {len(cases)} cases (a zero-test run fails)")
        check(len(cases) == len(expected_names), f"executed cases == expected cases ({len(expected_names)})")
        check(passed == len(cases), f"{passed}/{len(cases)} cases pass against the reference")

        # Expected vs actual for the three named cases, straight from canonical data.
        by_name = {c["description"]: c for c in emitted}
        for name in NAMED:
            case = by_name.get(name)
            if case is None:
                continue
            r = run([jq, "-r", "-f", stub], copy, env, stdin=json.dumps(case["input"]))
            actual = r.stdout.strip()
            expected = json.dumps(case["expected"])
            check(actual == expected, f"{name}: expected {expected}, actual {actual}")
            details.append({"case": name, "uuid": case["uuid"], "input": case["input"],
                            "expected": expected, "actual": actual})

        v = run([bash, str(REPO / "bin/validate_one_exercise"), str(copy)], REPO, env)
        check(v.returncode == 0, f"bin/validate_one_exercise exit code 0 (got {v.returncode})")

    results = {"task": "R07-T002", "tool_versions": versions, "tests_toml_counts": counts,
               "case_mapping": mapping, "generated_test_names": generated_names,
               "regeneration": {"gen1_equals_gen2": normalise(gen1) == normalise(gen2),
                                "gen_equals_committed": same_as_committed,
                                "normalisation": "'# generated on <ISO timestamp>' -> '# generated on <TIMESTAMP>'",
                                "diff_vs_committed": diff},
               "executed_cases": len(cases), "passed_cases": sum(c["passed"] for c in cases),
               "named_cases": details}
    if args.out:
        args.out.mkdir(parents=True, exist_ok=True)
        (args.out / "generated-1.bats").write_text(gen1)
        (args.out / "generated-2.bats").write_text(gen2)
    return finish(args.out, results, len(cases))


def finish(out, results, executed=0):
    results["failures"] = failures
    if out:
        out.mkdir(parents=True, exist_ok=True)
        (out / "results.json").write_text(json.dumps(results, indent=2) + "\n")
        print(f"Evidence written to {out}")
    print(f"\nExecuted {executed} cases; {len(failures)} failed assertion(s).")
    return 1 if failures else 0


if __name__ == "__main__":
    sys.exit(main())
