"""Guarded launcher for one supervised block of the v4 campaign.

Default is a DRY RUN: it checks everything and launches nothing. A block runs
only with `--executar`, which must be typed by the author (no agent starts the
campaign on its own). Fixed here, not left to the caller: protocol folder,
master hash, timeout 1,800 s, budget 1,000, population 20, 100,000 attempts.

Checks before launching:
- interpreter is the expected Python 3.12.14 (the controllers launch `sys.executable`);
- master hash and index; every index row has timeout 1,800 s;
- no STOP file; the new session folder does not exist;
- previous sessions in `campanha_sessoes/`: a session with `halt.json` blocks
  unless the halted position has an author inspection (`inspecao_<pos>.json`,
  written by `registrar_inspecao` below) classifying it as a final
  NON-REPEATABLE outcome consistent with the evidence (per-contrast rule of
  5/12/2026), or as `secondary_only_outside` (primary valid, only the secondary
  reference exceeded: a usable run under the approved rule; the hash-bound
  orchestrator halts on it because the audit status is `reference_blocked`); technical failures stay blocked until the single repetition is
  handled; `--inicio` is exactly the next position after the resolved ones, so
  no position is skipped or run twice;
- the block's output folders do not exist.
It writes `<session>_lancamento.json` (exclusive) beside the session folder with
interpreter, arguments and hashes, then calls the unchanged orchestrator.

Usage (from the repository root):
  python -m experiments.ieee_access_readiness_review.lancar_bloco_campanha_v4_20261205 --inicio 1 --n 10 --sessao bloco_001
  (add --executar only after the author's final review)
"""
import argparse
import hashlib
import json
import sys
from datetime import datetime, timezone
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
REVIEW = ROOT / 'experiments/ieee_access_readiness_review'
PROTOCOLS = REVIEW / 'protocolos_nucleo_900_v4_20261205'
SESSIONS = REVIEW / 'campanha_sessoes'
MASTER_SHA = '8a579bd847fea02ea073264238d9db4a5173ec84f5376693bcecdb67192415fb'
TIMEOUT, BUDGET, POP, ATTEMPTS = 1800, 1000, 20, 100000
PYTHON_VERSION = '3.12.14'


def _sha(path):
    return hashlib.sha256(Path(path).read_bytes()).hexdigest()


FINAL_NON_REPEATABLE = ('timeout', 'no_feasible', 'budget_incomplete', 'primary_out_of_bounds')
SECONDARY_ONLY = 'secondary_only_outside'  # approved rule: a USABLE run (primary valid), not missing
CLASSIFICATIONS = (*FINAL_NON_REPEATABLE, SECONDARY_ONLY)
AUDIT_STATUS_FOR = {'no_feasible': 'no_feasible', 'primary_out_of_bounds': 'out_of_bounds',
                    'budget_incomplete': 'incomplete'}


def _evidence(session, pos):
    files = [session / 'halt.json', session / f'{pos:03d}_attempt1' / 'outcome.json', session / f'{pos:03d}_audit.json']
    return {f.relative_to(session).as_posix(): _sha(f) for f in files if f.exists()}


def inspection_problem(session, pos, classification):
    """Why `classification` is NOT consistent with the halted evidence (None if consistent)."""
    if classification not in CLASSIFICATIONS:
        return f'classification {classification!r} is not an accepted final classification'
    halt = json.loads((session / 'halt.json').read_text(encoding='utf-8'))
    if halt.get('position') != pos:
        return 'halt position differs'
    if classification == 'timeout':
        outcome = session / f'{pos:03d}_attempt1' / 'outcome.json'
        if not outcome.exists() or json.loads(outcome.read_text(encoding='utf-8')).get('provisional_outcome') != 'timeout':
            return 'recorded provisional outcome is not timeout'
        return None
    audit = session / f'{pos:03d}_audit.json'
    if halt.get('reason') != 'audit_failed' or not audit.exists():
        return 'halt was not an audit result'
    row = json.loads(audit.read_text(encoding='utf-8')).get('analysis_row') or {}
    if classification == SECONDARY_ONLY:
        arms = (row.get('dual_reference') or {}).get('arms') or {}
        prim, sec = arms.get('primary') or {}, arms.get('sensitivity') or {}
        if not (row.get('status') == 'reference_blocked' and row.get('budget_audit') == 'verified'
                and prim.get('status') == 'computed' and prim.get('outside_points') == 0
                and sec.get('status') == 'blocked_outside' and (sec.get('outside_points') or 0) > 0):
            return 'evidence is not a verified run with only the secondary reference exceeded'
        return None
    if row.get('status') != AUDIT_STATUS_FOR[classification]:
        return f"audit status {row.get('status')!r} does not match {classification}"
    return None


def registrar_inspecao(session, pos, *, classification, inspected_by, note):
    """Record the AUTHOR's inspection of a halted position (exclusive write)."""
    session = Path(session)
    if not str(inspected_by).strip() or not str(note).strip():
        raise ValueError('inspected_by and note are required')
    problem = inspection_problem(session, pos, classification)
    if problem:
        raise ValueError(problem)
    record = {'position': pos, 'classification': classification, 'inspected_by': inspected_by, 'note': note,
              'utc': datetime.now(timezone.utc).isoformat(), 'evidence_sha256': _evidence(session, pos),
              'rule': 'per-contrast rule of 5/12/2026; no repetition for non-repeatable outcomes'}
    with (session / f'inspecao_{pos:03d}.json').open('x', encoding='utf-8') as f:
        json.dump(record, f, indent=2, ensure_ascii=False)
    return record


def _repetition_resolved(pos, *, repetitions_dir, protocols):
    """None if the single repetition of `pos` is recorded and resolved, else the problem."""
    from experiments.ieee_access_readiness_review.experimental_campaign_repetition_20261205 import resolve_repetition
    rep = Path(repetitions_dir) / f'{pos:03d}'
    if not rep.exists():
        return 'no repetition record'
    row = next((r for r in json.loads((protocols / 'indice.json').read_text(encoding='utf-8'))['runs']
                if r['position'] == pos), None)
    if row is None:
        return 'position not in index'
    _, problem = resolve_repetition(ROOT, rep, index_row=row, protocols_dir=protocols)
    return problem


def completed_positions(sessions_dir, *, repetitions_dir=None, protocols=PROTOCOLS):
    """Resolved positions and unresolved problems.

    Resolved: audit passed; halted with a valid final author inspection; or halted /
    interrupted (launched, no outcome) after a technical failure whose single
    repetition is recorded and resolved in `repetitions_dir`.
    """
    repetitions_dir = repetitions_dir if repetitions_dir is not None else Path(sessions_dir).parent / 'campanha_repeticoes'
    done, halted = [], []
    if not sessions_dir.exists():
        return done, halted
    for session in sorted(p for p in sessions_dir.iterdir() if p.is_dir()):
        ledger = session / 'ledger.jsonl'
        launched, passed, outcomes = [], set(), set()
        if ledger.exists():
            for line in ledger.read_text(encoding='utf-8').splitlines():
                event = json.loads(line)
                if event.get('event') == 'launch':
                    launched.append(event['position'])
                if event.get('event') == 'outcome':
                    outcomes.add(event['position'])
                if event.get('event') == 'audit' and event.get('passed') is True:
                    passed.add(event['position'])
                    done.append(event['position'])
        halt_pos = None
        if (session / 'halt.json').exists():
            halt_pos = json.loads((session / 'halt.json').read_text(encoding='utf-8')).get('position')
            insp = session / f'inspecao_{halt_pos:03d}.json' if type(halt_pos) is int else None
            if insp is not None and insp.exists():
                rec = json.loads(insp.read_text(encoding='utf-8'))
                problem = inspection_problem(session, halt_pos, rec.get('classification'))
                if problem is None and rec.get('evidence_sha256') != _evidence(session, halt_pos):
                    problem = 'evidence changed after inspection'
                if problem is None and not str(rec.get('inspected_by', '')).strip():
                    problem = 'inspection without inspector'
            elif type(halt_pos) is int:
                problem = _repetition_resolved(halt_pos, repetitions_dir=repetitions_dir, protocols=protocols)
                problem = None if problem is None else f'without inspection or resolved repetition ({problem})'
            else:
                problem = 'halt without position'
            if problem:
                halted.append(f'{session.name}: position {halt_pos}: {problem}')
            else:
                done.append(halt_pos)
        for pos in launched:
            if pos in passed or pos == halt_pos or pos in outcomes:
                continue
            problem = _repetition_resolved(pos, repetitions_dir=repetitions_dir, protocols=protocols)
            if problem:
                halted.append(f'{session.name}: position {pos} launched without outcome (interrupted): {problem}')
            else:
                done.append(pos)
    return done, halted


def check(start, n, session_name, *, sessions_dir=SESSIONS, protocols=PROTOCOLS, master_sha=MASTER_SHA,
          python_version=PYTHON_VERSION):
    problems = []
    if sys.version.split()[0] != python_version:
        problems.append(f'interpreter {sys.version.split()[0]} != expected {python_version}')
    if _sha(protocols / 'master.json') != master_sha:
        problems.append('master hash differs')
    index = json.loads((protocols / 'indice.json').read_text(encoding='utf-8'))
    if index.get('master_sha256') != master_sha:
        problems.append('index refers to another master')
    runs = sorted(index['runs'], key=lambda r: r['position'])
    if any(r.get('timeout_seconds') != TIMEOUT for r in runs):
        problems.append('index timeout differs from 1800')
    if type(start) is not int or type(n) is not int or start < 1 or n < 1:
        problems.append('start and n must be positive integers')
    if not session_name or Path(session_name).name != session_name:
        problems.append('session name must be a plain folder name')
    session = sessions_dir / session_name
    if session.exists() or (sessions_dir / f'{session_name}_lancamento.json').exists():
        problems.append('session folder or launch record already exists')
    if (protocols / 'STOP').exists():
        problems.append('STOP file present in the protocol folder')
    done, halted = completed_positions(sessions_dir, protocols=protocols)
    if halted:
        problems.append(f'earlier session(s) halted without a valid final inspection: {halted}')
    if len(done) != len(set(done)):
        problems.append('a position was completed more than once')
    expected_start = (max(done) + 1) if done else 1
    if sorted(done) != list(range(1, expected_start)):
        problems.append('completed positions are not a contiguous prefix')
    if start != expected_start:
        problems.append(f'start must be {expected_start} (next position), got {start}')
    block = [r for r in runs if r['position'] >= start][:n] if type(start) is int and type(n) is int else []
    existing = [r['position'] for r in block if Path(r['output_dir']).exists()]
    if existing:
        problems.append(f'output folders already exist for positions {existing}')
    return {'ok': not problems, 'problems': problems, 'session': str(session), 'expected_start': expected_start,
            'block': [(r['position'], r['instance'], r['seed'], r['method']) for r in block]}


def inspection_main(argv):
    """`... --inspecao --sessao S --posicao P --classificacao C --inspetor NOME --nota TEXTO` (author only)."""
    parser = argparse.ArgumentParser(description='Record the author inspection of a halted position')
    parser.add_argument('--inspecao', action='store_true', required=True)
    parser.add_argument('--sessao', required=True)
    parser.add_argument('--posicao', type=int, required=True)
    parser.add_argument('--classificacao', choices=CLASSIFICATIONS, required=True)
    parser.add_argument('--inspetor', required=True)
    parser.add_argument('--nota', required=True)
    args = parser.parse_args(argv)
    record = registrar_inspecao(SESSIONS / args.sessao, args.posicao, classification=args.classificacao,
                                inspected_by=args.inspetor, note=args.nota)
    print(json.dumps(record, indent=1, ensure_ascii=False))
    return 0


def main(argv=None):
    argv = sys.argv[1:] if argv is None else argv
    if '--inspecao' in argv:
        return inspection_main(argv)
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument('--inicio', type=int, required=True)
    parser.add_argument('--n', type=int, required=True)
    parser.add_argument('--sessao', required=True)
    parser.add_argument('--executar', action='store_true', help='launch for real (author only)')
    args = parser.parse_args(argv)
    report = check(args.inicio, args.n, args.sessao)
    print(json.dumps(report, indent=1, ensure_ascii=False))
    if not report['ok']:
        print('BLOQUEADO: nada foi lançado.')
        return 2
    if not args.executar:
        print('SIMULAÇÃO: verificações aprovadas; nada foi lançado (use --executar para rodar).')
        return 0
    from experiments.ieee_access_readiness_review.experimental_orchestrator_20261205 import orchestrate
    SESSIONS.mkdir(exist_ok=True)
    record = {'utc': datetime.now(timezone.utc).isoformat(), 'argv': sys.argv, 'executable': sys.executable,
              'python': sys.version, 'master_sha256': MASTER_SHA, 'launcher_sha256': _sha(__file__),
              'start': args.inicio, 'n': args.n, 'timeout_seconds': TIMEOUT, 'budget': BUDGET,
              'population': POP, 'max_attempts': ATTEMPTS, 'block': report['block']}
    with (SESSIONS / f'{args.sessao}_lancamento.json').open('x', encoding='utf-8') as f:
        json.dump(record, f, indent=2, ensure_ascii=False)
    result = orchestrate(PROTOCOLS, expected_master_sha256=MASTER_SHA, session_dir=SESSIONS / args.sessao,
                         start=args.inicio, max_runs=args.n, timeout_seconds=TIMEOUT, budget=BUDGET,
                         population=POP, max_attempts=ATTEMPTS)
    print(json.dumps(result, indent=1, default=str))
    return 0 if result.get('status') == 'block_completed' else 1


if __name__ == '__main__':
    sys.exit(main())
