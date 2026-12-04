# Alternative approach for R07-T006 (experiment, not the learner stub).
#
# Reference: one pass over the characters, updating a 4-key object, and
# rejecting a bad character when it is reached.
# Here: validate the whole strand first with one regex, then count each
# nucleotide separately with `indices`. There is no accumulator.

.strand as $strand
| if $strand | test("^[ACGT]*$") | not
    then "Invalid nucleotide in strand" | halt_error
    else reduce ("A", "C", "G", "T") as $n ({}; .[$n] = ($strand | indices($n) | length))
  end
