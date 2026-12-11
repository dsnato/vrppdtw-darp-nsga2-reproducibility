"""Launcher for the item-16 campaign (540 runs, 1000 evaluations each). Requires the frozen protocol and its SHA-256.
Adapted from lancar_item11_20261208.py (8/12/2026).

One worker thread per performance-core logical CPU listed in the protocol (0, 2, 4, 6, 8, 10); each worker runs one
child process at a time, pinned to its CPU (--pin-cpu), so at most 6 runs are simultaneous and no two share a
physical core. Jobs are ordered seed by seed, instance by instance, with the three methods of the same
(instance, seed) consecutive. Pinning only makes the descriptive wall times comparable; the budget is evaluations.

Before EVERY launch it re-checks the SHA-256 of every file listed in PROTOCOLO_CONGELADO_ITEM16_20261208.json and
refuses on any difference. Complete directories (result.json) are skipped. A directory without result.json that this
launcher did not start (interrupted run) stops everything before launching: inspect it, nothing is overwritten or
retried automatically. A failed child stops new launches; running children finish. Logs go to
campanha_item16_20261208/_logs/.

  python -m experiments.ieee_access_readiness_review.lancar_item16_20261208 --protocol-sha256 <sha> [--dry-run]
"""
from __future__ import annotations

import argparse
import hashlib
import json
import queue
import subprocess
import sys
import threading
import time
from pathlib import Path

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[1]
PROTOCOL = HERE / 'PROTOCOLO_CONGELADO_ITEM16_20261208.json'
RUNS = HERE / 'campanha_item16_20261208'
MODULE = 'experiments.ieee_access_readiness_review.formulacoes_item16_20261208'
SIZE_ORDER = ['b4-32', 'a4-32', 'b3-24', 'a3-24', 'b2-16', 'a2-16']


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
    for job in plan(g):
        d = RUNS / job[0] / job[1] / str(job[2])
        if (d / 'result.json').exists():
            done += 1
        elif d.exists():
            blocked.append(str(d))
        else:
            todo.append(job)
    print(json.dumps({'planned': len(plan(g)), 'complete': done, 'to_run': len(todo), 'incomplete_dirs': blocked,
                      'pinned_cpus': g['pinned_logical_cpus']}), flush=True)
    if blocked:
        raise SystemExit('incomplete directories need inspection; nothing launched')
    if a.dry_run:
        return
    logs = RUNS / '_logs'
    logs.mkdir(parents=True, exist_ok=True)
    jobs = queue.Queue()
    for job in todo:
        jobs.put(job)
    state = {'stop': None}
    lock = threading.Lock()
    t0 = time.time()

    def worker(cpu):
        while True:
            with lock:
                if state['stop']:
                    return
                try:
                    inst, method, seed = jobs.get_nowait()
                except queue.Empty:
                    return
                try:
                    check(a.protocol_sha256)
                except SystemExit as exc:
                    state['stop'] = str(exc)
                    return
                d = RUNS / inst / method / str(seed)
                if d.exists():
                    state['stop'] = f'directory appeared before launch: {d}'
                    return
                fh = (logs / f'{inst}_{method}_{seed}.txt').open('x', encoding='utf-8')
            cmd = [sys.executable, '-m', MODULE, '--instance', str(ROOT / g['instance_dir'] / inst), '--method', method,
                   '--seed', str(seed), '--max-evaluations', str(g['max_evaluations']), '--pin-cpu', str(cpu), '--output-dir', str(d)]
            with fh:
                rc = subprocess.run(cmd, cwd=ROOT, stdout=fh, stderr=subprocess.STDOUT).returncode
            ok = rc == 0 and (d / 'result.json').exists()
            with lock:
                print(inst, method, seed, f'cpu{cpu}', 'ok' if ok else f'FAILED rc={rc}', f'{(time.time() - t0) / 3600:.2f}h',
                      flush=True)
                if not ok and not state['stop']:
                    state['stop'] = f'child failed: {(inst, method, seed)}'

    threads = [threading.Thread(target=worker, args=(c,)) for c in g['pinned_logical_cpus']]
    for t in threads:
        t.start()
    for t in threads:
        t.join()
    print('stopped: ' + state['stop'] if state['stop'] else ('grid complete' if jobs.empty() else 'stopped'), flush=True)


if __name__ == '__main__':
    main()
