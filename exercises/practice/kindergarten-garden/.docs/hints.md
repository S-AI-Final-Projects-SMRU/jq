# Hints

## General

- Split the diagram into its two rows first: `"VVCG\nVVRC" / "\n"` gives `["VVCG", "VVRC"]`.
- jq can slice a string like an array: `"VVCG" | .[2:4]` gives `"CG"`.
- `index` finds the position of a value in an array: `["Alice", "Bob"] | index("Bob")` gives `1`.

## Debugging: only Alice's tests pass?

Each child owns **two** cups in each row, so a child's cups do not start at
their position in the class list. Alice (position 0) starts at column 0, but Bob
(position 1) starts at column 2, not column 1.

If you use the child's position directly as the starting column, every test
for Alice still passes, because position 0 and column 0 happen to be the same.
That is why the bug hides until you test the second child.

Try this small input with your solution:

    {"diagram": "VVCG\nVVRC", "student": "Bob"}

Bob's cups are `CG` in the first row and `RC` in the second row, so the expected
output is:

    ["clover","grass","radishes","clover"]

If you get `["violets","clover","violets","radishes"]`, your slice starts at
the wrong column.
