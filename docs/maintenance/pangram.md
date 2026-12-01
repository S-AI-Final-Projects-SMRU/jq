# pangram: test generation route

## Files

| File | Role | Maintained by |
|---|---|---|
| `problem-specifications/exercises/pangram/canonical-data.json` | Source of every test case (input + expected) | Exercism, upstream |
| `exercises/practice/pangram/.meta/tests.toml` | Which canonical cases this track includes | Hand (`configlet sync`) |
| `exercises/practice/pangram/.meta/template.j2` | Jinja2 template for one `@test` block | Hand |
| `bin/test-generator` | Renders the template for every included case | Hand |
| `exercises/practice/pangram/test-pangram.bats` | The tests learners run | **Generated, do not edit by hand** |
| `exercises/practice/pangram/.meta/example.jq` | Reference solution | Hand |
| `exercises/practice/pangram/pangram.jq` | Learner stub (stays unsolved) | Hand |

## Regenerate

Requirements: Python 3.11+ with `jinja2`, and problem-specifications at
`~/.cache/exercism/configlet/problem-specifications`
(`bin/test-generator` looks there, or under `$XDG_CACHE_HOME`).

    bin/test-generator --no-pull pangram

Notes:
- The first line after the shebang is `# generated on <UTC timestamp>`. Two runs differ only there.
- If the new output equals the existing file (ignoring that line), the generator does not write the file.
  To force a real generation in a scratch copy, delete `test-pangram.bats` first.

## Case-to-output mapping

tests.toml: 11 entries, 10 included, 1 excluded.

| UUID | Case | Input `sentence` | Expected | Status | test-pangram.bats line |
|---|---|---|---|---|---|
| 64f61791 | empty sentence | `""` | `false` | generated | 6 |
| 74858f80 | perfect lower case | `"abcdefghijklmnopqrstuvwxyz"` | `true` | generated | 20 |
| 61288860 | only lower case | `"the quick brown fox jumps over the lazy dog"` | `true` | generated | 34 |
| 6564267d | missing the letter 'x' | | `false` | generated | 48 |
| c79af1be | missing the letter 'h' | | `false` | generated | 62 |
| d835ec38 | with underscores | | `true` | generated | 76 |
| 8cc1e080 | with numbers | | `true` | generated | 90 |
| bed96b1c | missing letters replaced by numbers | | `false` | generated | 104 |
| 938bd5d8 | mixed case and punctuation | | `true` | generated | 118 |
| 2577bf54 | case insensitive | | | excluded (`include = false`), replaced by 7138e389 | none |
| 7138e389 | a-m and A-M are 26 different characters but not a pangram | | `false` | generated (reimplements 2577bf54) | 132 |

## Check

    python3 tools/course_checks/r07-t002.py
    python3 work/R07-T002/check.py      # same check, saves evidence in work/R07-T002/

It regenerates twice in temporary copies, compares both runs with each other and with the
committed file after replacing the timestamp with `<TIMESTAMP>`, checks every expected case
is present in order, and runs all tests against the reference. It exits non-zero on any failure.