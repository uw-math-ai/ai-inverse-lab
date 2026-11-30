import Lean.Replay
import Lean.PrettyPrinter

/-! Audit of a file whose statements are untrusted: `lean --run AuditAll.lean SYSROOT WORKDIR`.

Like `Audit.lean`, but no statement is given in advance. The compiled file is read as data and
replayed through the kernel. Every theorem is then listed with the axioms it uses, the file's own
declarations its statement mentions, and its statement printed from the kernel's copy with core
notation only, so the file's own notation cannot disguise it. Prints one JSON object. -/
open Lean

def axiomsOf (env : Kernel.Environment) (root : Name) : Array Name := Id.run do
  let mut todo := #[root]
  let mut seen : NameSet := {}
  let mut found := #[]
  while !todo.isEmpty do
    let n := todo.back!
    todo := todo.pop
    if seen.contains n then continue
    seen := seen.insert n
    let some c := env.find? n | continue
    if let .axiomInfo _ := c then found := found.push n
    let more := c.type.getUsedConstants ++ ((c.value? (allowOpaque := true)).map (·.getUsedConstants)).getD #[]
    let more := if let .inductInfo i := c then more ++ i.ctors.toArray else more
    todo := todo ++ more
  return found

def printed (env : Environment) (e : Expr) : IO String := do
  let opts : Options := ({} : Options).setBool `pp.fullNames true |>.setBool `pp.numericTypes true
  try
    let (f, _) ← (Meta.MetaM.run' (Meta.ppExpr e)).toIO
      { fileName := "", fileMap := default, options := opts, maxHeartbeats := 20000000 } { env }
    return f.pretty 100
  catch _ => return toString e

unsafe def main (args : List String) : IO UInt32 := do
  let [sysroot, dir] := args | throw <| IO.userError "usage: SYSROOT WORKDIR"
  initSearchPath sysroot [dir]
  let report (ok : Bool) (reason : String) (theorems : Array Json) : IO UInt32 := do
    IO.println (Json.mkObj [("ok", ok), ("reason", reason), ("axioms", toJson (#[] : Array String)),
      ("theorems", Json.arr theorems)]).compress
    return if ok then 0 else 1
  let (data, _) ← readModuleData (System.FilePath.mk dir / "LVSubmission.olean")
  enableInitializersExecution
  -- Only the trusted specification and core are imported, never the submission.
  let base ← importModules #[{ module := `LVSpec }] {} 0 (loadExts := true)
  let env := base.toKernelEnv
  let mut fresh : Std.HashMap Name ConstantInfo := {}
  for n in data.constNames, c in data.constants do
    if (env.find? n).isSome then return ← report false s!"redefines {n}" #[]
    if c.isUnsafe || c.isPartial then return ← report false s!"unsafe or partial declaration {n}" #[]
    if let .axiomInfo _ := c then return ← report false s!"declares axiom {n}" #[]
    fresh := fresh.insert n c
  let env ← try Kernel.Environment.replay fresh env
    catch e => return ← report false s!"kernel replay failed: {e}" #[]
  -- For printing only: the file's declarations as bare names with types.
  let mut shown := base
  for (n, c) in fresh do
    if let .ok e := shown.addDeclCore 0 0 (.axiomDecl { name := n, levelParams := c.levelParams, type := c.type, isUnsafe := false }) none (doCheck := false) then
      shown := e
  let mut out := #[]
  for n in data.constNames do
    let some (.thmInfo t) := env.find? n | continue
    let user := (privateToUserName? n).getD n
    if user.isInternalDetail then continue
    let axioms := axiomsOf env n
    let extra := axioms.filter fun a => !([``propext, ``Classical.choice, ``Quot.sound].contains a)
    let own := t.type.getUsedConstants.filter (fresh.contains ·)
    out := out.push <| Json.mkObj [("name", toString user), ("statement", ← printed shown t.type),
      ("axioms", toJson (axioms.map toString)), ("bad_axioms", toJson (extra.map toString)),
      ("own_definitions", toJson (own.map fun o => toString ((privateToUserName? o).getD o)))]
  report true "accepted" out
