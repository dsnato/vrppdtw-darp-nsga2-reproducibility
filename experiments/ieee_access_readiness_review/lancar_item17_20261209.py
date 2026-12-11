"""Launcher for item 17 (DRAFT, 9/12/2026), same rules as lancar_item18_20261209.py.

  --phase pilot     one run per instance and cooling arm (alns = scaled, alns_paper = paper) with seed 43001 (outside
                    the 30), into piloto_item17_20261209/<inst>/<arm>/43001; exploratory, only to measure time.
  --phase campaign  grid of the frozen protocol (--protocol file and --protocol-sha256 required) into
                    campanha_item17_20261209/<inst>/<arm>/<seed> (arm alns = primary cooling; alns_<mode> = sensitivity); every artifact re-hashed before every launch.
One worker per listed logical CPU, child pinned; larger instances first; complete dirs skipped; a dir without
result.json stops everything before launching; a failed child stops new launches. Logs in <root>/_logs/.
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
MODULE = 'experiments.ieee_access_readiness_review.alns_item17_20261209'
INSTANCES = ['a2-16', 'a3-24', 'a4-32', 'b2-16', 'b3-24', 'b4-32']
PILOT_SEEDS = [43001]
CPUS = [0, 2, 4, 6, 8, 10]


def _sha(p):
    return hashlib.sha256(Path(p).read_bytes()).hexdigest()


def check(protocol, sha):
    if _sha(protocol) != sha:
        raise SystemExit('protocol SHA-256 differs; refused')
    proto = json.loads(Path(protocol).read_text(encoding='utf-8'))
    bad = [rel for rel, h in proto['artifacts_sha256'].items() if _sha(ROOT / rel) != h]
    if bad:
        raise SystemExit(f'artifact hash differs; refused: {bad}')
    return proto


def main(argv=None):
    p = argparse.ArgumentParser()
    p.add_argument('--phase', choices=['pilot', 'campaign'], required=True)
    p.add_argument('--protocol')
    p.add_argument('--protocol-sha256')
    p.add_argument('--cpus', type=int, nargs='+')
    p.add_argument('--dry-run', action='store_true')
    a = p.parse_args(argv)
    if a.phase == 'campaign':
        if not (a.protocol and a.protocol_sha256):
            p.error('--protocol and --protocol-sha256 required')
        proto_path = HERE / a.protocol
        g = check(proto_path, a.protocol_sha256)['grid']
        names, seeds, cpus, root = g['instances'], g['seeds'], g['pinned_logical_cpus'], HERE / 'campanha_item17_20261209'
        evals = g['max_evaluations']
        arms = [('alns', g['cooling_mode'])] + [(f'alns_{c}', c) for c in g.get('sensitivity_cooling_modes', [])]
        verify = lambda: check(proto_path, a.protocol_sha256)  # noqa: E731
    else:
        names, seeds, cpus, root = INSTANCES, PILOT_SEEDS, a.cpus or CPUS, HERE / 'piloto_item17_20261209'
        evals = 1000
        arms = [('alns', 'scaled'), ('alns_paper', 'paper')]
        verify = lambda: None  # noqa: E731
    order = sorted(names, key=lambda n: -int(n.split('-')[1]))
    plan = [(i, s, arm, c) for s in seeds for i in order for arm, c in arms]
    todo, done, blocked = [], 0, []
    for inst, seed, arm, c in plan:
        d = root / inst / arm / str(seed)
        if (d / 'result.json').exists():
            done += 1
        elif d.exists():
            blocked.append(str(d))
        else:
            todo.append((inst, seed, arm, c))
    print(json.dumps({'phase': a.phase, 'planned': len(plan), 'complete': done, 'to_run': len(todo),
                      'incomplete_dirs': blocked, 'pinned_cpus': cpus, 'arms': arms}), flush=True)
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
                    inst, seed, arm, cooling = jobs.get_nowait()
                except queue.Empty:
                    return
                try:
                    verify()
                except SystemExit as exc:
                    state['stop'] = str(exc)
                    return
                d = root / inst / arm / str(seed)
                if d.exists():
                    state['stop'] = f'directory appeared before launch: {d}'
                    return
                d.parent.mkdir(parents=True, exist_ok=True)
                fh = (logs / f'{inst}_{arm}_{seed}.txt').open('x', encoding='utf-8')
            cmd = [sys.executable, '-m', MODULE, '--instance', str(ROOT / 'benchmarks/cordeau_darp/official' / inst),
                   '--seed', str(seed), '--max-evaluations', str(evals), '--output-dir', str(d),
                   '--pin-cpu', str(cpu), '--cooling-mode', cooling]
            with fh:
                rc = subprocess.run(cmd, cwd=ROOT, stdout=fh, stderr=subprocess.STDOUT).returncode
            ok = rc == 0 and (d / 'result.json').exists()
            with lock:
                print(inst, arm, seed, f'cpu{cpu}', 'ok' if ok else f'FAILED rc={rc}', f'{(time.time() - t0) / 3600:.2f}h',
                      flush=True)
                if not ok and not state['stop']:
                    state['stop'] = f'child failed: {(inst, arm, seed)}'

    threads = [threading.Thread(target=worker, args=(c,)) for c in cpus]
    for t in threads:
        t.start()
    for t in threads:
        t.join()
    print('stopped: ' + state['stop'] if state['stop'] else ('grid complete' if jobs.empty() else 'stopped'), flush=True)


if __name__ == '__main__':
    main()
