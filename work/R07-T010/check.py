#!/usr/bin/env python3
"""R07-T010 check: resistor-color-trio contract examples in .docs/hints.md.

Run from the repo root:  python3 work/R07-T010/check.py

It never changes the working tree. All work happens in temporary copies.

  1. Read .meta/config.json for the solution, test and example paths.
     Copy the exercise (dotfiles too) to a temp dir; check the learner stub
     is still unsolved; put the reference in its place and run every test
     with Bats (named cases included); run bin/validate_one_exercise.
  2. The issue names "Orange and orange and black", ": ;" (an empty entry)
     and "Blue and grey and brown". The two real names must be tests in
     tests.toml; every test name is non-empty, so the empty entry is not a
     test and none is invented.
  3. "Worked examples" table in .docs/hints.md: for each row, the test
     name, `colors` and output must equal that test's input and expected
     output in the .bats file, and the reference must print the same.
  4. "What each test requires" table: it covers EVERY test exactly once; for
     each row the `colors`, number and output equal that test's input and
     expected output, and the number is computed from the colors. The
     sentence listing which numbers get which unit is recomputed from the
     tests. The hint must not state a prefix rule the tests do not show
     (no "multiple of", no "only used").
  5. Micro-examples (a ```sh jq command followed by its ```text output) are
     run and compared with the published text. Key order: swapping the keys
     gives an object that is EQUAL as JSON but fails the tests.
  6. "Not specified": no test uses an unknown color, a wrong-case color or
     fewer than 3 colors, and no test has a number above 1000 that is not a
     multiple of 1000. The reference's behavior on such inputs is recorded.
  7. Save inputs, expected vs actual and tool versions to
     work/R07-T010/results.json. Exit 1 if any assertion fails.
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
REL = "exercises/practice/resistor-color-trio"
EXERCISE = REPO / REL
NAMED = ["Orange and orange and black", "Blue and grey and brown"]
ISSUE_BLANK = ":"          # the issue lists ": ;" between the two names
COLORS = ["black", "brown", "red", "orange", "yellow", "green", "blue", "violet", "grey", "white"]
SCALE = {"ohms": 1, "kiloohms": 10**3, "megaohms": 10**6, "gigaohms": 10**9}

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


def bats_cases(text):
    """name -> (input object, expected object) for each @test in the file."""
    pattern = re.compile(r"@test '(.*?)' \{.*?<< 'END_INPUT'\n(.*?)\nEND_INPUT.*?expected='(.*?)'\n\s*assert_equal", re.S)
    return {m[1]: (json.loads(m[2]), json.loads(m[3])) for m in pattern.finditer(text)}


def section(text, title):
    m = re.search(rf"^## {re.escape(title)}\n(.*?)(?=^## |\Z)", text, re.S | re.M)
    return m[1] if m else ""


def table_rows(block):
    rows = [[c.strip() for c in l.strip().strip("|").split("|")]
            for l in block.splitlines() if l.strip().startswith("|")]
    return rows[2:]  # drop the header and the --- separator


def code(cell):
    m = re.search(r"`(.*?)`", cell)
    return m[1] if m else None


def number_of(colors):
    d = [COLORS.index(c) for c in colors[:3]]
    return (10 * d[0] + d[1]) * 10 ** d[2]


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
    with open(EXERCISE / ".meta/tests.toml", "rb") as f:
        toml = tomllib.load(f)
    descriptions = [t["description"] for t in toml.values()]
    enabled = sum(1 for t in toml.values() if t.get("include", True))
    reference = (EXERCISE / example).read_text()
    hints_path = EXERCISE / ".docs/hints.md"
    hints = hints_path.read_text() if hints_path.is_file() else ""

    check(bool(hints), "exercise has .docs/hints.md")
    check(all(d.strip() for d in descriptions) and ISSUE_BLANK not in descriptions,
          "every test name is non-empty: the issue's empty ': ;' entry is not a test and none was invented")
    for name in NAMED:
        check(name in descriptions, f"issue case is a test in tests.toml: {name}")

    results = {"task": "R07-T010", "tool_versions": versions,
               "tests_toml": {"entries": len(toml), "enabled": enabled},
               "issue_cases": {"named": NAMED, "empty_entry": ": ;", "note": "the empty entry matches no test"}}

    with tempfile.TemporaryDirectory() as tmp:
        copy = Path(tmp) / "resistor-color-trio"
        shutil.copytree(EXERCISE, copy)  # includes .meta and .docs

        stub_run = run([jq, "-r", "-f", stub], copy, env, stdin='{"colors": ["orange","orange","black"]}')
        check(stub_run.returncode != 0, "learner stub is still unsolved (exits non-zero)")

        # ---- reference against the tests -----------------------------------------
        (copy / stub).write_text(reference)
        code_, cases = run_bats(bats, tests, copy, env)
        passed = sum(c["passed"] for c in cases)
        check(code_ == 0, f"bats exit code 0 (got {code_})")
        check(len(cases) > 0, f"executed {len(cases)} cases (a zero-test run fails)")
        check(len(cases) == enabled, f"executed cases == enabled cases in tests.toml ({enabled})")
        check(passed == len(cases), f"{passed}/{len(cases)} cases pass against the reference")
        for name in NAMED:
            c = next((c for c in cases if c["name"] == name), None)
            check(c is not None and c["passed"], f"named case passes: {name}")
        v = run([bash, str(REPO / "bin/validate_one_exercise"), str(copy)], REPO, env)
        check(v.returncode == 0, f"bin/validate_one_exercise exit code 0 (got {v.returncode})")

        bats_text = (EXERCISE / tests).read_text()
        by_name = bats_cases(bats_text)
        check(len(by_name) == enabled, f"parsed {len(by_name)} inputs/outputs from the .bats file")

        def ref_output(colors):
            r = run([jq, "-c", "-f", stub], copy, env, stdin=json.dumps({"colors": colors}))
            return r.returncode, r.stdout.strip(), r.stderr.strip()

        # ---- worked examples table ---------------------------------------------------
        worked = []
        rows = table_rows(section(hints, "Worked examples"))
        check(len(rows) == len(NAMED), f"worked-examples table has {len(rows)} rows (one per named case)")
        for row in rows:
            name, colors_cell, digits, zeros, number, output_cell = row[:6]
            test = by_name.get(name)
            check(test is not None, f"worked example row is a real test: {name}")
            if test is None:
                continue
            colors, expected = test
            published_colors = json.loads(code(colors_cell))
            published_out = json.loads(code(output_cell))
            check(published_colors == colors["colors"], f"{name}: published colors equal the test input {colors['colors']}")
            check(published_out == expected, f"{name}: published output equals the test's expected {expected}")
            rc, out, err = ref_output(published_colors)
            check(rc == 0 and json.loads(out) == published_out, f"{name}: reference prints {out}")
            n = number_of(published_colors)
            check(str(n) == number.strip(), f"{name}: number column {number.strip()} == computed {n}")
            worked.append({"test": name, "colors": published_colors, "expected": expected,
                           "published": published_out, "reference_output": out, "number": n})

        # ---- "What each test requires" table ------------------------------------
        table = []
        rows = table_rows(section(hints, "What each test requires"))
        check(len(rows) == enabled, f"requirements table has {len(rows)} rows, one per enabled test ({enabled})")
        check(sorted(r[0] for r in rows) == sorted(by_name), "the table covers every test exactly once")
        for name, colors_cell, number, output_cell, note in (r[:5] for r in rows):
            test = by_name.get(name)
            if test is None:
                check(False, f"table row is a real test: {name}")
                continue
            colors, expected = test
            n = number_of(colors["colors"])
            check(json.loads(code(colors_cell)) == colors["colors"], f"{name}: colors equal the test input")
            check(number.strip() == str(n), f"{name}: number {number.strip()} == computed {n}")
            check(json.loads(code(output_cell)) == expected, f"{name}: output equals the test's expected {expected}")
            rc, out, err = ref_output(colors["colors"])
            check(rc == 0 and json.loads(out) == expected, f"{name}: reference prints {out}")
            table.append({"test": name, "colors": colors["colors"], "number": n, "expected": expected,
                          "reference_output": out})
        # The sentence that lists which numbers get which unit.
        groups = {}
        for name, (colors, expected) in by_name.items():
            groups.setdefault(expected["unit"], []).append(number_of(colors["colors"]))
        for unit, numbers in groups.items():
            m = re.search(rf"`{unit}`\s+for\s+(?:the numbers\s+)?([\d, and]+?)(?:,\s+`|\.|\s+and\s+`)", hints)
            listed = sorted(int(x) for x in re.findall(r"\d+", m[1])) if m else None
            check(listed == sorted(numbers), f"unit sentence: `{unit}` for {sorted(numbers)} (hint lists {listed})")
        check("multiple of" not in hints and "only used" not in hints,
              "hint states no prefix rule the tests do not show (no 'multiple of', no 'only used')")
        check("6800" in section(hints, "What the exercise does not specify"),
              "6800 appears in the 'does not specify' section")
        check("6800" not in section(hints, "What each test requires") and "6800" not in section(hints, "Worked examples"),
              "6800 is not presented as a tested or explained value")
        decision = table

        # ---- micro-examples ---------------------------------------------------------
        examples = []
        pairs = re.findall(r"```sh\n(.*?)\n```\s*```text\n(.*?)\n```", hints, re.S)
        check(len(pairs) == 2, f"hint has 2 runnable micro-examples (found {len(pairs)})")
        for command, published in pairs:
            argv = shlex.split(command)
            r = run([jq, *argv[1:]], copy, env)
            check(argv[0] == "jq" and r.returncode == 0 and r.stdout.strip() == published.strip(),
                  f"micro-example output equals the published text: {command}")
            examples.append({"command": command, "published": published, "actual": r.stdout.strip()})
        check("```jq" not in hints, "no jq solution code block in the hint")

        # ---- key order -------------------------------------------------------------
        swapped = reference.replace("{value, unit: (", "{unit: (").replace('[.idx] + $unit)};', '[.idx] + $unit), value};')
        check(swapped != reference and "unit: (" in swapped, "swapped-key variant of the reference was built")
        (copy / "swapped.jq").write_text(swapped)
        sample = json.dumps({"colors": ["orange", "orange", "black"]})
        a = run([jq, "-c", "-f", stub], copy, env, stdin=sample).stdout.strip()
        b = run([jq, "-c", "-f", "swapped.jq"], copy, env, stdin=sample).stdout.strip()
        equal = run([jq, "-n", "-e", f"({a}) == ({b})"], copy, env).returncode == 0
        check(equal and a != b, f"swapped keys: equal as JSON values ({a} vs {b}) but different text")
        (copy / stub).write_text(swapped)
        code_s, cases_s = run_bats(bats, tests, copy, env)
        failed_s = [c["name"] for c in cases_s if not c["passed"]]
        check(code_s != 0 and set(NAMED) <= set(failed_s),
              f"swapped keys: Bats fails, including both named cases ({len(failed_s)} of {len(cases_s)} fail)")
        (copy / stub).write_text(reference)

        # ---- what is not specified --------------------------------------------------
        inputs = [inp["colors"] for inp, _ in by_name.values()]
        check(all(len(c) >= 3 and all(x in COLORS for x in c) for c in inputs),
              "no test uses an unknown color, a wrong-case color or fewer than 3 colors")
        check(all(number_of(c) < 1000 or number_of(c) % 1000 == 0 for c in inputs),
              "no test number is above 1000 without being a whole number of thousands (so 6800-like values are untested)")
        unspecified = []
        for label, colors in (("unknown color", ["pink", "orange", "black"]),
                              ("wrong case", ["Orange", "orange", "black"]),
                              ("fewer than 3 colors", ["orange", "orange"]),
                              ("6800 (not a whole number of thousands)", ["blue", "grey", "red"])):
            rc, out, err = ref_output(colors)
            unspecified.append({"case": label, "colors": colors, "exit": rc, "stdout": out, "stderr": err})
            print(f"      reference on {label}: exit {rc} {out or err}")
        check(unspecified[3]["stdout"] == '{"value":6800,"unit":"ohms"}',
              "reference prints 6800 ohms for blue-grey-red (the hint calls this unspecified)")

    results.update({"executed_cases": len(cases), "passed_cases": passed, "cases": cases,
                    "worked_examples": worked, "requirements_table": decision,
                    "micro_examples": examples, "unspecified_inputs": unspecified})
    return finish(results, len(cases))


def finish(results, executed=0):
    results["failures"] = failures
    (HERE / "results.json").write_text(json.dumps(results, indent=2) + "\n")
    print(f"\nExecuted {executed} cases; {len(failures)} failed assertion(s).")
    print(f"Evidence written to {HERE / 'results.json'}")
    return 1 if failures else 0


if __name__ == "__main__":
    sys.exit(main())
