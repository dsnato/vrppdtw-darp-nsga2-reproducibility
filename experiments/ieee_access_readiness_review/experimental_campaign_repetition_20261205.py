"""Single authorized repetition of ONE campaign position after a technical failure.

Glue between the orchestrator's session files and the existing, unchanged
`launch_repetition` (policy, retry claim, repetition master) and the audit
used by the orchestrator. Nothing here runs unless the AUTHOR calls it after
inspecting the failure; it never decides that a failure is technical.

Layout (all new, exclusive): `<repetitions_dir>/<pos:03d>/`
  attempt1.json            attempt-1 record for the policy (outcome technical_failure,
                           spec, snapshot of every attempt-1 file and claim)
  inspection.json          the author's inspection (cause, inspector, confirmations,
                           evidence hashes)
  protocolo_tentativa2.json  protocol identical to attempt 1 except output_dir
  registro/                record written by `launch_repetition`
  tentativa2_registro/     started/outcome written by the attempt recorder v2
  logs/                    controller logs of attempt 2
  tentativa2_audit.json    audit of attempt 2 (when the process completed)
  repeticao.json           summary
Attempt 2 output: `<attempt-1 output_dir>_tentativa2` (sibling, new).

Accepted attempt-1 situations: the orchestrator halted with
`attempt_not_completed` and a provisional outcome other than `timeout`, or the
position was launched and has no outcome at all (session interrupted).
Timeout and audit results are NOT repeatable (approved policy).
If attempt 2 does not pass its audit, the author records
`inspecao_tentativa2.json` (`registrar_inspecao_tentativa2`); the cell then
becomes declared missing under the per-contrast rule.
"""
from __future__ import annotations

import hashlib
import json
from datetime import datetime, timezone
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
REVIEW = ROOT / 'experiments/ieee_access_readiness_review'
CLAIMS = REVIEW / 'canonical_claims_experimental'
TECHNICAL_PROVISIONAL = ('process_failed_inspection_required', 'containment_unconfirmed_inspection_required',
                         'launch_exception_inspection_required', 'interrupted_inspection_required',
                         'unrecognized_inspection_required')
AUDIT_FINAL = {'no_feasible': 'no_feasible', 'out_of_bounds': 'primary_out_of_bounds', 'incomplete': 'budget_incomplete'}


def _sha(path):
    return hashlib.sha256(Path(path).read_bytes()).hexdigest()


def _read(path):
    return json.loads(Path(path).read_text(encoding='utf-8'))


def _write_new(path, payload):
    with Path(path).open('x', encoding='utf-8') as f:
        json.dump(payload, f, ensure_ascii=False, indent=2, sort_keys=True, default=str)


def _rel(root, p):
    return Path(p).resolve().relative_to(Path(root).resolve()).as_posix()


def _now():
    return datetime.now(timezone.utc).isoformat()


def claims_for(destination, claims_dir=CLAIMS):
    found = []
    for c in sorted(Path(claims_dir).glob('*.claim')):
        try:
            data = _read(c)
        except ValueError:
            continue
        if Path(str(data.get('destination', ''))).resolve() == Path(destination).resolve():
            found.append(c)
    return found


def attempt1_state(session, pos):
    """Classify the attempt-1 evidence of `pos` in `session`; raise if not repeatable."""
    session = Path(session)
    events = [json.loads(x) for x in (session / 'ledger.jsonl').read_text(encoding='utf-8').splitlines() if x.strip()]
    if pos not in [e.get('position') for e in events if e.get('event') == 'launch']:
        raise ValueError('position was not launched in this session')
    if any(e.get('event') == 'audit' and e.get('position') == pos for e in events):
        raise ValueError('position reached the audit; audit results are not repeatable')
    outcome_file = session / f'{pos:03d}_attempt1' / 'outcome.json'
    halt = _read(session / 'halt.json') if (session / 'halt.json').exists() else None
    if halt is not None:
        if halt.get('position') != pos or halt.get('reason') != 'attempt_not_completed':
            raise ValueError('halt is not an incomplete attempt at this position')
        provisional = _read(outcome_file).get('provisional_outcome')
        if provisional not in TECHNICAL_PROVISIONAL:
            raise ValueError(f'provisional outcome {provisional!r} is not repeatable')
        return {'kind': 'halted', 'provisional': provisional}
    if outcome_file.exists():
        raise ValueError('outcome recorded but no halt: inspect manually')
    return {'kind': 'interrupted_without_outcome', 'provisional': None}


def prepare_attempt1(root, *, session, pos, index_row, protocol1, master, claims_dir=CLAIMS):
    root = Path(root).resolve()
    session = Path(session)
    state = attempt1_state(session, pos)
    out1 = Path(index_row['output_dir'])
    claims = claims_for(out1, claims_dir)
    run_claims = [c for c in claims if c.name.startswith('run-')]
    if len(run_claims) != 1:
        raise ValueError('attempt-1 canonical claim not found exactly once; repetition impossible, inspect')
    paths = [p for p in (session / 'halt.json', session / f'{pos:03d}_attempt1', session / f'{pos:03d}_logs',
                         out1, protocol1, master, *claims) if Path(p).exists()]
    from experiments.ieee_access_readiness_review.experimental_repetition_policy_20261205 import snapshot
    attempt1 = {'attempt': 1, 'outcome': 'technical_failure', 'state': state, 'preserved': snapshot(paths),
                'spec': {'instance': index_row['instance'], 'method': index_row['method'],
                         'seed': index_row['seed'], 'protocol_sha256': index_row['protocol_sha256'],
                         'output_dir': _rel(root, out1), 'log_dir': _rel(root, session / f'{pos:03d}_logs')}}
    return attempt1, run_claims[0]


def make_protocol2(root, protocol1, protocol1_sha256, destination, output_dir2):
    from experiments.ieee_access_readiness_review.protocol_freeze import freeze_protocol, verify_protocol
    p1 = verify_protocol(root, protocol1, expected_sha256=protocol1_sha256)
    params = json.loads(json.dumps(p1['parameters']))
    params['output_dir'] = str(output_dir2)
    digest = freeze_protocol(root, destination, instances=p1['instances'], seeds=p1['seeds'], methods=p1['methods'],
                             budget=p1['evaluation_budget'], bounds=p1['bounds'], artifacts=list(p1['artifacts']),
                             purpose=p1['purpose'], parameters=params)
    if verify_protocol(root, destination, expected_sha256=digest)['artifacts'] != p1['artifacts']:
        raise ValueError('artifact hashes changed since attempt 1; repetition would not be the same configuration')
    return digest


def repeat_position(root, *, protocols_dir, expected_master_sha256, session, pos, cause, inspected_by, note,
                    confirm_no_active_processes, confirm_claims_consistent, repetitions_dir,
                    timeout_seconds, budget, population, max_attempts, launch_override=None, claims_dir=CLAIMS):
    """AUTHOR-invoked: authorize (policy), launch attempt 2 (real controller), audit it."""
    from experiments.ieee_access_readiness_review.experimental_attempt_record_v2_20261205 import recorded_attempt
    from experiments.ieee_access_readiness_review.experimental_orchestrator_20261205 import default_audit, default_launch
    from experiments.ieee_access_readiness_review.experimental_repetition_job_20261205 import launch_repetition
    from experiments.ieee_access_readiness_review.experimental_repetition_policy_20261205 import TECHNICAL_CAUSES
    root, protocols_dir, session = Path(root).resolve(), Path(protocols_dir), Path(session)
    if cause not in TECHNICAL_CAUSES:
        raise ValueError(f'cause must be one of {sorted(TECHNICAL_CAUSES)}')
    if not (confirm_no_active_processes is True and confirm_claims_consistent is True):
        raise ValueError('the author must confirm no active processes and consistent claims')
    if not str(inspected_by).strip() or not str(note).strip():
        raise ValueError('inspected_by and note are required')
    master = protocols_dir / 'master.json'
    if _sha(master) != expected_master_sha256 or _read(session / 'session.json').get('master_sha256') != expected_master_sha256:
        raise ValueError('master or session bound to another master')
    row = next(r for r in _read(protocols_dir / 'indice.json')['runs'] if r['position'] == pos)
    protocol1 = protocols_dir / row['protocol']
    attempt1, run_claim = prepare_attempt1(root, session=session, pos=pos, index_row=row, protocol1=protocol1,
                                           master=master, claims_dir=claims_dir)
    rep = Path(repetitions_dir) / f'{pos:03d}'
    rep.mkdir(parents=True, exist_ok=False)
    evidence = {_rel(root, p): _sha(p) for p in (session / 'halt.json', session / f'{pos:03d}_attempt1' / 'started.json',
                                                 session / f'{pos:03d}_attempt1' / 'outcome.json') if p.exists()}
    inspection = {'cause': cause, 'inspected_by': inspected_by, 'note': note, 'evidence': evidence,
                  'process_state': 'no_active_processes_verified', 'reservation_state': 'inspected_consistent',
                  'code_or_protocol_change_required': False, 'utc': _now(), 'session': session.name, 'position': pos}
    _write_new(rep / 'attempt1.json', attempt1)
    _write_new(rep / 'inspection.json', inspection)
    out2 = Path(str(row['output_dir']) + '_tentativa2')
    p2 = rep / 'protocolo_tentativa2.json'
    psha2 = make_protocol2(root, protocol1, row['protocol_sha256'], p2, out2)
    row2 = dict(row, output_dir=str(out2), protocol_sha256=psha2)
    # The normal launch arguments minus master/protocol/log fields, which launch_repetition supplies.
    controller, kwargs = (launch_override or default_launch)(
        row2, protocol=p2, master=master, master_sha=expected_master_sha256, log_dir=rep / 'logs',
        timeout=timeout_seconds, budget=budget, population=population, max_attempts=max_attempts)
    controller_kwargs = {k: v for k, v in kwargs.items()
                         if k not in ('root', 'master_path', 'expected_master_sha256', 'protocol',
                                      'protocol_sha256', 'log_dir', 'timeout_seconds')}
    outcome = recorded_attempt(
        launch_repetition, attempt_record_dir=rep / 'tentativa2_registro',
        identity={'instance': row['instance'], 'method': row['method'], 'seed': row['seed'], 'attempt': 2,
                  'protocol_sha256': psha2},
        root=root, controller=controller, master_path=master, master_sha256=expected_master_sha256,
        protocol1=protocol1, protocol1_sha256=row['protocol_sha256'], protocol2=p2, protocol2_sha256=psha2,
        attempt1=attempt1, inspection=inspection, attempt1_claim=run_claim,
        record_dir=_rel(root, rep / 'registro'), log_dir=rep / 'logs', timeout_seconds=timeout_seconds,
        controller_kwargs=controller_kwargs)
    summary = {'position': pos, 'protocol2_sha256': psha2, 'output_dir2': str(out2),
               'provisional_outcome': outcome['provisional_outcome'], 'utc': _now()}
    if outcome['provisional_outcome'] == 'process_completed_audit_pending':
        try:
            ok, evidence2 = default_audit(row2, protocol=p2, master=master, session=rep, budget=budget)
        except Exception as exc:  # noqa: BLE001 - an audit crash is never a pass
            ok, evidence2 = False, {'audit_exception': f'{type(exc).__name__}: {exc}'}
        _write_new(rep / 'tentativa2_audit.json', {'passed': ok, **evidence2})
        summary['audit_passed'] = ok
    _write_new(rep / 'repeticao.json', summary)
    return summary


def attempt2_problem(rep, classification):
    """Why `classification` is NOT consistent with attempt-2 evidence (None if consistent)."""
    from experiments.ieee_access_readiness_review.experimental_repetition_policy_20261205 import TECHNICAL_CAUSES
    rep = Path(rep)
    summary = _read(rep / 'repeticao.json')
    if summary.get('audit_passed') is True:
        return 'attempt 2 passed its audit; no inspection needed'
    audit = rep / 'tentativa2_audit.json'
    if audit.exists():
        row = _read(audit).get('analysis_row') or {}
        status = row.get('status')
        if classification == 'secondary_only_outside':
            arms = (row.get('dual_reference') or {}).get('arms') or {}
            p, s = arms.get('primary') or {}, arms.get('sensitivity') or {}
            ok = (status == 'reference_blocked' and row.get('budget_audit') == 'verified' and p.get('status') == 'computed'
                  and p.get('outside_points') == 0 and s.get('status') == 'blocked_outside')
            return None if ok else 'evidence is not a verified run with only the secondary reference exceeded'
        return None if AUDIT_FINAL.get(status) == classification else f'audit status {status!r} does not match'
    provisional = summary.get('provisional_outcome')
    if classification == 'timeout':
        return None if provisional == 'timeout' else 'attempt 2 provisional outcome is not timeout'
    if classification in TECHNICAL_CAUSES:
        return None if provisional in TECHNICAL_PROVISIONAL else 'attempt 2 outcome is not a technical failure'
    return f'classification {classification!r} not accepted'


def _evidence2(rep):
    rep = Path(rep)
    files = [rep / 'repeticao.json', rep / 'tentativa2_audit.json', rep / 'tentativa2_registro' / 'outcome.json']
    return {f.name if f.parent == rep else f'{f.parent.name}/{f.name}': _sha(f) for f in files if f.exists()}


def registrar_inspecao_tentativa2(rep, *, classification, inspected_by, note):
    rep = Path(rep)
    if not str(inspected_by).strip() or not str(note).strip():
        raise ValueError('inspected_by and note are required')
    problem = attempt2_problem(rep, classification)
    if problem:
        raise ValueError(problem)
    record = {'classification': classification, 'inspected_by': inspected_by, 'note': note, 'utc': _now(),
              'evidence_sha256': _evidence2(rep)}
    _write_new(rep / 'inspecao_tentativa2.json', record)
    return record


def resolve_repetition(root, rep, *, index_row, protocols_dir):
    """Return (attempts, problem). `attempts` is the 2-attempt list for `select_attempt`."""
    from experiments.ieee_access_readiness_review.experimental_repetition_job_20261205 import (
        check_same_protocol_except_output,
    )
    rep = Path(rep)
    need = ['attempt1.json', 'inspection.json', 'protocolo_tentativa2.json', 'repeticao.json',
            'registro/repetition_link.json', 'registro/repetition_result.json']
    missing = [n for n in need if not (rep / n).exists()]
    if missing:
        return None, f'repetition record incomplete: {missing}'
    a1, summary, link = _read(rep / 'attempt1.json'), _read(rep / 'repeticao.json'), _read(rep / 'registro/repetition_link.json')
    if (a1['spec']['instance'], a1['spec']['method'], a1['spec']['seed']) != (
            index_row['instance'], index_row['method'], index_row['seed']):
        return None, 'repetition record is for another cell'
    if a1['spec']['protocol_sha256'] != index_row['protocol_sha256'] or link.get('authorization_reasons') != []:
        return None, 'repetition not bound to the indexed protocol or not authorized'
    psha2 = summary['protocol2_sha256']
    try:
        check_same_protocol_except_output(root, Path(protocols_dir) / index_row['protocol'], index_row['protocol_sha256'],
                                          rep / 'protocolo_tentativa2.json', psha2)
    except (ValueError, KeyError, OSError) as exc:
        return None, f'protocol 2 check failed: {exc}'
    spec2 = dict(a1['spec'], output_dir=_rel(root, summary['output_dir2']), log_dir=_rel(root, rep / 'logs'), attempt=2)
    attempt2 = {'attempt': 2, 'spec': spec2, 'authorization': {'authorized': True}, 'row': None}
    if summary.get('audit_passed') is True:
        row = _read(rep / 'tentativa2_audit.json').get('analysis_row') or {}
        if row.get('protocol_sha256') != psha2:
            return None, 'attempt-2 audited row names another protocol'
        attempt2.update(outcome='complete', row=row)
    else:
        insp = rep / 'inspecao_tentativa2.json'
        if not insp.exists():
            return None, 'attempt 2 not completed/passed and not inspected'
        rec = _read(insp)
        problem = attempt2_problem(rep, rec.get('classification'))
        if problem is None and rec.get('evidence_sha256') != _evidence2(rep):
            problem = 'attempt-2 evidence changed after inspection'
        if problem:
            return None, problem
        if rec['classification'] == 'secondary_only_outside':
            row = _read(rep / 'tentativa2_audit.json').get('analysis_row') or {}
            attempt2.update(outcome='complete', row=row)
        else:
            attempt2.update(outcome=rec['classification'])
    attempt1 = {k: a1[k] for k in ('attempt', 'outcome', 'spec', 'preserved')}
    attempt1['row'] = None
    return [attempt1, attempt2], None


def main(argv=None):
    """Author-only CLI for the v4 campaign (fixed folders and parameters from the launcher).

    Repeat:  --repetir --sessao S --posicao P --causa C --inspetor NOME --nota TEXTO
             --confirmo-sem-processos-ativos --confirmo-travas-consistentes
    Inspect attempt 2 (only if it did not pass its audit):
             --inspecionar-tentativa2 --posicao P --classificacao K --inspetor NOME --nota TEXTO
    """
    import argparse
    import sys
    from experiments.ieee_access_readiness_review import lancar_bloco_campanha_v4_20261205 as L
    parser = argparse.ArgumentParser(description='Single repetition of one v4 campaign position (author only)')
    mode = parser.add_mutually_exclusive_group(required=True)
    mode.add_argument('--repetir', action='store_true')
    mode.add_argument('--inspecionar-tentativa2', action='store_true')
    parser.add_argument('--sessao')
    parser.add_argument('--posicao', type=int, required=True)
    parser.add_argument('--causa')
    parser.add_argument('--classificacao')
    parser.add_argument('--inspetor', required=True)
    parser.add_argument('--nota', required=True)
    parser.add_argument('--confirmo-sem-processos-ativos', action='store_true')
    parser.add_argument('--confirmo-travas-consistentes', action='store_true')
    args = parser.parse_args(argv)
    reps = L.SESSIONS.parent / 'campanha_repeticoes'
    if args.repetir:
        if sys.version.split()[0] != L.PYTHON_VERSION:
            raise SystemExit(f'interpreter must be Python {L.PYTHON_VERSION}')
        out = repeat_position(ROOT, protocols_dir=L.PROTOCOLS, expected_master_sha256=L.MASTER_SHA,
                              session=L.SESSIONS / args.sessao, pos=args.posicao, cause=args.causa,
                              inspected_by=args.inspetor, note=args.nota,
                              confirm_no_active_processes=args.confirmo_sem_processos_ativos,
                              confirm_claims_consistent=args.confirmo_travas_consistentes,
                              repetitions_dir=reps, timeout_seconds=L.TIMEOUT, budget=L.BUDGET,
                              population=L.POP, max_attempts=L.ATTEMPTS)
    else:
        out = registrar_inspecao_tentativa2(reps / f'{args.posicao:03d}', classification=args.classificacao,
                                            inspected_by=args.inspetor, note=args.nota)
    print(json.dumps(out, indent=1, ensure_ascii=False, default=str))
    return 0


if __name__ == '__main__':
    raise SystemExit(main())
