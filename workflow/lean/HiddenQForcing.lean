import HiddenQMoments

/- Modular proofs of the implemented forcing formulas. Conditional composition
lemmas are discharged by the actual supporting proofs at the end of this file. -/
namespace MathAILab.HiddenQProof
open MathAILab HiddenQ

theorem isolate_nonzero {K : Type} [Lean.Grind.Field K]
    (a b c d : K) (ha : a ≠ 0) (heq : c = b + a * d) :
    (c - b) / a = d := by
  grind

theorem knownRow_eq {N : Nat} {K : Type} [Lean.Grind.Field K]
    (w : Matrix N K) (q : Fin N → K) (C : List (Fin N))
    (M : Nat → Matrix N K) (H : Nat) (u t : Fin N)
    (hfirst : OccupancyZeroOneGoal) (hH : 1 ≤ H)
    (hu : u ∈ C) (hM : MomentInvariant (kernel w q) C M H) :
    knownRow w M u t = kernel w q u t := by
  have hdiag := hM 1 hH u hu u hu
  have hone := (hfirst N K (kernel w q) u u).2
  unfold knownRow kernel
  by_cases h : u = t
  · subst t
    simpa [kernel] using hdiag.trans hone
  · simp [h]

theorem crossRecovery_of_prerequisites
    (hsupport : FiniteSumSupportGoal) (hfirst : OccupancyZeroOneGoal)
    (hcongr : FiniteSumCongrGoal) : CrossRecoveryGoal := by
  intro N K _ w q C M H u v hC hu hv ha hout hM n hn z hz
  have hH : 1 ≤ H := by omega
  have hnu : u ≠ v := by
    intro h
    subst v
    exact hv hu
  have hrow (t : Fin N) := knownRow_eq w q C M H u t hfirst hH hu hM
  have hsum : sum C (fun t => knownRow w M u t * M n t z) =
      sum C (fun t => kernel w q u t * occupancyMoment (kernel w q) n t z) := by
    apply hcongr
    intro t ht
    rw [hrow t, hM n (by omega) t ht z hz]
  have hvanish : ∀ t, t ∉ C → t ≠ v →
      kernel w q u t * occupancyMoment (kernel w q) n t z = 0 := by
    intro t ht htv
    have hut : u ≠ t := by
      intro h
      subst t
      exact ht hu
    have hw := hout t ht htv
    simp [kernel, hut, hw]
    grind
  have hsplit := hsupport N K C v
    (fun t => kernel w q u t * occupancyMoment (kernel w q) n t z) hC hv hvanish
  have hrec : M (n+1) u z =
      sum C (fun t => knownRow w M u t * M n t z) +
        w u v * occupancyMoment (kernel w q) n v z := by
    rw [hM (n+1) hn u hu z hz]
    change sum (List.finRange N) (fun t => kernel w q u t * occupancyMoment (kernel w q) n t z) = _
    rw [hsplit, ← hsum]
    simp [kernel, hnu]
  unfold crossEntry
  exact isolate_nonzero _ _ _ _ ha hrec

theorem forcing_row_equation {N : Nat} {K : Type} [Lean.Grind.Field K]
    (hsupport : FiniteSumSupportGoal) (w : Matrix N K) (q : Fin N → K)
    (C : List (Fin N)) (u v : Fin N) (hC : C.Nodup) (hu : u ∈ C)
    (hv : v ∉ C) (hout : ∀ t, t ∉ C → t ≠ v → w u t = 0)
    (n : Nat) (z : Fin N) :
    occupancyMoment (kernel w q) (n+1) u z =
      sum C (fun t => kernel w q u t * occupancyMoment (kernel w q) n t z) +
        w u v * occupancyMoment (kernel w q) n v z := by
  have huv : u ≠ v := by intro h; subst v; exact hv hu
  have hvanish : ∀ t, t ∉ C → t ≠ v →
      kernel w q u t * occupancyMoment (kernel w q) n t z = 0 := by
    intro t ht htv
    have hut : u ≠ t := by intro h; subst t; exact ht hu
    have hw := hout t ht htv
    simp [kernel, hut, hw]
    grind
  change sum (List.finRange N) (fun t => kernel w q u t * occupancyMoment (kernel w q) n t z) = _
  rw [hsupport N K C v _ hC hv hvanish]
  simp [kernel, huv]

theorem singleForcingStep_of_prerequisites
    (hcross : CrossRecoveryGoal) (hsym : OccupancySymmetryGoal)
    (hsupport : FiniteSumSupportGoal) (hfirst : OccupancyZeroOneGoal)
    (hcongr : FiniteSumCongrGoal) : SingleForcingStepGoal := by
  intro N K _ w q C M H u v hC hw hu hv ha hout hH hM
  have hkernel : ∀ x y, kernel w q x y = kernel w q y x := by
    intro x y
    by_cases hxy : x = y
    · subst y; rfl
    · simp [kernel, hxy, Ne.symm hxy, hw x y]
  have hsymm := hsym N K (kernel w q) hkernel
  have hcross' := hcross N K w q C M H u v hC hu hv ha hout hM
  have hrow (t : Fin N) := knownRow_eq w q C M H u t hfirst (by omega) hu hM
  have hdiag (n : Nat) (hn : n+2 ≤ H) :
      (crossEntry w C M u v (n+1) u -
        sum C (fun t => knownRow w M u t * crossEntry w C M u v n t)) / w u v =
          occupancyMoment (kernel w q) n v v := by
    have hleft : crossEntry w C M u v (n+1) u = occupancyMoment (kernel w q) (n+1) u v := by
      rw [hcross' (n+1) (by omega) u hu, hsymm (n+1) v u]
    have hsum : sum C (fun t => knownRow w M u t * crossEntry w C M u v n t) =
        sum C (fun t => kernel w q u t * occupancyMoment (kernel w q) n t v) := by
      apply hcongr
      intro t ht
      rw [hrow t, hcross' n (by omega) t ht, hsymm n v t]
    rw [hleft, hsum]
    exact isolate_nonzero _ _ _ _ ha (forcing_row_equation hsupport w q C u v hC hu hv hout n v)
  constructor
  · exact List.nodup_cons.mpr ⟨hv, hC⟩
  · intro n hn x hx y hy
    have hn2 : n+2 ≤ H := by omega
    by_cases hxv : x = v
    · subst x
      by_cases hyv : y = v
      · subst y
        simpa [extendMoments] using hdiag n hn2
      · have hyC : y ∈ C := (List.mem_cons.mp hy).resolve_left hyv
        simpa [extendMoments, hyv] using hcross' n (by omega) y hyC
    · have hxC : x ∈ C := (List.mem_cons.mp hx).resolve_left hxv
      by_cases hyv : y = v
      · subst y
        have h := (hcross' n (by omega) x hxC).trans (hsymm n v x)
        simpa [extendMoments, hxv] using h
      · have hyC : y ∈ C := (List.mem_cons.mp hy).resolve_left hyv
        simpa [extendMoments, hxv, hyv] using hM n (by omega) x hxC y hyC

theorem finite_sum_support : FiniteSumSupportGoal := by
  intro N K _ C v f hC hv hs
  exact sum_support_split C v f hC hv hs

theorem finite_sum_congr : FiniteSumCongrGoal := by
  intro A K _ xs f g h
  exact sum_congr xs f g h

theorem cross_recovery : CrossRecoveryGoal :=
  crossRecovery_of_prerequisites finite_sum_support occupancy_zero_one finite_sum_congr

theorem single_forcing_step : SingleForcingStepGoal :=
  singleForcingStep_of_prerequisites cross_recovery occupancy_symmetry
    finite_sum_support occupancy_zero_one finite_sum_congr

#print axioms cross_recovery
#print axioms single_forcing_step

end MathAILab.HiddenQProof
