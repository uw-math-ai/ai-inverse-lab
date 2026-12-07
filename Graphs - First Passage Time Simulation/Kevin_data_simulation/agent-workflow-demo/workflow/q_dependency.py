"""Authenticated Lean dependency contexts for the fixed hidden-q obligation DAG."""
from copy import deepcopy
import re

from .benchmarks import load_benchmark
from .records import digest


def dependency_order(identifier):
    seen=set(); visiting=set(); order=[]
    def visit(key):
        if key in visiting: raise ValueError('Cyclic proof dependency.')
        if key in seen: return
        visiting.add(key)
        for dep in load_benchmark(key).get('dependency_ids',[]): visit(dep)
        visiting.remove(key); seen.add(key)
        if key!=identifier: order.append(key)
    visit(identifier)
    return order


def theorem_name(identifier):
    if identifier=='q-midpoint-squared-error': return 'MathAILab.CheckedMidpointError'
    return load_benchmark(identifier)['theorem_name']


class CheckedDependencyContext:
    """Only host-built contexts holding live receipts can extend a specification."""
    def __init__(self, packet, checks):
        from .verification import is_verified_receipt
        self.packet_hash=digest(packet)
        self.target_id=packet['id']
        self.checks=[]; self.names=[]; self.evidence=[]
        source=packet['verification_contract']['specification']+'\nopen MathAILab\n'
        if 'namespace MathAILab.HiddenQ' in source: source+='open MathAILab.HiddenQ\n'
        source+='set_option maxHeartbeats 200000\nset_option maxRecDepth 512\n'
        for identifier in dependency_order(packet['id']):
            item=checks.get(identifier)
            if not item or not is_verified_receipt(item['proposal'],item['receipt']):
                raise ValueError('Missing fresh verified dependency: '+identifier)
            dependency=load_benchmark(identifier)
            receipt=item['receipt']
            if receipt.get('benchmark_sha256')!=digest(dependency) or receipt.get('target_id')!=identifier:
                raise ValueError('Dependency target or fingerprint changed: '+identifier)
            # Common specifications include the exact declarations of all goals.
            declarations=dependency['verification_contract']['specification'].removeprefix('import Lean\n').strip()
            if declarations not in source:
                raise ValueError('Dependency definitions are not in the trusted target specification: '+identifier)
            name=theorem_name(identifier)
            if not re.fullmatch(r'MathAILab\.[A-Za-z][A-Za-z0-9_]*',name):
                raise ValueError('Invalid repository theorem name.')
            body=receipt['proof_input']['rendered_proof']
            source+='\n'+'theorem '+name+' : '+dependency['verification_contract']['target']+' := by\n'
            source+='\n'.join('  '+line for line in body.splitlines())+'\n'
            self.names.append(name)
            self.checks.append((deepcopy(item['proposal']),receipt))
            self.evidence.append({'target_id':identifier,'theorem_name':name,
                                  'source_sha256':receipt['source_sha256'],
                                  'benchmark_sha256':receipt['benchmark_sha256']})
        self.source=source
        self.seal=digest({'packet':self.packet_hash,'source':self.source,'names':self.names,'evidence':self.evidence})

    def valid_for(self, packet):
        from .verification import is_verified_receipt
        return (self.target_id==packet['id'] and self.packet_hash==digest(packet)
                and self.seal==digest({'packet':self.packet_hash,'source':self.source,'names':self.names,'evidence':self.evidence})
                and all(is_verified_receipt(p,r) for p,r in self.checks)
                and [e['target_id'] for e in self.evidence]==dependency_order(packet['id']))

    def public_lemmas(self):
        from .q_obligations import goal_source
        return [{'target_id':item['target_id'],'name':item['theorem_name'],
                 'type':load_benchmark(item['target_id'])['verification_contract']['target'],
                 'statement':load_benchmark(item['target_id'])['statement'],
                 'goal_declaration':(goal_source(item['target_id']) if item['target_id']!='q-midpoint-squared-error' else
                                     load_benchmark(item['target_id'])['verification_contract']['specification']),
                 'source_sha256':item['source_sha256']} for item in self.evidence]
