from fractions import Fraction as F
import unittest
from workflow.q_zero_forcing import recover, first_passage, boundary_moments, validated_graph, forcing_sequence


def graph(n, edges):
    W=[[F(0) for _ in range(n)] for _ in range(n)]
    for i,j in edges: W[i][j]=W[j][i]=F(1,2*n)
    return W


class ZeroForcingTests(unittest.TestCase):
    def test_endpoint_path_hidden_edges_and_all_horizons(self):
        W=graph(6,[(i,i+1) for i in range(5)]); B=[0]
        q=[(1-sum(W[x]))*F(x+1,8) for x in range(6)]
        for T in range(1,7):
            data=first_passage(W,q,B,2*T-1)
            answer=recover(W,B,{0:q[0]},data,T)
            self.assertEqual(len(answer['recovered_vertices']),T)
            for x in answer['recovered_vertices']: self.assertEqual(answer['estimate'][x],q[x])
            err=sum((answer['estimate'][x]-q[x])**2 for x in range(6))
            self.assertLessEqual(err,answer['squared_l2_error_bound'])
            self.assertEqual(answer['full_recovery'],T==6)

    def test_cycle_two_observed_vertices_and_extreme_q(self):
        W=graph(5,[(0,1),(1,2),(2,3),(3,4),(4,0)]); B=[0,1]
        for fraction in (F(0),F(1),F(1,3)):
            q=[(1-sum(row))*fraction for row in W]
            answer=recover(W,B,{x:q[x] for x in B},first_passage(W,q,B,7),4)
            self.assertEqual(answer['estimate'],dict(enumerate(q)))

    def test_nonforcing_boundary_refused_and_hidden_truth_not_an_input(self):
        W=graph(4,[(0,1),(0,2),(0,3)]); q=[F(0)]*4
        with self.assertRaisesRegex(ValueError,'not zero forcing'):
            recover(W,[0],{0:0},first_passage(W,q,[0],7),4)
        W=graph(2,[(0,1)])
        with self.assertRaisesRegex(ValueError,'hidden q'):
            recover(W,[0],{0:0,1:0},first_passage(W,[0,0],[0],3),2)

    def test_endpoint_horizon_before_threshold_cannot_see_last_diagonal(self):
        W=graph(4,[(0,1),(1,2),(2,3)]); q=[F(0)]*4; other=q[:]; other[3]=F(1,4)
        self.assertEqual(first_passage(W,q,[0],6),first_passage(W,other,[0],6))
        self.assertNotEqual(first_passage(W,q,[0],7),first_passage(W,other,[0],7))

    def test_bad_boundary_data_rejected(self):
        W=graph(2,[(0,1)]); data=first_passage(W,[0,0],[0],3)
        data[0,0][0]=F(0)
        with self.assertRaisesRegex(ValueError,'Time-one'):
            recover(W,[0],{0:0},data,2)


if __name__=='__main__': unittest.main()
