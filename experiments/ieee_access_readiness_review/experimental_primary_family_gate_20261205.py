"""Experimental fail-closed scope gate; not a confirmatory analysis pipeline."""
import math

from experiments.ieee_access_readiness_review.paired_analysis_guard import adjust_family

INSTANCES = ("a2-16", "a3-24", "a4-32", "b2-16", "b3-24", "b4-32")
DIMENSIONS = ("2d", "5d")
EXPECTED = frozenset((instance, f"factorial_{dimension}_pareto",
                      f"factorial_{dimension}_constraint")
                     for instance in INSTANCES for dimension in DIMENSIONS)


def adjust_primary_family(tests):
    """Apply Holm only to exactly the 12 named directional contrasts.

    Input p-values must already come from individually audited paired tests.
    This gate cannot establish their provenance, eligible seeds, statistical
    assumptions, scientific validity, or independent protocol preservation.
    """
    tests = list(tests)
    by_identity = {}
    for test in tests:
        if not isinstance(test, dict):
            raise ValueError("contrast must be a mapping")
        try:
            identity = (test["instance"], test["left"], test["right"])
            value = test["test"]["p_value"]
        except (KeyError, TypeError) as exc:
            raise ValueError("missing contrast identity or p-value") from exc
        if identity not in EXPECTED or identity in by_identity:
            raise ValueError("unexpected or duplicate contrast")
        if isinstance(value, bool) or not isinstance(value, (int, float)) or not math.isfinite(value) or not 0 <= value <= 1:
            raise ValueError("invalid p-value")
        by_identity[identity] = test
    if set(by_identity) != EXPECTED:
        raise ValueError("incomplete primary hypothesis family")
    ordered = sorted(EXPECTED)
    adjusted = adjust_family([by_identity[key] for key in ordered])
    return [{"instance": key[0], "left": key[1], "right": key[2],
             "p_value": by_identity[key]["test"]["p_value"], "p_holm": p}
            for key, p in zip(ordered, adjusted)]
