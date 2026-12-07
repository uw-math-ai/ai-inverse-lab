import HiddenQSpec

/- Structural proofs for the executable reconstruction. The list, coverage,
   and horizon theorems below are unconditional. `propagation_invariant_of_step`
   explicitly takes the one-step theorem as a parameter: it is a checked
   composition theorem, not a certification that the one-step theorem holds. -/
namespace MathAILab.HiddenQProof
open MathAILab.HiddenQ

theorem propagate_contains : PropagateContainsGoal := by
  intro N K field w C M forces
  induction forces generalizing C M with
  | nil =>
    intro x hx
    exact hx
  | cons edge rest ih =>
    rcases edge with ⟨u, v⟩
    intro x hx
    exact ih (v :: C) (extendMoments w C M u v) x (List.mem_cons_of_mem v hx)

theorem forcing_prefix : ForcingPrefixGoal := by
  intro N K field w C forces k
  induction k generalizing C forces with
  | zero =>
    intro hvalid
    simp only [List.take_zero, ForcingPrefix]
  | succ k ih =>
    cases forces with
    | nil =>
      intro hvalid
      simp only [List.take_nil, ForcingPrefix]
    | cons edge rest =>
      rcases edge with ⟨u, v⟩
      intro hvalid
      rcases hvalid with ⟨hu, hv, ha, hzero, hrest⟩
      simp only [List.take_succ_cons, ForcingPrefix]
      exact ⟨hu, hv, ha, hzero, ih (v :: C) rest hrest⟩

theorem horizon_budget : HorizonBudgetGoal := by
  intro A forces T hT
  have hlength : (forces.take (T - 1)).length ≤ T - 1 := by
    rw [List.length_take]
    exact Nat.min_le_left _ _
  omega

theorem forcing_coverage : ForcingCoverageGoal := by
  intro N K field w C M forces
  induction forces generalizing C M with
  | nil =>
    intro hvalid x
    exact hvalid x
  | cons edge rest ih =>
    rcases edge with ⟨u, v⟩
    intro hvalid
    exact ih (v :: C) (extendMoments w C M u v) hvalid.2.2.2.2

/-- Conditional composition: this theorem does not assume the final invariant;
    it derives it by induction from the separately stated one-step theorem. -/
theorem propagation_invariant_of_step
    (single_step : SingleForcingStepGoal) : PropagationInvariantGoal := by
  intro N K field w q C M H forces
  induction forces generalizing C M H with
  | nil =>
    intro hnodup hsym hprefix hbudget hM
    refine ⟨hnodup, ?_, ?_⟩
    · intro x hx
      exact hx
    · exact hM
  | cons edge rest ih =>
    rcases edge with ⟨u, v⟩
    intro hnodup hsym hprefix hbudget hM
    rcases hprefix with ⟨hu, hv, ha, hzero, hrest⟩
    have hH : 2 ≤ H := by
      simp only [List.length_cons] at hbudget
      omega
    have hstep := single_step N K w q C M H u v
      hnodup hsym hu hv ha hzero hH hM
    have hremaining : 2 * rest.length ≤ H - 2 := by
      simp only [List.length_cons] at hbudget
      omega
    have hind := ih (v :: C) (extendMoments w C M u v) (H - 2)
      hstep.1 hsym hrest hremaining hstep.2
    have hindex : (H - 2) - 2 * rest.length = H - 2 * (rest.length + 1) := by
      omega
    refine ⟨hind.1, ?_, ?_⟩
    · intro x hx
      exact hind.2.1 x (List.mem_cons_of_mem v hx)
    · simpa only [propagate, List.length_cons, hindex] using hind.2.2

theorem recovered_contains
    {N : Nat} {K : Type} [Lean.Grind.Field K]
    (w : Matrix N K) (B : List (Fin N)) (data : Nat → Matrix N K)
    (T : Nat) (forces : List (Fin N × Fin N)) :
    ∀ x, x ∈ B → x ∈ (recoveredState w B data T forces).1 := by
  exact propagate_contains N K w B (boundaryMoment B (truncateData B (2*T-1) data))
    (forces.take (T-1))

theorem recovered_coverage
    {N : Nat} {K : Type} [Lean.Grind.Field K]
    (w : Matrix N K) (B : List (Fin N)) (data : Nat → Matrix N K)
    (T : Nat) (forces : List (Fin N × Fin N))
    (hvalid : validForcing w B forces) (hfull : forces.length < T) :
    ∀ x, x ∈ (recoveredState w B data T forces).1 := by
  unfold recoveredState
  rw [List.take_of_length_le (by omega)]
  exact forcing_coverage N K w B (boundaryMoment B (truncateData B (2*T-1) data)) forces hvalid

/-- Conditional on the three explicit mathematical prerequisites, the actual
    observed-data reconstruction has the invariant and its order-one diagonal. -/
theorem recovered_moment_invariant_of
    (boundary_renewal : BoundaryRenewalGoal)
    (single_step : SingleForcingStepGoal)
    (zero_one : OccupancyZeroOneGoal) : RecoveredMomentInvariantGoal := by
  intro N K field w q B data T forces hnodup hsym hvalid hT hdata
  have hboundary := boundary_renewal N K (kernel w q) B data (2*T-1) hdata
  have hprefix := forcing_prefix N K w B forces (T-1) hvalid
  have hbudget := horizon_budget (Fin N × Fin N) forces T hT
  have hprop := propagation_invariant_of_step single_step N K w q B
    (boundaryMoment B (truncateData B (2*T-1) data)) (2*T-1) (forces.take (T-1))
    hnodup hsym hprefix (by omega) hboundary
  refine ⟨hprop.2.1, hprop.2.2, ?_⟩
  intro x hx
  have hmoment := hprop.2.2 1 hbudget.2 x hx x hx
  have hdiagonal := (zero_one N K (kernel w q) x x).2
  calc
    (recoveredState w B data T forces).2 1 x x = occupancyMoment (kernel w q) 1 x x := hmoment
    _ = kernel w q x x := hdiagonal
    _ = capacity w x - q x := by simp [kernel]

theorem recovered_reconstruction_of
    (moments : RecoveredMomentInvariantGoal) : RecoveredReconstructionGoal := by
  intro N K field w q knownQ B data T forces hnodup hsym hvalid hT hknown hdata x hx
  have hmoment := moments N K w q B data T forces hnodup hsym hvalid hT hdata
  unfold estimate
  by_cases hB : x ∈ B
  · simpa only [ite_eq_left hB] using hknown x hB
  · rw [ite_eq_right hB, ite_eq_left hx, hmoment.2.2 x hx]
    grind

theorem full_recovery_of_reconstruction
    (reconstruction : RecoveredReconstructionGoal) : FullRecoveryGoal := by
  intro N K field w q knownQ B data T forces hnodup hsym hvalid hT hknown hdata hfull x
  have hx := recovered_coverage w B data T forces hvalid hfull x
  exact reconstruction N K w q knownQ B data T forces hnodup hsym hvalid hT hknown hdata x hx

/-- Retained live-model midpoint proof, freshly rechecked in this module. -/
theorem midpoint_error : MidpointErrorGoal := by
  intro K fieldInstance leInstance ltInstance linearOrder lawfulLT orderedRing a b t hat htb
  have h1 : 0 ≤ t - a := by
    have : a ≤ t := hat
    grind
  have h2 : 0 ≤ b - t := by
    have : t ≤ b := htb
    grind
  have hnonneg : 0 ≤ (t - a) * (b - t) := by
    apply Lean.Grind.OrderedRing.mul_nonneg
    · exact h1
    · exact h2
  have hidentity : ((b - a) / 2)^2 - (t - (a + b) / 2)^2 = (t - a) * (b - t) := by
    grind
  have hdiff : 0 ≤ ((b - a) / 2)^2 - (t - (a + b) / 2)^2 := by
    simpa [hidentity] using hnonneg
  have : (t - (a + b) / 2)^2 ≤ ((b - a) / 2)^2 := by
    have : 0 ≤ ((b - a) / 2)^2 - (t - (a + b) / 2)^2 := hdiff
    grind
  exact this

/-- Retained live-model order proof for the exact fold-based sum. -/
theorem finite_sum_monotone : FiniteSumMonotoneGoal := by
  intro A K instField instLE instLT instLin instLaw instOrd xs
  induction xs with
  | nil =>
    intro f g hfg
    unfold sum
    simp [List.foldr_nil]
  | cons x xs ih =>
    intro f g hfg
    have hxmem : x ∈ (x :: xs) := by
      exact List.mem_cons_self
    have h_head : f x ≤ g x := hfg x hxmem
    have h_tail : ∀ y, y ∈ xs → f y ≤ g y := by
      intro y hy
      have hymem : y ∈ (x :: xs) := by
        exact List.mem_cons_of_mem x hy
      exact hfg y hymem
    have ih_apply : sum xs f ≤ sum xs g := ih f g h_tail
    have hsumf : sum (x :: xs) f = f x + sum xs f := by
      unfold sum
      simp [List.foldr_cons]
    have hsumg : sum (x :: xs) g = g x + sum xs g := by
      unfold sum
      simp [List.foldr_cons]
    rw [hsumf, hsumg]
    grind

/-- The midpoint and monotonicity inputs are separately checked propositions.
    This theorem proves their application to the exact finite error sum. -/
theorem summed_midpoint_bound_of
    (midpoint : MidpointErrorGoal)
    (sum_monotone : FiniteSumMonotoneGoal) : SummedMidpointBoundGoal := by
  intro N K field le lt order lawful ordered w B C qhat q hBC hadmissible hcorrect hmidpoint
  unfold squaredError remainingBound
  apply sum_monotone (Fin N) K (List.finRange N)
    (fun x => if x ∈ B then 0 else (qhat x-q x)^2)
    (fun x => if x ∈ C then 0 else (capacity w x/2)^2)
  intro x hx
  by_cases hC : x ∈ C
  · have hq := hcorrect x hC
    by_cases hB : x ∈ B
    · simp only [ite_eq_left hB, ite_eq_left hC]
      grind
    · simp only [ite_eq_right hB, ite_eq_left hC, hq]
      grind
  · have hB : x ∉ B := by
      intro hxB
      exact hC (hBC x hxB)
    rw [ite_eq_right hB, ite_eq_right hC, hmidpoint x hC]
    have hpoint := midpoint K 0 (capacity w x) (q x) (hadmissible x).1 (hadmissible x).2
    grind

theorem summed_midpoint_bound : SummedMidpointBoundGoal :=
  summed_midpoint_bound_of midpoint_error finite_sum_monotone

theorem recovered_error_bound_of
    (reconstruction : RecoveredReconstructionGoal)
    (summed_bound : SummedMidpointBoundGoal) : RecoveredErrorBoundGoal := by
  intro N K field le lt order lawful ordered w q knownQ B data T forces
    hnodup hsym hvalid hT hadmissible hknown hdata
  apply summed_bound N K w B (recoveredState w B data T forces).1
    (estimate w B knownQ data T forces) q
    (recovered_contains w B data T forces) hadmissible
    (reconstruction N K w q knownQ B data T forces hnodup hsym hvalid hT hknown hdata)
  intro x hx
  have hB : x ∉ B := by
    intro hxB
    exact hx (recovered_contains w B data T forces x hxB)
  unfold estimate
  rw [ite_eq_right hB, ite_eq_right hx]

/-- This final assembly retains the original target verbatim. It is conditional
    until every supplied prerequisite is discharged by a concrete proof. -/
theorem hidden_q_recovery_of
    (reconstruction : RecoveredReconstructionGoal)
    (error_bound : RecoveredErrorBoundGoal)
    (full_recovery : FullRecoveryGoal) : HiddenQRecoveryGoal := by
  intro N K field le lt order lawful ordered w B q knownQ data T forces
    hnodup hnonempty hdiag hsym hweights hcapacity hadmissible hknown hvalid hT hdata
  exact ⟨reconstruction N K w q knownQ B data T forces hnodup hsym hvalid hT hknown hdata,
    error_bound N K w q knownQ B data T forces hnodup hsym hvalid hT hadmissible hknown hdata,
    full_recovery N K w q knownQ B data T forces hnodup hsym hvalid hT hknown hdata⟩

end MathAILab.HiddenQProof

#print axioms MathAILab.HiddenQProof.propagate_contains
#print axioms MathAILab.HiddenQProof.forcing_prefix
#print axioms MathAILab.HiddenQProof.horizon_budget
#print axioms MathAILab.HiddenQProof.forcing_coverage
#print axioms MathAILab.HiddenQProof.propagation_invariant_of_step
#print axioms MathAILab.HiddenQProof.recovered_contains
#print axioms MathAILab.HiddenQProof.recovered_coverage
#print axioms MathAILab.HiddenQProof.recovered_moment_invariant_of
#print axioms MathAILab.HiddenQProof.recovered_reconstruction_of
#print axioms MathAILab.HiddenQProof.full_recovery_of_reconstruction
#print axioms MathAILab.HiddenQProof.midpoint_error
#print axioms MathAILab.HiddenQProof.finite_sum_monotone
#print axioms MathAILab.HiddenQProof.summed_midpoint_bound_of
#print axioms MathAILab.HiddenQProof.summed_midpoint_bound
#print axioms MathAILab.HiddenQProof.recovered_error_bound_of
#print axioms MathAILab.HiddenQProof.hidden_q_recovery_of
