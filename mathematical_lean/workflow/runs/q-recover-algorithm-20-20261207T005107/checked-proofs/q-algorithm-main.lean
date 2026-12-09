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


end MathAILab.HiddenQProof


                                                                         
                                                                              
                                         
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

theorem MathAILab.AgentRecoveredMomentInvariant : MathAILab.RecoveredMomentInvariantGoal := by
  intro N K instK w q B data T forces hBnodup hsym hvalid hT hdata
  
  change
    (∀ x, x ∈ B → x ∈ (recoveredState w B data T forces).1) ∧
      MomentInvariant (kernel w q)
        (recoveredState w B data T forces).1
        (recoveredState w B data T forces).2
        (2*T-1 - 2*(forces.take (T-1)).length) ∧
      (∀ x, x ∈ (recoveredState w B data T forces).1 →
        (recoveredState w B data T forces).2 1 x x = capacity w x - q x)
  
  let M0 : Nat → Matrix N K :=
    boundaryMoment B (truncateData B (2*T-1) data)
  let forcesTake : List (Fin N × Fin N) := forces.take (T-1)
  
  have hboundary :
      MomentInvariant (kernel w q) B M0 (2*T-1) := by
    dsimp [M0]
  
    apply MathAILab.HiddenQProof.boundary_renewal
      (N := N) (K := K) (P := kernel w q) (B := B) (data := data) (H := 2*T-1)
    intro n hn1 hnH x hx y hy
    exact hdata n hn1 hnH x hx y hy
  
  have hprefix : ForcingPrefix w B forcesTake := by
    dsimp [forcesTake]
    have h' :=
      MathAILab.HiddenQProof.forcing_prefix N K w B forces (T-1) hvalid
    simpa using h'
  
  have hbudget :=
    MathAILab.HiddenQProof.horizon_budget (Fin N × Fin N) forces T hT
  have hHle : 2 * forcesTake.length ≤ 2*T - 1 := by
  
    have hb1 : 2 * forcesTake.length + 1 ≤ 2*T - 1 := by
      simpa [forcesTake] using hbudget.1
    have h0 : 2 * forcesTake.length ≤ 2 * forcesTake.length + 1 := by
      omega
    exact Nat.le_trans h0 hb1
  have hHpos :
      1 ≤ 2*T - 1 - 2 * (forces.take (T-1)).length := by
    simpa [forcesTake] using hbudget.2
  
  have hprop_goal :=
    MathAILab.HiddenQProof.propagation_invariant_of_step
      MathAILab.HiddenQProof.single_forcing_step
  have hprop :=
    hprop_goal N K w q B M0 (2*T-1) forcesTake
      hBnodup hsym hprefix hHle hboundary
  
  have hMI_prop :
      MomentInvariant (kernel w q)
        (propagate w B M0 forcesTake).1
        (propagate w B M0 forcesTake).2
        (2*T-1 - 2 * forcesTake.length) := by
    have htrip :
        (propagate w B M0 forcesTake).1.Nodup ∧
        (∀ x, x ∈ B → x ∈ (propagate w B M0 forcesTake).1) ∧
        MomentInvariant (kernel w q)
          (propagate w B M0 forcesTake).1
          (propagate w B M0 forcesTake).2
          (2*T-1 - 2 * forcesTake.length) := by
      simpa using hprop
    exact (And.right htrip).2
  
  have hMI_rec_aux :
      MomentInvariant (kernel w q)
        (recoveredState w B data T forces).1
        (recoveredState w B data T forces).2
        (2*T-1 - 2 * forcesTake.length) := by
    simpa [recoveredState, M0, forcesTake] using hMI_prop
  have hMI_rec :
      MomentInvariant (kernel w q)
        (recoveredState w B data T forces).1
        (recoveredState w B data T forces).2
        (2*T-1 - 2 * (forces.take (T-1)).length) := by
    simpa [forcesTake] using hMI_rec_aux
  
  have hBase : ∀ x, x ∈ B →
      x ∈ (recoveredState w B data T forces).1 := by
    exact MathAILab.HiddenQProof.recovered_contains w B data T forces
  
  have hDiag : ∀ x,
      x ∈ (recoveredState w B data T forces).1 →
      (recoveredState w B data T forces).2 1 x x =
        capacity w x - q x := by
    intro x hx
  
    have hMoment :
        (recoveredState w B data T forces).2 1 x x =
          occupancyMoment (kernel w q) 1 x x := by
      exact hMI_rec 1 hHpos x hx x hx
  
    have hOcc :
        occupancyMoment (kernel w q) 1 x x =
          kernel w q x x :=
      MathAILab.HiddenQProof.occupancy_one (kernel w q) x x
  
    have hKernelDiag :
        kernel w q x x = capacity w x - q x := by
      simp [kernel]
    calc
      (recoveredState w B data T forces).2 1 x x
          = occupancyMoment (kernel w q) 1 x x := hMoment
      _   = kernel w q x x := hOcc
      _   = capacity w x - q x := hKernelDiag
  
  refine And.intro hBase ?hRest
  refine And.intro hMI_rec hDiag

theorem MathAILab.AgentRecoveredReconstruction : MathAILab.RecoveredReconstructionGoal := by
  intro N K _ w q knownQ B data T forces hBnodup hsym hvalid hT h_known hdata x hx
  
  
  have hRecAll :
      (∀ x, x ∈ B → x ∈ (recoveredState w B data T forces).1) ∧
        MomentInvariant (kernel w q)
          (recoveredState w B data T forces).1
          (recoveredState w B data T forces).2
          (2*T-1 - 2*(forces.take (T-1)).length) ∧
        (∀ x, x ∈ (recoveredState w B data T forces).1 →
          (recoveredState w B data T forces).2 1 x x = capacity w x - q x) := by
    have h :=
      (MathAILab.AgentRecoveredMomentInvariant
        (N:=N) (K:=K) (w:=w) (q:=q)
        (B:=B) (data:=data) (T:=T) (forces:=forces)
        hBnodup hsym hvalid hT hdata)
    simpa [RecoveredMomentInvariantGoal] using h
  
  
  have hDiagAll := And.right (And.right hRecAll)
  have hDiag := hDiagAll x hx
  
  
  by_cases hB : x ∈ B
  
  
  · have hQ := h_known x hB
    simpa [estimate, hB, hQ]
  
  
  · have hcalc :
      capacity w x - (recoveredState w B data T forces).2 1 x x = q x := by
      calc
        capacity w x - (recoveredState w B data T forces).2 1 x x
            = capacity w x - (capacity w x - q x) := by
                rw [hDiag]
        _ = q x := by
                grind
    have hEst :
        estimate w B knownQ data T forces x =
          capacity w x - (recoveredState w B data T forces).2 1 x x := by
      simp [estimate, hB, hx]
    exact Eq.trans hEst hcalc

theorem MathAILab.AgentSummedMidpointBound : MathAILab.SummedMidpointBoundGoal := by
  intro N K _ _ _ _ _ _ w B C qhat q hBC hq_range hqhat_onC hqhat_offC
  
  have hpointwise :
      ∀ x, x ∈ List.finRange N →
        (if x ∈ B then 0 else (qhat x - q x) ^ 2)
          ≤ (if x ∈ C then 0 else (capacity w x / 2) ^ 2) := by
    intro x hx
    by_cases hxB : x ∈ B
    ·
      have hxC : x ∈ C := hBC x hxB
      have hf : (if x ∈ B then 0 else (qhat x - q x) ^ 2) = (0 : K) := by
        simp [hxB]
      have hg : (if x ∈ C then 0 else (capacity w x / 2) ^ 2) = (0 : K) := by
        simp [hxC]
      have hz : (0 : K) ≤ 0 := by
        grind
      simpa [hf, hg] using hz
    ·
      by_cases hxC : x ∈ C
      ·
        have hqeq : qhat x = q x := hqhat_onC x hxC
        have hf_sq :
            (if x ∈ B then 0 else (qhat x - q x) ^ 2) = (q x - q x) ^ 2 := by
          simp [hxB, hqeq]
        have hzsq : (q x - q x) ^ 2 = (0 : K) := by
          grind
        have hf : (if x ∈ B then 0 else (qhat x - q x) ^ 2) = (0 : K) := by
          simpa [hf_sq, hzsq]
        have hg : (if x ∈ C then 0 else (capacity w x / 2) ^ 2) = (0 : K) := by
          simp [hxC]
        have hz : (0 : K) ≤ 0 := by
          grind
        simpa [hf, hg] using hz
      ·
        have hqhat_eq : qhat x = capacity w x / 2 := hqhat_offC x hxC
        have hq0 : 0 ≤ q x := (hq_range x).1
        have hqcap : q x ≤ capacity w x := (hq_range x).2
  
        have hmid := midpoint_error (K := K)
          (a := (0 : K)) (b := capacity w x) (t := q x) hq0 hqcap
  
        have hL : q x - (0 + capacity w x) / 2 = q x - capacity w x / 2 := by
          grind
        have hR : (capacity w x - 0) / 2 = capacity w x / 2 := by
          grind
        have hmid' :
            (q x - capacity w x / 2) ^ 2 ≤ (capacity w x / 2) ^ 2 := by
          simpa [hL, hR] using hmid
  
        have hflip :
            (q x - capacity w x / 2) ^ 2 =
              (capacity w x / 2 - q x) ^ 2 := by
          grind
        have hmid'' :
            (capacity w x / 2 - q x) ^ 2 ≤ (capacity w x / 2) ^ 2 := by
          have h := hmid'
          simpa [hflip] using h
  
        have hfinal :
            (qhat x - q x) ^ 2 ≤ (capacity w x / 2) ^ 2 := by
          simpa [hqhat_eq] using hmid''
  
        have hf :
            (if x ∈ B then 0 else (qhat x - q x) ^ 2)
              = (qhat x - q x) ^ 2 := by
          simp [hxB]
        have hg :
            (if x ∈ C then 0 else (capacity w x / 2) ^ 2)
              = (capacity w x / 2) ^ 2 := by
          simp [hxC]
        simpa [hf, hg] using hfinal
  
  have hsum := finite_sum_monotone
    (A := Fin N) (K := K)
    (xs := List.finRange N)
    (f := fun x => if x ∈ B then 0 else (qhat x - q x) ^ 2)
    (g := fun x => if x ∈ C then 0 else (capacity w x / 2) ^ 2)
    hpointwise
  
  simpa [squaredError, remainingBound] using hsum

theorem MathAILab.AgentRecoveredErrorBound : MathAILab.RecoveredErrorBoundGoal := by
  intro N K instField instLE instLT instIsLin instLaw instOR
  intro w q knownQ B data T forces
  intro hBnodup hSym hValid hT hqBounds hKnown hData
  
  let recovered := recoveredState w B data T forces
  
  have hsubset : ∀ x, x ∈ B → x ∈ recovered.1 := by
    intro x hxB
    have hxIn : x ∈ (recoveredState w B data T forces).1 :=
      (MathAILab.HiddenQProof.recovered_contains w B data T forces) x hxB
    simpa [recovered] using hxIn
  
  have hRec := MathAILab.AgentRecoveredReconstruction
    (N := N) (K := K) (w := w) (q := q) (knownQ := knownQ)
    (B := B) (data := data) (T := T) (forces := forces)
    hBnodup hSym hValid hT hKnown hData
  have hqhat_on_C : ∀ x, x ∈ recovered.1 →
      estimate w B knownQ data T forces x = q x := by
    intro x hxC
    have hxC' : x ∈ (recoveredState w B data T forces).1 := by
      simpa [recovered] using hxC
    exact hRec x hxC'
  
  have hqhat_outside_C : ∀ x, x ∉ recovered.1 →
      estimate w B knownQ data T forces x = capacity w x / 2 := by
    intro x hxC
  
    have hxBfalse : x ∉ B := by
      intro hxB
      have : x ∈ recovered.1 := hsubset x hxB
      exact hxC this
  
    have hxeq : estimate w B knownQ data T forces x = capacity w x / 2 := by
      simp [estimate, recovered, hxBfalse, hxC]
    exact hxeq
  
  have hbound := MathAILab.AgentSummedMidpointBound
    (N := N) (K := K)
    (w := w) (B := B) (C := recovered.1)
    (qhat := estimate w B knownQ data T forces) (q := q)
    hsubset hqBounds hqhat_on_C hqhat_outside_C
  
  simpa [recovered] using hbound

theorem MathAILab.AgentFullRecovery : MathAILab.FullRecoveryGoal := by
  intro N K _inst w q knownQ B data T forces hBnodup hsym hvalid hT hknownQ hdata hforces x
  have hRR :=
    MathAILab.AgentRecoveredReconstruction
      N K w q knownQ B data T forces hBnodup hsym hvalid hT hknownQ hdata
  have hx : x ∈ (recoveredState w B data T forces).1 :=
    MathAILab.HiddenQProof.recovered_coverage
      w B data T forces hvalid hforces x
  exact hRR x hx

open MathAILab
open MathAILab.HiddenQ
set_option maxHeartbeats 200000
set_option maxRecDepth 512
theorem MathAILab.candidate : MathAILab.HiddenQRecoveryGoal := by
  intro N K _field _LE _LT _lin _law _ord w B q knownQ data T forces
  intro hBnodup hBne hdiag hsym hw_nonneg hcap_nonneg hq_admiss hknownQ hvalid hT hdata
  
  
  change
    (∀ x, x ∈ (recoveredState w B data T forces).1 →
          estimate w B knownQ data T forces x = q x) ∧
    squaredError B (estimate w B knownQ data T forces) q ≤
      remainingBound w (recoveredState w B data T forces).1 ∧
    (forces.length < T → ∀ x, estimate w B knownQ data T forces x = q x)
  
  refine And.intro ?h1 ?hrest
  ·
  
  
    have h_recon :=
      (MathAILab.AgentRecoveredReconstruction
        (N := N) (K := K) (w := w) (q := q) (knownQ := knownQ)
        (B := B) (data := data) (T := T) (forces := forces)
        hBnodup hsym hvalid hT hknownQ hdata)
    exact h_recon
  ·
  
    refine And.intro ?h2 ?h3
    ·
  
      have h_err :=
        (MathAILab.AgentRecoveredErrorBound
          (N := N) (K := K) (w := w) (q := q) (knownQ := knownQ)
          (B := B) (data := data) (T := T) (forces := forces)
          hBnodup hsym hvalid hT hq_admiss hknownQ hdata)
      exact h_err
    ·
  
      intro hlen
      have h_full :=
        (MathAILab.AgentFullRecovery
          (N := N) (K := K) (w := w) (q := q) (knownQ := knownQ)
          (B := B) (data := data) (T := T) (forces := forces)
          hBnodup hsym hvalid hT hknownQ hdata hlen)
      exact h_full

#print axioms MathAILab.candidate
