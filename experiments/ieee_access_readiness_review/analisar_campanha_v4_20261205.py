"""Final analysis of the v4 campaign (pre-declared before data; read-only on inputs).

Default: PROGRESS ONLY. Counts resolved cells from the session folders and reports
what still blocks; computes nothing statistical. With `--analisar` it refuses unless
all 900 cells are recorded and the builder reports no problem; then it runs the full
pre-declared chain once:

  sessions -> `build_attempt_ledger` -> `run_secondary` (which runs `run_contrast_rule_flow`)

with the reference binding read from the protocols (one hash for all 900), the
planned seeds 30001-30030, the five methods and budget 1,000. The result is written
once to `resultado_campanha_v4/analise_<UTC>.json` (exclusive), with the input
hashes. A second run writes a new file; nothing is overwritten.
"""
import argparse
import hashlib
import json
from datetime import datetime, timezone

from experiments.ieee_access_readiness_review import lancar_bloco_campanha_v4_20261205 as L
from experiments.ieee_access_readiness_review.campaign_draft_schedule import METHODS
from experiments.ieee_access_readiness_review.experimental_attempt_ledger_builder_20261205 import (
    build_attempt_ledger, reference_binding_from_protocols,
)

SEEDS = list(range(30001, 30031))
REF_REL = 'experiments/ieee_access_readiness_review/referencias_propostas_2x2_20261202.json'
OUT = L.REVIEW / 'resultado_campanha_v4'


def _sha(p):
    return hashlib.sha256(p.read_bytes()).hexdigest()


def progress():
    built = build_attempt_ledger(L.SESSIONS, L.PROTOCOLS, expected_master_sha256=L.MASTER_SHA,
                                 repetitions_dir=L.SESSIONS.parent / 'campanha_repeticoes')
    done, unresolved = L.completed_positions(L.SESSIONS, protocols=L.PROTOCOLS)
    return built, {'cells_recorded': built['cells_recorded'], 'cells_planned': built['cells_planned'],
                   'first_attempt_outcomes': built['outcomes'], 'builder_problems': built['problems'],
                   'positions_resolved': len(done), 'next_start': (max(done) + 1) if done else 1,
                   'unresolved': unresolved,
                   'sessions_possibly_still_running': sorted(
                       p.name for p in L.SESSIONS.iterdir() if p.is_dir() and (p / 'session.json').exists()
                       and not (p / 'block_summary.json').exists() and not (p / 'halt.json').exists()),
                   'note': 'A position of a session that is still running looks interrupted; read only after the block ends.'}


def analyse():
    from experiments.ieee_access_readiness_review.experimental_secondary_analyses_20261205 import run_secondary
    built, prog = progress()
    if prog['cells_recorded'] != prog['cells_planned'] or prog['builder_problems'] or prog['unresolved']:
        return {'status': 'refused_campaign_not_complete_or_problems', **prog}
    if sorted(built['ledger']) != sorted({(r['instance'], r['method'], r['seed'])
                                          for r in json.loads((L.PROTOCOLS / 'indice.json').read_text(encoding='utf-8'))['runs']}):
        return {'status': 'refused_grid_mismatch', **prog}
    binding = reference_binding_from_protocols(L.ROOT, L.PROTOCOLS, REF_REL)
    result = run_secondary(built['ledger'], seeds=SEEDS, methods=list(METHODS), budget=L.BUDGET,
                           reference_binding=binding)
    return {'status': 'analysed', 'utc': datetime.now(timezone.utc).isoformat(), 'progress': prog,
            'inputs': {'master_sha256': L.MASTER_SHA, 'reference_binding': binding,
                       'session_ledgers_sha256': {p.parent.name: _sha(p) for p in sorted(L.SESSIONS.glob('*/ledger.jsonl'))}},
            'result': result,
            'note': 'Pre-declared analysis; one run. Local hashes are not independent preregistration.'}


def main(argv=None):
    parser = argparse.ArgumentParser(description='v4 campaign: progress (default) or final analysis')
    parser.add_argument('--analisar', action='store_true')
    args = parser.parse_args(argv)
    if not args.analisar:
        print(json.dumps(progress()[1], indent=1, ensure_ascii=False, default=str))
        return 0
    out = analyse()
    if out['status'] == 'analysed':
        OUT.mkdir(exist_ok=True)
        stamp = out['utc'].replace(':', '').replace('-', '')[:15]
        with (OUT / f'analise_{stamp}.json').open('x', encoding='utf-8') as f:
            json.dump(out, f, indent=2, ensure_ascii=False, default=str)
    print(json.dumps({k: v for k, v in out.items() if k != 'result'}, indent=1, ensure_ascii=False, default=str))
    return 0 if out['status'] == 'analysed' else 2


if __name__ == '__main__':
    raise SystemExit(main())
