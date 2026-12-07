import unittest
from fractions import Fraction as F
from workflow.q_research import exact_case, materialize, execute_tests, PRESETS
from workflow.q_reconstruction import recover


class QResearchTests(unittest.TestCase):
    def test_recipes_execute_for_every_graph_and_extreme_potential(self):
        for graph in PRESETS:
            for tick in (0,8):
                request={'purpose':'test','graph':graph,'q_ticks':[tick]*6,'hidden_alternative_ticks':[8-tick]*6,'horizon':5}
                result=exact_case(materialize(request))
                self.assertEqual(result['execution_status'],'executed')
                self.assertTrue(result['renewal_checked_on_case'])

    def test_bad_request_is_never_counted_as_executed(self):
        request={'purpose':'test','graph':'path2','q_ticks':['q(0)']*6,'hidden_alternative_ticks':[0]*6,'horizon':1}
        results=execute_tests([request],1)
        self.assertEqual(results[0]['execution_status'],'rejected')
        self.assertEqual(results[1]['execution_status'],'executed')
        self.assertEqual(results[1]['origin'],'fixed_control')

    def test_constructive_recovery_uses_only_boundary_data(self):
        c={'purpose':'test','vertices':4,'edges':[[0,1],[1,2],[2,3]],'edge_weight':'1/4','observed':[1,3],
           'q':['1/3','1/8','1/5','1/4'],'q_other':['1/3','1/8','1/5','1/4'],'horizon':3}
        r=exact_case(c)
        weights=[[F(0) for _ in range(4)] for _ in range(4)]
        for i,j in c['edges']: weights[i][j]=weights[j][i]=F(1,4)
        data={tuple(map(int,k.split(','))):v for k,v in r['first_passage_q'].items()}
        self.assertEqual(recover(weights,[1,3],{1:F(1,8),3:F(1,4)},data),{0:F(1,3),2:F(1,5)})
        with self.assertRaises(ValueError): recover(weights,[0],{0:F(1,3)},data)

    def test_positive_return_and_first_hidden_difference(self):
        c={'purpose':'test','vertices':2,'edges':[[0,1]],'edge_weight':'1/4','observed':[0],
           'q':['1/4','1/4'],'q_other':['1/4','1/2'],'horizon':3}
        r=exact_case(c)
        self.assertEqual(r['first_passage_q']['0,0'],['1/2','1/16','1/32'])
        self.assertEqual(r['first_difference'][0],'3')
        self.assertTrue(r['renewal_checked_on_case'])
        c['horizon']=2
        self.assertTrue(exact_case(c)['equal_through_horizon'])

    def test_labelled_hidden_symmetry_and_invalid_observed_potential(self):
        c={'purpose':'test','vertices':3,'edges':[[0,1],[0,2]],'edge_weight':'1/4','observed':[0],
           'q':['0','1/4','1/2'],'q_other':['0','1/2','1/4'],'horizon':12}
        r=exact_case(c)
        self.assertTrue(r['equal_through_horizon'])
        self.assertTrue(r['potentials_distinct'])
        c['q_other'][0]='1/4'
        with self.assertRaises(ValueError): exact_case(c)


if __name__=='__main__': unittest.main()
