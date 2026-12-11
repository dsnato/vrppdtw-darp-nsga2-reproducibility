"""Launcher for the item-9 campaign (360 budget-curve runs, B_max 10000). Requires the frozen protocol and its SHA-256.

Runs up to `parallel` (from the protocol) child processes of curvas_orcamento_item9_20261207, each in a new
directory campanha_item9_20261207/<instance>/<method>/<seed>/. Before EVERY launch it re-checks the SHA-256 of every
file listed in PROTOCOLO_CONGELADO_ITEM9_20261207.json and refuses on any difference. A complete directory
(result.json) is skipped. A directory without result.json that this launcher did not start (an interrupted run)
stops new launches for inspection: no overwrite, no automatic retry. A child that fails also stops new launches;
running children are allowed to finish. Child output goes to campanha_item9_20261207/_logs/.

  python -m experiments.ieee_access_readiness_review.lancar_item9_20261207 --protocol-sha256 <sha> [--dry-run]
"""
from __future__ import annotations

import argparse
import hashlib
import json
import subprocess
import sys
import time
from pathlib import Path

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[1]
PROTOCOL = HERE / 'PROTOCOLO_CONGELADO_ITEM9_20261207.json'
RUNS = HERE / 'campanha_item9_20261207'
MODULE = 'experiments.ieee_access_readiness_review.curvas_orcamento_item9_20261207'
SIZE_ORDER = ['b4-32', 'a4-32', 'b3-24', 'a3-24', 'b2-16', 'a2-16']  # longest first, for load balance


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


def plan(grid):
    order = [i for i in SIZE_ORDER if i in grid['instances']]
    return [(inst, method, seed) for seed in grid['seeds'] for inst in order for method in grid['methods']]


def main(argv=None):
    p = argparse.ArgumentParser()
    p.add_argument('--protocol-sha256', required=True)
    p.add_argument('--dry-run', action='store_true')
    a = p.parse_args(argv)
    proto = check(a.protocol_sha256)
    g = proto['grid']
    todo, done, blocked = [], 0, []
    for inst, method, seed in plan(g):
        d = RUNS / inst / method / str(seed)
        if (d / 'result.json').exists():
            done += 1
        elif d.exists():
            blocked.append(str(d))
        else:
            todo.append((inst, method, seed))
    print(json.dumps({'planned': len(plan(g)), 'complete': done, 'to_run': len(todo), 'incomplete_dirs': blocked}),
          flush=True)
    if blocked:
        raise SystemExit('incomplete directories need inspection; nothing launched')
    if a.dry_run:
        return
    logs = RUNS / '_logs'
    logs.mkdir(parents=True, exist_ok=True)
    running, stop, t0 = {}, None, time.time()
    while (todo and stop is None) or running:
        for key, (proc, fh) in list(running.items()):
            if proc.poll() is not None:
                fh.close()
                del running[key]
                inst, method, seed = key
                ok = proc.returncode == 0 and (RUNS / inst / method / str(seed) / 'result.json').exists()
                print(inst, method, seed, 'ok' if ok else f'FAILED rc={proc.returncode}',
                      f'{(time.time() - t0) / 3600:.2f}h', flush=True)
                if not ok and stop is None:
                    stop = f'child failed: {key}'
        while todo and stop is None and len(running) < g['parallel']:
            check(a.protocol_sha256)
            inst, method, seed = todo.pop(0)
            d = RUNS / inst / method / str(seed)
            if d.exists():
                stop = f'directory appeared before launch: {d}'
                break
            fh = (logs / f'{inst}_{method}_{seed}.txt').open('x', encoding='utf-8')
            cmd = [sys.executable, '-m', MODULE, '--instance', str(ROOT / g['instance_dir'] / inst), '--method', method,
                   '--seed', str(seed), '--max-evaluations', str(g['max_evaluations']), '--output-dir', str(d)]
            running[(inst, method, seed)] = (subprocess.Popen(cmd, cwd=ROOT, stdout=fh, stderr=subprocess.STDOUT), fh)
        time.sleep(5)
    print('stopped: ' + stop if stop else 'grid complete', flush=True)


if __name__ == '__main__':
    main()
