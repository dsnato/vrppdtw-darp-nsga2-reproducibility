"""Experimental SERIAL orchestrator for a generated protocol set (supervised blocks).

Behaviour, fail-closed:
- Follows `indice.json` strictly in position order, starting at `start` and
  running at most `max_runs` (supervised blocks; never "run everything" by default).
- Before each run: master hash unchanged, protocol hash unchanged, no STOP file,
  output directory and attempt record do not exist (an existing one means a
  previous attempt -> human inspection, never automatic resume or repetition).
- Each launch goes through `recorded_attempt` (v2) around the existing
  controllers (`run_master_job` / `run_random_master_job`), unchanged.
- After each run: output manifest + independent audit (`audited_analysis_rows`).
- STOPS at the first run that is not `process_completed_audit_pending` or that
  fails audit; writes `halt.json`. Repetition is never automatic; it needs
  `authorize_repetition` + `launch_repetition` after human inspection.
- Append-only ledger (`ledger.jsonl`, fsync per line) and a session record with
  this file's own hash.

Not a campaign authorization. TOCTOU, processes outside the Job Object and
machine-load effects remain as documented elsewhere.
"""
from __future__ import annotations

import hashlib
import json
import os
from datetime import datetime, timezone
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
REF = ROOT / 'experiments/ieee_access_readiness_review/referencias_propostas_2x2_20261202.json'
STOP_FILE = 'STOP'


def _sha(path):
    return hashlib.sha256(Path(path).read_bytes()).hexdigest()


def _now():
    return datetime.now(timezone.utc).isoformat()


def _write_new(path, payload):
    with Path(path).open('x', encoding='utf-8') as f:
        json.dump(payload, f, ensure_ascii=False, indent=2, sort_keys=True, default=str)
        f.flush()
        os.fsync(f.fileno())


def _append(ledger, payload):
    with Path(ledger).open('a', encoding='utf-8') as f:
        f.write(json.dumps(payload, ensure_ascii=False, sort_keys=True, default=str) + '\n')
        f.flush()
        os.fsync(f.fileno())


def run_paths(row, budget_note=None):
    """Result/sidecar/log paths the runners write for one indexed run."""
    out = Path(row['output_dir'])
    if row['method'] == 'random':
        return {'result_path': out / 'result.json', 'sidecar_path': out / 'neutral_evaluated.json',
                'started_path': out / 'started.json'}
    folder = out / row['instance'] / row['method']
    seed = row['seed']
    return {'result_path': folder / f'seed_{seed}_results.json',
            'sidecar_path': folder / f'seed_{seed}_neutral_evaluated.json',
            'execution_log_path': folder / f'seed_{seed}_execution_log.json'}


def default_launch(row, *, protocol, master, master_sha, log_dir, timeout, budget, population, max_attempts):
    from experiments.ieee_access_readiness_review.experimental_master_job_controller import run_master_job
    from experiments.ieee_access_readiness_review.experimental_random_master_job_20261204 import run_random_master_job
    inst = ROOT / 'benchmarks/cordeau_darp/official' / row['instance']
    common = dict(master_path=master, expected_master_sha256=master_sha, protocol=protocol,
                  protocol_sha256=row['protocol_sha256'], reference_file=REF, instance_path=inst,
                  seed=row['seed'], budget=budget, output_dir=row['output_dir'], log_dir=log_dir,
                  timeout_seconds=timeout)
    if row['method'] == 'random':
        return run_random_master_job, dict(root=ROOT, population=population, max_attempts=max_attempts, **common)
    return run_master_job, dict(root=ROOT, method=row['method'], **common)


def default_audit(row, *, protocol, master, session, budget):
    from experiments.ieee_access_readiness_review.artifact_integrity_manifest import create_manifest
    from experiments.ieee_access_readiness_review.experimental_audit_rows_20261205 import audited_analysis_rows
    paths = run_paths(row)
    plan = json.loads(Path(protocol).read_text(encoding='utf-8'))
    inst = ROOT / 'benchmarks/cordeau_darp/official' / row['instance']
    files = [inst, protocol, master, *paths.values(), *(ROOT / a for a in plan['artifacts'])]
    if row['method'] == 'random':
        started = json.loads(paths['started_path'].read_text(encoding='utf-8'))
        files += [ROOT / x for x in started['input_sha256']]
    manifest = Path(session) / f"{row['position']:03d}_output_manifest.json"
    create_manifest(ROOT, list(dict.fromkeys(Path(f).resolve() for f in files)), manifest,
                    packages=['numpy'] if row['method'] != 'random' else ())
    spec = dict(instance_path=str(inst), method=row['method'], seed=row['seed'], protocol=str(protocol),
                protocol_sha256=row['protocol_sha256'], manifest=str(manifest), manifest_sha256=_sha(manifest),
                **{k: str(v) for k, v in paths.items()})
    if row['method'] != 'random':
        spec['execution_log_sha256'] = _sha(paths['execution_log_path'])
    result = audited_analysis_rows(ROOT, [spec], instances=[row['instance']], seeds=[row['seed']],
                                   budget=budget, references=REF, references_sha256=_sha(REF))
    analysis_row = result['rows'][0]
    ok = analysis_row.get('status') == 'complete' and analysis_row.get('budget_audit') == 'verified'
    return ok, {'analysis_row': analysis_row, 'block_row': result['audit']['rows'][0]}


def orchestrate(protocol_dir, *, expected_master_sha256, session_dir, start, max_runs, timeout_seconds,
                budget, population, max_attempts, launch=default_launch, audit=default_audit):
    from experiments.ieee_access_readiness_review.experimental_attempt_record_v2_20261205 import recorded_attempt
    protocol_dir, session = Path(protocol_dir), Path(session_dir)
    master = protocol_dir / 'master.json'
    if _sha(master) != expected_master_sha256:
        raise ValueError('master manifest hash differs from the expected value')
    index = json.loads((protocol_dir / 'indice.json').read_text(encoding='utf-8'))
    if index['master_sha256'] != expected_master_sha256:
        raise ValueError('index refers to another master')
    if type(max_runs) is not int or max_runs <= 0 or type(start) is not int or start < 1:
        raise ValueError('explicit positive start and max_runs are required')
    rows = [r for r in sorted(index['runs'], key=lambda r: r['position']) if r['position'] >= start][:max_runs]
    if not rows or rows[0]['position'] != start:
        raise ValueError('start position not in index')
    session.mkdir(parents=True, exist_ok=False)
    ledger = session / 'ledger.jsonl'
    _write_new(session / 'session.json', {
        'started_utc': _now(), 'protocol_dir': str(protocol_dir), 'master_sha256': expected_master_sha256,
        'orchestrator_sha256': _sha(__file__), 'start': start, 'max_runs': max_runs,
        'timeout_seconds': timeout_seconds, 'note': 'Supervised block; stops at first failure.'})
    done = []
    for row in rows:
        pos = row['position']
        protocol = protocol_dir / row['protocol']
        record_dir = session / f'{pos:03d}_attempt1'
        pre = None
        if (session / STOP_FILE).exists() or (protocol_dir / STOP_FILE).exists():
            pre = 'operator_stop_file'
        elif _sha(master) != expected_master_sha256:
            pre = 'master_changed'
        elif _sha(protocol) != row['protocol_sha256']:
            pre = 'protocol_changed'
        elif Path(row['output_dir']).exists():
            pre = 'output_exists_previous_attempt_requires_inspection'
        if pre:
            halt = {'position': pos, 'reason': pre, 'utc': _now(), 'completed_positions': done}
            _append(ledger, {'event': 'halt_before_launch', **halt})
            _write_new(session / 'halt.json', halt)
            return {'status': 'halted', **halt}
        controller, kwargs = launch(row, protocol=protocol, master=master, master_sha=expected_master_sha256,
                                    log_dir=session / f'{pos:03d}_logs', timeout=timeout_seconds,
                                    budget=budget, population=population, max_attempts=max_attempts)
        _append(ledger, {'event': 'launch', 'position': pos, 'identity': [row['instance'], row['method'], row['seed']],
                         'utc': _now()})
        outcome = recorded_attempt(controller, attempt_record_dir=record_dir,
                                   identity={'instance': row['instance'], 'method': row['method'],
                                             'seed': row['seed'], 'attempt': 1,
                                             'protocol_sha256': row['protocol_sha256']}, **kwargs)
        _append(ledger, {'event': 'outcome', 'position': pos, 'provisional': outcome['provisional_outcome'],
                         'utc': _now()})
        if outcome['provisional_outcome'] != 'process_completed_audit_pending':
            halt = {'position': pos, 'reason': 'attempt_not_completed', 'provisional': outcome['provisional_outcome'],
                    'utc': _now(), 'completed_positions': done,
                    'next': 'Human inspection; repetition only via authorize_repetition/launch_repetition.'}
            _write_new(session / 'halt.json', halt)
            return {'status': 'halted', **halt}
        try:
            ok, evidence = audit(row, protocol=protocol, master=master, session=session, budget=budget)
        except Exception as exc:  # noqa: BLE001 - an audit crash is a halt, never a pass
            ok, evidence = False, {'audit_exception': f'{type(exc).__name__}: {exc}'}
        _write_new(session / f'{pos:03d}_audit.json', evidence)
        _append(ledger, {'event': 'audit', 'position': pos, 'passed': ok, 'utc': _now()})
        if not ok:
            halt = {'position': pos, 'reason': 'audit_failed', 'utc': _now(), 'completed_positions': done}
            _write_new(session / 'halt.json', halt)
            return {'status': 'halted', **halt}
        done.append(pos)
    summary = {'status': 'block_completed', 'completed_positions': done, 'utc': _now()}
    _write_new(session / 'block_summary.json', summary)
    return summary
