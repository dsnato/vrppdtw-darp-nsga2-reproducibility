"""Persist the PRIMARY result of the v4 campaign analysis (recording-gap fix, 6/12/2026).

`analisar_campanha_v4_20261205 --analisar` ran once (resultado_campanha_v4/analise_20261206T210103.json).
It called `run_secondary`, which runs the pre-declared primary flow (`run_contrast_rule_flow`)
internally but returns only `primary_status`; the 12 primary contrasts were computed but
not written. This script writes them, with NO change of method:

- it re-reads the same session ledgers and refuses if any hash differs from the one
  recorded in the analysis file (same inputs);
- it calls the same deterministic function (`run_contrast_rule_flow`; exact Wilcoxon,
  Holm m=12; no random numbers) with the same seeds, methods, budget and reference binding;
- it refuses if the recomputed status differs from the recorded `primary_status`;
- it writes `resultado_campanha_v4/primaria_<UTC>.json` (exclusive creation).

Nothing statistical is chosen here; this only records what the declared analysis computed.
"""
import hashlib
import json
from datetime import datetime, timezone

from experiments.ieee_access_readiness_review import analisar_campanha_v4_20261205 as A
from experiments.ieee_access_readiness_review import lancar_bloco_campanha_v4_20261205 as L
from experiments.ieee_access_readiness_review.campaign_draft_schedule import METHODS
from experiments.ieee_access_readiness_review.experimental_attempt_ledger_builder_20261205 import (
    build_attempt_ledger, reference_binding_from_protocols,
)
from experiments.ieee_access_readiness_review.experimental_contrast_rule_flow_20261205 import run_contrast_rule_flow

ANALYSIS = A.OUT / 'analise_20261206T210103.json'


def _sha(p):
    return hashlib.sha256(p.read_bytes()).hexdigest()


def main():
    recorded = json.loads(ANALYSIS.read_text(encoding='utf-8'))
    now = {p.parent.name: _sha(p) for p in sorted(L.SESSIONS.glob('*/ledger.jsonl'))}
    if now != recorded['inputs']['session_ledgers_sha256']:
        print('REFUSED: session ledgers differ from the analysed ones')
        return 2
    binding = reference_binding_from_protocols(L.ROOT, L.PROTOCOLS, A.REF_REL)
    if binding != recorded['inputs']['reference_binding']:
        print('REFUSED: reference binding differs')
        return 2
    built = build_attempt_ledger(L.SESSIONS, L.PROTOCOLS, expected_master_sha256=L.MASTER_SHA,
                                 repetitions_dir=L.SESSIONS.parent / 'campanha_repeticoes')
    primary = run_contrast_rule_flow(built['ledger'], seeds=A.SEEDS, methods=list(METHODS), budget=L.BUDGET,
                                     reference_binding=binding)
    if primary['status'] != recorded['result']['primary_status']:
        print('REFUSED: recomputed primary status differs from the recorded one')
        return 2
    out = {'utc': datetime.now(timezone.utc).isoformat(), 'analysis_file': ANALYSIS.name,
           'analysis_file_sha256': _sha(ANALYSIS), 'inputs': recorded['inputs'], 'primary': primary,
           'note': 'Recording-gap fix: same inputs (hash-checked), same deterministic pre-declared function.'}
    stamp = out['utc'].replace(':', '').replace('-', '')[:15]
    with (A.OUT / f'primaria_{stamp}.json').open('x', encoding='utf-8') as f:
        json.dump(out, f, indent=2, ensure_ascii=False, default=str)
    print(f'written primaria_{stamp}.json; status={primary["status"]}')
    return 0


if __name__ == '__main__':
    raise SystemExit(main())
