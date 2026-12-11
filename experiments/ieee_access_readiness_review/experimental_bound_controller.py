"""Experimental single factorial launcher; not a campaign controller.

Only the internally built command is launched; no caller-supplied command or
extra flags. Existing runners are unchanged. Not safe against concurrent writes,
process-tree leaks, interpreter/environment substitution or TOCTOU changes.
"""
import subprocess
import sys
from pathlib import Path

from experiments.ieee_access_readiness_review.confirmatory_preflight_guard import F, preflight
from experiments.ieee_access_readiness_review.protocol_freeze import verify_protocol

FACTORIAL = {f'factorial_{d}_{r}' for d in ('2d', '5d') for r in ('pareto', 'constraint')}
PARAMETERS = {
    'pop_size', 'generations', 'local_search_attempts', 'ppdd_attempts', 'max_archive_size',
    'output_dir', 'save_generation_best_routes', 'surrogate_rates', 'disable_surrogate_prefilter',
    'surrogate_refinement_audit', 'surrogate_prefilter_min_confidence',
    'surrogate_prefilter_distance_margin', 'surrogate_prefilter_violation_margin',
    'surrogate_prefilter_start_ratio', 'surrogate_prefilter_max_skips_per_gen',
    'surrogate_final_max_queries_per_gen', 'surrogate_activation_mode',
    'surrogate_activation_warmup_ratio', 'surrogate_activation_patience',
    'surrogate_activation_feasible_threshold', 'surrogate_activation_improvement_tolerance',
    'surrogate_activation_diversity_threshold', 'surrogate_large_instance_requests',
    'surrogate_large_filter_multiplier', 'surrogate_high_diversity_filter_multiplier',
    'surrogate_low_diversity_filter_multiplier', 'local_search_activation_mode',
    'local_search_activation_warmup_ratio', 'local_search_activation_patience',
    'local_search_activation_diversity_threshold', 'local_search_activation_improvement_tolerance',
    'local_search_min_requests', 'local_search_max_requests',
}
SUPPORT = (
    'experiments/ieee_access_readiness_review/experimental_bound_controller.py',
    'experiments/ieee_access_readiness_review/confirmatory_preflight_guard.py',
    'experiments/ieee_access_readiness_review/protocol_freeze.py',
    'experiments/ieee_access_readiness_review/neutral_evaluation_archive.py',
    'experiments/ieee_access_readiness_review/resume_manifest_preflight.py',
    'experiments/ieee_access_readiness_review/artifact_integrity_manifest.py',
)


def build_checked_command(root, *, protocol, protocol_sha256, reference_file, instance_path,
                          method, seed, budget, output_dir):
    root = Path(root).resolve(strict=True)
    if method not in FACTORIAL:
        raise ValueError('experimental controller supports factorial methods only')
    plan = verify_protocol(root, protocol, expected_sha256=protocol_sha256)
    params = plan.get('parameters')
    if not isinstance(params, dict) or set(params) != PARAMETERS:
        raise ValueError('unrecognized or incomplete factorial parameter set')
    if (root / params['output_dir']).resolve() != (root / output_dir).resolve():
        raise ValueError('output differs from frozen configuration')
    required = [root / p for p in SUPPORT]
    required += sorted(root.glob('*.py')) + sorted((root / 'src').rglob('*.py'))
    preflight(root, protocol=protocol, protocol_sha256=protocol_sha256,
              reference_file=reference_file, module=F, instance_path=instance_path,
              method=method, seed=seed, budget=budget, parameters=params,
              required_artifacts=required, output_dir=output_dir)
    cmd = [sys.executable, '-u', '-m', F, '--instances', str(instance_path),
           '--methods', method, '--seeds', str(seed), '--max-evaluations', str(budget),
           '--protocol', str(protocol), '--protocol-sha256', protocol_sha256]
    for key in sorted(params):
        value = params[key]
        flag = '--' + key.replace('_', '-')
        if value is None or value is False:
            continue
        if value is True:
            if key not in {'disable_surrogate_prefilter', 'save_generation_best_routes'}:
                raise ValueError('invalid boolean parameter')
            cmd.append(flag)
        elif isinstance(value, list):
            if key != 'surrogate_rates' or not value:
                raise ValueError('invalid list parameter')
            cmd.extend([flag, *(str(v) for v in value)])
        elif isinstance(value, (str, int, float)):
            cmd.extend([flag, str(value)])
        else:
            raise ValueError('invalid parameter type')
    return cmd


def run_checked(root, *, timeout_seconds, **spec):
    """Single synchronous test launch; result is not a validated scientific run."""
    if not isinstance(timeout_seconds, (int, float)) or not 0 < timeout_seconds <= 300:
        raise ValueError('experimental timeout must be between 0 and 300 seconds')
    cmd = build_checked_command(root, **spec)
    completed = subprocess.run(cmd, cwd=str(Path(root).resolve()), shell=False,
                               timeout=timeout_seconds, capture_output=True, text=True)
    return {'command': cmd, 'returncode': completed.returncode,
            'stdout': completed.stdout, 'stderr': completed.stderr,
            'status': 'process_exited_not_audited'}
