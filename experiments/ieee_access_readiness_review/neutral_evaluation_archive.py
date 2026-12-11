"""Independent evaluation record; does not affect evolutionary selection."""
import json
import math
from pathlib import Path


def write_evaluation_record(candidates, output_path, *, run_fingerprint=None):
    """Write all distinct feasible 3D points, retaining counts and route examples."""
    grouped = {}
    feasible = 0
    for sol in candidates:
        if not sol.viavel:
            continue
        feasible += 1
        point = (float(sol.distancia), float(sol.tempo_total), float(sol.tempo_espera))
        if not all(math.isfinite(x) for x in point):
            raise ValueError('Non-finite neutral objective')
        if point not in grouped:
            profiles = []
            if len(sol.route_metrics) != len(sol.rotas):
                raise ValueError('Route metrics do not match route count')
            for route, metrics in zip(sol.rotas, sol.route_metrics):
                profile = metrics.get('time_profile_full_precision')
                if metrics.get('nodes') != list(route) or profile is None or len(profile) != len(route):
                    raise ValueError('Missing or mismatched full-precision time profile')
                if any(not math.isfinite(x) for x in profile):
                    raise ValueError('Non-finite time profile')
                profiles.append(list(profile))
            grouped[point] = {'objectives': list(point), 'count': 0, 'example_routes': sol.rotas,
                              'example_time_profiles': profiles}
        grouped[point]['count'] += 1
    payload = {'definition': ['distancia', 'tempo_total', 'tempo_espera'],
               'run_fingerprint': run_fingerprint,
               'recorded_complete_candidates': len(candidates), 'feasible_candidates': feasible,
               'unique_feasible_points': len(grouped), 'points': list(grouped.values()),
               'note': 'Recorded complete solution objects, not the bounded evolutionary archive. The budget counter may include partial route checks rejected before a solution object is constructed. Cache hits are not new complete evaluations. Exact float equality for deduplication. Each distinct point retains one representative route and full-precision service-start profile.'}
    path = Path(output_path)
    if path.exists():
        raise FileExistsError(f'Refusing to overwrite {path}')
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(payload, indent=2, ensure_ascii=False), encoding='utf-8')
    return payload
