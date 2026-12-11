"""Launcher for item 18 (9/12/2026), adapted from lancar_item16_20261208.py.

  --phase pilot     calibration runs (seeds 47001, 47002; both methods) on the instances given with --instances,
                    into piloto_item18_20261209/<instance>/<method>/<seed>. Exploratory: used only to fix the HV boxes
                    (fixar_caixas_item18_20261209) and to measure cost. No protocol needed.
  --phase campaign  the frozen grid of PROTOCOLO_CONGELADO_ITEM18_20261209.json (SHA-256 required) into
                    campanha_item18_20261209/<instance>/<method>/<seed>; every protocol artifact is re-hashed before
                    every launch.
Common rules: one worker per listed logical CPU, each child pinned to its CPU; larger instances first; complete
directories (result.json) skipped; a directory without result.json stops everything before launching (inspect it,
nothing is overwritten); a failed child stops new launches. Logs in <root>/_logs/.

  python -m experiments.ieee_access_readiness_review.lancar_item18_20261209 --phase pilot --instances a2-20 ... [--dry-run]
  python -m experiments.ieee_access_readiness_review.lancar_item18_20261209 --phase campaign --protocol-sha256 <sha> [--dry-run]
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
PROTOCOL = HERE / 'PROTOCOLO_CONGELADO_ITEM18_20261209.json'
MODULE = 'experiments.ieee_access_readiness_review.executar_item18_20261209'
METHODS = ['factorial_2d_constraint', 'heuristic_sampling']
PILOT_SEEDS = [47001, 47002]
CPUS = [0, 2, 4, 6, 8, 10]
OFFICIAL = 'benchmarks/cordeau_darp/official/'
VARIANTS = 'benchmarks/cordeau_darp/janelas_apertadas_20261209/'


def _sha(p):
    return hashlib.sha256(Path(p).read_bytes()).hexdigest()


def instance_path(name):
    return ROOT / (VARIANTS + name if '-tw' in name else OFFICIAL + name)


def size(name):
    return int(name.split('-')[1])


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
    p.add_argument('--phase', choices=['pilot', 'campaign'], required=True)
    p.add_argument('--instances', nargs='+')
    p.add_argument('--protocol-sha256')
    p.add_argument('--cpus', type=int, nargs='+', help='pilot only: logical CPUs (default 0 2 4 6 8 10)')
    p.add_argument('--dry-run', action='store_true')
    a = p.parse_args(argv)
    if a.phase == 'campaign':
        if not a.protocol_sha256:
            p.error('--protocol-sha256 required')
        g = check(a.protocol_sha256)['grid']
        names, seeds, cpus, root = g['f1_instances'] + g['f2_variants'], g['seeds'], g['pinned_logical_cpus'], \
            HERE / 'campanha_item18_20261209'
        verify = lambda: check(a.protocol_sha256)  # noqa: E731
    else:
        if not a.instances:
            p.error('--instances required for the pilot')
        names, seeds, cpus, root = a.instances, PILOT_SEEDS, a.cpus or CPUS, HERE / 'piloto_item18_20261209'
        verify = lambda: None  # noqa: E731
    order = sorted(names, key=lambda n: -size(n))
    plan = [(i, m, s) for s in seeds for i in order for m in METHODS]
    missing = [n for n in names if not instance_path(n).is_file()]
    if missing:
        raise SystemExit(f'instance files not found: {missing}')
    todo, done, blocked = [], 0, []
    for job in plan:
        d = root / job[0] / job[1] / str(job[2])
        if (d / 'result.json').exists():
            done += 1
        elif d.exists():
            blocked.append(str(d))
        else:
            todo.append(job)
    print(json.dumps({'phase': a.phase, 'planned': len(plan), 'complete': done, 'to_run': len(todo),
                      'incomplete_dirs': blocked, 'pinned_cpus': cpus}), flush=True)
    if blocked:
        raise SystemExit('incomplete directories need inspection; nothing launched')
    if a.dry_run:
        return
    logs = root / '_logs'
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
                    verify()
                except SystemExit as exc:
                    state['stop'] = str(exc)
                    return
                d = root / inst / method / str(seed)
                if d.exists():
                    state['stop'] = f'directory appeared before launch: {d}'
                    return
                d.parent.mkdir(parents=True, exist_ok=True)
                fh = (logs / f'{inst}_{method}_{seed}.txt').open('x', encoding='utf-8')
            cmd = [sys.executable, '-m', MODULE, '--method', method, '--instance', str(instance_path(inst)),
                   '--seed', str(seed), '--output-dir', str(d), '--pin-cpu', str(cpu)]
            with fh:
                rc = subprocess.run(cmd, cwd=ROOT, stdout=fh, stderr=subprocess.STDOUT).returncode
            ok = rc == 0 and (d / 'result.json').exists()
            with lock:
                print(inst, method, seed, f'cpu{cpu}', 'ok' if ok else f'FAILED rc={rc}',
                      f'{(time.time() - t0) / 3600:.2f}h', flush=True)
                if not ok and not state['stop']:
                    state['stop'] = f'child failed: {(inst, method, seed)}'

    threads = [threading.Thread(target=worker, args=(c,)) for c in cpus]
    for t in threads:
        t.start()
    for t in threads:
        t.join()
    print('stopped: ' + state['stop'] if state['stop'] else ('grid complete' if jobs.empty() else 'stopped'), flush=True)


if __name__ == '__main__':
    main()
