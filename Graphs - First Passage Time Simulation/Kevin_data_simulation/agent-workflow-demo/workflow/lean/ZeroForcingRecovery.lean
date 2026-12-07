import Lean

/- Recovery identities for the actual moment-propagation algorithm.
The row recurrence and moment symmetry are explicit premises. Their derivation
from a killed Markov chain and the real l2 bound are documented separately. -/
namespace MathAILab.ZeroForcing

def rowSum {V K : Type} [Lean.Grind.Field K] (C : List V) (row f : V → K) : K :=
  match C with
  | [] => 0
  | t :: rest => row t * f t + rowSum rest row f

theorem rowSum_congr {V K : Type} [Lean.Grind.Field K]
    (C : List V) (row f g : V → K) (h : ∀ z ∈ C, f z = g z) :
    rowSum C row f = rowSum C row g := by
  induction C with
  | nil => rfl
  | cons t rest ih =>
    simp only [rowSum]
    rw [h t (by simp)]
    rw [ih (by intro z hz; exact h z (by simp [hz]))]

def cross {V K : Type} [Lean.Grind.Field K] (C : List V) (row : V → K)
    (M : Nat → V → V → K) (u : V) (a : K) (n : Nat) (z : V) : K :=
  (M (n+1) u z - rowSum C row (M n · z)) / a

theorem rowSum_append {V K : Type} [Lean.Grind.Field K]
    (C R : List V) (row f : V → K) :
    rowSum (C ++ R) row f = rowSum C row f + rowSum R row f := by
  induction C with
  | nil => simp only [List.nil_append, rowSum]; grind
  | cons t rest ih => simp only [List.cons_append, rowSum, ih]; grind

theorem rowSum_zero {V K : Type} [Lean.Grind.Field K]
    (R : List V) (row f : V → K) (h : ∀ z ∈ R, row z = 0) :
    rowSum R row f = 0 := by
  induction R with
  | nil => rfl
  | cons t rest ih =>
    have ht := h t (by simp)
    have hr : rowSum rest row f = 0 := ih (by intro z hz; exact h z (by simp [hz]))
    simp only [rowSum, ht, hr]
    grind

theorem forced_row_recurrence {V K : Type} [Lean.Grind.Field K]
    (C R : List V) (M : Nat → V → V → K) (kernel : V → V → K)
    (u v z : V) (n : Nat)
    (hzero : ∀ t ∈ R, kernel u t = 0)
    (hrow : M (n+1) u z = rowSum (C ++ v :: R) (kernel u) (M n · z)) :
    M (n+1) u z = rowSum C (kernel u) (M n · z) + kernel u v * M n v z := by
  rw [rowSum_append] at hrow
  have hz := rowSum_zero R (kernel u) (M n · z) hzero
  simp only [rowSum, hz] at hrow
  grind

def renewalSum {K : Type} [Lean.Grind.Field K] (f p : Nat → K) (n : Nat) : K :=
  rowSum (List.range n) (fun j => f (j+1)) (fun j => p (n-(j+1)))

theorem renewal_unique {K : Type} [Lean.Grind.Field K]
    (f p q : Nat → K) (h0 : p 0 = q 0)
    (hp : ∀ n, p (n+1) = renewalSum f p (n+1))
    (hq : ∀ n, q (n+1) = renewalSum f q (n+1)) : ∀ n, p n = q n := by
  intro n
  induction n using Nat.strongRecOn with
  | ind n ih =>
    cases n with
    | zero => exact h0
    | succ n =>
      rw [hp, hq]
      apply rowSum_congr
      intro j hj
      have hjlt : j < n+1 := List.mem_range.mp hj
      exact ih (n+1-(j+1)) (by omega)

theorem cross_correct {V K : Type} [Lean.Grind.Field K]
    (C : List V) (row : V → K) (M : Nat → V → V → K)
    (u v z : V) (a : K) (n : Nat) (ha : a ≠ 0)
    (hrow : M (n+1) u z = rowSum C row (M n · z) + a * M n v z) :
    cross C row M u a n z = M n v z := by
  unfold cross
  grind

def diagonal {V K : Type} [Lean.Grind.Field K] (C : List V) (row : V → K)
    (M : Nat → V → V → K) (u : V) (a : K) (n : Nat) : K :=
  (cross C row M u a (n+1) u - rowSum C row (cross C row M u a n)) / a

theorem diagonal_correct {V K : Type} [Lean.Grind.Field K]
    (C : List V) (row : V → K) (M : Nat → V → V → K)
    (u v : V) (a : K) (n : Nat) (ha : a ≠ 0)
    (hsym : ∀ k x y, M k x y = M k y x)
    (hnext : M (n+2) u u = rowSum C row (M (n+1) · u) + a * M (n+1) v u)
    (hknown : ∀ z ∈ C, M (n+1) u z = rowSum C row (M n · z) + a * M n v z)
    (hnew : M (n+1) u v = rowSum C row (M n · v) + a * M n v v) :
    diagonal C row M u a n = M n v v := by
  have hc : cross C row M u a (n+1) u = M (n+1) v u :=
    cross_correct C row M u v u a (n+1) ha hnext
  have hs : rowSum C row (cross C row M u a n) = rowSum C row (M n · v) := by
    apply rowSum_congr
    intro z hz
    rw [cross_correct C row M u v z a n ha (hknown z hz)]
    exact hsym n v z
  unfold diagonal
  rw [hc, hs, hsym (n+1) v u]
  grind

theorem potential_recovered {K : Type} [Lean.Grind.Field K]
    (degree q recoveredDiagonal : K) (h : recoveredDiagonal = 1-degree-q) :
    1-degree-recoveredDiagonal = q := by grind

theorem moment_budget (m k : Nat) (hk : k ≤ m) :
    2*m+1 - 2*k = 2*(m-k)+1 := by omega

theorem force_budget (T k : Nat) (hT : 1 ≤ T) (hk : k < T-1) :
    3 ≤ 2*T-1-2*k := by omega

#print axioms cross_correct
#print axioms diagonal_correct
#print axioms potential_recovered
#print axioms moment_budget
#print axioms force_budget
#print axioms forced_row_recurrence
#print axioms renewal_unique
end MathAILab.ZeroForcing
