# pascals-triangle: file roles and metadata check

## File roles

`exercises/practice/pascals-triangle/.meta/config.json` lists the exercise's
files under `files`. Each path there is **relative to the exercise
directory**.

| `files` role | Path | What it is | Who changes it |
|---|---|---|---|
| `solution` | `exercises/practice/pascals-triangle/pascals-triangle.jq` | Learner stub. Must stay unsolved (`halt_error`). | Hand |
| `test` | `exercises/practice/pascals-triangle/test-pascals-triangle.bats` | Bats tests the learner runs. **Generated, do not edit by hand.** | `bin/test-generator` |
| `example` | `exercises/practice/pascals-triangle/.meta/example.jq` | Reference solution, used only to check the tests | Hand |
| `invalidator` | `bats-extra.bash`, `bats-jq.bash` | Bats helper libraries loaded by the test file | Shared track files |
| (not listed) | `.meta/tests.toml` | Which canonical cases are included (8, all included) | `configlet sync` |
| (not listed) | `.meta/template.j2` | Jinja2 template the test file is generated from | Hand |
| (not listed) | `.docs/instructions.md`, `.docs/introduction.md` | Learner-facing text | Synced from problem-specifications |

There is no `editor` role in this exercise. It is optional, and
`bin/validate_one_exercise` reads it as an empty list.

The file `test-pascals-triangle.bats` is a **generated artifact**. To change
a test, change `.meta/tests.toml` or `.meta/template.j2` and run
`bin/test-generator pascals-triangle`. The other files above are hand-written.

## How the tools find the test and the reference

`bin/validate_one_exercise exercises/practice/pascals-triangle`:

1. `cd`s into the exercise and reads `./.meta/config.json`.
2. Takes the first entry of each role with jq:
   - stub = `.files.solution[0]`, i.e. `pascals-triangle.jq`
   - tests = `.files.test[0]`, i.e. `test-pascals-triangle.bats`
   - reference = `.files.example[0] // .files.exemplar[0]`, i.e. `.meta/example.jq`
   - editor files = `.files.editor[]?` (none here)
3. Stops with `Missing ... file` if any of the three does not exist.
4. Checks that the test file has exactly one commented-out
   `[[ $BATS_RUN_SKIPPED == "true" ]] || skip` line.
5. In a fresh temp dir, copies the **reference to the stub's name**
   (`example.jq` → `pascals-triangle.jq`), the test file and `bats-*.bash`,
   then runs `BATS_RUN_SKIPPED=true bats test-pascals-triangle.bats`.

`bin/test-generator` reads the same `config.json`: `files.solution[0]`
becomes the file name in each `run jq -c -f ...` line, and `files.test[0]` is
where the generated file is written.

Note: step 5 copies `bats-*.bash` by glob, not from the `invalidator` list.

## Validation commands

Run from the repository root:

    python3 tools/course_checks/r07-t008.py
    bin/validate_one_exercise exercises/practice/pascals-triangle

The first command checks the metadata only, and exits 0 if every path is
valid. For each role in `files` it checks that:

- the role is a list of strings, and `solution`, `test` and `example` (or
  `exemplar`) are present and non-empty;
- the path is relative, has no `..` component, and resolves inside the
  exercise directory after following symlinks;
- the path names an existing file.

Each failure is printed with a code (`missing-file`, `outside-exercise`,
`missing-role`, ...). Use `--json` for a machine-readable report, or pass
another exercise directory as the first argument.

The second command runs the full test suite against the reference.

## Result for this exercise

The real `config.json` passes. All five listed files exist inside the
exercise, and `config.json` was **not changed**.

`work/R07-T008/check.py` also builds three broken copies:

| Fixture | Fault | `r07-t008.py` | `bin/validate_one_exercise` |
|---|---|---|---|
| missing-reference | `.meta/example.jq` deleted | `missing-file`, example | fails: `Missing solution file` |
| missing-test | `test-pascals-triangle.bats` deleted | `missing-file`, test | fails: `Missing tests file` |
| outside-exercise | `example` = `../hello-world/hello-world.jq` (an existing file) | `outside-exercise`, example | **passes** |

The last row is why the path check is needed. The track validator only tests
`-f`, so an example path pointing outside the exercise directory is accepted
as long as that file exists.
