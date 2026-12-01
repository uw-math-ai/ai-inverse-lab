/- This file is concatenated after HiddenQTarget.lean by q_obligations.py.
It supplies definitions and proof obligations, not assumed facts or proofs.
occupancyMoment P n is the ordinary n-step kernel P^n. It is deliberately
different from firstHit P n, which counts first positive hits/returns only. -/
namespace MathAILab.HiddenQ

def occupancyMoment {N : Nat} {K : Type} [Lean.Grind.Field K]
    (P : Matrix N K) : Nat → Matrix N K
  | 0 => fun x y => if x = y then 1 else 0
  | n+1 => fun x y => sum (List.finRange N) (fun z => P x z * occupancyMoment P n z y)

def MomentInvariant {N : Nat} {K : Type} [Lean.Grind.Field K]
    (P : Matrix N K) (C : List (Fin N)) (M : Nat → Matrix N K) (H : Nat) : Prop :=
  ∀ n, n ≤ H → ∀ x, x ∈ C → ∀ y, y ∈ C → M n x y = occupancyMoment P n x y

/-- A locally valid forcing list, with no terminal spanning requirement. -/
def ForcingPrefix {N : Nat} {K : Type} [Lean.Grind.Field K]
    (w : Matrix N K) (C : List (Fin N)) : List (Fin N × Fin N) → Prop
  | [] => True
  | (u,v)::rest => u ∈ C ∧ v ∉ C ∧ w u v ≠ 0 ∧
      (∀ z, z ∉ C → z ≠ v → w u z = 0) ∧ ForcingPrefix w (v::C) rest

end MathAILab.HiddenQ

namespace MathAILab
open HiddenQ

-- BEGIN q-kernel-diagonal
def KernelDiagonalGoal : Prop :=
  ∀ (N : Nat) (K : Type) [Lean.Grind.Field K] (w : Matrix N K) (q : Fin N → K) (x : Fin N),
    firstHit (kernel w q) 1 x x = capacity w x - q x
-- END q-kernel-diagonal

-- BEGIN q-data-truncation
def DataTruncationGoal : Prop :=
  ∀ (N : Nat) (K : Type) [Lean.Grind.Field K] (B : List (Fin N))
    (H : Nat) (data : Nat → Matrix N K) (n : Nat) (x y : Fin N),
    n ≤ H → x ∈ B → y ∈ B → truncateData B H data n x y = data n x y
-- END q-data-truncation

-- BEGIN q-finite-sum-congr
def FiniteSumCongrGoal : Prop :=
  ∀ (A K : Type) [Lean.Grind.Field K] (xs : List A) (f g : A → K),
    (∀ x, x ∈ xs → f x = g x) → sum xs f = sum xs g
-- END q-finite-sum-congr

-- BEGIN q-finite-sum-linear
def FiniteSumLinearGoal : Prop :=
  ∀ (A K : Type) [Lean.Grind.Field K] (xs : List A) (f g : A → K) (a : K),
    sum xs (fun x => f x + g x) = sum xs f + sum xs g ∧
    sum xs (fun x => a * f x) = a * sum xs f ∧
    sum xs (fun x => f x * a) = sum xs f * a
-- END q-finite-sum-linear

-- BEGIN q-finite-sum-swap
def FiniteSumSwapGoal : Prop :=
  ∀ (A D K : Type) [Lean.Grind.Field K] (xs : List A) (ys : List D) (f : A → D → K),
    sum xs (fun x => sum ys (f x)) = sum ys (fun y => sum xs (fun x => f x y))
-- END q-finite-sum-swap

-- BEGIN q-finite-sum-monotone
def FiniteSumMonotoneGoal : Prop :=
  ∀ (A K : Type) [Lean.Grind.Field K] [LE K] [LT K]
    [Std.IsLinearOrder K] [Std.LawfulOrderLT K] [Lean.Grind.OrderedRing K]
    (xs : List A) (f g : A → K),
    (∀ x, x ∈ xs → f x ≤ g x) → sum xs f ≤ sum xs g
-- END q-finite-sum-monotone

-- BEGIN q-finite-sum-delta
def FiniteSumDeltaGoal : Prop :=
  ∀ (A K : Type) [DecidableEq A] [Lean.Grind.Field K]
    (xs : List A) (x : A) (f : A → K), xs.Nodup → x ∈ xs →
    sum xs (fun y => if y = x then f y else 0) = f x
-- END q-finite-sum-delta

-- BEGIN q-finite-sum-support
def FiniteSumSupportGoal : Prop :=
  ∀ (N : Nat) (K : Type) [Lean.Grind.Field K]
    (C : List (Fin N)) (v : Fin N) (f : Fin N → K),
    C.Nodup → v ∉ C → (∀ z, z ∉ C → z ≠ v → f z = 0) →
    sum (List.finRange N) f = sum C f + f v
-- END q-finite-sum-support

-- BEGIN q-occupancy-zero-one
def OccupancyZeroOneGoal : Prop :=
  ∀ (N : Nat) (K : Type) [Lean.Grind.Field K] (P : Matrix N K) (x y : Fin N),
    occupancyMoment P 0 x y = (if x = y then 1 else 0) ∧ occupancyMoment P 1 x y = P x y
-- END q-occupancy-zero-one

-- BEGIN q-occupancy-right-recurrence
def OccupancyRightRecurrenceGoal : Prop :=
  ∀ (N : Nat) (K : Type) [Lean.Grind.Field K] (P : Matrix N K) (n : Nat) (x y : Fin N),
    occupancyMoment P (n+1) x y =
      sum (List.finRange N) (fun z => occupancyMoment P n x z * P z y)
-- END q-occupancy-right-recurrence

-- BEGIN q-occupancy-symmetry
def OccupancySymmetryGoal : Prop :=
  ∀ (N : Nat) (K : Type) [Lean.Grind.Field K] (P : Matrix N K),
    (∀ x y, P x y = P y x) → ∀ n x y, occupancyMoment P n x y = occupancyMoment P n y x
-- END q-occupancy-symmetry

-- BEGIN q-first-hit-renewal
def FirstHitRenewalGoal : Prop :=
  ∀ (N : Nat) (K : Type) [Lean.Grind.Field K] (P : Matrix N K) (n : Nat) (x y : Fin N),
    occupancyMoment P (n+1) x y = sum (List.finRange (n+1)) (fun j =>
      firstHit P (j.val+1) x y * occupancyMoment P (n-j.val) y y)
-- END q-first-hit-renewal

-- BEGIN q-boundary-renewal
def BoundaryRenewalGoal : Prop :=
  ∀ (N : Nat) (K : Type) [Lean.Grind.Field K] (P : Matrix N K)
    (B : List (Fin N)) (data : Nat → Matrix N K) (H : Nat),
    (∀ n, 1 ≤ n → n ≤ H → ∀ x, x ∈ B → ∀ y, y ∈ B → data n x y = firstHit P n x y) →
    MomentInvariant P B (boundaryMoment B (truncateData B H data)) H
-- END q-boundary-renewal

-- BEGIN q-propagate-contains
def PropagateContainsGoal : Prop :=
  ∀ (N : Nat) (K : Type) [Lean.Grind.Field K] (w : Matrix N K)
    (C : List (Fin N)) (M : Nat → Matrix N K) (forces : List (Fin N × Fin N)),
    ∀ x, x ∈ C → x ∈ (propagate w C M forces).1
-- END q-propagate-contains

-- BEGIN q-forcing-prefix
def ForcingPrefixGoal : Prop :=
  ∀ (N : Nat) (K : Type) [Lean.Grind.Field K] (w : Matrix N K)
    (C : List (Fin N)) (forces : List (Fin N × Fin N)) (k : Nat),
    validForcing w C forces → ForcingPrefix w C (forces.take k)
-- END q-forcing-prefix

-- BEGIN q-horizon-budget
def HorizonBudgetGoal : Prop :=
  ∀ (A : Type) (forces : List A) (T : Nat), 1 ≤ T →
    2 * (forces.take (T-1)).length + 1 ≤ 2*T-1 ∧
    1 ≤ 2*T-1 - 2 * (forces.take (T-1)).length
-- END q-horizon-budget

-- BEGIN q-cross-recovery
def CrossRecoveryGoal : Prop :=
  ∀ (N : Nat) (K : Type) [Lean.Grind.Field K] (w : Matrix N K) (q : Fin N → K)
    (C : List (Fin N)) (M : Nat → Matrix N K) (H : Nat) (u v : Fin N),
    C.Nodup → u ∈ C → v ∉ C → w u v ≠ 0 →
    (∀ z, z ∉ C → z ≠ v → w u z = 0) →
    MomentInvariant (kernel w q) C M H →
    ∀ n, n+1 ≤ H → ∀ z, z ∈ C →
      crossEntry w C M u v n z = occupancyMoment (kernel w q) n v z
-- END q-cross-recovery

-- BEGIN q-single-forcing-step
def SingleForcingStepGoal : Prop :=
  ∀ (N : Nat) (K : Type) [Lean.Grind.Field K] (w : Matrix N K) (q : Fin N → K)
    (C : List (Fin N)) (M : Nat → Matrix N K) (H : Nat) (u v : Fin N),
    C.Nodup → (∀ x y, w x y = w y x) →
    u ∈ C → v ∉ C → w u v ≠ 0 →
    (∀ z, z ∉ C → z ≠ v → w u z = 0) → 2 ≤ H →
    MomentInvariant (kernel w q) C M H →
    (v::C).Nodup ∧ MomentInvariant (kernel w q) (v::C) (extendMoments w C M u v) (H-2)
-- END q-single-forcing-step

-- BEGIN q-propagation-invariant
def PropagationInvariantGoal : Prop :=
  ∀ (N : Nat) (K : Type) [Lean.Grind.Field K] (w : Matrix N K) (q : Fin N → K)
    (C : List (Fin N)) (M : Nat → Matrix N K) (H : Nat) (forces : List (Fin N × Fin N)),
    C.Nodup → (∀ x y, w x y = w y x) → ForcingPrefix w C forces →
    2 * forces.length ≤ H → MomentInvariant (kernel w q) C M H →
    let result := propagate w C M forces
    result.1.Nodup ∧ (∀ x, x ∈ C → x ∈ result.1) ∧
      MomentInvariant (kernel w q) result.1 result.2 (H - 2 * forces.length)
-- END q-propagation-invariant

-- BEGIN q-recovered-moment-invariant
def RecoveredMomentInvariantGoal : Prop :=
  ∀ (N : Nat) (K : Type) [Lean.Grind.Field K] (w : Matrix N K) (q : Fin N → K)
    (B : List (Fin N)) (data : Nat → Matrix N K) (T : Nat) (forces : List (Fin N × Fin N)),
    B.Nodup → (∀ x y, w x y = w y x) → validForcing w B forces → 1 ≤ T →
    (∀ n, 1 ≤ n → n ≤ 2*T-1 → ∀ x, x ∈ B → ∀ y, y ∈ B → data n x y = firstHit (kernel w q) n x y) →
    let result := recoveredState w B data T forces
    (∀ x, x ∈ B → x ∈ result.1) ∧
      MomentInvariant (kernel w q) result.1 result.2 (2*T-1 - 2*(forces.take (T-1)).length) ∧
      (∀ x, x ∈ result.1 → result.2 1 x x = capacity w x - q x)
-- END q-recovered-moment-invariant

-- BEGIN q-recovered-reconstruction
def RecoveredReconstructionGoal : Prop :=
  ∀ (N : Nat) (K : Type) [Lean.Grind.Field K] (w : Matrix N K) (q knownQ : Fin N → K)
    (B : List (Fin N)) (data : Nat → Matrix N K) (T : Nat) (forces : List (Fin N × Fin N)),
    B.Nodup → (∀ x y, w x y = w y x) → validForcing w B forces → 1 ≤ T →
    (∀ x, x ∈ B → knownQ x = q x) →
    (∀ n, 1 ≤ n → n ≤ 2*T-1 → ∀ x, x ∈ B → ∀ y, y ∈ B → data n x y = firstHit (kernel w q) n x y) →
    ∀ x, x ∈ (recoveredState w B data T forces).1 → estimate w B knownQ data T forces x = q x
-- END q-recovered-reconstruction

-- BEGIN q-summed-midpoint-bound
def SummedMidpointBoundGoal : Prop :=
  ∀ (N : Nat) (K : Type) [Lean.Grind.Field K] [LE K] [LT K]
    [Std.IsLinearOrder K] [Std.LawfulOrderLT K] [Lean.Grind.OrderedRing K]
    (w : Matrix N K) (B C : List (Fin N)) (qhat q : Fin N → K),
    (∀ x, x ∈ B → x ∈ C) → (∀ x, 0 ≤ q x ∧ q x ≤ capacity w x) →
    (∀ x, x ∈ C → qhat x = q x) → (∀ x, x ∉ C → qhat x = capacity w x / 2) →
    squaredError B qhat q ≤ remainingBound w C
-- END q-summed-midpoint-bound

-- BEGIN q-recovered-error-bound
def RecoveredErrorBoundGoal : Prop :=
  ∀ (N : Nat) (K : Type) [Lean.Grind.Field K] [LE K] [LT K]
    [Std.IsLinearOrder K] [Std.LawfulOrderLT K] [Lean.Grind.OrderedRing K]
    (w : Matrix N K) (q knownQ : Fin N → K) (B : List (Fin N))
    (data : Nat → Matrix N K) (T : Nat) (forces : List (Fin N × Fin N)),
    B.Nodup → (∀ x y, w x y = w y x) → validForcing w B forces → 1 ≤ T →
    (∀ x, 0 ≤ q x ∧ q x ≤ capacity w x) → (∀ x, x ∈ B → knownQ x = q x) →
    (∀ n, 1 ≤ n → n ≤ 2*T-1 → ∀ x, x ∈ B → ∀ y, y ∈ B → data n x y = firstHit (kernel w q) n x y) →
    squaredError B (estimate w B knownQ data T forces) q ≤ remainingBound w (recoveredState w B data T forces).1
-- END q-recovered-error-bound

-- BEGIN q-forcing-coverage
def ForcingCoverageGoal : Prop :=
  ∀ (N : Nat) (K : Type) [Lean.Grind.Field K] (w : Matrix N K)
    (C : List (Fin N)) (M : Nat → Matrix N K) (forces : List (Fin N × Fin N)),
    validForcing w C forces → ∀ x, x ∈ (propagate w C M forces).1
-- END q-forcing-coverage

-- BEGIN q-full-recovery
def FullRecoveryGoal : Prop :=
  ∀ (N : Nat) (K : Type) [Lean.Grind.Field K] (w : Matrix N K) (q knownQ : Fin N → K)
    (B : List (Fin N)) (data : Nat → Matrix N K) (T : Nat) (forces : List (Fin N × Fin N)),
    B.Nodup → (∀ x y, w x y = w y x) → validForcing w B forces → 1 ≤ T →
    (∀ x, x ∈ B → knownQ x = q x) →
    (∀ n, 1 ≤ n → n ≤ 2*T-1 → ∀ x, x ∈ B → ∀ y, y ∈ B → data n x y = firstHit (kernel w q) n x y) →
    forces.length < T → ∀ x, estimate w B knownQ data T forces x = q x
-- END q-full-recovery

end MathAILab
