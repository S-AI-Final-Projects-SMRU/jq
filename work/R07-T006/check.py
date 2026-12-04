#!/usr/bin/env python3
"""R07-T006 check: nucleotide-count, reference vs an alternative approach.

Run from the repo root:  python3 work/R07-T006/check.py

It never changes the working tree. All work happens in temporary copies.

  1. Read .meta/config.json for the solution, test and example paths.
  2. Copy the exercise (dotfiles too) to a temp dir; check the learner stub
     is still unsolved.
  3. Run the full Bats suite twice in that copy: once with the reference
     (.meta/example.jq) in the stub's place, once with the alternative
     (work/R07-T006/alternative.jq). Both must pass every enabled case,
     including the three named cases. Run bin/validate_one_exercise.
  4. Check the alternative is a different approach, not a rename: the
     reference folds over characters (explode/implode, reduce, has); the
     alternative validates with test and counts with indices.
  5. Run both on extra inputs (worked example, invalid at the end,
     lowercase); outputs and exit codes must agree.
  6. Check .docs/hints.md: it has the approach-selection section and the
     "GATTACA" worked example, and no jq code block in it solves the
     exercise (each block is run against the full test suite).
  7. Measure both on 1,000,000-character strands (valid, fixed seed): the
     median of 5 runs and the peak memory of the jq process.
  8. Save inputs, expected vs actual, measurements and tool versions to
     work/R07-T006/results.json. Exit 1 if any assertion fails.
"""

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
EXERCISE = REPO / "exercises/practice/nucleotide-count"
ALTERNATIVE = HERE / "alternative.jq"
NAMED = [
    "empty strand",
    "can count one nucleotide in single-character input",
    "strand with repeated nucleotide",
]
EXTRA = ["GATTACA", "AAAAAAAAAX", "gattaca", "ACGU", "TTTT"]
BIG_N = 1_000_000
SEED = 6
REPS = 5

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


def peak_rss_mb(cmd, cwd, env):
    """Run cmd in a small Python wrapper and return the child's peak memory in MB."""
    unit = 1 if platform.system() == "Darwin" else 1024  # bytes on macOS, KB on Linux
    code = ("import resource,subprocess,sys;"
            "subprocess.run(sys.argv[1:],stdout=subprocess.DEVNULL,stderr=subprocess.DEVNULL);"
            "print(resource.getrusage(resource.RUSAGE_CHILDREN).ru_maxrss)")
    r = run([sys.executable, "-c", code, *cmd], cwd, env)
    return round(int(r.stdout.strip()) * unit / 1e6, 1)


def main():
    jq, bash, bats, ggrep = (find_tool("jq", jq18), find_tool("bash", bash4),
                             find_tool("bats"), find_tool("ggrep"))
    for name, path in [("jq >= 1.8", jq), ("bash >= 4", bash), ("bats", bats), ("GNU grep (ggrep)", ggrep)]:
        check(path is not None, f"{name} is available")
    check(ALTERNATIVE.is_file(), f"alternative exists: {ALTERNATIVE.relative_to(REPO)}")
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

    config = json.loads((EXERCISE / ".meta/config.json").read_text())
    stub, tests, example = (config["files"][k][0] for k in ("solution", "test", "example"))
    for rel in (stub, tests, example):
        check((EXERCISE / rel).is_file(), f"config.json path exists: {rel}")
    with open(EXERCISE / ".meta/tests.toml", "rb") as f:
        toml = tomllib.load(f)
    enabled = sum(1 for t in toml.values() if t.get("include", True))

    reference = (EXERCISE / example).read_text()
    alternative = ALTERNATIVE.read_text()
    code_lines = lambda t: [l for l in t.splitlines() if l.strip() and not l.lstrip().startswith("#")]

    # ---- different approach, not a rename -------------------------------------
    ref_ops = {"explode", "implode", "reduce", "has("}
    alt_ops = {"test(", "indices("}
    check(all(op in reference for op in ref_ops), f"reference folds over characters: uses {sorted(ref_ops)}")
    check(all(op in "\n".join(code_lines(alternative)) for op in alt_ops),
          f"alternative validates then counts: uses {sorted(alt_ops)}")
    check(not any(op in "\n".join(code_lines(alternative)) for op in ("explode", "implode", "has(")),
          "alternative does not split into characters or use has()")

    results = {"task": "R07-T006", "tool_versions": versions,
               "tests_toml": {"entries": len(toml), "enabled": enabled},
               "approaches": {"reference": "reduce over characters into {A,C,G,T}; has() rejects other characters",
                              "alternative": "test('^[ACGT]*$') once, then indices(letter) | length for each letter"}}

    with tempfile.TemporaryDirectory() as tmp:
        copy = Path(tmp) / "nucleotide-count"
        shutil.copytree(EXERCISE, copy)  # includes .meta and .docs

        stub_run = run([jq, "-c", "-f", stub], copy, env, stdin='{"strand": ""}')
        check(stub_run.returncode != 0, "learner stub is still unsolved (exits non-zero)")

        # ---- both implementations, same test suite -----------------------------
        suites = {}
        for label, program in (("reference", reference), ("alternative", alternative)):
            (copy / stub).write_text(program)
            code, cases = run_bats(bats, tests, copy, env)
            passed = sum(c["passed"] for c in cases)
            check(code == 0, f"{label}: bats exit code 0 (got {code})")
            check(len(cases) > 0, f"{label}: executed {len(cases)} cases (a zero-test run fails)")
            check(len(cases) == enabled, f"{label}: executed cases == enabled cases in tests.toml ({enabled})")
            check(passed == len(cases), f"{label}: {passed}/{len(cases)} cases pass")
            for name in NAMED:
                c = next((c for c in cases if c["name"] == name), None)
                check(c is not None and c["passed"], f"{label}: named case passes: {name}")
            suites[label] = cases
            if label == "reference":
                v = run([bash, str(REPO / "bin/validate_one_exercise"), str(copy)], REPO, env)
                check(v.returncode == 0, f"bin/validate_one_exercise exit code 0 (got {v.returncode})")

        # ---- extra inputs: both must agree --------------------------------------
        (copy / "reference.jq").write_text(reference)
        (copy / "alternative.jq").write_text(alternative)
        extra = []
        for strand in EXTRA:
            inp = json.dumps({"strand": strand})
            out = {}
            for label in ("reference", "alternative"):
                p = run([jq, "-c", "-f", f"{label}.jq"], copy, env, stdin=inp)
                out[label] = {"exit": p.returncode, "stdout": p.stdout.strip(), "stderr": p.stderr.strip()}
            check(out["reference"] == out["alternative"],
                  f"extra input {strand!r}: both give exit {out['reference']['exit']} "
                  f"{out['reference']['stdout'] or out['reference']['stderr']}")
            extra.append({"strand": strand, **out})

        # The split pitfall described in the hint.
        p = run([jq, "-c", "-n", '"" / "A" | length - 1'], copy, env)
        check(p.stdout.strip() == "-1", f'pitfall in hint: ("" / "A" | length - 1) is {p.stdout.strip()}')

        # ---- hints.md -------------------------------------------------------------
        hints_path = EXERCISE / ".docs/hints.md"
        hints = hints_path.read_text() if hints_path.is_file() else ""
        check(bool(hints), "exercise has .docs/hints.md")
        check("## Choosing an approach" in hints, "hints.md has the approach-selection section")
        check("GATTACA" in hints and "### Trade-off" in hints, "hints.md has the GATTACA worked example and a trade-off")
        blocks = re.findall(r"```jq\n(.*?)```", hints, re.S) + re.findall(r"`([^`\n]{12,})`", hints)
        solving = []
        for i, block in enumerate(blocks):
            (copy / stub).write_text(block)
            code, cases = run_bats(bats, tests, copy, env)
            if cases and all(c["passed"] for c in cases):
                solving.append(block)
        check(not solving, f"no code snippet in hints.md solves the exercise ({len(blocks)} snippets tried)")
        for line in code_lines(alternative):
            if len(line.strip()) > 30:
                check(line.strip() not in hints, f"alternative code line not copied into hints: {line.strip()[:40]}")

        # ---- measurements --------------------------------------------------------
        rng = random.Random(SEED)
        big = "".join(rng.choice("ACGT") for _ in range(BIG_N))
        inputs = {"valid": big, "invalid_at_end": "A" * (BIG_N - 1) + "X"}
        measurements = {}
        for kind, strand in inputs.items():
            path = copy / f"{kind}.json"
            path.write_text(json.dumps({"strand": strand}))
            row = {}
            outputs = set()
            for label in ("reference", "alternative"):
                cmd = [jq, "-c", "-f", f"{label}.jq", path.name]
                first = run(cmd, copy, env)
                outputs.add((first.returncode, first.stdout.strip(), first.stderr.strip()))
                times = []
                for _ in range(REPS):
                    t0 = time.perf_counter()
                    subprocess.run(cmd, cwd=copy, env=env, stdin=subprocess.DEVNULL, capture_output=True)
                    times.append(round((time.perf_counter() - t0) * 1000, 1))
                row[label] = {"runs_ms": times, "median_ms": statistics.median(times),
                              "peak_rss_mb": peak_rss_mb(cmd, copy, env)}
            check(len(outputs) == 1, f"n={BIG_N:,} {kind}: both give the same result before timing: {outputs.pop()[:2]}")
            if kind == "valid":
                want = {n: strand.count(n) for n in "ACGT"}
                got = json.loads(first.stdout) if first.returncode == 0 else None
                check(got == want, f"n={BIG_N:,} valid: counts match Python {want}")
            ratio = row["reference"]["median_ms"] / max(row["alternative"]["median_ms"], 0.1)
            row["reference_over_alternative"] = round(ratio, 1)
            measurements[kind] = row
        base = peak_rss_mb([jq, ".strand | length", "valid.json"], copy, env)

    check(measurements["valid"]["reference_over_alternative"] > 10,
          f"alternative is more than 10x faster on n={BIG_N:,} "
          f"({measurements['valid']['reference_over_alternative']}x)")

    print(f"\n n = {BIG_N:,}           reference           alternative     (median of {REPS}, peak memory)")
    for kind, row in measurements.items():
        r, a = row["reference"], row["alternative"]
        print(f" {kind:<16} {r['median_ms']:>8} ms {r['peak_rss_mb']:>6} MB   "
              f"{a['median_ms']:>8} ms {a['peak_rss_mb']:>6} MB")
    print(f" (jq reading the same input and printing its length: {base} MB)")

    results.update({"executed_cases": len(suites["reference"]),
                    "reference_cases": suites["reference"], "alternative_cases": suites["alternative"],
                    "extra_inputs": extra,
                    "measurements": {"n": BIG_N, "seed": SEED, "repetitions": REPS,
                                     "baseline_peak_rss_mb": base, **measurements}})
    return finish(results, len(suites["reference"]))


def finish(results, executed=0):
    results["failures"] = failures
    (HERE / "results.json").write_text(json.dumps(results, indent=2) + "\n")
    print(f"\nExecuted {executed} cases per implementation; {len(failures)} failed assertion(s).")
    print(f"Evidence written to {HERE / 'results.json'}")
    return 1 if failures else 0


if __name__ == "__main__":
    sys.exit(main())
