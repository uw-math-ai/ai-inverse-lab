import HiddenQForcing
import HiddenQRenewal
import HiddenQPropagation

/- End-to-end assembly of the ORIGINAL recovery proposition.
All intermediate inputs below are actual proved theorems. The final declaration
has no additional premise about reconstruction, renewal, or forcing correctness.
This is assistant-directed proof development after the capped agent campaign;
it must not be attributed to that campaign's model iterations. -/
/-! ## Reading the recovery theorems

**Walk and observations.** Think of the scalars as real numbers. At x, the walk
moves to a different vertex y with known probability w(x,y). The capacity
c(x) = 1 − ∑ᵧ w(x,y) is the probability left after those moves. Of this,
q(x) is the probability of being killed and c(x) − q(x) the probability of
holding at x. The kernel P contains the move and hold probabilities, so its
row at x sums to 1 − q(x). The observed vertices form B. The inputs include
q on B and the exact first positive hit masses for pairs in B through time
H = 2T − 1. For x = y, a first positive hit is a first return, including a
hold at time one. All these probabilities include the possibility of killing.

**Moments and the table.** The order-n occupancy moment (Pⁿ)(x,y) is the
probability of being at y after n steps starting at x. Earlier visits to y
are allowed. Order zero is the identity matrix and order one is P. Lean's
M n x y is a candidate table entry indexed by time, start and destination.
MomentInvariant P C M H says these entries equal the true kernel powers for
both vertices in C and all orders from zero through H. Only this part of the
table is certified. Renewal initializes the table on B by summing over the
time of the first positive visit and then accounting for the remaining steps.

**Force list and horizon.** Start with C = B. A pair (u,v) instructs the
algorithm to extend C by v. It is legal when u belongs to C and v is the
unique vertex outside C with nonzero weight from u. This isolates the unknown
term in row u of the moment recurrence. ForcingPrefix checks legality in
sequence; validForcing also requires that the final C cover every vertex.
Nodup means each vertex appears once, so a sum over C counts each term once.
The algorithm executes at most T − 1 pairs, preserving order one for reading q.

For example, on the path 0—1—2 observed at 0, the list [(0,1),(1,2)] is
valid. With T = 2, observations through order 3 give the initial table on
{0}. The first pair extends it to {0,1} through order 1, revealing q(1).
Vertex 2 receives the midpoint c(2)/2. With T = 3, the horizons are 5, 3,
and 1, so both pairs run and q(2) is recovered as well.

**Hypotheses and logical axioms.** The main theorem assumes a finite vertex
set, symmetric nonnegative weights with zero diagonal, nonnegative capacities,
0 ≤ q(x) ≤ c(x), a nonempty duplicate-free B, a valid spanning force list,
T ≥ 1, and correct observed inputs. The algebraic moment identities use field
arithmetic; the error bound also uses order. The final axiom audit reports
propext (equivalent propositions are equal), Classical.choice (select a
witness of existence), and Quot.sound (equivalent representatives have the
same quotient value). These concern Lean's logic. The graph and observation
hypotheses are explicit premises of the mathematical theorem. -/

namespace MathAILab.HiddenQProof
open MathAILab

/-- Suppose the weights are symmetric, the current vertex list has no duplicates,
and the table agrees with the true kernel powers on that list through order H.
After k legal forces with 2k ≤ H, the new list still has no duplicates, contains
the original list, and has correct moments through order H − 2k.

Proof. Induct on the force list. The empty list gives the initial hypotheses.
For a first force u → v, row u of the matrix recurrence has just one nonzero
coefficient outside the current set, w(u,v). Subtract the known terms and divide
by this coefficient to obtain the cross moments of v through order H − 1.
By symmetry these also give the reverse entries. Using the same recurrence
with column v gives its diagonal moments through H − 2. Adjoining v preserves
distinctness because v was outside the list. The remaining k − 1 forces have
budget 2(k − 1) ≤ H − 2, so induction gives all three conclusions. -/
theorem propagation_invariant : PropagationInvariantGoal :=
  propagation_invariant_of_step single_forcing_step

/-- Suppose B has no duplicates, the weights are symmetric, the supplied forcing
list is valid and spanning, T ≥ 1, and the observed positive-time first-hit data
on B are exact through H = 2T − 1. Take the first k = min(T − 1, list length)
forces. The resulting set C contains B, its moments are correct through H − 2k,
and its order-one diagonal at every x in C equals capacity(x) − q(x).

Proof. At order zero the moment table is the identity on B. For positive n,
split walks ending at y according to the first positive visit to y, at time s.
Multiply the first-hit entry at s by the return occupancy at order n − s and
sum over s from 1 to n. Boundary renewal proves this recursion recovers the
true moments on B through H. The chosen prefix is legal, so propagation gives
containment and correctness through H − 2k. Since k ≤ T − 1, this horizon is
at least one. The first kernel power is the kernel itself, whose diagonal
is capacity(x) − q(x). -/
theorem recovered_moment_invariant : RecoveredMomentInvariantGoal :=
  recovered_moment_invariant_of boundary_renewal single_forcing_step occupancy_zero_one

/-- Under the recovered-moment hypotheses, assume also that the supplied
potential agrees with q on B. Then the estimate equals q at every recovered x.

Proof. On B the estimator returns the supplied value. At a recovered vertex
outside B it subtracts the reconstructed order-one diagonal from capacity(x).
The previous theorem identifies that diagonal as capacity(x) − q(x), so the
subtraction gives q(x). -/
theorem recovered_reconstruction : RecoveredReconstructionGoal :=
  recovered_reconstruction_of recovered_moment_invariant

/-- Under the reconstruction hypotheses, work over an ordered field and assume
0 ≤ q(x) ≤ capacity(x) everywhere. The squared error summed outside B is at
most the sum of (capacity(x)/2)² over vertices outside the recovered set C.

Proof. Recovered vertices have zero error. Since B is contained in C, each
unrecovered vertex is hidden and receives the midpoint capacity(x)/2. Both
endpoints of its admissible interval are at distance capacity(x)/2 from that
midpoint. Squaring the pointwise bounds and summing gives the claim. -/
theorem recovered_error_bound : RecoveredErrorBoundGoal :=
  recovered_error_bound_of recovered_reconstruction summed_midpoint_bound

/-- Under the reconstruction hypotheses, if the forcing list has length less
than T, the estimate equals the true potential at every vertex.

Proof. The algorithm takes up to T − 1 forces, so it executes the entire list.
Validity requires the set at the end of that list to contain every vertex.
Exactness on recovered vertices therefore applies everywhere. -/
theorem full_recovery : FullRecoveryGoal :=
  full_recovery_of_reconstruction recovered_reconstruction

/-- For a finite vertex set over an ordered field, suppose the weights are
symmetric, nonnegative, and zero on the diagonal, capacities are nonnegative,
and 0 ≤ q(x) ≤ capacity(x). Let B be nonempty and duplicate-free, with the
correct supplied potential on B and a valid spanning forcing list. Given exact
positive-time first-hit data on B through 2T − 1 with T ≥ 1, the estimator is
exact on its recovered set, satisfies the hidden squared-error bound above,
and is exact everywhere if the forcing list has length less than T.

Proof. Apply recovered_reconstruction, recovered_error_bound, and full_recovery
to the same inputs. Their conclusions are the three clauses of the stated
recovery guarantee, so their conjunction proves it. -/
theorem hidden_q_recovery : HiddenQRecoveryGoal :=
  hidden_q_recovery_of recovered_reconstruction recovered_error_bound full_recovery

#check hidden_q_recovery
#print axioms hidden_q_recovery
end MathAILab.HiddenQProof
