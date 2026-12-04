def ipow(num; power):
  # could be implemented with a reduce, or even `pow|floor`
  #
  # The state is a pair [$remaining, $product]: how many more times to
  # multiply by num, and the product so far. Invariant at every step:
  #     $product * num^$remaining == num^power
  # It starts as [power, 1] (num^power * 1). When $remaining reaches 0,
  # $product is the answer. In armstrong_sum, num is one digit (0-9) and
  # power is the digit count, so this is digit^width.
  def _ipow:
    . as [$remaining, $product]
    | if $remaining == 0
        then $product
        else [$remaining - 1, $product * num] | _ipow
      end
  ;
  [power, 1] | _ipow
;

def armstrong_sum:
  ((log10 | floor) + 1) as $wid
  | reduce range($wid) as $i ([0, .];
      . as [$sum, $num]
      | [ $sum + ipow($num % 10; $wid)
        , ($num / 10 | floor)
      ]
    )
  | first
;

.number | armstrong_sum == .
