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

#check HiddenQRecoveryGoal
end MathAILab
