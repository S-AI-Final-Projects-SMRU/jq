# largest-series-product: cost of `assert` in the reference

This note goes with the comment above the three `assert` calls in
`exercises/practice/largest-series-product/.meta/example.jq`.

## Input size

For this exercise, size means **n = the number of characters in `.digits`**.
The span **k = `.span`** is the other parameter. All measurements below use
k = 13, the span from Project Euler problem 8 that the exercise is based on.

Each measured input follows the specification. `.digits` contains only the
ASCII characters 0-9, and 0 <= k <= n. Every input comes from
`random.Random(5)` in `work/R07-T005/check.py`, so it is the same on every
run. The n = 1,000 input is saved in `work/R07-T005/inputs/`, and the
SHA-256 of all three is in `results.json`.

## What the code costs

| Part | Work | Cost |
|---|---|---|
| `assert(cond; msg)` itself | evaluates `cond` once, passes `.` through or halts | O(1) plus the cost of `cond` |
| `.span >= 0` | one comparison | O(1) |
| `.span <= (.digits \| length)` | jq walks the string to count code points | O(n) |
| `.digits \| test("^\\d*$")` | one regex scan | O(n) |
| **validation total** | runs once, before any product | **O(n)** |
| main work | (n - k + 1) windows, k multiplications each | **O((n - k + 1) * k)** |

## Operation counts (from an instrumented copy of the reference)

Before timing, the check runs a copy of the reference that reports how many
windows it built and how many multiplications `product` did. Then it checks
the answer against a plain Python implementation.

| n | k | windows | multiplications | answer (checked against Python) |
|---:|---:|---:|---:|---:|
| 1,000 | 13 | 988 | 12,844 | 15237476352 |
| 10,000 | 13 | 9,988 | 129,844 | 105345515520 |
| 100,000 | 13 | 99,988 | 1,299,844 | 342843217920 |

## Timings

Three programs run on the same input file, 7 times each, interleaved. The
table shows the median wall-clock time of the whole `jq` process, in ms.

- **startup** is `.span`: start jq, compile, read and parse the JSON. No algorithm work.
- **guards** is the three asserts followed by `| .span`: startup plus validation.
- **full** is the reference: startup, validation and main work.

| n | startup | guards | full | validation = guards - startup | main work = full - guards | main work per window |
|---:|---:|---:|---:|---:|---:|---:|
| 1,000 | 5.16 | 5.35 | 8.95 | 0.19 | 3.60 | 3.6 µs |
| 10,000 | 5.47 | 5.60 | 39.65 | 0.13 | 34.05 | 3.4 µs |
| 100,000 | 7.54 | 7.53 | 353.22 | -0.01 | 345.69 | 3.5 µs |

Measured with jq 1.8.2, Python 3.15.2, Darwin 27.2.0 arm64. All runs are in
`work/R07-T005/results.json`.

## What this shows

1. **Startup and compilation are separate from algorithm work.** About 5 ms
   is spent starting jq and parsing the input. At n = 1,000 that is more
   than half of the total time, so a single end-to-end timing would
   overstate the algorithm.
2. **The asserts cost too little to measure here.** Validation is O(n), but
   guards minus startup stays within about ±0.2 ms, which is the noise
   level of these runs (one value is negative).
3. **The main work grows linearly in n for fixed k.** When n grows 10x, main
   work grows about 10x (3.6 → 34 → 346 ms). The cost per window stays
   about 3.5 µs, which matches O((n - k + 1) * k).

## Limits of this conclusion

- These are the results of one run on one machine. Absolute numbers will
  differ on other hardware. The 10x growth and the "asserts are within
  noise" result are what to compare. `python3 work/R07-T005/check.py`
  measures again every time it runs.
- k is fixed at 13. The O(... * k) part was not measured for other spans.
- Products stay exact only while 9^k < 2^53, i.e. k <= 16. jq numbers are
  doubles. All test spans and k = 13 are well inside that limit.
- jq's `\d` also matches non-ASCII digits (for example U+0661). Such input
  passes the third assert and then makes `tonumber` fail. It is outside the
  canonical tests and was not measured.
- No speedup is claimed. The reference code is unchanged; only a comment
  was added.
