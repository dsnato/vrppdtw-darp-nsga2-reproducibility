"""Launcher for the item-15 campaign: 3 exact-front enumerations + 90 runs of the 2D NSGA-II with routes. Requires the
frozen protocol PROTOCOLO_CONGELADO_ITEM15_20261209.json and its SHA-256. Adapted from lancar_item16_20261208.py.

One worker per logical CPU listed in the protocol; each worker runs one child at a time pinned to its CPU. The three
enumerations are queued first (they are the longest), then the runs seed by seed. Before EVERY launch the SHA-256 of
every protocol artifact is re-checked. Complete directories (result.json) are skipped; a directory without result.json
stops everything before launching (inspect it; nothing is overwritten or retried). A failed child stops new launches.
Logs: campanha_item15_20261209/_logs/.

  python -m experiments.ieee_access_readiness_review.lancar_item15_20261209 --protocol-sha256 <sha> [--dry-run]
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
PROTOCOL = HERE / 'PROTOCOLO_CONGELADO_ITEM15_20261209.json'
RUNS = HERE / 'campanha_item15_20261209'
PKG = 'experiments.ieee_access_readiness_review.'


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


def plan(g):
    jobs = [('frente', inst, None) for inst in g['instances']]
    jobs += [('nsga2', inst, seed) for seed in g['seeds'] for inst in g['instances']]
    return jobs


def job_dir(job):
    kind, inst, seed = job
    return RUNS / 'frente' / inst if kind == 'frente' else RUNS / 'nsga2' / inst / str(seed)


def command(job, g, cpu):
    kind, inst, seed = job
    path = str(ROOT / g['instance_paths'][inst])
    if kind == 'frente':
        return [sys.executable, '-m', PKG + 'enumerar_frente_item15_20261209', '--instance', path,
                '--pool', str(ROOT / g['pools'][inst]), '--output-dir', str(job_dir(job)), '--pin-cpu', str(cpu)]
    return [sys.executable, '-m', PKG + 'nsga2_rotas_item15_20261209', '--instance', path, '--seed', str(seed),
            '--output-dir', str(job_dir(job)), '--pin-cpu', str(cpu)]


def main(argv=None):
    p = argparse.ArgumentParser()
    p.add_argument('--protocol-sha256', required=True)
    p.add_argument('--dry-run', action='store_true')
    a = p.parse_args(argv)
    proto = check(a.protocol_sha256)
    g = proto['grid']
    todo, done, blocked = [], 0, []
    for job in plan(g):
        d = job_dir(job)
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
                    job = jobs.get_nowait()
                except queue.Empty:
                    return
                try:
                    check(a.protocol_sha256)
                except SystemExit as exc:
                    state['stop'] = str(exc)
                    return
                d = job_dir(job)
                if d.exists():
                    state['stop'] = f'directory appeared before launch: {d}'
                    return
                d.parent.mkdir(parents=True, exist_ok=True)
                name = '_'.join(str(x) for x in job if x is not None)
                fh = (logs / f'{name}.txt').open('x', encoding='utf-8')
            with fh:
                rc = subprocess.run(command(job, g, cpu), cwd=ROOT, stdout=fh, stderr=subprocess.STDOUT).returncode
            ok = rc == 0 and (d / 'result.json').exists()
            with lock:
                print(*[x for x in job if x is not None], f'cpu{cpu}', 'ok' if ok else f'FAILED rc={rc}',
                      f'{(time.time() - t0) / 3600:.2f}h', flush=True)
                if not ok and not state['stop']:
                    state['stop'] = f'child failed: {job}'

    threads = [threading.Thread(target=worker, args=(c,)) for c in g['pinned_logical_cpus']]
    for t in threads:
        t.start()
    for t in threads:
        t.join()
    print('stopped: ' + state['stop'] if state['stop'] else ('grid complete' if jobs.empty() else 'stopped'), flush=True)


if __name__ == '__main__':
    main()
