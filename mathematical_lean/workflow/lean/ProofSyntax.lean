import Lean
open Lean
set_option linter.unusedVariables false

def collect (stx : Syntax) : Array String := Id.run do
  let mut found : Array String := #[]
  let mut visited := 0
  for current in stx.topDown do
    visited := visited + 1
    if visited > 200000 then
      return #["resource_limit_exceeded"]
    match current with
    | .node _ kind _ =>
      if !found.contains kind.toString then
        found := found.push kind.toString
    | _ => pure ()
  return found

unsafe def main (args : List String) : IO Unit := do
  let sysroot ← match args[1]? with
    | some path => pure (System.FilePath.mk path)
    | none => findSysroot
  initSearchPath sysroot
  enableInitializersExecution
  let env ← importModules #[{module := `Lean}] {} (loadExts := true)
  let text ← IO.FS.readFile args[0]!
  let output ← IO.getStdout
  let parseOne (text : String) : Json :=
    match Parser.runParserCategory env `term text with
    | .error error => Json.mkObj [("error", toJson error)]
    | .ok parsed => Json.mkObj [("nodes", toJson (collect parsed))]
  match Json.parse text with
  | .ok (.arr entries) =>
    let results := entries.map fun entry =>
      match entry.getStr? with
      | .ok value => parseOne value
      | .error error => Json.mkObj [("error", toJson error)]
    output.putStrLn (Json.arr results).compress
  | _ => output.putStrLn (parseOne text).compress
