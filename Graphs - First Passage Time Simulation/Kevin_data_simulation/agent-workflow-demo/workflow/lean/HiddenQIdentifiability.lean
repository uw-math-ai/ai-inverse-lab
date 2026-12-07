import HiddenQStructured

/- Identifiability and necessity results for the hidden-q problem.

1. `hidden_q_identifiability` states uniqueness without mentioning the
   reconstruction algorithm: two potentials that produce the same boundary
   first-hit data agree on B and on the first T-1 forced vertices. Admissibility
   and an order are not needed; the statement holds over every field.

2. `first_hit_relabel` shows first-hit masses are invariant under relabelling
   the vertices by an involution that preserves the kernel.

3. Two counterexamples over the rationals show that the main hypotheses cannot
   simply be dropped, for any reconstruction method:
   * `horizon_needed_path3`: on the path 0-1-2 observed at 0, data through time
     3 do not determine q at vertex 2 (the main theorem needs time 5 there).
   * `zero_forcing_needed_star`: on the star with centre 0 and leaves 1, 2,
     observed at the centre, B = [0] admits no valid forcing sequence, and two
     different admissible potentials produce identical data at every time.

The specification files are unchanged. This module adds statements; it does
not modify HiddenQRecoveryGoal. -/
namespace MathAILab.HiddenQProof

open MathAILab MathAILab.HiddenQ

/-! ### Forced vertices, independent of the reconstruction -/

/-- The observed set together with the targets of the first `k` forcing steps. -/
def forcedSet {N : Nat} (B : List (Fin N)) (forces : List (Fin N × Fin N)) (k : Nat) : List (Fin N) :=
  B ++ (forces.take k).map Prod.snd

theorem propagate_fst {N : Nat} {K : Type} [Lean.Grind.Field K] (w : Matrix N K) :
    ∀ (forces : List (Fin N × Fin N)) (C : List (Fin N)) (M : Nat → Matrix N K),
      (propagate w C M forces).1 = (forces.map Prod.snd).reverse ++ C := by
  intro forces
  induction forces with
  | nil => intro C M; rfl
  | cons f rest ih =>
    intro C M
    obtain ⟨u, v⟩ := f
    simp only [propagate, ih, List.map_cons, List.reverse_cons, List.append_assoc,
      List.singleton_append]

theorem mem_recovered_of_forced {N : Nat} {K : Type} [Lean.Grind.Field K]
    (w : Matrix N K) (B : List (Fin N)) (data : Nat → Matrix N K) (T : Nat)
    (forces : List (Fin N × Fin N)) (x : Fin N) (hx : x ∈ forcedSet B forces (T-1)) :
    x ∈ (recoveredState w B data T forces).1 := by
  unfold recoveredState
  rw [propagate_fst]
  unfold forcedSet at hx
  simp only [List.mem_append, List.mem_reverse] at hx ⊢
  exact hx.symm

/-- Algorithm-free uniqueness: equal boundary data force equal potentials on the forced set. -/
def HiddenQIdentifiabilityGoal : Prop :=
  ∀ (N : Nat) (K : Type) [Lean.Grind.Field K]
    (w : Matrix N K) (B : List (Fin N)) (q q' : Fin N → K) (T : Nat)
    (forces : List (Fin N × Fin N)),
    B.Nodup → (∀ x y, w x y = w y x) → validForcing w B forces → 1 ≤ T →
    (∀ x, x ∈ B → q x = q' x) →
    (∀ n, 1 ≤ n → n ≤ 2*T-1 → ∀ x, x ∈ B → ∀ y, y ∈ B →
      firstHit (kernel w q) n x y = firstHit (kernel w q') n x y) →
    (∀ x, x ∈ forcedSet B forces (T-1) → q x = q' x) ∧
    (forces.length < T → ∀ x, q x = q' x)

theorem hidden_q_identifiability : HiddenQIdentifiabilityGoal := by
  intro N K _ w B q q' T forces hB hsym hvalid hT hagree hdata
  let data : Nat → Matrix N K := fun n x y => firstHit (kernel w q) n x y
  have hq : ∀ x, x ∈ (recoveredState w B data T forces).1 →
      estimate w B q data T forces x = q x :=
    recovered_reconstruction N K w q q B data T forces hB hsym hvalid hT
      (fun _ _ => rfl) (fun _ _ _ _ _ _ _ => rfl)
  have hq' : ∀ x, x ∈ (recoveredState w B data T forces).1 →
      estimate w B q data T forces x = q' x :=
    recovered_reconstruction N K w q' q B data T forces hB hsym hvalid hT hagree
      (fun n h1 h2 x hx y hy => hdata n h1 h2 x hx y hy)
  have hfull : forces.length < T → ∀ x, x ∈ (recoveredState w B data T forces).1 := by
    intro hlen x
    apply mem_recovered_of_forced
    have hcov := forcing_coverage N K w B (fun _ _ _ => 0) forces hvalid x
    rw [propagate_fst] at hcov
    unfold forcedSet
    rw [List.take_of_length_le (by omega)]
    simp only [List.mem_append, List.mem_reverse] at hcov ⊢
    exact hcov.symm
  refine ⟨fun x hx => ?_, fun hlen x => ?_⟩
  · have hr := mem_recovered_of_forced w B data T forces x hx
    rw [← hq x hr, hq' x hr]
  · have hr := hfull hlen x
    rw [← hq x hr, hq' x hr]

/-! ### Relabelling invariance of first-hit masses -/

theorem sum_map_eq {K : Type} [Lean.Grind.Field K] {A D : Type} (xs : List A) (g : A → D) (f : D → K) :
    sum (xs.map g) f = sum xs (fun a => f (g a)) := by
  induction xs with
  | nil => rfl
  | cons a xs ih => simp only [List.map_cons, sum_cons, ih]

theorem sum_perm {K : Type} [Lean.Grind.Field K] {A : Type} {xs ys : List A} (h : xs.Perm ys) (f : A → K) :
    sum xs f = sum ys f := by
  induction h with
  | nil => rfl
  | cons x _ ih => simp only [sum_cons, ih]
  | swap x y l => simp only [sum_cons]; grind
  | trans _ _ ih1 ih2 => rw [ih1, ih2]

theorem sum_finRange_involution {N : Nat} {K : Type} [Lean.Grind.Field K] (σ : Fin N → Fin N) (hσ : ∀ x, σ (σ x) = x)
    (f : Fin N → K) :
    sum (List.finRange N) (fun z => f (σ z)) = sum (List.finRange N) f := by
  have hinj : ∀ a b, σ a = σ b → a = b := fun a b h => by rw [← hσ a, h, hσ b]
  have hperm : ((List.finRange N).map σ).Perm (List.finRange N) := by
    have hnd : ((List.finRange N).map σ).Nodup :=
      List.Pairwise.map σ (fun a b hab h => hab (hinj a b h)) (List.nodup_finRange N)
    rw [List.perm_ext_iff_of_nodup hnd (List.nodup_finRange N)]
    intro a
    simp only [List.mem_map, List.mem_finRange, true_and, iff_true]
    exact ⟨σ a, hσ a⟩
  rw [← sum_map_eq, sum_perm hperm]

/-- Relabelling by a kernel-preserving involution does not change first-hit masses. -/
theorem first_hit_relabel {N : Nat} {K : Type} [Lean.Grind.Field K] (P P' : Matrix N K) (σ : Fin N → Fin N)
    (hσ : ∀ x, σ (σ x) = x) (hP : ∀ x y, P' (σ x) (σ y) = P x y) :
    ∀ n x y, firstHit P' n (σ x) (σ y) = firstHit P n x y := by
  have hinj : ∀ a b, σ a = σ b → a = b := fun a b h => by rw [← hσ a, h, hσ b]
  intro n
  induction n with
  | zero => intro x y; rfl
  | succ n ih =>
    intro x y
    by_cases h0 : n = 0
    · subst h0; simp only [firstHit, ite_true]; exact hP x y
    · simp only [firstHit, h0, ite_false]
      rw [← sum_finRange_involution σ hσ]
      apply sum_congr
      intro z _
      have hzy : (σ z = σ y) ↔ (z = y) := ⟨hinj z y, fun h => h ▸ rfl⟩
      by_cases hz : z = y
      · simp only [hz, ite_true]
      · have : ¬ σ z = σ y := fun h => hz (hzy.mp h)
        simp only [this, hz, ite_false, hP, ih]


/-! ### Counterexamples over the rationals -/

/-- Everything the main theorem assumes about `w` and `q`, except the observation data. -/
def Admissible {N : Nat} (w : Matrix N Rat) (q : Fin N → Rat) : Prop :=
  (∀ x, w x x = 0) ∧ (∀ x y, w x y = w y x) ∧ (∀ x y, 0 ≤ w x y) ∧
  (∀ x, 0 ≤ capacity w x) ∧ (∀ x, 0 ≤ q x ∧ q x ≤ capacity w x)

/-- Path 0 - 1 - 2 with edge weight 1/3. -/
def pathW : Matrix 3 Rat := fun x y =>
  if x.val + 1 = y.val ∨ y.val + 1 = x.val then 1/3 else 0

def pathQa : Fin 3 → Rat := fun x => if x.val = 0 then 1/10 else if x.val = 1 then 1/5 else 0
def pathQb : Fin 3 → Rat := fun x => if x.val = 0 then 1/10 else if x.val = 1 then 1/5 else 1/3

/-- On the path observed at 0, the forcing sequence (0,1),(1,2) is valid, so the
main theorem recovers q everywhere from data through time 5 (T = 3). With data
only through time 3 (T = 2) no method can recover q at vertex 2: two admissible
potentials that differ there produce identical observations. -/
theorem horizon_needed_path3 :
    validForcing pathW [0] [(0, 1), (1, 2)] ∧
    Admissible pathW pathQa ∧ Admissible pathW pathQb ∧
    (∀ x, x ∈ [(0 : Fin 3)] → pathQa x = pathQb x) ∧
    (∀ n, 1 ≤ n → n ≤ 2*2-1 → ∀ x, x ∈ [(0 : Fin 3)] → ∀ y, y ∈ [(0 : Fin 3)] →
      firstHit (kernel pathW pathQa) n x y = firstHit (kernel pathW pathQb) n x y) ∧
    pathQa 2 ≠ pathQb 2 ∧
    firstHit (kernel pathW pathQa) 5 0 0 ≠ firstHit (kernel pathW pathQb) 5 0 0 := by
  refine ⟨?_, ?_, ?_, ?_, ?_, ?_, ?_⟩
  · simp only [validForcing, List.mem_cons, List.not_mem_nil]; decide +kernel
  · unfold Admissible; decide +kernel
  · unfold Admissible; decide +kernel
  · intro x hx; simp only [List.mem_cons, List.not_mem_nil, or_false] at hx; subst hx; decide +kernel
  · intro n h1 h2 x hx y hy
    simp only [List.mem_cons, List.not_mem_nil, or_false] at hx hy
    subst hx; subst hy
    have : n = 1 ∨ n = 2 ∨ n = 3 := by omega
    rcases this with rfl | rfl | rfl <;> decide +kernel
  · decide +kernel
  · decide +kernel

/-- Star with centre 0 and leaves 1, 2, edge weight 1/3. -/
def starW : Matrix 3 Rat := fun x y =>
  if (x.val = 0 ∧ y.val ≠ 0) ∨ (y.val = 0 ∧ x.val ≠ 0) then 1/3 else 0

def starQa : Fin 3 → Rat := fun x => if x.val = 0 then 0 else if x.val = 1 then 1/5 else 1/2
def starQb : Fin 3 → Rat := fun x => if x.val = 0 then 0 else if x.val = 1 then 1/2 else 1/5

/-- Swap the two leaves. -/
def starSwap : Fin 3 → Fin 3 := fun x => if x.val = 1 then 2 else if x.val = 2 then 1 else x

/-- Observing only the centre of the star: no forcing sequence exists, and swapping
the leaves' potentials leaves every observation unchanged at every time, so q is
not identifiable on the leaves by any method. -/
theorem zero_forcing_needed_star :
    (∀ forces, ¬ validForcing starW [0] forces) ∧
    Admissible starW starQa ∧ Admissible starW starQb ∧
    (∀ x, x ∈ [(0 : Fin 3)] → starQa x = starQb x) ∧
    (∀ n, ∀ x, x ∈ [(0 : Fin 3)] → ∀ y, y ∈ [(0 : Fin 3)] →
      firstHit (kernel starW starQa) n x y = firstHit (kernel starW starQb) n x y) ∧
    starQa 1 ≠ starQb 1 := by
  refine ⟨?_, ?_, ?_, ?_, ?_, ?_⟩
  · intro forces h
    cases forces with
    | nil =>
      have := h 1
      simp only [List.mem_cons, List.not_mem_nil, or_false] at this
      exact absurd this (by decide)
    | cons f rest =>
      obtain ⟨u, v⟩ := f
      obtain ⟨hu, hv, hw, hz, _⟩ := h
      have key : ∀ u v : Fin 3, u ∈ [(0 : Fin 3)] → v ∉ [(0 : Fin 3)] → starW u v ≠ 0 →
          ¬ (∀ z, z ∉ [(0 : Fin 3)] → z ≠ v → starW u z = 0) := by
        simp only [List.mem_cons, List.not_mem_nil, or_false]; decide +kernel
      exact key u v hu hv hw hz
  · unfold Admissible; decide +kernel
  · unfold Admissible; decide +kernel
  · intro x hx; simp only [List.mem_cons, List.not_mem_nil, or_false] at hx; subst hx; decide +kernel
  · intro n x hx y hy
    simp only [List.mem_cons, List.not_mem_nil, or_false] at hx hy
    subst hx; subst hy
    have hσ : ∀ x, starSwap (starSwap x) = x := by decide +kernel
    have hP : ∀ x y, kernel starW starQb (starSwap x) (starSwap y) = kernel starW starQa x y := by
      decide +kernel
    have := first_hit_relabel (kernel starW starQa) (kernel starW starQb) starSwap hσ hP n 0 0
    exact this.symm
  · decide +kernel

end MathAILab.HiddenQProof
