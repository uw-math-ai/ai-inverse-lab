"""Compact compiler evidence tied to the rendered proof, never a claimed repair."""
import json
import re


def repair_feedback(result: dict, contract: dict) -> dict:
    errors=[]
    for line in result.get('compiler',{}).get('output','').splitlines():
        try: item=json.loads(line)
        except (ValueError,TypeError): continue
        if isinstance(item,dict) and item.get('severity')=='error': errors.append(item)
    # Syntax errors are more actionable than the consequent top-level unsolved goal.
    selected=next((e for e in errors if 'unexpected token' in e.get('data','')), errors[0] if errors else {})
    message=selected.get('data') or '; '.join(result.get('gaps',[]))
    proof=result.get('proof_input',{}).get('rendered_proof','')
    source=result.get('source','').splitlines()
    start=next((i+2 for i,line in enumerate(source,1) if line.startswith('theorem MathAILab.candidate :')),None)
    source_line=selected.get('pos',{}).get('line')
    line_number=source_line-start+2 if source_line and start else None
    lines=proof.splitlines()
    failed=lines[line_number-1] if line_number and 1 <= line_number <= len(lines) else None
    obligation=None
    if failed is not None:
        indent=len(failed)-len(failed.lstrip())
        for line in reversed(lines[:line_number-1]):
            if len(line)-len(line.lstrip()) < indent:
                match=re.match(r'\s*have\s+\S+\s*:\s*(.*?)\s*:=\s*by\s*$',line)
                if match: obligation=match[1]; break
    context=message.split('[grind]')[0].strip()
    goals=re.findall(r'⊢ ([^\n]+)',context)
    syntax='unexpected token' in message
    category='lean_syntax' if syntax else 'proof_obligation' if errors else 'submission'
    suggestions=contract.get('lemma_catalog',[]) if obligation and '0 ≤' in obligation and '*' in obligation else []
    return {'category':category,'proof_line':line_number,'failing_step':failed.strip() if failed else None,
            'enclosing_obligation':obligation,'goal':obligation or (goals[-1] if goals else None),
            'local_context':context[:5000], 'message':message[:6000],
            'suggested_lemmas':suggestions,
            'next_action':('Use structured steps with sibling indent 0 and child have proofs one level deeper.' if syntax else
                           'Apply the listed lemma to already established hypotheses; Lean must check the application.' if suggestions else
                           'Repair this exact step or supply the missing hypothesis; rerun the fixed target.'),
            'evidence':'Compiler diagnostic' if errors else 'Submission validation; Lean has not run'}
