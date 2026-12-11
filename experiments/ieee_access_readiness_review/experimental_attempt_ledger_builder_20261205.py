"""Build the attempt ledger for `run_contrast_rule_flow` from campaign session folders.

Read-only. Converts what the orchestrator and the author's inspections left on
disk into {(instance, method, seed): [attempt, ...]}:

- position whose audit passed (ledger event `audit` passed=True)
  -> attempt 1, outcome `complete`, row = audited analysis row;
- halted position with a valid author inspection (launcher rules, evidence
  hashes unchanged):
    `secondary_only_outside` -> outcome `complete` (usable run, approved rule);
    `timeout` / `no_feasible` / `budget_incomplete` / `primary_out_of_bounds`
    -> that outcome, no row (per-contrast rule);
- halted position without a valid inspection -> `inspection_missing_or_invalid`;
- launched position with no audit and no halt (e.g. host died)
  -> `interrupted_without_record`.
The last two make the analysis BLOCK (fail closed) unless the position has a
recorded and resolved single repetition (`experimental_campaign_repetition_20261205`)
in `<repetitions_dir>/<pos:03d>/`: then the cell gets the two attempts
(technical failure + attempt 2) and `select_attempt` applies the approved rule.

Consistency checks (each failure is reported in `problems` and the cell is
marked `builder_rejected`, which also blocks): session bound to the expected
master; row identity and protocol hash equal to the index; a position appearing
in more than one session; positions outside the index.
Cells never launched are simply absent, so a partial campaign cannot be analysed.
"""
from __future__ import annotations

import hashlib
import json
from pathlib import Path

from experiments.ieee_access_readiness_review.lancar_bloco_campanha_v4_20261205 import (
    FINAL_NON_REPEATABLE, SECONDARY_ONLY, _evidence, inspection_problem,
)


def _sha(path):
    return hashlib.sha256(Path(path).read_bytes()).hexdigest()


def _read(path):
    return json.loads(Path(path).read_text(encoding='utf-8'))


def _audit_row(session, pos):
    return (_read(session / f'{pos:03d}_audit.json').get('analysis_row')) or {}


def _session_events(session):
    ledger = session / 'ledger.jsonl'
    if not ledger.exists():
        return []
    return [json.loads(line) for line in ledger.read_text(encoding='utf-8').splitlines() if line.strip()]


def _halted_attempt(session, pos):
    insp = session / f'inspecao_{pos:03d}.json'
    if not insp.exists():
        return {'outcome': 'inspection_missing_or_invalid', 'detail': 'no inspection file'}
    rec = _read(insp)
    cls = rec.get('classification')
    problem = inspection_problem(session, pos, cls)
    if problem is None and rec.get('evidence_sha256') != _evidence(session, pos):
        problem = 'evidence changed after inspection'
    if problem is None and (rec.get('position') != pos or not str(rec.get('inspected_by', '')).strip()):
        problem = 'inspection position or inspector invalid'
    if problem:
        return {'outcome': 'inspection_missing_or_invalid', 'detail': problem}
    if cls == SECONDARY_ONLY:
        return {'outcome': 'complete', 'row': _audit_row(session, pos), 'inspection': insp.name}
    assert cls in FINAL_NON_REPEATABLE
    return {'outcome': cls, 'row': None, 'inspection': insp.name}


def build_attempt_ledger(sessions_dir, protocols_dir, *, expected_master_sha256, repetitions_dir=None):
    sessions_dir, protocols_dir = Path(sessions_dir), Path(protocols_dir)
    if _sha(protocols_dir / 'master.json') != expected_master_sha256:
        raise ValueError('master hash differs from the expected value')
    index = _read(protocols_dir / 'indice.json')
    if index.get('master_sha256') != expected_master_sha256:
        raise ValueError('index refers to another master')
    by_pos = {r['position']: r for r in index['runs']}
    repetitions_dir = Path(repetitions_dir) if repetitions_dir is not None else sessions_dir.parent / 'campanha_repeticoes'

    def repeated(pos):
        from experiments.ieee_access_readiness_review.experimental_campaign_repetition_20261205 import (
            ROOT, resolve_repetition,
        )
        rep = repetitions_dir / f'{pos:03d}'
        if not rep.exists():
            return None, 'no repetition record'
        return resolve_repetition(ROOT, rep, index_row=by_pos[pos], protocols_dir=protocols_dir)
    ledger, problems, seen = {}, [], {}

    def put(pos, attempt, session):
        row = by_pos[pos]
        cell = (row['instance'], row['method'], row['seed'])
        if pos in seen:
            problems.append({'position': pos, 'problem': f'position in two sessions: {seen[pos]} and {session.name}'})
            ledger[cell] = [{'attempt': 1, 'outcome': 'builder_rejected', 'row': None}]
            return
        seen[pos] = session.name
        if 'attempts' in attempt:  # resolved single repetition (identity/protocol checked by the resolver)
            ledger[cell] = attempt['attempts']
            return
        r = attempt.get('row')
        if r is not None:
            if (r.get('instance'), r.get('method'), r.get('seed')) != cell:
                problems.append({'position': pos, 'problem': 'audited row identity differs from index'})
                attempt = {'outcome': 'builder_rejected', 'row': None}
            elif r.get('protocol_sha256') != row['protocol_sha256']:
                problems.append({'position': pos, 'problem': 'audited row protocol hash differs from index'})
                attempt = {'outcome': 'builder_rejected', 'row': None}
        ledger[cell] = [{'attempt': 1, 'session': session.name, 'position': pos, **attempt}]

    sessions = sorted(p for p in sessions_dir.iterdir() if p.is_dir() and (p / 'session.json').exists()) \
        if sessions_dir.exists() else []
    for session in sessions:
        meta = _read(session / 'session.json')
        if meta.get('master_sha256') != expected_master_sha256:
            problems.append({'session': session.name, 'problem': 'session bound to another master; ignored'})
            continue
        events = _session_events(session)
        launched = [e['position'] for e in events if e.get('event') == 'launch']
        passed = {e['position'] for e in events if e.get('event') == 'audit' and e.get('passed') is True}
        halt_pos = _read(session / 'halt.json').get('position') if (session / 'halt.json').exists() else None
        for pos in dict.fromkeys(launched + ([halt_pos] if halt_pos is not None else [])):
            if pos not in by_pos:
                problems.append({'session': session.name, 'position': pos, 'problem': 'position not in index'})
                continue
            if pos in passed:
                put(pos, {'outcome': 'complete', 'row': _audit_row(session, pos)}, session)
            else:
                attempt = _halted_attempt(session, pos) if pos == halt_pos else                     {'outcome': 'interrupted_without_record', 'row': None}
                no_inspection = not (session / f'inspecao_{pos:03d}.json').exists()
                if attempt['outcome'] in ('inspection_missing_or_invalid', 'interrupted_without_record') and no_inspection:
                    attempts, problem = repeated(pos)
                    if attempts is not None:
                        attempt = {'attempts': attempts}
                    elif problem != 'no repetition record':
                        problems.append({'position': pos, 'problem': f'repetition: {problem}'})
                        attempt = {'outcome': 'builder_rejected', 'row': None}
                put(pos, attempt, session)
    planned = len(by_pos)
    return {'ledger': ledger, 'problems': problems, 'cells_recorded': len(ledger), 'cells_planned': planned,
            'complete_cells': sum(1 for a in ledger.values() if a[0]['outcome'] == 'complete'),
            'outcomes': _count(a[0]['outcome'] for a in ledger.values()),
            'note': 'Read-only; cells never launched are absent, so a partial campaign blocks the analysis.'}


def _count(values):
    out = {}
    for v in values:
        out[v] = out.get(v, 0) + 1
    return out


def reference_binding_from_protocols(root, protocols_dir, reference_relpath):
    """The reference file hash declared by EVERY protocol (must be one value)."""
    index = _read(Path(protocols_dir) / 'indice.json')
    hashes = {_read(Path(protocols_dir) / r['protocol'])['artifacts'][reference_relpath] for r in index['runs']}
    if len(hashes) != 1:
        raise ValueError('protocols declare different reference hashes')
    return {'path': str(Path(root) / reference_relpath), 'sha256': hashes.pop()}
