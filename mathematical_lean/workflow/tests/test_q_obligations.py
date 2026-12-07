"""Check the mathematical target interface without pretending it proves the goal."""
import json
from pathlib import Path
import unittest

from workflow.q_obligations import (
    ASSEMBLY_ID, DEPENDENCIES, MAIN_ID, MIDPOINT_ID, OBLIGATION_IDS,
    GOAL_NAMES, packet, prerequisite_order, specification_source,
)
from workflow.verification import _compile, lean_status


class ObligationSpecificationTests(unittest.TestCase):
    def test_all_obligations_elaborate_and_original_goal_is_unchanged(self):
        original=Path(__file__).parents[1].joinpath('lean/HiddenQTarget.lean').read_text(encoding='utf-8')
        original=original.replace('#check HiddenQRecoveryGoal','')
        source=specification_source()
        self.assertTrue(source.startswith(original+'\n'))
        self.assertEqual(packet(ASSEMBLY_ID)['verification_contract']['target'],'MathAILab.HiddenQRecoveryGoal')
        source+='\n'+'\n'.join('#check '+GOAL_NAMES[identifier] for identifier in OBLIGATION_IDS)
        result=_compile(source,lean_status()['executable'])
        self.assertEqual(result['return_code'],0,result['output'])

    def test_dependency_graph_does_not_assume_the_main_result(self):
        allowed=set(OBLIGATION_IDS)|{MIDPOINT_ID}
        for identifier in OBLIGATION_IDS:
            seen=set(); active=set()
            def visit(node):
                self.assertNotIn(node,active,'Dependency cycle at '+node)
                if node in seen: return
                active.add(node)
                for dependency in DEPENDENCIES.get(node,()):
                    self.assertIn(dependency,allowed)
                    self.assertNotEqual(dependency,ASSEMBLY_ID)
                    self.assertNotEqual(dependency,MAIN_ID)
                    visit(dependency)
                active.remove(node); seen.add(node)
            visit(identifier)
        self.assertIn('q-first-hit-renewal',prerequisite_order(ASSEMBLY_ID))
        self.assertIn('q-single-forcing-step',prerequisite_order(ASSEMBLY_ID))
        self.assertIn(MIDPOINT_ID,prerequisite_order(ASSEMBLY_ID))

    def test_ordinary_moments_are_not_first_hit_probabilities(self):
        # A one-state holding chain has return mass 1/2 only at time one, but
        # ordinary occupancy 1/4 at time two. Renewal must recover the latter.
        source=specification_source()+'''
namespace ObligationFixture
open MathAILab.HiddenQ
def P : Matrix 1 Rat := fun _ _ => 1/2
#eval occupancyMoment P 2 0 0 == (1/4 : Rat)
#eval firstHit P 2 0 0 == (0 : Rat)
#eval boundaryMoment [0] (truncateData [0] 2 (firstHit P)) 2 0 0 == (1/4 : Rat)
end ObligationFixture
'''
        result=_compile(source,lean_status()['executable'])
        self.assertEqual(result['return_code'],0,result['output'])
        values=[json.loads(line).get('data') for line in result['output'].splitlines()]
        self.assertEqual(values.count('true'),3,result['output'])

    def test_single_step_numeric_fixture_covers_horizon_zero_and_one(self):
        # This executes a concrete fixture, not a universal theorem. It catches
        # swapped first-hit/occupancy definitions and an off-by-one horizon.
        source=specification_source()+'''
namespace ObligationFixture
open MathAILab.HiddenQ
def w : Matrix 2 Rat := fun x y => if x = y then 0 else 1/4
def q : Fin 2 → Rat := fun x => if x.val = 0 then 1/4 else 1/2
def P := kernel w q
def M := boundaryMoment [0] (truncateData [0] 3 (firstHit P))
def extended := extendMoments w [0] M 0 1
#eval ((List.range 2).all fun n => (List.finRange 2).all fun x =>
  (List.finRange 2).all fun y => extended n x y == occupancyMoment P n x y)
#eval extended 1 1 1 == (1/4 : Rat)
#eval (capacity w 1 - extended 1 1 1) == q 1
end ObligationFixture
'''
        result=_compile(source,lean_status()['executable'])
        self.assertEqual(result['return_code'],0,result['output'])
        values=[json.loads(line).get('data') for line in result['output'].splitlines()]
        self.assertEqual(values.count('true'),3,result['output'])
