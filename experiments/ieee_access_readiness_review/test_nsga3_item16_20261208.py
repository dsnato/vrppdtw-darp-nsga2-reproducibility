"""Software tests for item 16 (no scientific value). Run from the repo root with the campaign Python:
    python -m experiments.ieee_access_readiness_review.test_nsga3_item16_20261208
"""
from __future__ import annotations

import random
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT))
from experiments.ieee_access_readiness_review.nsga3_item16_20261208 import (  # noqa: E402
    associate, das_dennis, niching, normalize)


def test_das_dennis():
    d = das_dennis(3, 4)
    assert len(d) == 15 and len(set(d)) == 15
    assert all(abs(sum(p) - 1) < 1e-12 and min(p) >= 0 for p in d)
    assert len(das_dennis(3, 5)) == 21 and len(das_dennis(2, 19)) == 20


def test_normalize_scales_axes():
    base = [[1, 0, 0], [0, 1, 0], [0, 0, 1], [0.5, 0.5, 0.5]]
    scaled = [[a * 10 + 3, b * 100 - 7, c * 1000 + 1] for a, b, c in base]
    n = normalize(scaled)
    for got, want in zip(n, base):
        assert all(abs(g - w) < 1e-9 for g, w in zip(got, want)), (got, want)


def test_normalize_degenerate_falls_back():
    pts = [[1, 1, 1], [1, 1, 1], [2, 2, 2]]
    n = normalize(pts)
    assert n[2] == [1.0, 1.0, 1.0] and n[0] == [0.0, 0.0, 0.0]


def test_association():
    dirs = das_dennis(3, 4)
    (k, d), = associate([[0.0, 0.0, 2.0]], dirs)
    assert dirs[k] == (0.0, 0.0, 1.0) and d < 1e-12


def test_niching_spreads_over_empty_niches():
    dirs = das_dennis(3, 4)
    front = [[1, 0, 0], [0.99, 0.01, 0], [0, 1, 0], [0.01, 0.99, 0], [0, 0, 1], [0, 0.01, 0.99]]
    picks = niching([], front, 3, dirs, rng=random.Random(1))
    corners = {tuple(map(round, front[i])) for i in picks}
    assert corners == {(1, 0, 0), (0, 1, 0), (0, 0, 1)}, picks


def test_niching_prefers_less_crowded_niche():
    dirs = das_dennis(3, 4)
    selected = [[1, 0, 0], [0, 1, 0], [0, 0, 1], [0.95, 0.05, 0]]
    front = [[0.97, 0.03, 0], [0.5, 0.5, 0]]
    picks = niching(selected, front, 1, dirs, rng=random.Random(3))
    assert picks == [1], picks


def main():
    tests = [v for k, v in globals().items() if k.startswith('test_')]
    for t in tests:
        t()
        print('ok', t.__name__)
    print(f'{len(tests)} passed')


if __name__ == '__main__':
    main()
