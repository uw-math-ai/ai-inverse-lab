import Lean

/- Executable specification, not a reference proof.
Weighted positive-time first-hit masses are defined by the finite killed-kernel
recurrence. The goal quantifies over ordered fields, including the real-valued
interpretation; it does not assume reconstruction or uniqueness in a premise. -/
namespace MathAILab.HiddenQ

abbrev Matrix (N : Nat) (K : Type) := Fin N → Fin N → K

def sum {A K : Type} [Lean.Grind.Field K] (xs : List A) (f : A → K) : K :=
  xs.foldr (fun x acc => f x + acc) 0

def capacity {N : Nat} {K : Type} [Lean.Grind.Field K] (w : Matrix N K) (x : Fin N) : K :=
  1 - sum (List.finRange N) (w x)

def kernel {N : Nat} {K : Type} [Lean.Grind.Field K]
    (w : Matrix N K) (q : Fin N → K) : Matrix N K :=
  fun x y => if x = y then capacity w x - q x else w x y

def firstHit {N : Nat} {K : Type} [Lean.Grind.Field K]
    (P : Matrix N K) : Nat → Matrix N K
  | 0 => fun _ _ => 0
  | n+1 => fun x y => if n = 0 then P x y else
      sum (List.finRange N) (fun z => if z = y then 0 else P x z * firstHit P n z y)

def boundaryMoment {N : Nat} {K : Type} [Lean.Grind.Field K]
    (B : List (Fin N)) (data : Nat → Matrix N K) (n : Nat) : Matrix N K :=
  fun x y => if x ∈ B ∧ y ∈ B then
    match n with
    | 0 => if x = y then 1 else 0
    | k+1 => sum (List.finRange (k+1)) (fun j =>
        data (j.val+1) x y * boundaryMoment B data (k-j.val) y y)
    else 0
termination_by n
decreasing_by omega

def truncateData {N : Nat} {K : Type} [Lean.Grind.Field K]
    (B : List (Fin N)) (H : Nat) (data : Nat → Matrix N K) : Nat → Matrix N K :=
  fun n x y => if n ≤ H ∧ x ∈ B ∧ y ∈ B then data n x y else 0

def knownRow {N : Nat} {K : Type} [Lean.Grind.Field K]
    (w : Matrix N K) (M : Nat → Matrix N K) (u t : Fin N) : K :=
  if u = t then M 1 u u else w u t

def crossEntry {N : Nat} {K : Type} [Lean.Grind.Field K]
    (w : Matrix N K) (C : List (Fin N)) (M : Nat → Matrix N K)
    (u v : Fin N) (n : Nat) (z : Fin N) : K :=
  (M (n+1) u z - sum C (fun t => knownRow w M u t * M n t z)) / w u v

def extendMoments {N : Nat} {K : Type} [Lean.Grind.Field K]
    (w : Matrix N K) (C : List (Fin N)) (M : Nat → Matrix N K)
    (u v : Fin N) : Nat → Matrix N K := fun n x y =>
  if x = v then
    if y = v then
      (crossEntry w C M u v (n+1) u -
        sum C (fun t => knownRow w M u t * crossEntry w C M u v n t)) / w u v
    else crossEntry w C M u v n y
  else if y = v then crossEntry w C M u v n x else M n x y

def propagate {N : Nat} {K : Type} [Lean.Grind.Field K]
    (w : Matrix N K) (C : List (Fin N)) (M : Nat → Matrix N K) :
    List (Fin N × Fin N) → List (Fin N) × (Nat → Matrix N K)
  | [] => (C, M)
  | (u,v)::rest => propagate w (v::C) (extendMoments w C M u v) rest

def validForcing {N : Nat} {K : Type} [Lean.Grind.Field K]
    (w : Matrix N K) (C : List (Fin N)) : List (Fin N × Fin N) → Prop
  | [] => ∀ x, x ∈ C
  | (u,v)::rest => u ∈ C ∧ v ∉ C ∧ w u v ≠ 0 ∧
      (∀ z, z ∉ C → z ≠ v → w u z = 0) ∧ validForcing w (v::C) rest

def recoveredState {N : Nat} {K : Type} [Lean.Grind.Field K]
    (w : Matrix N K) (B : List (Fin N)) (data : Nat → Matrix N K)
    (T : Nat) (forces : List (Fin N × Fin N)) :=
  propagate w B (boundaryMoment B (truncateData B (2*T-1) data)) (forces.take (T-1))

def estimate {N : Nat} {K : Type} [Lean.Grind.Field K]
    (w : Matrix N K) (B : List (Fin N)) (knownQ : Fin N → K)
    (data : Nat → Matrix N K) (T : Nat) (forces : List (Fin N × Fin N)) : Fin N → K :=
  let recovered := recoveredState w B data T forces
  fun x => if x ∈ B then knownQ x else if x ∈ recovered.1 then
    capacity w x - recovered.2 1 x x else capacity w x / 2

def squaredError {N : Nat} {K : Type} [Lean.Grind.Field K]
    (B : List (Fin N)) (qhat q : Fin N → K) : K :=
  sum (List.finRange N) (fun x => if x ∈ B then 0 else (qhat x-q x)^2)

def remainingBound {N : Nat} {K : Type} [Lean.Grind.Field K]
    (w : Matrix N K) (C : List (Fin N)) : K :=
  sum (List.finRange N) (fun x => if x ∈ C then 0 else (capacity w x/2)^2)

end MathAILab.HiddenQ

namespace MathAILab
open HiddenQ

/-- Complete zero-forcing reconstruction target. There is deliberately no proof here. -/
def HiddenQRecoveryGoal : Prop :=
  ∀ (N : Nat) (K : Type) [Lean.Grind.Field K] [LE K] [LT K]
    [Std.IsLinearOrder K] [Std.LawfulOrderLT K] [Lean.Grind.OrderedRing K]
    (w : Matrix N K) (B : List (Fin N)) (q knownQ : Fin N → K)
    (data : Nat → Matrix N K) (T : Nat) (forces : List (Fin N × Fin N)),
    B.Nodup → B ≠ [] →
    (∀ x, w x x = 0) → (∀ x y, w x y = w y x) →
    (∀ x y, 0 ≤ w x y) → (∀ x, 0 ≤ capacity w x) →
    (∀ x, 0 ≤ q x ∧ q x ≤ capacity w x) →
    (∀ x, x ∈ B → knownQ x = q x) →
    validForcing w B forces → 1 ≤ T →
    (∀ n, 1 ≤ n → n ≤ 2*T-1 → ∀ x, x ∈ B → ∀ y, y ∈ B →
      data n x y = firstHit (kernel w q) n x y) →
    let recovered := recoveredState w B data T forces
    let qhat := estimate w B knownQ data T forces
    (∀ x, x ∈ recovered.1 → qhat x = q x) ∧
    squaredError B qhat q ≤ remainingBound w recovered.1 ∧
    (forces.length < T → ∀ x, qhat x = q x)


end MathAILab

namespace MathAILab
def MidpointErrorGoal : Prop :=
  ∀ (K : Type) [Lean.Grind.Field K] [LE K] [LT K]
    [Std.IsLinearOrder K] [Std.LawfulOrderLT K] [Lean.Grind.OrderedRing K]
    (a b t : K), a ≤ t → t ≤ b → (t-(a+b)/2)^2 ≤ ((b-a)/2)^2
end MathAILab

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


                                                                  
                                                                            
                                                                         
                                                                            
namespace MathAILab.HiddenQProof

open MathAILab.HiddenQ

variable {A D K : Type} [Lean.Grind.Field K]

@[simp] theorem sum_nil (f : A → K) : sum [] f = 0 := rfl

@[simp] theorem sum_cons (a : A) (xs : List A) (f : A → K) :
    sum (a::xs) f = f a + sum xs f := rfl

theorem sum_congr (xs : List A) (f g : A → K)
    (h : ∀ x, x ∈ xs → f x = g x) : sum xs f = sum xs g := by
  induction xs with
  | nil => rfl
  | cons a xs ih =>
    rw [sum_cons, sum_cons, h a (List.mem_cons_self)]
    rw [ih (fun x hx => h x (List.mem_cons_of_mem a hx))]

@[simp] theorem sum_zero (xs : List A) : sum xs (fun _ => (0 : K)) = 0 := by
  induction xs with
  | nil => rfl
  | cons a xs ih => rw [sum_cons, ih]; grind

theorem sum_add (xs : List A) (f g : A → K) :
    sum xs (fun x => f x + g x) = sum xs f + sum xs g := by
  induction xs with
  | nil => simp only [sum_nil]; grind
  | cons a xs ih => simp only [sum_cons]; rw [ih]; grind

theorem sum_mul_left (xs : List A) (a : K) (f : A → K) :
    sum xs (fun x => a * f x) = a * sum xs f := by
  induction xs with
  | nil => simp only [sum_nil]; grind
  | cons x xs ih => simp only [sum_cons]; rw [ih]; grind

theorem sum_mul_right (xs : List A) (a : K) (f : A → K) :
    sum xs (fun x => f x * a) = sum xs f * a := by
  induction xs with
  | nil => simp only [sum_nil]; grind
  | cons x xs ih => simp only [sum_cons]; rw [ih]; grind

theorem sum_swap (xs : List A) (ys : List D) (f : A → D → K) :
    sum xs (fun x => sum ys (f x)) = sum ys (fun y => sum xs (fun x => f x y)) := by
  induction xs with
  | nil => simp only [sum_nil, sum_zero]
  | cons a xs ih =>
    simp only [sum_cons]
    rw [sum_add, ih]

theorem sum_delta_or_zero [DecidableEq A] (xs : List A) (hn : xs.Nodup)
    (x : A) (f : A → K) :
    sum xs (fun y => if y = x then f y else 0) = if x ∈ xs then f x else 0 := by
  induction xs with
  | nil => simp only [sum_nil, List.not_mem_nil, ite_false]
  | cons a xs ih =>
    have ha : a ∉ xs := (List.nodup_cons.mp hn).1
    have ht : xs.Nodup := (List.nodup_cons.mp hn).2
    rw [sum_cons, ih ht]
    by_cases hax : a = x
    · subst a
      simp [ha] <;> grind
    · by_cases hx : x ∈ xs
      · have hc : x ∈ a::xs := List.mem_cons_of_mem a hx
        simp [hax, hx, hc] <;> grind
      · have hc : x ∉ a::xs := by
          intro hmem
          rcases List.mem_cons.mp hmem with heq | htail
          · exact hax heq.symm
          · exact hx htail
        simp [hax, hx, hc] <;> grind

theorem sum_delta [DecidableEq A] (xs : List A) (hn : xs.Nodup)
    (x : A) (hx : x ∈ xs) (f : A → K) :
    sum xs (fun y => if y = x then f y else 0) = f x := by
  rw [sum_delta_or_zero xs hn x f, ite_eq_left hx]

theorem finRange_nodup (N : Nat) : (List.finRange N).Nodup := by
  apply List.nodup_iff_eq_of_getElem_eq.mpr
  intro i j hi hj hij
  have hv := congrArg Fin.val hij
  simpa using hv

theorem sum_support_split {N : Nat} (C : List (Fin N)) (v : Fin N)
    (f : Fin N → K) (hn : C.Nodup) (hv : v ∉ C)
    (hs : ∀ z, z ∉ C → z ≠ v → f z = 0) :
    sum (List.finRange N) f = sum C f + f v := by
  have pointwise : ∀ z, z ∈ List.finRange N →
      f z = sum C (fun x => if z = x then f z else 0) + (if z = v then f z else 0) := by
    intro z hz
    have hindicator : sum C (fun x => if z = x then f z else 0) =
        if z ∈ C then f z else 0 := by
      have hswap : sum C (fun x => if z = x then f z else 0) =
          sum C (fun x => if x = z then f x else 0) := by
        apply sum_congr
        intro x hx
        by_cases hzx : z = x
        · subst x; rfl
        · have hxz : x ≠ z := fun heq => hzx heq.symm
          simp [hzx, hxz]
      rw [hswap, sum_delta_or_zero C hn z f]
    rw [hindicator]
    by_cases hzC : z ∈ C
    · have hzv : z ≠ v := by intro heq; subst z; exact hv hzC
      simp [hzC, hzv] <;> grind
    · by_cases hzv : z = v
      · simp [hzv] <;> grind
      · rw [ite_eq_right hzC, ite_eq_right hzv, hs z hzC hzv]
        grind
  rw [sum_congr (List.finRange N) f _ pointwise, sum_add, sum_swap]
  have first : sum C (fun x => sum (List.finRange N) (fun z => if z = x then f z else 0)) = sum C f := by
    apply sum_congr
    intro x hx
    exact sum_delta (List.finRange N) (finRange_nodup N) x (List.mem_finRange x) f
  rw [first, sum_delta (List.finRange N) (finRange_nodup N) v (List.mem_finRange v) f]

end MathAILab.HiddenQProof


                                                                                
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

                                                                             
                                                                           

end MathAILab.HiddenQProof
open MathAILab.HiddenQProof

open MathAILab
open MathAILab.HiddenQ
set_option maxHeartbeats 200000
set_option maxRecDepth 512
theorem MathAILab.candidate : MathAILab.FirstHitRenewalGoal := by
  intro N K inst P n x y
  induction n generalizing x y with
  | zero =>
  
  
      have hL : occupancyMoment P 1 x y = P x y := by
        simpa using (MathAILab.HiddenQProof.occupancy_one (P := P) (x := x) (y := y))
  
      have hfin : List.finRange 1 = (0 : Fin 1) :: [] := by
        simpa using (List.finRange_succ (n := 0))
  
      have hR :
          sum (List.finRange 1)
              (fun j : Fin 1 =>
                firstHit P (j.val + 1) x y * occupancyMoment P (0 - j.val) y y)
            = firstHit P 1 x y := by
  
        rw [hfin, MathAILab.HiddenQProof.sum_cons, MathAILab.HiddenQProof.sum_nil]
  
        simp [firstHit, occupancyMoment]
  
      have hFH : firstHit P 1 x y = P x y := by
        simp [firstHit]
  
      calc
        occupancyMoment P 1 x y
            = P x y := hL
        _ = firstHit P 1 x y := by simpa using hFH.symm
        _ =
            sum (List.finRange 1)
              (fun j : Fin 1 =>
                firstHit P (j.val + 1) x y * occupancyMoment P (0 - j.val) y y) := by
              simpa using hR.symm
  | succ n ih =>
  
  
  
      have hL :
          occupancyMoment P (n + 2) x y =
            sum (List.finRange N)
              (fun z => occupancyMoment P (n + 1) x z * P z y) := by
        simpa using
          (MathAILab.HiddenQProof.occupancy_right (P := P) (n := n + 1) x y)
      rw [hL]
  
      have hsum :
          sum (List.finRange N)
              (fun z => occupancyMoment P (n + 1) x z * P z y) =
            sum (List.finRange N)
              (fun z =>
                sum (List.finRange (n + 1))
                  (fun j =>
                    firstHit P (j.val + 1) x z *
                      occupancyMoment P (n - j.val) z z) *
                  P z y) := by
        apply MathAILab.HiddenQProof.sum_congr
        intro z hz
        have ihz :
            occupancyMoment P (n + 1) x z =
              sum (List.finRange (n + 1))
                (fun j =>
                  firstHit P (j.val + 1) x z *
                    occupancyMoment P (n - j.val) z z) :=
          ih x z
        exact congrArg (fun t => t * P z y) ihz
      rw [hsum]
  
      have hmul :
          sum (List.finRange N)
              (fun z =>
                sum (List.finRange (n + 1))
                    (fun j =>
                      firstHit P (j.val + 1) x z *
                        occupancyMoment P (n - j.val) z z) *
                  P z y) =
            sum (List.finRange N)
              (fun z =>
                sum (List.finRange (n + 1))
                  (fun j =>
                    firstHit P (j.val + 1) x z *
                      occupancyMoment P (n - j.val) z z *
                      P z y)) := by
        apply MathAILab.HiddenQProof.sum_congr
        intro z hz
  
        have h :=
          (MathAILab.HiddenQProof.sum_mul_right
            (List.finRange (n + 1))
            (fun j =>
              firstHit P (j.val + 1) x z *
                occupancyMoment P (n - j.val) z z)
            (P z y))
        exact h.symm
      rw [hmul]
  
      have hswap :
          sum (List.finRange N)
              (fun z =>
                sum (List.finRange (n + 1))
                  (fun j =>
                    firstHit P (j.val + 1) x z *
                      occupancyMoment P (n - j.val) z z *
                      P z y)) =
            sum (List.finRange (n + 1))
              (fun j =>
                sum (List.finRange N)
                  (fun z =>
                    firstHit P (j.val + 1) x z *
                      occupancyMoment P (n - j.val) z z *
                      P z y)) := by
        simpa using
          (MathAILab.HiddenQProof.sum_swap
            (List.finRange N)
            (List.finRange (n + 1))
            (fun z j =>
              firstHit P (j.val + 1) x z *
                occupancyMoment P (n - j.val) z z *
                P z y))
      rw [hswap]

#print axioms MathAILab.candidate
