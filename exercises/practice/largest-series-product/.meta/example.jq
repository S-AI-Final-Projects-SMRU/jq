def assert(cond; msg):
  if cond then . else (msg | halt_error) end
;

def product:
  reduce .[] as $n (1; . * $n)
;

# Cost of the three guards below (n = length of .digits, k = .span):
#   assert itself is O(1): it evaluates cond once and passes . through
#   unchanged (or halts with msg). Its cost is the cost of cond:
#     .span >= 0                      O(1)
#     .span <= (.digits | length)     O(n)  jq walks the string to count code points
#     .digits | test("^\\d*$")        O(n)  one regex scan
#   So validation is O(n) and runs once, before any product is computed.
# Invariant after the guards: 0 <= k <= n and every character matches \d.
#   For ASCII digits (every test input) tonumber cannot fail and
#   range(n - k + 1) yields at least one window. (\d also matches other
#   Unicode digits such as Arabic-Indic U+0661; tonumber then fails. No
#   test covers that.)
# The main work after the guards is (n - k + 1) windows x k multiplications,
#   O((n - k + 1) * k), which is larger than validation whenever k > 1.
# Measurements: docs/maintenance/largest-series-product.md
  assert(.span >= 0;                  "span must not be negative")
| assert(.span <= (.digits | length); "span must not exceed string length")
| assert(.digits | test("^\\d*$");    "digits input must only contain digits")

| .span as $span
| (.digits / "" | map(tonumber)) as $digits
| [
    range(($digits | length) - $span + 1)
    | $digits[.:. + $span]
    | product
  ]
| max
