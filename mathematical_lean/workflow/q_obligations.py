"""Exact, independently checkable obligations for hidden-q reconstruction.

These are theorem statements, never reference proofs. A dependency is usable
only after the host rechecks and declares its submitted proof. In particular,
none of the goal definitions introduces an axiom or assumes the main result.
The original HiddenQRecoveryGoal remains unchanged.
"""
from copy import deepcopy
from functools import lru_cache
from pathlib import Path
import re

from .proof_language import public_language

MIDPOINT_ID = 'q-midpoint-squared-error'
MAIN_ID = 'q-hidden-zero-forcing-v1'
ASSEMBLY_ID = 'q-hidden-goal-assembly'
CATALOG_VERSION = 1

# In dependency order; external midpoint is already a separately checked goal.
# id: (goal name, title, mathematical purpose, direct dependencies, obligation).
_NODES = {
    'q-kernel-diagonal': ('KernelDiagonalGoal', 'One-step diagonal identifies q',
        'Unfold the positive-time first-hit and killed-kernel definitions at time one. This proves an identity for every vertex, with no reconstruction premise.', [], 'reconstruction'),
    'q-data-truncation': ('DataTruncationGoal', 'Available boundary data survive truncation',
        'Within the supplied horizon and on two observed vertices, truncateData returns the original data.', [], 'observations_to_moments'),
    'q-finite-sum-congr': ('FiniteSumCongrGoal', 'Finite sums preserve pointwise equality',
        'Prove congruence for the exact foldr-based sum used by the executable reconstruction.', [], 'observations_to_moments'),
    'q-finite-sum-linear': ('FiniteSumLinearGoal', 'Finite sums distribute over addition and multiplication',
        'Prove addition and both scalar-multiplication identities for the custom finite sum.', [], 'observations_to_moments'),
    'q-finite-sum-swap': ('FiniteSumSwapGoal', 'Exchange two finite sums',
        'Prove the finite double-sum exchange needed by moment recurrences and renewal.', ['q-finite-sum-linear'], 'observations_to_moments'),
    'q-finite-sum-monotone': ('FiniteSumMonotoneGoal', 'Finite sums preserve pointwise order',
        'Prove monotonicity for any finite list. Nonnegativity of the summands is not needed.', [], 'error_bound'),
    'q-finite-sum-delta': ('FiniteSumDeltaGoal', 'Evaluate a finite delta sum',
        'A noduplicate list containing x has exactly one contribution from an indicator selecting x.', [], 'observations_to_moments'),
    'q-finite-sum-support': ('FiniteSumSupportGoal', 'Split a uniquely supported outside term',
        'If f vanishes outside a noduplicate known set C except at v, the full vertex sum is the C sum plus f v.', ['q-finite-sum-congr','q-finite-sum-linear','q-finite-sum-delta'], 'forcing_invariant'),
    'q-occupancy-zero-one': ('OccupancyZeroOneGoal', 'Ordinary moments at orders zero and one',
        'The ordinary walk moment is the identity at zero and the kernel at one. It is not the first-hit family.', ['q-finite-sum-delta'], 'observations_to_moments'),
    'q-occupancy-right-recurrence': ('OccupancyRightRecurrenceGoal', 'Ordinary moments satisfy the right recurrence',
        'Prove the right kernel-multiplication recurrence from the left recursive definition of occupancyMoment. This avoids assuming matrix powers commute without a proof.', ['q-finite-sum-congr','q-finite-sum-linear','q-finite-sum-swap','q-occupancy-zero-one'], 'forcing_invariant'),
    'q-occupancy-symmetry': ('OccupancySymmetryGoal', 'Symmetric kernels have symmetric ordinary moments',
        'Use the checked right recurrence and the left defining recurrence to establish symmetry by induction.', ['q-occupancy-right-recurrence','q-finite-sum-congr'], 'forcing_invariant'),
    'q-first-hit-renewal': ('FirstHitRenewalGoal', 'First positive hits determine ordinary moments',
        'Prove the renewal convolution: the ordinary moment of order n+1 is the sum of first-hit masses at positive times times ordinary return moments. The zero ordinary moment is a delta, while firstHit at zero is zero.', ['q-finite-sum-congr','q-finite-sum-linear','q-finite-sum-swap','q-finite-sum-delta','q-occupancy-zero-one'], 'observations_to_moments'),
    'q-boundary-renewal': ('BoundaryRenewalGoal', 'Observed renewal table equals true ordinary moments',
        'From exact positive-time first-hit data through H, prove the recursive boundaryMoment table equals occupancyMoment through H. Do not equate ordinary moments with first-hit probabilities.', ['q-data-truncation','q-first-hit-renewal','q-finite-sum-congr'], 'observations_to_moments'),
    'q-propagate-contains': ('PropagateContainsGoal', 'Propagation retains all previously known vertices',
        'Prove containment for any forcing list; this is a structural property independent of numerical correctness.', [], 'forcing_invariant'),
    'q-forcing-prefix': ('ForcingPrefixGoal', 'Every prefix of a spanning forcing list is locally valid',
        'Separate local forcing validity from terminal spanning. A proper prefix need not cover every vertex.', [], 'forcing_invariant'),
    'q-horizon-budget': ('HorizonBudgetGoal', 'Truncated propagation retains at least moment one',
        'For T>=1, taking at most T-1 forcing edges from horizon 2T-1 leaves at least one usable moment after spending two orders per edge.', [], 'finite_horizon'),
    'q-cross-recovery': ('CrossRecoveryGoal', 'A forcing row determines the new cross moments',
        'Given the current invariant and a unique nonzero outside neighbour, derive crossEntry correctness through H-1 from the finite kernel row equation. No reconstruction conclusion is assumed.', ['q-finite-sum-support','q-occupancy-zero-one','q-finite-sum-congr'], 'forcing_invariant'),
    'q-single-forcing-step': ('SingleForcingStepGoal', 'One forcing step preserves correctness through H minus two',
        'With H>=2, a noduplicate known set, symmetric weights, and exactly one nonzero outside neighbour, prove extendMoments is correct on the enlarged set through H-2. H>=3 therefore retains the diagonal moment needed for q.', ['q-cross-recovery','q-occupancy-symmetry','q-finite-sum-support','q-finite-sum-congr'], 'forcing_invariant'),
    'q-propagation-invariant': ('PropagationInvariantGoal', 'Inductively propagate the moment invariant',
        'Prove correctness after a locally valid list of k forcing steps through H-2k, together with nodup and containment. The initial invariant is a reusable lemma premise; the actual recovered-state theorem below establishes that premise from observations.', ['q-single-forcing-step','q-propagate-contains'], 'forcing_invariant'),
    'q-recovered-moment-invariant': ('RecoveredMomentInvariantGoal', 'Actual observed-data reconstruction has correct moments',
        'Combine renewal, a valid forcing prefix, and the finite horizon. Establish the invariant for recoveredState from exact observed data, including the diagonal formula at every recovered vertex. No correct-reconstruction premise is allowed.', ['q-boundary-renewal','q-forcing-prefix','q-horizon-budget','q-propagation-invariant','q-occupancy-zero-one','q-kernel-diagonal'], 'reconstruction'),
    'q-recovered-reconstruction': ('RecoveredReconstructionGoal', 'The implemented estimate equals q on recovered vertices',
        'Prove the first substantive conjunct of the main target from original observations and graph assumptions, using knownQ only on B and the checked moment invariant elsewhere.', ['q-recovered-moment-invariant'], 'reconstruction'),
    'q-summed-midpoint-bound': ('SummedMidpointBoundGoal', 'Sum the midpoint error over unrecovered vertices',
        'A reusable assembly lemma: when qhat is exact on C containing B and is the capacity midpoint outside C, admissibility implies the stated squared-error sum bound.', [MIDPOINT_ID,'q-finite-sum-monotone'], 'error_bound'),
    'q-recovered-error-bound': ('RecoveredErrorBoundGoal', 'The implemented reconstruction satisfies the error bound',
        'Establish the main error bound from the observed data, applying the previously proved reconstruction result and summed midpoint bound.', ['q-recovered-reconstruction','q-propagate-contains','q-summed-midpoint-bound'], 'error_bound'),
    'q-forcing-coverage': ('ForcingCoverageGoal', 'A full valid forcing list covers every vertex',
        'Use the terminal spanning clause of validForcing to prove coverage of the actual propagated list.', [], 'forcing_invariant'),
    'q-full-recovery': ('FullRecoveryGoal', 'Enough observations give exact recovery everywhere',
        'When forces.length<T, the truncated list contains every forcing edge; combine spanning and checked reconstruction to prove qhat=q at every vertex.', ['q-recovered-reconstruction','q-forcing-coverage'], 'reconstruction'),
    ASSEMBLY_ID: ('HiddenQRecoveryGoal', 'Assemble the exact original hidden-q theorem',
        'Prove the existing MathAILab.HiddenQRecoveryGoal unchanged, combining independently checked reconstruction, error bound and full-recovery results. This is the main theorem, not a supporting component.', ['q-recovered-reconstruction','q-recovered-error-bound','q-full-recovery'], 'lean_certificate'),
}

OBLIGATION_IDS = tuple(_NODES)
DEPENDENCIES = {identifier: tuple(node[3]) for identifier,node in _NODES.items()}
MAIN_DEPENDENCIES = ('q-recovered-reconstruction','q-recovered-error-bound','q-full-recovery')
GOAL_NAMES = {identifier: 'MathAILab.'+node[0] for identifier,node in _NODES.items()}
THEOREM_NAMES = {identifier: 'MathAILab.Checked'+node[0].removesuffix('Goal') for identifier,node in _NODES.items()}

SCOPE_CONTRACT = {
    'version':1,
    'included':['zero-forcing B','exact unconditional first-hit data','explicit finite-horizon reconstruction','squared error bound'],
    'excluded':['all non-peeling B','arbitrary observation sets without zero forcing','measurement noise','novelty claims'],
    'rule':'Check the exact supporting statement. Supporting results may have weaker assumptions than the main theorem. They do not certify the main result by themselves; excluded extensions cannot block them.',
}

_EXTRA = '''omega unfold induction cases subst rename_i revert generalizing rcases obtain
Nat Fin List DecidableEq Type Prop LE LT Nat.strongRecOn Nat.min_le_right Nat.min_le_left
List.Nodup List.finRange List.foldr List.take List.length List.map List.cons List.nil List.Perm
List.mem_cons List.mem_cons_self List.mem_cons_of_mem List.not_mem_nil List.mem_append
List.mem_finRange List.finRange_succ List.finRange_succ_last List.getElem_finRange
List.nodup_nil List.nodup_cons List.nodup_iff_eq_of_getElem_eq List.perm_ext_iff_of_nodup
List.Perm.foldr_eq' List.length_finRange List.mem_map List.foldr_map List.Pairwise.imp
List.length_take List.take_of_length_le List.take_zero List.take_succ_cons List.take_nil
List.take_append List.mem_of_mem_take List.nodup_append List.mem_range
List.foldr_nil List.foldr_cons Lean.Grind.OrderedRing.mul_nonneg
Nat.sub_add_cancel Nat.le_trans Nat.le_min Nat.sub_le Nat.succ_le_iff
Fin.val Fin.isLt Fin.succ Fin.castSucc Fin.last Fin.ext Fin.mk.injEq
Lean.Grind.Field Lean.Grind.OrderedRing Std.IsLinearOrder Std.LawfulOrderLT
if_pos if_neg ite_eq_left ite_eq_right ite_true ite_false Or.resolve_left Or.resolve_right Ne.symm congrArg congrFun congr ext
N A D K P C M H T B w q knownQ data forces xs ys f g a x y z n u v k rest
'''.split()


# Exact compiler signatures: no conjectural Mathlib names.
CORE_LEMMA_CATALOG = [
  {
    "name": "Nat.strongRecOn",
    "signature": "Nat.strongRecOn.{u} {motive : Nat \u2192 Sort u} (n : Nat) (ind : (n : Nat) \u2192 ((m : Nat) \u2192 m < n \u2192 motive m) \u2192 motive n) :\n  motive n",
    "source": "Lean 4.35.0 core; validated locally with #check."
  },
  {
    "name": "Nat.min_le_right",
    "signature": "Nat.min_le_right (a b : Nat) : min a b \u2264 b",
    "source": "Lean 4.35.0 core; validated locally with #check."
  },
  {
    "name": "Nat.min_le_left",
    "signature": "Nat.min_le_left (a b : Nat) : min a b \u2264 a",
    "source": "Lean 4.35.0 core; validated locally with #check."
  },
  {
    "name": "List.Nodup",
    "signature": "List.Nodup.{u} {\u03b1 : Type u} : List \u03b1 \u2192 Prop",
    "source": "Lean 4.35.0 core; validated locally with #check."
  },
  {
    "name": "List.finRange",
    "signature": "List.finRange (n : Nat) : List (Fin n)",
    "source": "Lean 4.35.0 core; validated locally with #check."
  },
  {
    "name": "List.foldr",
    "signature": "List.foldr.{u, v} {\u03b1 : Type u} {\u03b2 : Type v} (f : \u03b1 \u2192 \u03b2 \u2192 \u03b2) (init : \u03b2) (l : List \u03b1) : \u03b2",
    "source": "Lean 4.35.0 core; validated locally with #check."
  },
  {
    "name": "List.take",
    "signature": "List.take.{u} {\u03b1 : Type u} (n : Nat) (xs : List \u03b1) : List \u03b1",
    "source": "Lean 4.35.0 core; validated locally with #check."
  },
  {
    "name": "List.length",
    "signature": "List.length.{u_1} {\u03b1 : Type u_1} : List \u03b1 \u2192 Nat",
    "source": "Lean 4.35.0 core; validated locally with #check."
  },
  {
    "name": "List.map",
    "signature": "List.map.{u_1, u_2} {\u03b1 : Type u_1} {\u03b2 : Type u_2} (f : \u03b1 \u2192 \u03b2) (l : List \u03b1) : List \u03b2",
    "source": "Lean 4.35.0 core; validated locally with #check."
  },
  {
    "name": "List.cons",
    "signature": "List.cons.{u} {\u03b1 : Type u} (head : \u03b1) (tail : List \u03b1) : List \u03b1",
    "source": "Lean 4.35.0 core; validated locally with #check."
  },
  {
    "name": "List.nil",
    "signature": "List.nil.{u} {\u03b1 : Type u} : List \u03b1",
    "source": "Lean 4.35.0 core; validated locally with #check."
  },
  {
    "name": "List.Perm",
    "signature": "List.Perm.{u} {\u03b1 : Type u} : List \u03b1 \u2192 List \u03b1 \u2192 Prop",
    "source": "Lean 4.35.0 core; validated locally with #check."
  },
  {
    "name": "List.mem_cons",
    "signature": "List.mem_cons.{u_1} {\u03b1\u271d : Type u_1} {b : \u03b1\u271d} {l : List \u03b1\u271d} {a : \u03b1\u271d} : a \u2208 b :: l \u2194 a = b \u2228 a \u2208 l",
    "source": "Lean 4.35.0 core; validated locally with #check."
  },
  {
    "name": "List.mem_cons_self",
    "signature": "List.mem_cons_self.{u_1} {\u03b1 : Type u_1} {a : \u03b1} {l : List \u03b1} : a \u2208 a :: l",
    "source": "Lean 4.35.0 core; validated locally with #check."
  },
  {
    "name": "List.mem_cons_of_mem",
    "signature": "List.mem_cons_of_mem.{u_1} {\u03b1 : Type u_1} (y : \u03b1) {a : \u03b1} {l : List \u03b1} : a \u2208 l \u2192 a \u2208 y :: l",
    "source": "Lean 4.35.0 core; validated locally with #check."
  },
  {
    "name": "List.not_mem_nil",
    "signature": "List.not_mem_nil.{u_1} {\u03b1 : Type u_1} {a : \u03b1} : \u00aca \u2208 []",
    "source": "Lean 4.35.0 core; validated locally with #check."
  },
  {
    "name": "List.mem_append",
    "signature": "List.mem_append.{u_1} {\u03b1 : Type u_1} {a : \u03b1} {s t : List \u03b1} : a \u2208 s ++ t \u2194 a \u2208 s \u2228 a \u2208 t",
    "source": "Lean 4.35.0 core; validated locally with #check."
  },
  {
    "name": "List.mem_finRange",
    "signature": "List.mem_finRange {n : Nat} (x : Fin n) : x \u2208 List.finRange n",
    "source": "Lean 4.35.0 core; validated locally with #check."
  },
  {
    "name": "List.finRange_succ",
    "signature": "List.finRange_succ {n : Nat} : List.finRange (n + 1) = 0 :: List.map Fin.succ (List.finRange n)",
    "source": "Lean 4.35.0 core; validated locally with #check."
  },
  {
    "name": "List.finRange_succ_last",
    "signature": "List.finRange_succ_last {n : Nat} : List.finRange (n + 1) = List.map Fin.castSucc (List.finRange n) ++ [Fin.last n]",
    "source": "Lean 4.35.0 core; validated locally with #check."
  },
  {
    "name": "List.getElem_finRange",
    "signature": "List.getElem_finRange {n i : Nat} (h : i < (List.finRange n).length) : (List.finRange n)[i] = Fin.cast \u22ef \u27e8i, h\u27e9",
    "source": "Lean 4.35.0 core; validated locally with #check."
  },
  {
    "name": "List.nodup_nil",
    "signature": "List.nodup_nil.{u_1} {\u03b1 : Type u_1} : [].Nodup",
    "source": "Lean 4.35.0 core; validated locally with #check."
  },
  {
    "name": "List.nodup_cons",
    "signature": "List.nodup_cons.{u_1} {\u03b1 : Type u_1} {a : \u03b1} {l : List \u03b1} : (a :: l).Nodup \u2194 \u00aca \u2208 l \u2227 l.Nodup",
    "source": "Lean 4.35.0 core; validated locally with #check."
  },
  {
    "name": "List.nodup_iff_eq_of_getElem_eq",
    "signature": "List.nodup_iff_eq_of_getElem_eq.{u_1} {\u03b1 : Type u_1} {l : List \u03b1} :\n  l.Nodup \u2194 \u2200 (i j : Nat) (_hi : i < l.length) (_hj : j < l.length), l[i] = l[j] \u2192 i = j",
    "source": "Lean 4.35.0 core; validated locally with #check."
  },
  {
    "name": "List.perm_ext_iff_of_nodup",
    "signature": "List.perm_ext_iff_of_nodup.{u_1} {\u03b1 : Type u_1} {l\u2081 l\u2082 : List \u03b1} (d\u2081 : l\u2081.Nodup) (d\u2082 : l\u2082.Nodup) :\n  l\u2081.Perm l\u2082 \u2194 \u2200 (a : \u03b1), a \u2208 l\u2081 \u2194 a \u2208 l\u2082",
    "source": "Lean 4.35.0 core; validated locally with #check."
  },
  {
    "name": "List.Perm.foldr_eq'",
    "signature": "List.Perm.foldr_eq'.{u_1, u_2} {\u03b1 : Type u_1} {\u03b2 : Type u_2} {f : \u03b1 \u2192 \u03b2 \u2192 \u03b2} {l\u2081 l\u2082 : List \u03b1} (p : l\u2081.Perm l\u2082)\n  (comm : \u2200 (x : \u03b1), x \u2208 l\u2081 \u2192 \u2200 (y : \u03b1), y \u2208 l\u2081 \u2192 \u2200 (z : \u03b2), f y (f x z) = f x (f y z)) (init : \u03b2) :\n  List.foldr f init l\u2081 = List.foldr f init l\u2082",
    "source": "Lean 4.35.0 core; validated locally with #check."
  },
  {
    "name": "List.length_finRange",
    "signature": "List.length_finRange {n : Nat} : (List.finRange n).length = n",
    "source": "Lean 4.35.0 core; validated locally with #check."
  },
  {
    "name": "List.mem_map",
    "signature": "List.mem_map.{u_1, u_2} {\u03b1 : Type u_1} {\u03b2 : Type u_2} {b : \u03b2} {f : \u03b1 \u2192 \u03b2} {l : List \u03b1} :\n  b \u2208 List.map f l \u2194 \u2203 a, a \u2208 l \u2227 f a = b",
    "source": "Lean 4.35.0 core; validated locally with #check."
  },
  {
    "name": "List.foldr_map",
    "signature": "List.foldr_map.{u_1, u_2, u_3} {\u03b1\u2081 : Type u_1} {\u03b1\u2082 : Type u_2} {\u03b2 : Type u_3} {f : \u03b1\u2081 \u2192 \u03b1\u2082} {g : \u03b1\u2082 \u2192 \u03b2 \u2192 \u03b2}\n  {l : List \u03b1\u2081} {init : \u03b2} : List.foldr g init (List.map f l) = List.foldr (fun x y => g (f x) y) init l",
    "source": "Lean 4.35.0 core; validated locally with #check."
  },
  {
    "name": "List.Pairwise.imp",
    "signature": "List.Pairwise.imp.{u_1} {\u03b1 : Type u_1} {R S : \u03b1 \u2192 \u03b1 \u2192 Prop} (H : \u2200 {a b : \u03b1}, R a b \u2192 S a b) {l : List \u03b1} :\n  List.Pairwise R l \u2192 List.Pairwise S l",
    "source": "Lean 4.35.0 core; validated locally with #check."
  },
  {
    "name": "List.length_take",
    "signature": "List.length_take.{u_1} {\u03b1 : Type u_1} {i : Nat} {l : List \u03b1} : (List.take i l).length = min i l.length",
    "source": "Lean 4.35.0 core; validated locally with #check."
  },
  {
    "name": "List.take_of_length_le",
    "signature": "List.take_of_length_le.{u_1} {\u03b1 : Type u_1} {i : Nat} {l : List \u03b1} (h : l.length \u2264 i) : List.take i l = l",
    "source": "Lean 4.35.0 core; validated locally with #check."
  },
  {
    "name": "List.take_zero",
    "signature": "List.take_zero.{u} {\u03b1 : Type u} {l : List \u03b1} : List.take 0 l = []",
    "source": "Lean 4.35.0 core; validated locally with #check."
  },
  {
    "name": "List.take_succ_cons",
    "signature": "List.take_succ_cons.{u} {\u03b1 : Type u} {a : \u03b1} {as : List \u03b1} {i : Nat} : List.take (i + 1) (a :: as) = a :: List.take i as",
    "source": "Lean 4.35.0 core; validated locally with #check."
  },
  {
    "name": "List.take_nil",
    "signature": "List.take_nil.{u} {\u03b1 : Type u} {i : Nat} : List.take i [] = []",
    "source": "Lean 4.35.0 core; validated locally with #check."
  },
  {
    "name": "List.take_append",
    "signature": "List.take_append.{u_1} {\u03b1 : Type u_1} {l\u2081 l\u2082 : List \u03b1} {i : Nat} :\n  List.take i (l\u2081 ++ l\u2082) = List.take i l\u2081 ++ List.take (i - l\u2081.length) l\u2082",
    "source": "Lean 4.35.0 core; validated locally with #check."
  },
  {
    "name": "List.mem_of_mem_take",
    "signature": "List.mem_of_mem_take.{u_1} {\u03b1 : Type u_1} {i : Nat} {a : \u03b1} {l : List \u03b1} (h : a \u2208 List.take i l) : a \u2208 l",
    "source": "Lean 4.35.0 core; validated locally with #check."
  },
  {
    "name": "List.nodup_append",
    "signature": "List.nodup_append.{u_1} {\u03b1 : Type u_1} {l\u2081 l\u2082 : List \u03b1} :\n  (l\u2081 ++ l\u2082).Nodup \u2194 l\u2081.Nodup \u2227 l\u2082.Nodup \u2227 \u2200 (a : \u03b1), a \u2208 l\u2081 \u2192 \u2200 (b : \u03b1), b \u2208 l\u2082 \u2192 a \u2260 b",
    "source": "Lean 4.35.0 core; validated locally with #check."
  },
  {
    "name": "List.mem_range",
    "signature": "List.mem_range {m n : Nat} : m \u2208 List.range n \u2194 m < n",
    "source": "Lean 4.35.0 core; validated locally with #check."
  },
  {
    "name": "List.foldr_nil",
    "signature": "List.foldr_nil.{u_1, u_2} {\u03b1\u271d : Type u_1} {\u03b1\u271d\u00b9 : Type u_2} {f : \u03b1\u271d \u2192 \u03b1\u271d\u00b9 \u2192 \u03b1\u271d\u00b9} {b : \u03b1\u271d\u00b9} : List.foldr f b [] = b",
    "source": "Lean 4.35.0 core; validated locally with #check."
  },
  {
    "name": "List.foldr_cons",
    "signature": "List.foldr_cons.{u, v} {\u03b1 : Type u} {\u03b2 : Type v} {a : \u03b1} {l : List \u03b1} {f : \u03b1 \u2192 \u03b2 \u2192 \u03b2} {b : \u03b2} :\n  List.foldr f b (a :: l) = f a (List.foldr f b l)",
    "source": "Lean 4.35.0 core; validated locally with #check."
  },
  {
    "name": "Lean.Grind.OrderedRing.mul_nonneg",
    "signature": "Lean.Grind.OrderedRing.mul_nonneg.{u} {R : Type u} [Lean.Grind.Ring R] [LE R] [LT R] [Std.IsPartialOrder R]\n  [Lean.Grind.OrderedRing R] [Std.LawfulOrderLT R] {a b : R} (h\u2081 : 0 \u2264 a) (h\u2082 : 0 \u2264 b) : 0 \u2264 a * b",
    "source": "Lean 4.35.0 core; validated locally with #check."
  },
  {
    "name": "Nat.sub_add_cancel",
    "signature": "Nat.sub_add_cancel {n m : Nat} (h : m \u2264 n) : n - m + m = n",
    "source": "Lean 4.35.0 core; validated locally with #check."
  },
  {
    "name": "Nat.le_trans",
    "signature": "Nat.le_trans {n m k : Nat} : n \u2264 m \u2192 m \u2264 k \u2192 n \u2264 k",
    "source": "Lean 4.35.0 core; validated locally with #check."
  },
  {
    "name": "Nat.le_min",
    "signature": "Nat.le_min {a b c : Nat} : a \u2264 min b c \u2194 a \u2264 b \u2227 a \u2264 c",
    "source": "Lean 4.35.0 core; validated locally with #check."
  },
  {
    "name": "Nat.sub_le",
    "signature": "Nat.sub_le (n m : Nat) : n - m \u2264 n",
    "source": "Lean 4.35.0 core; validated locally with #check."
  },
  {
    "name": "Nat.succ_le_iff",
    "signature": "Nat.succ_le_iff {m n : Nat} : m.succ \u2264 n \u2194 m < n",
    "source": "Lean 4.35.0 core; validated locally with #check."
  },
  {
    "name": "Fin.val",
    "signature": "Fin.val {n : Nat} (self : Fin n) : Nat",
    "source": "Lean 4.35.0 core; validated locally with #check."
  },
  {
    "name": "Fin.isLt",
    "signature": "Fin.isLt {n : Nat} (self : Fin n) : \u2191self < n",
    "source": "Lean 4.35.0 core; validated locally with #check."
  },
  {
    "name": "Fin.succ",
    "signature": "Fin.succ {n : Nat} : Fin n \u2192 Fin (n + 1)",
    "source": "Lean 4.35.0 core; validated locally with #check."
  },
  {
    "name": "Fin.castSucc",
    "signature": "Fin.castSucc {n : Nat} : Fin n \u2192 Fin (n + 1)",
    "source": "Lean 4.35.0 core; validated locally with #check."
  },
  {
    "name": "Fin.last",
    "signature": "Fin.last (n : Nat) : Fin (n + 1)",
    "source": "Lean 4.35.0 core; validated locally with #check."
  },
  {
    "name": "Fin.ext",
    "signature": "Fin.ext {n : Nat} {a b : Fin n} (h : \u2191a = \u2191b) : a = b",
    "source": "Lean 4.35.0 core; validated locally with #check."
  },
  {
    "name": "Fin.mk.injEq",
    "signature": "Fin.mk.injEq {n : Nat} (val : Nat) (isLt : val < n) (val\u271d : Nat) (isLt\u271d : val\u271d < n) :\n  (\u27e8val, isLt\u27e9 = \u27e8val\u271d, isLt\u271d\u27e9) = (val = val\u271d)",
    "source": "Lean 4.35.0 core; validated locally with #check."
  },
  {
    "name": "Lean.Grind.Field",
    "signature": "Lean.Grind.Field.{u} (\u03b1 : Type u) : Type u",
    "source": "Lean 4.35.0 core; validated locally with #check."
  },
  {
    "name": "Lean.Grind.OrderedRing",
    "signature": "Lean.Grind.OrderedRing.{u} (R : Type u) [Lean.Grind.Semiring R] [LE R] [LT R] [Std.IsPreorder R] : Prop",
    "source": "Lean 4.35.0 core; validated locally with #check."
  },
  {
    "name": "Std.IsLinearOrder",
    "signature": "Std.IsLinearOrder.{u} (\u03b1 : Type u) [LE \u03b1] : Prop",
    "source": "Lean 4.35.0 core; validated locally with #check."
  },
  {
    "name": "Std.LawfulOrderLT",
    "signature": "Std.LawfulOrderLT.{u} (\u03b1 : Type u) [LT \u03b1] [LE \u03b1] : Prop",
    "source": "Lean 4.35.0 core; validated locally with #check."
  },
  {
    "name": "if_pos",
    "signature": "if_pos.{u} {c : Prop} {h : Decidable c} (hc : c) {\u03b1 : Sort u} {t e : \u03b1} : (if c then t else e) = t",
    "source": "Lean 4.35.0 core; validated locally with #check."
  },
  {
    "name": "if_neg",
    "signature": "if_neg.{u} {c : Prop} {h : Decidable c} (hnc : \u00acc) {\u03b1 : Sort u} {t e : \u03b1} : (if c then t else e) = e",
    "source": "Lean 4.35.0 core; validated locally with #check."
  }
]

@lru_cache(maxsize=1)
def specification_source():
    """All immutable goal definitions; dependency theorem declarations follow it."""
    folder=Path(__file__).with_name('lean')
    base=folder.joinpath('HiddenQTarget.lean').read_text(encoding='utf-8').replace('#check HiddenQRecoveryGoal','')
    # Local import avoids a module-load cycle when scoped_packet imports this catalog.
    from .q_scoped import midpoint_packet
    midpoint=midpoint_packet()['verification_contract']['specification'].removeprefix('import Lean\n')
    return base+'\n'+midpoint+'\n'+folder.joinpath('HiddenQObligations.lean').read_text(encoding='utf-8')


def goal_source(identifier):
    """Exact registered Prop declaration, suitable for compact model context."""
    if identifier not in _NODES: raise ValueError(identifier)
    source=specification_source()
    if identifier==ASSEMBLY_ID:
        return 'def HiddenQRecoveryGoal : Prop :='+source.split('def HiddenQRecoveryGoal : Prop :=',1)[1].split('end MathAILab',1)[0].strip()
    return source.split('-- BEGIN '+identifier+'\n',1)[1].split('-- END '+identifier,1)[0].strip()


def prerequisite_order(identifier):
    """Transitive prerequisites in declaration order, including external IDs."""
    seen=set(); result=[]
    def visit(current):
        for dep in DEPENDENCIES.get(current, MAIN_DEPENDENCIES if current==MAIN_ID else ()):
            if dep in seen: continue
            visit(dep); seen.add(dep); result.append(dep)
    if identifier not in _NODES and identifier!=MAIN_ID: raise ValueError(identifier)
    visit(identifier)
    return result


def catalog():
    """Compact DAG inventory; proof bodies must come from checked run receipts."""
    return [{'id':identifier,'title':node[1],'target':GOAL_NAMES[identifier],
             'theorem_name':THEOREM_NAMES[identifier],'dependency_ids':list(DEPENDENCIES[identifier]),
             'obligation_id':node[4],'is_main':identifier==ASSEMBLY_ID,'status':'unproved'} for identifier,node in _NODES.items()]


def packet(identifier):
    if identifier not in _NODES: raise ValueError(identifier)
    goal,title,statement,deps,obligation=_NODES[identifier]
    source=specification_source()
    names=re.findall(r'^(?:def|abbrev) (\w+)',source,re.M)
    allowed=set(_EXTRA)|set(names)|set(GOAL_NAMES.values())|set(THEOREM_NAMES.values())
    for name in names:
        allowed.add('MathAILab.'+name)
        allowed.add('HiddenQ.'+name)
        allowed.add('MathAILab.HiddenQ.'+name)
    language=public_language()
    language['allowed_identifiers']=sorted(set(language['allowed_identifiers'])|allowed)
    return {
        'id':identifier,'title':title,'short_title':title,
        'research_family':'hidden-q-obligation','catalog_version':CATALOG_VERSION,
        'is_main':identifier==ASSEMBLY_ID,
        'statement':statement,'formal_statement':goal_source(identifier),
        'assumptions':['Exactly the hypotheses in '+GOAL_NAMES[identifier]+'.'],
        'milestone_ids':[], 'dependency_ids':list(deps),'proof_dependencies':list(deps),
        'theorem_name':THEOREM_NAMES[identifier],'obligation_id':obligation,
        'scope_contract':deepcopy(SCOPE_CONTRACT),
        'allowed_results':['Lean core (import Lean), the executable definitions, and independently rechecked dependency constants supplied by the host. No Mathlib or reference proof is assumed.'],
        'research_rules':[
            'Attempt this exact supporting target; do not replace it with the full theorem or a numerical example.',
            'Use occupancyMoment for ordinary kernel powers, firstHit for positive first hits/returns, and boundaryMoment for the table computed from observations.',
            'A dependency ID is a plan, not evidence. Use its theorem constant only when the host supplies a rechecked proof receipt.',
            'Submit an actual Lean proof or a concrete mathematical obstruction. Rephrasing an open gap is not progress.',
        ],
        'verification_contract':{
            'kind':'lean4','status':'ready','target_id':identifier,'target_binding':'repository_owned',
            'target':GOAL_NAMES[identifier],'specification':source,
            'trusted_extra_identifiers':sorted(allowed),'trusted_extra_symbols':'∈∉⊆∪∩',
            'proof_language':language,'theorem_name':THEOREM_NAMES[identifier],
            'lemma_catalog':deepcopy(CORE_LEMMA_CATALOG),
            'dependency_ids':list(deps),
            'instructions':'Submit a tactic body for this exact Prop. Proved prerequisites may be used by their supplied named constants; no new axiom, proof hole, external import, or changed specification is permitted. This supporting theorem alone never certifies the full hidden-q theorem.',
        },
    }
