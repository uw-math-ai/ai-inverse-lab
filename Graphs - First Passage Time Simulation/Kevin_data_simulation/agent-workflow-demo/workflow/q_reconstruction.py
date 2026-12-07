"""Exact constructive recovery for independent hidden vertices and full-column-rank coupling."""
from fractions import Fraction as F


def transpose(A): return [list(row) for row in zip(*A)]


def multiply(A, B):
    return [[sum(x*y for x,y in zip(row,col)) for col in zip(*B)] for row in A]


def inverse(A):
    n=len(A); M=[[F(x) for x in row]+[F(i==j) for j in range(n)] for i,row in enumerate(A)]
    for i in range(n):
        pivot=next((j for j in range(i,n) if M[j][i]),None)
        if pivot is None: raise ValueError('Boundary coupling lacks full column rank.')
        M[i],M[pivot]=M[pivot],M[i]; v=M[i][i]; M[i]=[x/v for x in M[i]]
        for j in range(n):
            if j!=i:
                v=M[j][i]; M[j]=[x-v*y for x,y in zip(M[j],M[i])]
    return [row[n:] for row in M]


def recover(weights, observed, q_observed, first_passage):
    """Inputs contain no hidden q. first_passage[(x,y)] contains r(1),r(2),r(3)."""
    n=len(weights); W0=[[F(x) for x in row] for row in weights]; B=list(observed)
    if any(len(row)!=n for row in W0) or len(set(B))!=len(B) or not 0<len(B)<n or any(not 0<=b<n for b in B):
        raise ValueError('Invalid graph or observed set.')
    if any(W0[i][i] or sum(W0[i])>1 or any(x<0 for x in W0[i]) for i in range(n)) or W0!=transpose(W0):
        raise ValueError('Require symmetric admissible nonnegative weights with zero diagonal.')
    if any(F(q_observed[b])<0 or F(q_observed[b])>1-sum(W0[b]) for b in B): raise ValueError('Invalid known q.')
    S=[i for i in range(n) if i not in B]
    if any(W0[i][j] for i in S for j in S): raise ValueError('Hidden set must be independent.')
    W=[[W0[b][s] for s in S] for b in B]
    L=multiply(inverse(multiply(transpose(W),W)),transpose(W))
    A=[[1-sum(W0[x])-F(q_observed[x]) if x==y else W0[x][y] for y in B] for x in B]
    M3=[]
    for x in B:
        row=[]
        for y in B:
            f1,f2,f3=map(F,first_passage[x,y][:3]); g1,g2,_=map(F,first_passage[y,y][:3])
            row.append(f3+f2*g1+f1*(g2+g1*g1))
        M3.append(row)
    WW=multiply(W,transpose(W)); A3=multiply(multiply(A,A),A)
    X=multiply(A,WW); Y=multiply(WW,A)
    C=[[M3[i][j]-A3[i][j]-X[i][j]-Y[i][j] for j in range(len(B))] for i in range(len(B))]
    D=multiply(multiply(L,C),transpose(L))
    if any(D[i][j] for i in range(len(S)) for j in range(len(S)) if i!=j):
        raise ValueError('Data inconsistent with diagonal hidden block.')
    q={s:1-sum(W0[s])-D[i][i] for i,s in enumerate(S)}
    if any(q[s]<0 or q[s]>1-sum(W0[s]) for s in S): raise ValueError('Recovered potential inadmissible.')
    return q
