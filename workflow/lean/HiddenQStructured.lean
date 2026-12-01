import HiddenQForcing
import HiddenQRenewal
import HiddenQPropagation

/- End-to-end assembly of the ORIGINAL recovery proposition.
All intermediate inputs below are actual proved theorems. The final declaration
has no additional premise about reconstruction, renewal, or forcing correctness.
This is assistant-directed proof development after the capped agent campaign;
it must not be attributed to that campaign's model iterations. -/
namespace MathAILab.HiddenQProof
open MathAILab

theorem propagation_invariant : PropagationInvariantGoal :=
  propagation_invariant_of_step single_forcing_step

theorem recovered_moment_invariant : RecoveredMomentInvariantGoal :=
  recovered_moment_invariant_of boundary_renewal single_forcing_step occupancy_zero_one

theorem recovered_reconstruction : RecoveredReconstructionGoal :=
  recovered_reconstruction_of recovered_moment_invariant

theorem recovered_error_bound : RecoveredErrorBoundGoal :=
  recovered_error_bound_of recovered_reconstruction summed_midpoint_bound

theorem full_recovery : FullRecoveryGoal :=
  full_recovery_of_reconstruction recovered_reconstruction

theorem hidden_q_recovery : HiddenQRecoveryGoal :=
  hidden_q_recovery_of recovered_reconstruction recovered_error_bound full_recovery

#check hidden_q_recovery
#print axioms hidden_q_recovery
end MathAILab.HiddenQProof
