# Hints

## General

- The result is always an object with exactly the four keys `A`, `C`, `G`
  and `T`, even when a count is 0. The empty strand must give
  `{"A":0,"C":0,"G":0,"T":0}`.
- Any character other than `A`, `C`, `G` or `T` (lowercase letters
  included) is an error. Use `halt_error` with the message
  `Invalid nucleotide in strand`.

## Choosing an approach

There are two natural ways to solve this. They differ in how the data is
held while you work.

### 1. Tally as you go (one pass, one accumulator)

Turn the strand into a stream of one-character strings and fold over it with
`reduce`. The accumulator is the answer object itself, and it starts as
`{A:0, C:0, G:0, T:0}`. For each character, check whether the accumulator
`has` that key: if it does, add 1; if it does not, the character is invalid.

Worked example, strand `"GATTACA"`:

| character | accumulator after it |
|---|---|
| (start) | `{A:0, C:0, G:0, T:0}` |
| `G` | `{A:0, C:0, G:1, T:0}` |
| `A` | `{A:1, C:0, G:1, T:0}` |
| `T` | `{A:1, C:0, G:1, T:1}` |
| `T` | `{A:1, C:0, G:1, T:2}` |
| `A` | `{A:2, C:0, G:1, T:2}` |
| `C` | `{A:2, C:1, G:1, T:2}` |
| `A` | `{A:3, C:1, G:1, T:2}` |

Validation comes for free here: the four keys of the starting object *are*
the alphabet. The empty strand works without a special case, because
`reduce` over nothing returns the starting object.

### 2. Validate first, then count each letter

First check the whole strand once with a regular expression (`test`). If it
passes, build the object one key at a time. Each count is "how many times
does this letter occur", which the `indices` builtin answers directly:
`"GATTACA" | indices("A")` is `[1,4,6]`, so the count of `A` is 3.

Same example: the regex accepts `"GATTACA"`. Then `A` → `[1,4,6]` → 3,
`C` → `[5]` → 1, `G` → `[0]` → 1, `T` → `[2,3]` → 2.

Watch out for the empty strand if you count by splitting instead
(`$strand / "A" | length - 1`). In jq, `"" / "A"` is `[]`, not `[""]`, so
that formula gives -1. The "empty strand" test catches this.

### Trade-off

| | Tally as you go | Validate, then count |
|---|---|---|
| Passes over the strand | 1 (in jq code, per character) | 5 (1 regex + 4 `indices`, each inside a jq builtin) |
| Extra memory | one string per character, plus a 4-key object | one array of positions per letter |
| Alphabet written | once (the starting object) | twice (the regex and the list of letters) |
| Clearer when | you think of the problem as "keep a running tally" | you think of it as "check the input, then ask four questions" |

Approach 1 is the usual `reduce` pattern and keeps all the logic in one
place. Approach 2 does more passes, but each pass runs inside a builtin
written in C rather than as a jq loop step. On a 1,000,000-character strand
it was about 50 times faster in one measurement with jq 1.8 (whole jq
process, startup included), and it used about half the peak memory. For
strands the size of the tests, both are instant, so choose the one you find
clearer.
