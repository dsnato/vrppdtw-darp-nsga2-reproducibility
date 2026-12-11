"""Launcher for the item-10 campaign (180 heuristic_sampling runs). Requires the frozen protocol and its SHA-256.

Before every run it re-checks the SHA-256 of every file listed in PROTOCOLO_CONGELADO_ITEM10_20261207.json and
refuses on any difference. One run per new directory campanha_item10_20261207/<instance>/<seed>/; a complete
directory (result.json) is skipped; a directory with started.json but no result.json stops the launcher for
inspection (no overwrite, no automatic retry).

  python -m experiments.ieee_access_readiness_review.lancar_item10_20261207 --protocol-sha256 <sha>
"""
from __future__ import annotations

import argparse
import hashlib
import json
import time
from pathlib import Path

from experiments.ieee_access_readiness_review.amostragem_heuristica_item10_20261207 import execute

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[1]
PROTOCOL = HERE / 'PROTOCOLO_CONGELADO_ITEM10_20261207.json'
RUNS = HERE / 'campanha_item10_20261207'


def _sha(p):
    return hashlib.sha256(Path(p).read_bytes()).hexdigest()


def check(protocol_sha):
    if _sha(PROTOCOL) != protocol_sha:
        raise SystemExit('protocol SHA-256 differs; refused')
    proto = json.loads(PROTOCOL.read_text(encoding='utf-8'))
    bad = [rel for rel, h in proto['artifacts_sha256'].items() if _sha(ROOT / rel) != h]
    if bad:
        raise SystemExit(f'artifact hash differs; refused: {bad}')
    return proto


def main(argv=None):
    p = argparse.ArgumentParser()
    p.add_argument('--protocol-sha256', required=True)
    a = p.parse_args(argv)
    proto = check(a.protocol_sha256)
    g = proto['grid']
    for seed in g['seeds']:
        for inst in g['instances']:
            d = RUNS / inst / str(seed)
            if (d / 'result.json').exists():
                continue
            if d.exists():
                raise SystemExit(f'incomplete directory needs inspection: {d}')
            check(a.protocol_sha256)
            t = time.perf_counter()
            r = execute(ROOT / g['instance_dir'] / inst, d, seed=seed, population=g['population_for_solver'],
                        evaluations=g['max_evaluations'], max_attempts=g['max_attempts'])
            print(inst, seed, r['metrics']['status'], r['metrics']['evaluations'], round(time.perf_counter() - t, 1),
                  flush=True)
    print('grid complete')


if __name__ == '__main__':
    main()
