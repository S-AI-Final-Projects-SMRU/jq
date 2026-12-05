# all-your-base: canonical case notes

Source: `exercises/practice/all-your-base/.meta/tests.toml` (21 cases).
Included/excluded: before 21 / 0, after 21 / 0. No inclusion was changed.

| UUID | Test name | Input → expected | jq operation covered |
|---|---|---|---|
| 5ce422f9 | single bit one to decimal | base 2 `[1]` → base 10 `[1]` | `reduce` with one digit |
| 0cc3fea8 | binary to single decimal | base 2 `[1,0,1]` → base 10 `[5]` | `reduce .[] as $d (0; base * . + $d)` |
| f12db0f9 | single decimal to binary | base 10 `[5]` → base 2 `[1,0,1]` | `%` and `[$digit] + .digits` in `to_base`; palindrome output, so digit order is checked by 65ddb8b4 (42 → `[1,0,1,0,1,0]`) |

Rationales are stored as `comment` keys (not `#` comments) because
`configlet sync` removes `#` comments when it regenerates the file.

Check: `python3 work/R07-T001/check.py`