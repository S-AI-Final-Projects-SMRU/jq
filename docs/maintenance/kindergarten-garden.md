# kindergarten-garden: mutation test record

## Mutant

One semantic change to `.meta/example.jq`, made only in a temporary copy:

| | Line |
|---|---|
| Original | `map(.[$offset * 2:$offset * 2 + 2])` |
| Mutant | `map(.[$offset:$offset + 2])` |

Mistaken assumption: each child owns one column per row instead of two.
This is a behaviour change, not formatting.

## Result (17 enabled cases)

| Test | UUID | Original | Mutant |
|---|---|---|---|
| partial garden: garden with single student | 1fc316ed | pass | pass (survives) |
| partial garden: different garden with single student | acd19dc1 | pass | pass (survives) |
| full garden: for Alice, first student's garden | 149b4290 | pass | pass (survives) |
| **partial garden: garden with two students** | **c376fcc8** | pass | **fail (rejects the mutant)** |
| All other cases for Bob to Larry | | pass | fail (14 failures in total) |

The single-student cases cannot detect this mutant: Alice's offset is 0, and
`0 * 2 == 0`, so both versions read the same columns.

## Smallest rejecting input

`c376fcc8` is already the smallest input allowed by the specification that
rejects the mutant: the second child needs at least 4 cups per row.

| Input | Expected (original) | Mutant output |
|---|---|---|
| `{"diagram": "VVCG\nVVRC", "student": "Bob"}` | `["clover","grass","radishes","clover"]` | `["violets","clover","violets","radishes"]` |

The existing suite already catches this mutant, so no new case is proposed.

## Check

    python3 work/R07-T003/check.py

It runs the original and the mutant against the same tests in temporary copies,
and saves the evidence to `work/R07-T003/results.json`. It exits non-zero if
the original fails or the mutant survives `c376fcc8`.
