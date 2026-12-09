"""The hard-step ablation withholds renewal, forcing and propagation without disturbing Dec 7."""

import json
from pathlib import Path
import unittest

from workflow import q_algorithm_campaign, q_hardstep_campaign as hardstep
from workflow.benchmarks import load_benchmark
from workflow.q_campaign_adapter import contract_identity, target_catalog


class HardStepCampaignTests(unittest.TestCase):
    def test_withheld_steps_never_reach_library_or_specification(self):
        names = set(hardstep.supplied_theorem_names())
        self.assertFalse(names & set(hardstep.WITHHELD))
        self.assertTrue(names < set(__import__('re').findall(r'\btheorem\s+(\w+)', q_algorithm_campaign.supplied_library())))
        for key in hardstep.IDS:
            contract = load_benchmark(key)['verification_contract']
            for name in hardstep.WITHHELD:
                self.assertNotIn('theorem ' + name, contract['specification'], (key, name))
                self.assertNotIn('MathAILab.HiddenQProof.' + name, contract['proof_language']['allowed_identifiers'], (key, name))

    def test_dependency_graph_and_single_main_target(self):
        rows = target_catalog(list(hardstep.IDS))
        self.assertEqual([r['id'] for r in rows if r['is_main']], [hardstep.MAIN_ID])
        known = set()
        for row in rows:
            self.assertTrue(set(row['dependencies']) <= known, row)
            known.add(row['id'])

    def test_finished_december_7_campaign_contracts_unchanged(self):
        path = Path(__file__).resolve().parents[1] / 'runs' / 'q-recover-algorithm-20-20261207T005107' / 'campaign.json'
        if not path.is_file():
            self.skipTest('Dec 7 campaign record not present')
        frozen = json.loads(path.read_text(encoding='utf-8'))['config']['target_contracts']
        for key, value in frozen.items():
            self.assertEqual(contract_identity(load_benchmark(key)), value, key)


if __name__ == '__main__':
    unittest.main()
