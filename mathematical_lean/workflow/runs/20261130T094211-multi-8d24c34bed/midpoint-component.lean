import Lean
namespace MathAILab
def MidpointErrorGoal : Prop :=
  ∀ (K : Type) [Lean.Grind.Field K] [LE K] [LT K]
    [Std.IsLinearOrder K] [Std.LawfulOrderLT K] [Lean.Grind.OrderedRing K]
    (a b t : K), a ≤ t → t ≤ b → (t-(a+b)/2)^2 ≤ ((b-a)/2)^2
end MathAILab

open MathAILab
set_option maxHeartbeats 200000
set_option maxRecDepth 512
theorem MathAILab.candidate : MathAILab.MidpointErrorGoal := by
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

#print axioms MathAILab.candidate
