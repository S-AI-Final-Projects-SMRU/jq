# Hints

## General

- Use the remainder operator `%` to test divisibility: `$n % 3 == 0`.
- The sounds always appear in the order Pling, Plang, Plong.
- If no sound applies, the answer is the number itself, e.g. `34` for 34.

## jq: keep exactly one value flowing through the pipeline

A jq filter can output zero, one or many values for each input. This is
called its *stream cardinality*. A raindrops solution usually builds the
answer step by step in a pipeline: start with `""`, then for each factor
either add a sound or leave the string as it is. That only works if **every
step outputs exactly one value**. Otherwise there is no string left to pass
to the next step.

`if ... then ... else . end` guarantees one output. When the condition is
false, `else .` passes the input through unchanged. (In jq 1.7 and later,
`if A then B end` without `else` means the same thing.) `select`, by
contrast, outputs **nothing** when its condition is false.

The examples below use a different rule ("is it even?") so they don't solve
the exercise. Each wraps the pipeline in `[ ... ]` so you can see how many
values come out.

Every input produces one output with `if ... else . end`:

```sh
jq -nc '[range(1; 5) | if . % 2 == 0 then "even" else . end]'
```

```text
[1,"even",3,"even"]
```

With `select`, inputs that fail the condition disappear:

```sh
jq -nc '[range(1; 5) | select(. % 2 == 0) | "even"]'
```

```text
["even","even"]
```

Four values went in. `if` gave four back, but `select` gave only two, because
1 and 3 produced *no output at all*, not an empty string.

**Why this matters here:** if one of your "add a sound" steps uses `select`
and the number isn't divisible, that step outputs nothing, and so does
everything after it, including the final "no sound, so use the number" step.
If only the Pling step uses `select`, then 1, 5 and 52 print nothing, so
"the sound for 1 is 1" and "the sound for 5 is Plang" fail with empty output.
If all three steps use `select`, only numbers divisible by 3, 5 *and* 7 (like
105) print anything at all.

Read more in the jq manual:

- [`if-then-else-end`](https://jqlang.org/manual/v1.8/#if-then-else-end)
- [`select`](https://jqlang.org/manual/v1.8/#select)
- [Generators and iterators](https://jqlang.org/manual/v1.8/#generators-and-iterators)
