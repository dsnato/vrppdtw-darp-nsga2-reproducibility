"""Fail-closed prospective preflight; it never starts or resumes a run.

The gate is a prototype: an orchestrator must invoke it and bind its result to
the exact child command. It is not a registration, lock, or scientific review.
"""
import json
import math
from pathlib import Path

from experiments.ieee_access_readiness_review.protocol_freeze import enforce_protocol

F = "experiments.article_vrppdtw.run_ablation_study"
R = "experiments.ieee_access_readiness_review.run_simple_controls"
V = "experiments.ieee_access_readiness_review.run_violation_controls_fixed_weights"
ALLOWED = {
    **{f"factorial_{d}_{rule}": F for d in ("2d", "5d") for rule in ("pareto", "constraint")},
    **{f"factorial_{d}_violation_pareto_pesos_fixos": V for d in ("2d", "5d")},
    "random": R,
}


def _bound(value):
    if not isinstance(value, dict):
        raise ValueError("missing bound")
    lo, hi = value.get("lower"), value.get("reference")
    if not isinstance(lo, list) or not isinstance(hi, list) or len(lo) != 3 or len(hi) != 3:
        raise ValueError("invalid bound shape")
    if any(type(x) not in (float, int) or not math.isfinite(x) for x in lo + hi):
        raise ValueError("nonfinite bound")
    if any(a >= b for a, b in zip(lo, hi)):
        raise ValueError("invalid bound ordering")


def preflight(root, *, protocol, protocol_sha256, reference_file, module,
              instance_path, method, seed, budget, parameters, required_artifacts,
              output_dir):
    """Check one proposed run; callers must independently enforce and audit it."""
    root = Path(root).resolve(strict=True)
    if ALLOWED.get(method) != module:
        raise ValueError("runner is not approved for this method")
    if type(seed) is not int or seed < 0 or type(budget) is not int or budget <= 0:
        raise ValueError("invalid seed or budget")
    output = (root / output_dir).resolve()
    if not output.is_relative_to(root) or output == root or output.exists():
        raise ValueError("output must be a new workspace path")
    module_file = root.joinpath(*module.split('.')).with_suffix('.py')
    refs = (root / reference_file).resolve(strict=True)
    if not refs.is_relative_to(root):
        raise ValueError("reference outside workspace")
    plan = enforce_protocol(root, protocol, expected_sha256=protocol_sha256,
        instance_paths=[instance_path], seeds=[seed], methods=[method], budget=budget,
        parameters=parameters, required_artifacts=[*required_artifacts, refs, module_file])
    instance = Path(instance_path).stem
    refset = json.loads(refs.read_text(encoding="utf-8"))["instances"][instance]
    primary = refset["proposed_primary_50_percent"]
    sensitivity = refset["proposed_sensitivity_20_percent"]
    _bound(primary)
    _bound(sensitivity)
    if plan["bounds"][instance] != primary:
        raise ValueError("primary reference differs from frozen protocol")
    return {"status": "preflight_only", "protocol_sha256": protocol_sha256,
            "module": module, "method": method, "instance": instance, "seed": seed,
            "budget": budget, "output_dir": str(output),
            "limitations": ["No process was started; runner enforcement remains optional.",
                            "No file lock, atomic claim, or protection from changes after this check.",
                            "Does not validate scientific choices, independent preservation or output audits."]}
