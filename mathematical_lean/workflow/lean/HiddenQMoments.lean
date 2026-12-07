import HiddenQFiniteSums

/- Ordinary kernel powers: these are occupancy moments, not first-hit masses. -/
namespace MathAILab.HiddenQProof

open MathAILab.HiddenQ

variable {N : Nat} {K : Type} [Lean.Grind.Field K]

theorem occupancy_one (P : Matrix N K) (x y : Fin N) :
    occupancyMoment P 1 x y = P x y := by
  change sum (List.finRange N) (fun z => P x z * (if z = y then 1 else 0)) = P x y
  calc
    _ = sum (List.finRange N) (fun z => if z = y then P x z else 0) := by
      apply sum_congr
      intro z hz
      by_cases hzy : z = y
      · rw [ite_eq_left hzy, ite_eq_left hzy]; grind
      · rw [ite_eq_right hzy, ite_eq_right hzy]; grind
    _ = P x y := sum_delta (List.finRange N) (finRange_nodup N) y (List.mem_finRange y) (P x)

theorem occupancy_zero_one : MathAILab.OccupancyZeroOneGoal := by
  intro N K fieldInstance P x y
  constructor
  · rfl
  · exact occupancy_one P x y

theorem occupancy_right (P : Matrix N K) (n : Nat) :
    ∀ x y, occupancyMoment P (n+1) x y =
      sum (List.finRange N) (fun z => occupancyMoment P n x z * P z y) := by
  induction n with
  | zero =>
    intro x y
    rw [occupancy_one]
    have hcongr : sum (List.finRange N) (fun z => occupancyMoment P 0 x z * P z y) =
        sum (List.finRange N) (fun z => if z = x then P z y else 0) := by
      apply sum_congr
      intro z hz
      change (if x = z then 1 else 0) * P z y = if z = x then P z y else 0
      by_cases hxz : x = z
      · subst z
        simp only [ite_true]
        grind
      · have hzx : z ≠ x := fun h => hxz h.symm
        rw [ite_eq_right hxz, ite_eq_right hzx]
        grind
    rw [hcongr, sum_delta (List.finRange N) (finRange_nodup N) x (List.mem_finRange x) (fun z => P z y)]
  | succ n ih =>
    intro x y
    change sum (List.finRange N) (fun z => P x z * occupancyMoment P (n+1) z y) = _
    calc
      _ = sum (List.finRange N) (fun z => sum (List.finRange N)
          (fun t => (P x z * occupancyMoment P n z t) * P t y)) := by
        apply sum_congr
        intro z hz
        rw [ih z y, ← sum_mul_left]
        apply sum_congr
        intro t ht
        grind
      _ = sum (List.finRange N) (fun t => sum (List.finRange N)
          (fun z => (P x z * occupancyMoment P n z t) * P t y)) := sum_swap _ _ _
      _ = sum (List.finRange N) (fun t => occupancyMoment P (n+1) x t * P t y) := by
        apply sum_congr
        intro t ht
        rw [sum_mul_right]
        rfl

theorem occupancy_right_recurrence : MathAILab.OccupancyRightRecurrenceGoal := by
  intro N K fieldInstance P n x y
  exact occupancy_right P n x y

theorem occupancy_symmetry : MathAILab.OccupancySymmetryGoal := by
  intro N K fieldInstance P hsym n
  induction n with
  | zero =>
    intro x y
    change (if x = y then 1 else 0) = (if y = x then 1 else 0)
    by_cases hxy : x = y
    · subst y; rfl
    · have hyx : y ≠ x := fun h => hxy h.symm
      rw [ite_eq_right hxy, ite_eq_right hyx]
  | succ n ih =>
    intro x y
    rw [occupancy_right P n y x]
    change sum (List.finRange N) (fun z => P x z * occupancyMoment P n z y) = _
    apply sum_congr
    intro z hz
    rw [ih z y, hsym x z]
    grind

end MathAILab.HiddenQProof
