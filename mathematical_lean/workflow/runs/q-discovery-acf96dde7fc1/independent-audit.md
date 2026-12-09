# Independent mathematical audit: potential-q recovery

This audit is separate from the 30-iteration CA/reviewer experiment. The counterexample and restricted theorem below were developed by the supervising assistant, not discovered or proved by the live CA loop. They have mathematical arguments and exact computational checks, but no Lean formalization. Novelty is not claimed.

## 1. Separator-only uniqueness is false

**Run outcome:** exactly 30 author/reviewer iterations and 60 requests completed. Every one of the 30 agent-proposed tests failed input validation. No exhaustive enumeration of graphs ran. Therefore the final agents' claim of being “certified up to |X|≤5” is unsupported, despite the reviewer's approval. See the original records in [state.json](state.json).

**Direct counterexample to the final horizon claim:** take a two-vertex graph with one edge of weight `1/4`, observed set `{0}`, known `q(0)=1/4`, and hidden `q(1)=1/4` or `1/2`. There is no nonidentity automorphism fixing the observed vertex. The diameter is 1, so the agents' claimed threshold allows `T=1`. But the only datum is `r(1,0,0)=1/2`, independent of hidden q. This failure holds for arbitrary admissible positive edge weights, not just a specially tuned weight. Thus even the final small-graph theorem is false as stated.

Take vertices `0,1,2`, edges `0–1` and `0–2`, both with weight `1/4`, observed set `B={0}`, and known `q(0)=0`. Compare

\[
q=(0,1/4,1/2),\qquad \widetilde q=(0,1/2,1/4).
\]

Both potentials are admissible. The hidden set is independent, so it satisfies the intended separator condition between distinct hidden vertices. Yet exchanging vertices 1 and 2 fixes the observed vertex and every edge weight, and conjugates one killed-walk kernel to the other. Consequently every observed first-return probability agrees for **all times** despite different labelled hidden potentials.

More explicitly, the observed positive-time return probabilities are

\[
r(1,0,0)=\tfrac12,\qquad
r(n,0,0)=\tfrac1{16}\left[(\tfrac12)^{n-2}+(\tfrac14)^{n-2}\right],\quad n\ge2.
\]

Swapping the hidden potentials leaves this formula unchanged. The same swap ambiguity holds for unequal admissible hidden potentials in an open set, so restricting to generic potentials does not resolve this labelled ambiguity. See [the exact five-step calculation](independent-counterexample.json); the all-time conclusion comes from the displayed formula and symmetry, not from the finite test.

This also obstructs a reconstruction error bound that tends to zero uniformly over this class. Any estimator receives identical data for the two potentials; its maximum error on the pair is at least half their Euclidean distance, namely `sqrt(2)/8`, for every horizon. Meanwhile both hidden holding probabilities are less than one, so hidden excursion tails decay. A small forward tail alone cannot bound inverse reconstruction error.

### A stronger obstruction: ambiguity without a weighted symmetry

For a four-vertex star with observed center `0`, take its three edge weights to be `3/20, 1/5, 1/4`, and set the known center potential to zero. Compare the admissible hidden potentials

\[
(13/20,3/5,7/20)\quad\text{and}\quad(9/20,2/5,11/20).
\]

The hidden holding probabilities are respectively `(1/5,1/5,2/5)` and `(2/5,2/5,1/5)`. Since `(3/20)²+(1/5)²=(1/4)²=1/16`, both have the same observed return law

\[
r(1,0,0)=2/5,\qquad r(n,0,0)=\tfrac1{16}[(1/5)^{n-2}+(2/5)^{n-2}],\quad n\ge2.
\]

The three distinct known edge weights prevent nonidentity weighted automorphisms fixing the center. The potential triples are not even permutations of one another. Thus a universal claim of uniqueness *up to automorphism* is false as well. This example does not refute a properly formulated generic-parameter result; it refutes a universal assertion that symmetry is the only obstruction. See the [exact calculation](independent-asymmetric-counterexample.json). Both hidden tails decay while this all-time ambiguity persists.

## 2. A restricted constructive recovery theorem

**Claim.** In the project's known labelled weighted graph, let `S=X\B` be independent. Let

\[
W=(w_{bs})_{b\in B,s\in S}
\]

have full column rank. With `q` known on `B`, unconditional positive-time first-passage/return observations for `n=1,2,3` uniquely and constructively determine `q` on `S`. Thus the contract's horizon `1,...,2T-1` is sufficient whenever `T≥2`. The exact-data reconstruction error is zero under these hypotheses.

These are sufficient conditions, not a characterization of every identifiable graph. In particular, full column rank requires `|B|≥|S|`; many interesting graphs lie outside this result.

### Step A: reconstruct boundary occupancy moments

Write `f_xy(n)=r(n,x,y)` and `p_xy(n)=(K_q^n)_{xy}`. Decomposing at the first positive hitting time of `y` gives, for `n≥1`,

\[
p_{xy}(n)=\sum_{k=1}^{n} f_{xy}(k)p_{yy}(n-k),\qquad p_{yy}(0)=1.
\]

This also holds for `x=y` with the positive-return convention. Paths absorbed before arriving contribute to neither side. Hence

\[
p_{xy}(3)=f_{xy}(3)+f_{xy}(2)f_{yy}(1)
+f_{xy}(1)\bigl[f_{yy}(2)+f_{yy}(1)^2\bigr].
\]

All entries of `M3=(K_q^3)_{BB}` are therefore obtained from the supplied observations alone.

### Step B: isolate the hidden diagonal

Since `S` is independent and the weights are symmetric,

\[
K_q=\begin{pmatrix}A&W\\W^\top&D\end{pmatrix},
\qquad D=\operatorname{diag}\left(1-\sum_yw_{sy}-q(s)\right)_{s\in S}.
\]

Here `A` and `W` are known: `A` uses only known weights and known observed potentials. Direct block multiplication gives

\[
M3=A^3+AWW^\top+WW^\top A+WDW^\top.
\]

Set `C=M3−A³−AWWᵀ−WWᵀA`. Full column rank makes `WᵀW` invertible, so the known matrix

\[
L=(W^\top W)^{-1}W^\top
\]

satisfies `LW=I`. Therefore

\[
\boxed{D=LCL^\top},\qquad
\boxed{q(s)=1-\sum_yw_{sy}-D_{ss}}.
\]

This proves uniqueness and supplies an explicit reconstruction algorithm. It does not rely on counting equations, a generic Jacobian assertion, unobserved infinite-time tails, or hidden-vertex observations.

### Computational check and limitations

The exact implementation is [q_reconstruction.py](../../q_reconstruction.py). A rational test uses the four-vertex path `0–1–2–3`, weight `1/4`, `B={1,3}`, and `S={0,2}`. Its coupling matrix is `[[1/4,1/4],[0,1/4]]`, which has full column rank. From only boundary data at times 1–3 and known `q(1)=1/8,q(3)=1/4`, the algorithm recovers `q(0)=1/3,q(2)=1/5` exactly. The test does not pass hidden potentials to the reconstruction function.

This test checks the implementation on one case. The general argument is the renewal identity and block-matrix proof above; it has not been checked in Lean. Conditioning depends on the left inverse `L`, so no uniform noise stability claim is made here. For `T=1`, only one-step observed entries are supplied and they contain no hidden diagonal information; exact recovery cannot generally be promised.

## 3. Prior literature and interpretation

[Blåsten, Isozaki, Lassas and Lu, *Inverse problems for discrete heat equations and random walks for a class of graphs*](https://arxiv.org/abs/2107.00494) studies recovery from first-passing-time distributions under geometric conditions. Its abstract establishes that this is an existing research area. It does not, by itself, certify that our particular killed-walk finite-horizon statement follows from its results. A full theorem-by-theorem comparison is still needed before any novelty claim.

The literature was checked by the supervising assistant, not supplied as a theorem/proof to the live agents. The experiment should be assessed on its saved proposals and criticisms, including incorrect claims, rather than credited with this independent audit's theorem.
