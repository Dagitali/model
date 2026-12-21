namespace Counting

def triple (n : Nat) : Nat := n + n + n

theorem triple_value (n : Nat) : triple n = 3 * n := by
  unfold triple
  omega

theorem larger (n : Nat) : n < n + 1 := by
  omega

end Counting
