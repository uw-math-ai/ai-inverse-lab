import HiddenQFiniteSums

/- The first-hit/occupancy bridge for the unchanged hidden-q definitions.
   These proofs are authored in the current proof-structure repair, separately
   from the historical agent campaign. -/
namespace MathAILab.HiddenQProof

open MathAILab.HiddenQ

set_option maxHeartbeats 800000
set_option maxRecDepth 2048

variable {A D K : Type} [Lean.Grind.Field K]

theorem renewal_sum_map (xs : List A) (g : A → D) (f : D → K) :
    sum (xs.map g) f = sum xs (fun x => f (g x)) := by
  induction xs with
  | nil => rfl
  | cons x xs ih => simp only [List.map_cons, sum_cons, ih]

theorem renewal_sum_fin_succ (n : Nat) (f : Fin (n+1) → K) :
    sum (List.finRange (n+1)) f =
      f 0 + sum (List.finRange n) (fun j => f j.succ) := by
  rw [List.finRange_succ, sum_cons, renewal_sum_map]

theorem renewal_sum_split {N : Nat} (y : Fin N) (f : Fin N → K) :
    sum (List.finRange N) f =
      f y + sum (List.finRange N) (fun z => if z = y then 0 else f z) := by
  have split : sum (List.finRange N) f =
      sum (List.finRange N) (fun z => (if z = y then f z else 0) +
        (if z = y then 0 else f z)) := by
    apply sum_congr
    intro z hz
    by_cases heq : z = y <;> simp [heq] <;> grind
  rw [split, sum_add,
    sum_delta (List.finRange N) (finRange_nodup N) y (List.mem_finRange y) f]

theorem renewal_occupancy_one {N : Nat} (P : Matrix N K) (x y : Fin N) :
    occupancyMoment P 1 x y = P x y := by
  change sum (List.finRange N) (fun z => P x z * (if z = y then 1 else 0)) = P x y
  have h : sum (List.finRange N) (fun z => P x z * (if z = y then 1 else 0)) =
      sum (List.finRange N) (fun z => if z = y then P x z else 0) := by
    apply sum_congr
    intro z hz
    by_cases hzy : z = y <;> simp [hzy] <;> grind
  rw [h, sum_delta (List.finRange N) (finRange_nodup N) y (List.mem_finRange y)]

theorem first_hit_renewal : MathAILab.FirstHitRenewalGoal := by
  intro N K _ P n
  induction n with
  | zero =>
    intro x y
    rw [renewal_occupancy_one, renewal_sum_fin_succ]
    simp [firstHit, occupancyMoment, sum, List.finRange_zero]
    grind
  | succ n ih =>
    intro x y
    have hsplit := renewal_sum_split y (fun z => P x z * occupancyMoment P (n+1) z y)
    have hrec : occupancyMoment P (n+1+1) x y =
        P x y * occupancyMoment P (n+1) y y +
          sum (List.finRange N) (fun z => if z = y then 0 else
            P x z * occupancyMoment P (n+1) z y) := hsplit
    have hexpand :
        sum (List.finRange N) (fun z => if z = y then 0 else
          P x z * occupancyMoment P (n+1) z y) =
        sum (List.finRange N) (fun z => sum (List.finRange (n+1)) (fun j =>
          (if z = y then 0 else P x z * firstHit P (j.val+1) z y) *
            occupancyMoment P (n-j.val) y y)) := by
      apply sum_congr
      intro z hz
      by_cases hzy : z = y
      · simp only [hzy, ite_true]
        have hz0 : sum (List.finRange (n+1)) (fun j =>
            (0 : K) * occupancyMoment P (n-j.val) y y) = 0 := by
          calc
            _ = sum (List.finRange (n+1)) (fun _ => (0 : K)) := by
              apply sum_congr
              intro j hj
              grind
            _ = 0 := sum_zero _
        exact hz0.symm
      · simp only [hzy, ite_false]
        rw [ih z y, ← sum_mul_left]
        apply sum_congr
        intro j hj
        grind
    have hcombine :
        sum (List.finRange (n+1)) (fun j => sum (List.finRange N) (fun z =>
          (if z = y then 0 else P x z * firstHit P (j.val+1) z y) *
            occupancyMoment P (n-j.val) y y)) =
        sum (List.finRange (n+1)) (fun j =>
          firstHit P (j.val+1+1) x y * occupancyMoment P (n-j.val) y y) := by
      apply sum_congr
      intro j hj
      rw [sum_mul_right]
      have hjpos : j.val+1 ≠ 0 := by omega
      simp only [firstHit, hjpos, ite_false]
    have htail :
        sum (List.finRange (n+1+1)) (fun j =>
          firstHit P (j.val+1) x y * occupancyMoment P (n+1-j.val) y y) =
        P x y * occupancyMoment P (n+1) y y +
          sum (List.finRange (n+1)) (fun j =>
            firstHit P (j.val+1+1) x y * occupancyMoment P (n-j.val) y y) := by
      rw [renewal_sum_fin_succ]
      simp only [Fin.val_zero, Nat.sub_zero, firstHit, ite_true,
        Fin.val_succ, Nat.add_sub_add_right]
    rw [hrec, hexpand, sum_swap, hcombine]
    exact htail.symm

theorem boundary_renewal : MathAILab.BoundaryRenewalGoal := by
  intro N K _ P B data H hdata n
  induction n using Nat.strongRecOn with
  | ind n ih =>
    intro hn x hx y hy
    cases n with
    | zero => simp [boundaryMoment, occupancyMoment, hx, hy]
    | succ k =>
      rw [boundaryMoment]
      simp only [hx, hy, and_self, ite_true]
      rw [first_hit_renewal N K P k x y]
      apply sum_congr
      intro j hj
      have hjH : j.val+1 ≤ H := by have := j.isLt; omega
      have ht : truncateData B H data (j.val+1) x y = data (j.val+1) x y := by
        simp [truncateData, hjH, hx, hy]
      rw [ht, hdata (j.val+1) (by omega) hjH x hx y hy]
      rw [ih (k-j.val) (by omega) (by omega) y hy y hy]

#print axioms first_hit_renewal
#print axioms boundary_renewal

end MathAILab.HiddenQProof
