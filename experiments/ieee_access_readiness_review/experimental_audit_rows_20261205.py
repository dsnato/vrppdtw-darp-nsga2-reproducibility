"""Turn audited block rows into analysis rows that carry `references_sha256`.

The reference hash is READ FROM EACH RUN'S OWN PROTOCOL (frozen before the run),
not assigned by the caller. `mixed_controls_grid.process_mixed_grid` already
requires every protocol to list the reference file with the audited hash; this
module records that value on the row so `run_primary_flow` can enforce it.

Does not modify `integrated_budget_route_reference_20261204.py` or
`mixed_controls_grid.py`, whose hashes appear in earlier specifications.
"""
from __future__ import annotations

import hashlib
import json
from pathlib import Path

from experiments.ieee_access_readiness_review.integrated_budget_route_reference_20261204 import inspect_block


def _sha(path):
    return hashlib.sha256(Path(path).read_bytes()).hexdigest()


def protocol_reference_hash(root, protocol, protocol_sha256, references):
    """Reference hash declared inside a protocol whose bytes match its recorded hash.

    Only the protocol bytes are checked here (not the current bytes of every
    listed artifact): the question is what the run declared before executing.
    """
    root = Path(root).resolve(strict=True)
    data = Path(protocol).read_bytes()
    if hashlib.sha256(data).hexdigest() != protocol_sha256:
        raise ValueError('protocol bytes differ from recorded hash')
    key = Path(references).resolve().relative_to(root).as_posix()
    value = json.loads(data)['artifacts'].get(key)
    if value is None:
        raise ValueError('protocol does not declare the reference file')
    return value


def to_analysis_row(row, *, references_sha256):
    """Flatten one inspect_block row; budget verdict becomes `budget_audit`."""
    technical = dict(row['technical'] or {'instance': row['instance'], 'method': row['method'],
                                           'seed': row['seed'], 'status': 'invalid'})
    technical['budget_audit'] = ('verified' if (row.get('budget') or {}).get('status')
                                 == 'budget_record_consistent_only' else 'unverified')
    technical['references_sha256'] = references_sha256
    return technical


def audited_analysis_rows(root, specs, *, instances, seeds, budget, references, references_sha256):
    """Run the existing block audit, then attach each protocol's reference hash."""
    specs = list(specs)
    audit = inspect_block(root, specs, instances=instances, seeds=seeds, budget=budget,
                          references=references, references_sha256=references_sha256)
    by_key = {(Path(s['instance_path']).stem, s['method'], s['seed']): s for s in specs}
    rows = []
    for row in audit['rows']:
        spec = by_key[(row['instance'], row['method'], row['seed'])]
        declared = protocol_reference_hash(root, spec['protocol'], spec['protocol_sha256'], references)
        rows.append(to_analysis_row(row, references_sha256=declared))
    return {'audit': audit, 'rows': rows}
