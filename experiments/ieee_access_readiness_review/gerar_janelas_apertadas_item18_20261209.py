"""Item 18: synthetic tight-window variants of Cordeau instances (9/12/2026). New dated module; originals untouched.

In Cordeau's DARP instances every request has one end with a 15-min window and the other end open ([0, 1440]).
Rule (applied per request i, pickup i, delivery i+n, s = pickup service time, T = direct travel time p->d of the
instance's own time matrix):
  outbound (delivery open):  delivery window = [floor(e_p + s + T), ceil(l_p + s + T) + S]
  inbound  (pickup open):    pickup window   = [max(0, floor(e_d - s - T) - S), max(0, ceil(l_d - s - T))]
i.e. the open end receives the tight end's window shifted by service + direct travel, widened by S minutes on the
outer side only. S = 0 is the strict level, S = 15 the moderate level. Everything else (coordinates, service, demand,
depot, header) is copied verbatim. Requests whose both ends are already narrower than the horizon are left unchanged
and counted. A variant is NOT claimed feasible by construction: feasibility is checked separately.

  python -m experiments.ieee_access_readiness_review.gerar_janelas_apertadas_item18_20261209 --slack 0 15 \
      --instances a2-16 a3-24 a4-32 b2-16 b3-24 b4-32
"""
from __future__ import annotations

import argparse
import hashlib
import json
import math
from pathlib import Path

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[1]
SRC = ROOT / 'benchmarks/cordeau_darp/official'
DST = ROOT / 'benchmarks/cordeau_darp/janelas_apertadas_20261209'
OPEN_WIDTH = 1440 - 1e-9


def parse(text):
    lines = text.splitlines()
    header = lines[0].split()
    nodes = [ln.split() for ln in lines[1:] if ln.strip()]
    return lines, header, nodes


def variant(name, slack):
    text = (SRC / name).read_text(encoding='utf-8')
    lines, header, nodes = parse(text)
    n = int(header[1])
    if len(nodes) != 2 * n + 2:
        raise ValueError(f'{name}: expected {2 * n + 2} node lines, got {len(nodes)}')
    by_id = {int(f[0]): f for f in nodes}
    xy = {i: (float(f[1]), float(f[2])) for i, f in by_id.items()}
    new = {i: list(f) for i, f in by_id.items()}
    stats = {'outbound': 0, 'inbound': 0, 'unchanged': 0, 'clipped_at_zero': 0}
    for i in range(1, n + 1):
        p, d = by_id[i], by_id[i + n]
        s = float(p[3])
        t = math.dist(xy[i], xy[i + n])  # Cordeau: travel time = Euclidean distance (as in cordeau_reader)
        ep, lp, ed, ld = float(p[5]), float(p[6]), float(d[5]), float(d[6])
        if ld - ed >= OPEN_WIDTH and lp - ep < OPEN_WIDTH:
            new[i + n][5], new[i + n][6] = str(math.floor(ep + s + t)), str(math.ceil(lp + s + t) + slack)
            stats['outbound'] += 1
        elif lp - ep >= OPEN_WIDTH and ld - ed < OPEN_WIDTH:
            lo, hi = math.floor(ed - s - t) - slack, math.ceil(ld - s - t)
            if lo < 0 or hi < 0:
                stats['clipped_at_zero'] += 1
            new[i][5], new[i][6] = str(max(0, lo)), str(max(0, hi))
            stats['inbound'] += 1
        else:
            stats['unchanged'] += 1
    out = [lines[0]]
    for f in nodes:
        g = new[int(f[0])]
        out.append(f'{int(g[0]):3d} {float(g[1]):7.3f} {float(g[2]):7.3f} {int(float(g[3])):3d} {int(float(g[4])):3d} '
                   f'{int(float(g[5])):4d} {int(float(g[6])):4d}')
    return '\n'.join(out) + '\n', stats


def main(argv=None):
    ap = argparse.ArgumentParser()
    ap.add_argument('--slack', type=int, nargs='+', required=True)
    ap.add_argument('--instances', nargs='+', required=True)
    a = ap.parse_args(argv)
    DST.mkdir(parents=True, exist_ok=True)
    manifest = {}
    for name in a.instances:
        for slack in a.slack:
            text, stats = variant(name, slack)
            target = DST / f'{name}-tw{slack}'
            with target.open('x', encoding='utf-8', newline='\n') as f:
                f.write(text)
            manifest[target.name] = {'source': f'benchmarks/cordeau_darp/official/{name}',
                                     'source_sha256': hashlib.sha256((SRC / name).read_bytes()).hexdigest(),
                                     'slack_minutes': slack, 'stats': stats,
                                     'sha256': hashlib.sha256(target.read_bytes()).hexdigest()}
            print(target.name, stats)
    with (DST / 'manifesto_geracao.json').open('x', encoding='utf-8') as f:
        json.dump({'rule': __doc__.split('Rule')[1].split('  python')[0].strip(), 'generator_sha256':
                   hashlib.sha256(Path(__file__).read_bytes()).hexdigest(), 'variants': manifest}, f, indent=1,
                  ensure_ascii=False)


if __name__ == '__main__':
    main()
