/-!
# FormalAgent: checked contracts for agent workflows

Layers 1-3 in the style of Lean4Agent (arXiv:2606.06523), core Lean only.

Two deliberate differences from the paper:

* The LLM-execution assumption is a *hypothesis on runs* (`Conforms`), never an `axiom`.
  An axiom quantified over all nodes proves `False` as soon as one contract is unsatisfiable.
* Facts about a variable are dropped when a step may overwrite it, and a precondition must
  hold on *every* path to a node, not just on one.

Variables, field names and string values are interned as natural numbers by the Python side,
so every check reduces in the kernel by `decide +kernel`: no `native_decide`, no added axioms.
-/
namespace FormalAgent

/-! ## Values and predicates -/

/-- JSON values. `str id len` is an interned string with its length. `num n d` is the exact rational `n/d`. -/
inductive Value where
  | null
  | bool (b : Bool)
  | num (n : Int) (d : Nat)
  | str (id len : Nat)
  | list (xs : List Value)
  | obj (fields : List (Nat × Value))

inductive Pred where
  | present
  | isStr | isNum | isInt | isBool | isList | isObj
  | nonEmpty
  | numRange (lo : Int) (loD : Nat) (hi : Int) (hiD : Nat)
  | oneOf (ids : List Nat)
  | hasField (key : Nat) (p : Pred)
  | allItems (p : Pred)
  /-- A natural-language claim: opaque to Lean, so it can be propagated but never decided. -/
  | claim (name : Nat)
  deriving DecidableEq

def field (k : Nat) : List (Nat × Value) → Option Value
  | [] => none
  | (k', v) :: rest => if k = k' then some v else field k rest

/-- Meaning of a predicate. `C` interprets natural-language claims. -/
def Pred.holds (C : Nat → Value → Prop) : Pred → Value → Prop
  | present, _ => True
  | isStr, v => ∃ i n, v = .str i n
  | isNum, v => ∃ n d, v = .num n d
  | isInt, v => ∃ n, v = .num n 1
  | isBool, v => ∃ b, v = .bool b
  | isList, v => ∃ xs, v = .list xs
  | isObj, v => ∃ fs, v = .obj fs
  | nonEmpty, v => (∃ i n, v = .str i n ∧ 0 < n) ∨ (∃ x xs, v = .list (x :: xs))
  | numRange lo loD hi hiD, v => ∃ n d, v = .num n d ∧ lo * d ≤ n * loD ∧ n * hiD ≤ hi * d
  | oneOf ids, v => ∃ i n, v = .str i n ∧ i ∈ ids
  | hasField k p, v => ∃ fs x, v = .obj fs ∧ field k fs = some x ∧ p.holds C x
  | allItems p, v => ∃ xs, v = .list xs ∧ ∀ x ∈ xs, p.holds C x
  | claim c, v => C c v

/-- Decision procedure. Claims are never accepted. -/
def Pred.check : Pred → Value → Bool
  | present, _ => true
  | isStr, .str _ _ => true
  | isNum, .num _ _ => true
  | isInt, .num _ d => d == 1
  | isBool, .bool _ => true
  | isList, .list _ => true
  | isObj, .obj _ => true
  | nonEmpty, .str _ n => decide (0 < n)
  | nonEmpty, .list (_ :: _) => true
  | numRange lo loD hi hiD, .num n d => decide (lo * d ≤ n * loD) && decide (n * hiD ≤ hi * d)
  | oneOf ids, .str i _ => ids.contains i
  | hasField k p, .obj fs => match field k fs with
      | some x => p.check x
      | none => false
  | allItems p, .list xs => xs.all p.check
  | _, _ => false

theorem Pred.check_sound (C : Nat → Value → Prop) (p : Pred) :
    ∀ v, p.check v = true → p.holds C v := by
  induction p with
  | hasField k p ih =>
    intro v h
    cases v <;> simp only [Pred.check, Bool.false_eq_true] at h
    rename_i fs
    split at h
    · rename_i x hx
      exact ⟨fs, x, rfl, hx, ih x h⟩
    · cases h
  | allItems p ih =>
    intro v h
    cases v <;> simp only [Pred.check, Bool.false_eq_true] at h
    rename_i xs
    exact ⟨xs, rfl, fun x hx => ih x (List.all_eq_true.mp h x hx)⟩
  | nonEmpty =>
    intro v h
    cases v with
    | str i n => exact Or.inl ⟨i, n, rfl, by simpa [Pred.check] using h⟩
    | list xs => cases xs with
      | nil => simp [Pred.check] at h
      | cons x xs => exact Or.inr ⟨x, xs, rfl⟩
    | _ => simp [Pred.check] at h
  | isInt =>
    intro v h
    cases v <;> simp [Pred.check] at h
    subst h; exact ⟨_, rfl⟩
  | numRange lo loD hi hiD =>
    intro v h
    cases v <;> simp [Pred.check] at h
    exact ⟨_, _, rfl, h.1, h.2⟩
  | oneOf ids =>
    intro v h
    cases v <;> simp [Pred.check] at h
    exact ⟨_, _, rfl, h⟩
  | present => intro v _; trivial
  | claim c => intro v h; simp [Pred.check] at h
  | _ =>
    intro v h
    cases v <;> simp [Pred.check] at h <;> simp [Pred.holds]

/-- `p.entails q`: every value satisfying `p` satisfies `q`. Incomplete but sound. -/
def Pred.entails : Pred → Pred → Bool
  | _, .present => true
  | .hasField k p, .hasField k' q => k == k' && p.entails q
  | .allItems p, .allItems q => p.entails q
  | .hasField _ _, .isObj => true
  | .allItems _, .isList => true
  | .isInt, .isNum => true
  | .numRange _ _ _ _, .isNum => true
  | .oneOf _, .isStr => true
  | .oneOf a, .oneOf b => a.all b.contains
  | p, q => decide (p = q)

theorem Pred.entails_sound (C : Nat → Value → Prop) (p : Pred) :
    ∀ q v, p.entails q = true → p.holds C v → q.holds C v := by
  induction p with
  | hasField k p ih =>
    intro q v h hp
    cases q <;> simp [Pred.entails] at h
    case present => trivial
    case isObj => obtain ⟨fs, _, rfl, _⟩ := hp; exact ⟨fs, rfl⟩
    case hasField k' q =>
      obtain ⟨rfl, h⟩ := h
      obtain ⟨fs, x, rfl, hx, hp⟩ := hp
      exact ⟨fs, x, rfl, hx, ih q x h hp⟩
  | allItems p ih =>
    intro q v h hp
    cases q <;> simp [Pred.entails] at h
    case present => trivial
    case isList => obtain ⟨xs, rfl, _⟩ := hp; exact ⟨xs, rfl⟩
    case allItems q =>
      obtain ⟨xs, rfl, hp⟩ := hp
      exact ⟨xs, rfl, fun x hx => ih q x h (hp x hx)⟩
  | isInt =>
    intro q v h hp
    cases q <;> simp [Pred.entails] at h
    case present => trivial
    case isNum => obtain ⟨n, rfl⟩ := hp; exact ⟨n, 1, rfl⟩
    case isInt => exact hp
  | numRange lo loD hi hiD =>
    intro q v h hp
    cases q <;> simp [Pred.entails] at h
    case present => trivial
    case isNum => obtain ⟨n, d, rfl, _⟩ := hp; exact ⟨n, d, rfl⟩
    case numRange => obtain ⟨rfl, rfl, rfl, rfl⟩ := h; exact hp
  | oneOf ids =>
    intro q v h hp
    cases q <;> simp [Pred.entails] at h
    case present => trivial
    case isStr => obtain ⟨i, n, rfl, _⟩ := hp; exact ⟨i, n, rfl⟩
    case oneOf b => obtain ⟨i, n, rfl, hi⟩ := hp; exact ⟨i, n, rfl, h i hi⟩
  | _ =>
    intro q v h hp
    cases q <;> simp [Pred.entails] at h <;> first | trivial | exact hp | (subst h; exact hp)

/-! ## Facts about variables -/

structure Fact where
  var : Nat
  pred : Pred
  deriving DecidableEq

abbrev Env := Nat → Option Value

def Fact.holds (C : Nat → Value → Prop) (f : Fact) (e : Env) : Prop :=
  ∃ v, e f.var = some v ∧ f.pred.holds C v

def Fact.check (f : Fact) (e : List (Nat × Value)) : Bool :=
  match field f.var e with
  | some v => f.pred.check v
  | none => false

/-- Layer 3: a kernel-checked observation really satisfies its predicate. -/
theorem Fact.check_sound (C : Nat → Value → Prop) (f : Fact) (e : List (Nat × Value))
    (h : f.check e = true) : f.holds C (fun k => field k e) := by
  unfold Fact.check at h
  split at h
  · rename_i v hv; exact ⟨v, hv, Pred.check_sound C _ _ h⟩
  · cases h

def Fact.entails (f g : Fact) : Bool := f.var == g.var && f.pred.entails g.pred

def entailed (ctx : List Fact) (g : Fact) : Bool := ctx.any (·.entails g)

def AllHold (C : Nat → Value → Prop) (fs : List Fact) (e : Env) : Prop := ∀ f ∈ fs, f.holds C e

theorem entailed_sound (C : Nat → Value → Prop) (ctx : List Fact) (g : Fact) (e : Env)
    (h : entailed ctx g = true) (hc : AllHold C ctx e) : g.holds C e := by
  obtain ⟨f, hf, he⟩ := List.any_eq_true.mp h
  simp [Fact.entails] at he
  obtain ⟨v, hv, hp⟩ := hc f hf
  exact ⟨v, he.1 ▸ hv, Pred.entails_sound C _ _ _ he.2 hp⟩

/-! ## Workflows, runs, and the Layer 2 soundness theorem -/

structure Node where
  id : Nat
  pre : List Fact
  post : List Fact
  writes : List Nat

structure Workflow where
  params : List Fact
  entry : Nat
  nodes : List Node
  edges : List (Nat × Nat)

/-- A step meets its contract: it establishes its postconditions and writes only what it declares.
This is the paper's LLMExec assumption, stated about one concrete step. -/
def Conforms (C : Nat → Value → Prop) (n : Node) (e e' : Env) : Prop :=
  AllHold C n.post e' ∧ ∀ v, v ∉ n.writes → e' v = e v

/-- `Reach C w n e`: some run whose steps all conform arrives at `n` with variables `e`.
A step is only assumed to conform when its preconditions held. -/
inductive Reach (C : Nat → Value → Prop) (w : Workflow) : Node → Env → Prop
  | start {n e} : n ∈ w.nodes → n.id = w.entry → AllHold C w.params e → Reach C w n e
  | step {a b e e'} : Reach C w a e → (AllHold C a.pre e → Conforms C a e e') →
      b ∈ w.nodes → (a.id, b.id) ∈ w.edges → Reach C w b e'

/-- Facts surviving `n`: those about variables it does not write, plus its postconditions. -/
def after (n : Node) (ctx : List Fact) : List Fact :=
  ctx.filter (fun f => !n.writes.contains f.var) ++ n.post

/-- An invariant certificate: facts that hold on arrival at each node, on every path. -/
abbrev Cert := List (Nat × List Fact)

def Cert.get (c : Cert) (id : Nat) : List Fact :=
  match c with
  | [] => []
  | (k, fs) :: rest => if k = id then fs else Cert.get rest id

def initOk (w : Workflow) (c : Cert) : Bool := (c.get w.entry).all (entailed w.params)

def preOk (c : Cert) (n : Node) : Bool := n.pre.all (entailed (c.get n.id))

def edgeOk (w : Workflow) (c : Cert) (n : Node) : Bool :=
  w.edges.all fun (a, b) => a != n.id || (c.get b).all (entailed (after n (c.get n.id)))

def certOk (w : Workflow) (c : Cert) : Bool :=
  initOk w c && w.nodes.all fun n => preOk c n && edgeOk w c n

theorem after_sound (C : Nat → Value → Prop) (n : Node) (ctx : List Fact) (e e' : Env)
    (h : AllHold C ctx e) (hs : Conforms C n e e') : AllHold C (after n ctx) e' := by
  intro f hf
  rcases List.mem_append.mp hf with hf | hf
  · obtain ⟨hm, hw⟩ := List.mem_filter.mp hf
    obtain ⟨v, hv, hp⟩ := h f hm
    refine ⟨v, ?_, hp⟩
    rw [hs.2 f.var (by simpa using hw)]; exact hv
  · exact hs.1 f hf

theorem cert_invariant {C : Nat → Value → Prop} {w : Workflow} {c : Cert} (h : certOk w c = true)
    {n : Node} {e : Env} (r : Reach C w n e) : n ∈ w.nodes ∧ AllHold C (c.get n.id) e := by
  simp only [certOk, Bool.and_eq_true, List.all_eq_true] at h
  induction r with
  | start hn hid hp =>
    refine ⟨hn, fun f hf => ?_⟩
    have := h.1
    simp only [initOk, List.all_eq_true] at this
    exact entailed_sound C _ _ _ (this f (hid ▸ hf)) hp
  | @step a b e e' _ hs hb hedge ih =>
    refine ⟨hb, fun f hf => ?_⟩
    obtain ⟨ha, hinv⟩ := ih
    obtain ⟨hpre, hedges⟩ := h.2 a ha
    simp only [preOk, List.all_eq_true] at hpre
    have hc := hs (fun g hg => entailed_sound C _ _ _ (hpre g hg) hinv)
    simp only [edgeOk, List.all_eq_true] at hedges
    have := hedges _ hedge
    simp at this
    exact entailed_sound C _ _ _ (this f hf) (after_sound C a _ _ _ hinv hc)

/-- **Layer 2 soundness.** If the certificate checks, then in every run whose steps conform to
their contracts, on every path, each step's preconditions hold when it starts. -/
theorem sound {C : Nat → Value → Prop} {w : Workflow} {c : Cert} (h : certOk w c = true)
    {n : Node} {e : Env} (r : Reach C w n e) : AllHold C n.pre e := by
  obtain ⟨hn, hinv⟩ := cert_invariant h r
  simp only [certOk, Bool.and_eq_true, List.all_eq_true] at h
  have hp := (h.2 n hn).1
  simp only [preOk, List.all_eq_true] at hp
  exact fun f hf => entailed_sound C _ _ _ (hp f hf) hinv

/-! ## Control flow: path and cut certificates -/

abbrev Edges := List (Nat × Nat)

inductive Path (E : Edges) : Nat → Nat → Prop
  | refl (a) : Path E a a
  | tail {a b c} : Path E a b → (b, c) ∈ E → Path E a c

/-- Check an explicit walk `a → ... → b`. -/
def walkOk (E : Edges) : Nat → List Nat → Nat → Bool
  | a, [], b => a == b
  | a, x :: xs, b => E.contains (a, x) && walkOk E x xs b

theorem Path.head {E : Edges} {a b c : Nat} (h : (a, b) ∈ E) (p : Path E b c) : Path E a c := by
  induction p with
  | refl => exact .tail (.refl a) h
  | tail _ h' ih => exact .tail ih h'

theorem walkOk_sound (E : Edges) (xs : List Nat) : ∀ a b, walkOk E a xs b = true → Path E a b := by
  induction xs with
  | nil => intro a b h; simp [walkOk] at h; subst h; exact .refl a
  | cons x xs ih =>
    intro a b h
    simp [walkOk] at h
    exact .head h.1 (ih x b h.2)

/-- A path that never visits `cut`. -/
inductive Avoids (E : Edges) (cut : List Nat) : Nat → Nat → Prop
  | refl {a} : a ∉ cut → Avoids E cut a a
  | tail {a b c} : Avoids E cut a b → (b, c) ∈ E → c ∉ cut → Avoids E cut a c

/-- `S` contains `a` (unless cut), is closed under edges avoiding `cut`, and misses `targets`. -/
def cutOk (E : Edges) (cut S : List Nat) (a : Nat) (targets : List Nat) : Bool :=
  (cut.contains a || S.contains a)
    && E.all (fun (x, y) => !S.contains x || cut.contains y || S.contains y)
    && targets.all (fun t => !S.contains t)

/-- Every path from `a` to a target goes through `cut`. -/
theorem cutOk_sound {E : Edges} {cut S : List Nat} {a : Nat} {targets : List Nat}
    (h : cutOk E cut S a targets = true) : ∀ t ∈ targets, ¬ Avoids E cut a t := by
  simp only [cutOk, Bool.and_eq_true, List.all_eq_true] at h
  obtain ⟨⟨ha, hE⟩, ht⟩ := h
  have inS : ∀ b, Avoids E cut a b → b ∈ S := by
    intro b hb
    induction hb with
    | refl hc =>
      simp at ha
      rcases ha with ha | ha
      · exact absurd ha hc
      · exact ha
    | tail _ he hc ih =>
      have := hE _ he
      simp at this
      rcases this with (h | h) | h
      · exact absurd ih h
      · exact absurd h hc
      · exact h
  intro t htm hav
  have := ht t htm
  simp at this
  exact this (inS t hav)

end FormalAgent
