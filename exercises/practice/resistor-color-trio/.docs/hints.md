# Hints

## General

- The input is an object with a `colors` array, for example
  `{"colors": ["orange", "orange", "black"]}`.
- The output is an object with two keys: `value` (a number) and `unit` (a
  string such as `"ohms"` or `"kiloohms"`).

## Worked examples

Each band is a digit, and the third band says how many zeros follow the
first two digits.

| Test name | `colors` | First two digits | Third band = zeros | Number | Output |
|---|---|---|---|---|---|
| Orange and orange and black | `["orange","orange","black"]` | 3, 3 → 33 | black = 0 → add no zeros | 33 | `{"value":33,"unit":"ohms"}` |
| Blue and grey and brown | `["blue","grey","brown"]` | 6, 8 → 68 | brown = 1 → add one zero | 680 | `{"value":680,"unit":"ohms"}` |

Why they come out like that:

- **Orange and orange and black.** Black is 0, and "zero zeros" means the
  number stays 33. A black third band does not mean the result is 0.
- **Blue and grey and brown.** The digits give 68. Brown is 1, so one zero is
  added: 680. A metric prefix is only used when the number is a whole
  multiple of 1000 (2000 becomes `2 kiloohms`, and 51000 becomes
  `51 kiloohms`). 680 is not, so the unit stays `ohms`, not a fraction of a
  kiloohm.

## Decision table

| If... | Then | Covered by test |
|---|---|---|
| the number is 0 | `0 ohms` (no prefix) | Minimum possible value |
| the number is not a multiple of 1000 | plain `ohms` | the two examples above |
| the number is a multiple of 1000 | divide by 1000, add `kilo` | Red and black and red (2 kiloohms) |
| it is also a multiple of 1000 after that | divide again, add `mega` | Blue and violet and blue (67 megaohms) |
| and once more | divide again, add `giga` | Maximum possible value (99 gigaohms) |
| the first digit is black (0) | the first two digits are read as a decimal number, so black + grey is 8 | First two colors make an invalid octal number |
| there are more than three colors | only the first three are used | Ignore extra colors |

## The order of the keys matters

The tests compare the **printed text** of your answer, not the JSON value. In
jq, `{value: 33, unit: "ohms"}` and `{unit: "ohms", value: 33}` are equal as
values, but they print differently:

```sh
jq -n '{value: 33, unit: "ohms"}'
```

```text
{
  "value": 33,
  "unit": "ohms"
}
```

```sh
jq -n '{unit: "ohms", value: 33}'
```

```text
{
  "unit": "ohms",
  "value": 33
}
```

The tests expect `value` first and `unit` second, so build the object in that
order.

## What the exercise does not specify

The tests only use three valid color names in the order band 1, band 2,
band 3 (and one test with a fourth color). The instructions and tests do not
say what to do for:

- a color name that is not in the list, or the same name in a different case
  (for example `"Orange"`);
- fewer than three colors;
- a number such as 6800 that is not a multiple of 1000 but is larger than 1000
  (should it be `6800 ohms` or `6.8 kiloohms`?). No test asks for it.

Your solution does not need to handle these, and you should not add special
rules for them to pass the tests. If you want your program to be robust, you
can choose your own behavior, such as an error message with `halt_error`.
