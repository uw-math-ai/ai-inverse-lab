import Lean
namespace MathAILab
def ProductGoal : Prop :=
  ∀ (K : Type) [Lean.Grind.Field K] (a b c x y : K), a≠0 → c≠0 → a*(b*x+c)=a*(b*y+c) → b=0 ∨ x=y
end MathAILab

open MathAILab
set_option maxHeartbeats 200000
set_option maxRecDepth 512
theorem MathAILab.candidate : MathAILab.ProductGoal := by
  intro K inst a b c x y ha hc
    have h : a * (b * x + c) = a * (b * y + c)
    grind
    have sub_eq : b * x = b * y
    constructor
      exact h
      exact sub_eq

#print axioms MathAILab.candidate
