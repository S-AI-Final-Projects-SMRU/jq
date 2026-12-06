# pig-latin: isolated test runner

`tools/course_checks/r07-t009.py` runs the pig-latin tests against the
reference solution without touching the learner's files.

## Command

From the repository root:

    python3 tools/course_checks/r07-t009.py

Example output:

    workdir: /var/folders/.../r07-t009-abc123
    executed 23, passed 23, failed 0
    exercise files unchanged: True; temp dir removed: True

Options:

| Option | Effect |
|---|---|
| `--reference FILE` | Test another implementation instead of `.meta/example.jq` |
| `--filter REGEX` | Only run tests whose name matches (passed to `bats --filter`) |
| `--exercise DIR` | Another exercise directory (default `exercises/practice/pig-latin`) |
| `--json` | Print a JSON report (counts, failed test names, temp dir, hashes check) |

For example, to run just the three "word beginning with a / e / i" cases:

    python3 tools/course_checks/r07-t009.py --filter 'word beginning with [aei]$'

## Requirements

- Python 3.9 or later (standard library only)
- `jq` on `PATH` (the track uses 1.8)
- `bats` (bats-core) on `PATH`

`bin/validate_one_exercise`, which the course check also runs, additionally
needs bash 4 or later and GNU grep (`ggrep` on macOS).

## What it does

1. Reads `.meta/config.json` and takes `files.solution[0]` (stub
   `pig-latin.jq`), `files.test[0]` (`test-pig-latin.bats`) and
   `files.example[0]` (`.meta/example.jq`).
2. Hashes every file in the exercise directory with SHA-256.
3. Copies the exercise, `.meta` and `.docs` included, into a new temporary
   directory, and copies the reference over the stub **in the copy only**.
4. Runs `bats --tap test-pig-latin.bats` there with `BATS_RUN_SKIPPED=true`,
   so the tests that are normally skipped also run, and counts the `ok` and
   `not ok` lines.
5. Removes the temporary directory (`tempfile.TemporaryDirectory`). This also
   happens after a failure, Ctrl-C, or SIGTERM: SIGTERM is turned into an
   exception so the cleanup code still runs. bats is started in its own
   process group, and on an interrupt the whole group is killed. Otherwise
   bats's helper processes could keep running on the deleted copy (this
   was seen once while testing an earlier version).
6. Hashes the exercise again. If anything changed, the run is a setup error.

The learner stub `pig-latin.jq` is never written. It stays
`"Remove this line and implement your solution" | halt_error`.

## Exit status

| Code | Meaning |
|---|---|
| 0 | At least one test ran, all passed, and the exercise files are unchanged |
| 1 | At least one test failed (or bats exited non-zero) |
| 2 | Zero tests ran, e.g. a `--filter` that matches nothing |
| 3 | Setup problem: missing tool or file, unreadable config, or exercise files changed |
| 130 / 143 | Interrupted by SIGINT / SIGTERM (temp dir still removed) |

A run that executes zero tests is **not** treated as a success.

## Verified behaviour

`python3 work/R07-T009/check.py` runs the runner five ways and hashes all 10
exercise files before and after each run:

| Run | Exit | Cases |
|---|---|---|
| Real reference | 0 | 23 executed, 23 passed (all 23 enabled cases in `tests.toml`) |
| Failing reference (`+ "ay"` changed to `+ "ya"`) | 1 | 23 executed, all failed |
| Empty selection (`--filter` with no match) | 2 | 0 executed |
| SIGINT while bats is running | 130 | (interrupted) |
| SIGTERM while bats is running | 143 | (interrupted) |

In every run the temporary directory was removed and the hashes were
unchanged. After the two interrupted runs, no bats process was still running.
