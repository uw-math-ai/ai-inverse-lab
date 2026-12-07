import HiddenQSpec

/- Reusable proofs for the exact foldr-based sum in HiddenQTarget.
   These proofs are authored for the present reconstruction module. They are
   not claimed as model-generated campaign results. No definitions of the
   reconstruction, observation model, or target theorem are changed here. -/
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
