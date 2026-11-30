import Lean.Replay

/-! Independent audit of a compiled submission: `lean --run Audit.lean SYSROOT WORKDIR`.

The submission is read as data, never imported, so none of its notation, instances,
initializers or other code can influence the audit. Its constants are replayed through the
kernel on top of the trusted specification, and the kernel must then accept
`LV.solution` as a term of the *specification's* `LV.Target`. Prints one JSON object. -/
open Lean

def kind : ConstantInfo → String
  | .axiomInfo _ => "axiom" | .opaqueInfo _ => "opaque" | .thmInfo _ => "theorem"
  | .defnInfo _ => "def" | _ => "other"

/-- Every axiom reachable from `root`, through types and values. -/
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

unsafe def main (args : List String) : IO UInt32 := do
  let [sysroot, dir] := args | throw <| IO.userError "usage: SYSROOT WORKDIR"
  initSearchPath sysroot [dir]
  let report (ok : Bool) (reason : String) (axioms : Array Name) (new : Array String) : IO UInt32 := do
    IO.println (Json.mkObj [("ok", ok), ("reason", reason),
      ("axioms", toJson (axioms.map toString)), ("declarations", toJson new)]).compress
    return if ok then 0 else 1
  let (data, _) ← readModuleData (System.FilePath.mk dir / "LVSubmission.olean")
  let env := (← importModules #[{ module := `LVSpec }] {} 0).toKernelEnv
  let mut fresh : Std.HashMap Name ConstantInfo := {}
  let mut names : Array String := #[]
  for n in data.constNames, c in data.constants do
    if (env.find? n).isSome then return ← report false s!"redefines {n}" #[] #[]
    if c.isUnsafe || c.isPartial then return ← report false s!"unsafe or partial declaration {n}" #[] #[]
    if kind c == "axiom" then return ← report false s!"declares axiom {n}" #[] #[]
    fresh := fresh.insert n c
    unless n.isInternal do names := names.push s!"{kind c} {n}"
  let env ← try Kernel.Environment.replay fresh env
    catch e => return ← report false s!"kernel replay failed: {e}" #[] names
  let some (.thmInfo sol) := env.find? `LV.solution
    | return ← report false "LV.solution is missing or not a theorem" #[] names
  unless sol.levelParams.isEmpty do
    return ← report false "LV.solution has universe parameters" #[] names
  let decl := Declaration.thmDecl
    { name := `LV.audit, levelParams := [], type := mkConst `LV.Target, value := mkConst `LV.solution }
  match env.addDecl {} decl with
  | .error _ => report false "LV.solution does not prove the specification's LV.Target" #[] names
  | .ok env =>
    let axioms := axiomsOf env `LV.audit
    let extra := axioms.filter fun a => !([``propext, ``Classical.choice, ``Quot.sound].contains a)
    if extra.isEmpty then report true "accepted" axioms names
    else report false s!"uses non-standard axioms {extra.toList}" axioms names
