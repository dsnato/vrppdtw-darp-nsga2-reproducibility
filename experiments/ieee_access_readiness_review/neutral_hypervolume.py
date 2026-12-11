"""Exact 3D minimization HV with explicit, fixed per-instance bounds.

Inputs must be fixed before analyzing confirmatory runs. No silent clipping.
"""
from __future__ import annotations

import math
from typing import Iterable


def audit_reference_bounds(points, lower, reference):
    """Validate points and count coordinates outside [lower, reference)."""
    if len(lower) != 3 or len(reference) != 3:
        raise ValueError('Expected three-dimensional bounds')
    if any(not math.isfinite(x) for x in (*lower, *reference)):
        raise ValueError('Bounds must be finite')
    if any(lo >= ref for lo, ref in zip(lower, reference)):
        raise ValueError('Each lower bound must be strictly below reference')
    outside_points = 0
    below_by_axis = [0, 0, 0]
    at_or_above_by_axis = [0, 0, 0]
    for point in points:
        if len(point) != 3 or any(not math.isfinite(x) for x in point):
            raise ValueError('Each point must contain three finite values')
        below = [x < lo for x, lo in zip(point, lower)]
        above = [x >= ref for x, ref in zip(point, reference)]
        outside_points += int(any(below) or any(above))
        for i in range(3):
            below_by_axis[i] += int(below[i])
            at_or_above_by_axis[i] += int(above[i])
    return {'outside_points': outside_points, 'below_by_axis': below_by_axis,
            'at_or_above_by_axis': at_or_above_by_axis}


def hypervolume_3d(points: Iterable[tuple[float, float, float]],
                   lower: tuple[float, float, float],
                   reference: tuple[float, float, float]) -> float:
    points = list(points)
    audit = audit_reference_bounds(points, lower, reference)
    if audit['outside_points']:
        raise ValueError(f'Point outside fixed bounds; do not clip: {audit}')
    normalized = set()
    for point in points:
        normalized.add(tuple((x-lo)/(ref-lo) for x, lo, ref in zip(point, lower, reference)))
    xs = sorted({p[0] for p in normalized} | {1.0})
    volume = 0.0
    for left, right in zip(xs, xs[1:]):
        yz = sorted((p[1], p[2]) for p in normalized if p[0] <= left)
        area = 0.0
        best_z = 1.0
        for y, z in yz:
            if z < best_z:
                area += (1.0-y)*(best_z-z)
                best_z = z
        volume += (right-left)*area
    return volume
