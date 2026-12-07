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

What the tests show:

- **Orange and orange and black.** Black is 0, and "zero zeros" means the
  number stays 33. A black third band does not mean the result is 0.
- **Blue and grey and brown.** The digits give 68. Brown is 1, so one zero is
  added: 680. In this test, as in the 33 ohms test, the answer stays in
  `ohms`.

## What each test requires

Every test in the exercise, with its number and the required output:

| Test name | `colors` | Number | Output | Note |
|---|---|---|---|---|
| Minimum possible value | `["black","black","black"]` | 0 | `{"value":0,"unit":"ohms"}` | |
| Orange and orange and black | `["orange","orange","black"]` | 33 | `{"value":33,"unit":"ohms"}` | |
| First two colors make an invalid octal number | `["black","grey","black"]` | 8 | `{"value":8,"unit":"ohms"}` | first two digits 0 and 8 give 8 |
| Blue and grey and brown | `["blue","grey","brown"]` | 680 | `{"value":680,"unit":"ohms"}` | |
| Red and black and red | `["red","black","red"]` | 2000 | `{"value":2,"unit":"kiloohms"}` | 2000 is written as 2 kiloohms |
| Green and brown and orange | `["green","brown","orange"]` | 51000 | `{"value":51,"unit":"kiloohms"}` | |
| Yellow and violet and yellow | `["yellow","violet","yellow"]` | 470000 | `{"value":470,"unit":"kiloohms"}` | |
| Ignore extra colors | `["blue","green","yellow","orange"]` | 650000 | `{"value":650,"unit":"kiloohms"}` | the fourth color is not used |
| Blue and violet and blue | `["blue","violet","blue"]` | 67000000 | `{"value":67,"unit":"megaohms"}` | 67000000 is written as 67 megaohms |
| Maximum possible value | `["white","white","white"]` | 99000000000 | `{"value":99,"unit":"gigaohms"}` | 99000000000 is written as 99 gigaohms |

In these tests the unit is `ohms` for the numbers 0, 8, 33 and 680, `kiloohms`
for 2000, 51000, 470000 and 650000, `megaohms` for 67000000, and `gigaohms` for
99000000000. The `value` is the number divided by 1000, 1000000 or
1000000000 for kilo, mega and giga.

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

The tests use only valid, lowercase color names, at least three of them, in
the order band 1, band 2, band 3. The instructions and tests do not say what
to do for:

- a color name that is not in the list, or the same name in a different case
  (for example `"Orange"`);
- fewer than three colors;
- a number such as 6800 or 1500, which is above 1000 but is not a whole
  number of thousands. It could be shown as `6800 ohms` or as a fraction of
  a kiloohm, and no test asks for it.

Your solution does not need to handle these, and you should not add special
rules for them to pass the tests. If you want your program to be robust, you
can choose your own behavior, such as an error message with `halt_error`.
