"""Audit timing and passenger metrics for fixed v9 routes; no optimization claim."""
from __future__ import annotations
import hashlib
import json
import math
import sys
from pathlib import Path
from types import SimpleNamespace

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT))
from decodificador_v3 import _construir_rota
from src.independent_route_validator import validate_routes_independently
from src.instance_readers.cordeau_reader import read_cordeau_instance
from src.passenger_service_metrics import calculate_passenger_service_metrics

SOURCE = ROOT / 'experiments/ieee_access_readiness_review/v9_exact_ridebound_symmetry_warm_60s_20261126'
OUT = ROOT / 'experiments/ieee_access_readiness_review/v9_exact_schedule_audit_20261126'


def audit(inst, routes, profiles, tolerance):
    result = validate_routes_independently(inst, routes, profiles, tolerance=tolerance)
    if not result.is_feasible:
        raise ValueError('Independent route audit failed: ' + json.dumps(result.to_dict()))
    metric_routes = [SimpleNamespace(nos=r, perfil_tempo=t) for r, t in zip(routes, profiles)]
    service = calculate_passenger_service_metrics(inst, metric_routes)
    if service.passengers_evaluated != len(inst.requests):
        raise ValueError('Not all passengers were evaluated')
    return {'route_audit': result.to_dict(), 'passenger_metrics': service.to_dict()}


def main():
    manifest = json.loads((SOURCE / 'manifest.json').read_text(encoding='utf-8'))
    matrix_file = ROOT / 'instances/v9_ufrpe_matrix.json'
    matrix_hash = hashlib.sha256(matrix_file.read_bytes()).hexdigest()
    if manifest['hashes']['matrix_file_sha256'] != matrix_hash:
        raise ValueError('Current matrix file differs from source experiment')
    inst = read_cordeau_instance(ROOT / 'instances/v9_ufrpe.txt')
    source = json.loads((SOURCE / 'result.json').read_text(encoding='utf-8'))
    routes = source['candidate_routes']
    if any(not route for route in routes):
        raise ValueError('This study expects both recorded routes to be nonempty')
    original = audit(inst, routes, source['profiles'], 1e-6)
    info = [_construir_rota(route[1:-1], inst, {}, optimize_departure=True,
                            use_route_schedule_optimizer=True) for route in routes]
    if any(route is None for route in info):
        raise ValueError('Schedule optimizer could not construct a route')
    if any(item.nos != route for item, route in zip(info, routes)):
        raise ValueError('Schedule optimization changed route sequence')
    optimized_profiles = [item.perfil_tempo for item in info]
    optimized = audit(inst, routes, optimized_profiles, 1e-6)
    if not math.isclose(original['route_audit']['total_distance'], optimized['route_audit']['total_distance'], abs_tol=1e-9):
        raise ValueError('Distance changed while optimizing schedules')
    source_heuristic = ROOT / 'experiments/article_vrppdtw/kpd_confirmatory_v9_30seeds/runs/v9_ufrpe/small/constraint_kpd3_search/seed_7_results.json'
    historical = json.loads(source_heuristic.read_text(encoding='utf-8'))
    heuristic = next(p for p in historical['pareto_front'] if p['distancia'] == 16.0 and p['tempo_total'] == 789.65)
    heur_audit = audit(inst, heuristic['rotas'], [m['time_profile'] for m in heuristic['metricas_rotas']], 0.0001)
    OUT.mkdir(parents=False, exist_ok=False)
    payload = {'matrix_sha256': matrix_hash, 'source_result_sha256': hashlib.sha256((SOURCE / 'result.json').read_bytes()).hexdigest(),
               'heuristic_source_sha256': hashlib.sha256(source_heuristic.read_bytes()).hexdigest(),
               'exact_solver_schedule': original, 'exact_routes_heuristic_reschedule': optimized,
               'heuristic_kpd_seed7_historical_schedule': heur_audit,
               'rescheduled_profiles': optimized_profiles,
               'caveat': 'Same exact routes; route schedule optimizer is heuristic, not guaranteed optimal. Historical profile rounded; matrix historical hash unresolved.'}
    (OUT / 'audit.json').write_text(json.dumps(payload, indent=2, ensure_ascii=False, allow_nan=False), encoding='utf-8')
    lines = ['# Auditoria temporal das rotas v9', '',
             '| Programação | Distância (km) | Soma das durações (min) | Espera total (min) | Inconveniência total (min) | Passageiros |',
             '|---|---:|---:|---:|---:|---:|']
    for label, value in [('Rotas exatas — horários do MIP', original), ('Mesmas rotas — horários reprogramados', optimized),
                         ('kPD3 seed 7 — horários históricos', heur_audit)]:
        a, m = value['route_audit'], value['passenger_metrics']
        lines.append(f"| {label} | {a['total_distance']:.4f} | {a['total_time']:.4f} | {a['total_waiting_time']:.4f} | {m['total_passenger_inconvenience']:.4f} | {m['passengers_evaluated']} |")
    lines += ['', 'Todas as rotas passaram na auditoria independente; tolerância 1e-6 min para os horários atuais '
              'e 0,0001 min para o registro histórico arredondado. As somas são por veículo, não a duração de uma única viagem.',
              'O reprogramador é uma heurística: não garante o mínimo global de espera, duração ou inconveniência, '
              'e não muda o objetivo do MIP de distância. A comparação kPD3 é de uma seed, não estatística. '
              'A identidade integral da matriz histórica ainda não foi comprovada por hash.', '']
    (OUT / 'RELATORIO.md').write_text('\n'.join(lines), encoding='utf-8')
    print('\n'.join(lines))


if __name__ == '__main__':
    main()
