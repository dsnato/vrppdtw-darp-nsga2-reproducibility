"""Build candidate specification v3 (review-only; NOT executable, NOT frozen).

v3 = v2 artifacts re-hashed from disk + the 5/12 modules that the campaign
would use + the chosen execution order file. It records which v2 hashes
changed. It does not create protocols, a master manifest or any run.
"""
import ast
import hashlib
import json
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
REVIEW = ROOT / "experiments/ieee_access_readiness_review"
SOURCE = REVIEW / "especificacao_candidata_nucleo_900_v2_20261205.json"
ORDER = REVIEW / "grade_candidata_900_20261202.json"
OUTPUT = REVIEW / "especificacao_candidata_nucleo_900_v3_20261205.json"
R = "experiments/ieee_access_readiness_review/"
NEW_MODULES = [R + n for n in (
    "primary_sensitivity_gate_experimental_20261205.py",
    "experimental_primary_family_gate_20261205.py",
    "experimental_primary_analysis_flow_20261205.py",
    "experimental_repetition_policy_20261205.py",
    "experimental_repetition_job_20261205.py",
    "experimental_audit_rows_20261205.py",
    "experimental_attempt_record_v2_20261205.py",  # v2 only; v1 kept for earlier pilots
    "campaign_draft_schedule.py",
)]
NEW_DATA = [R + "grade_candidata_900_20261202.json"]


def digest(path):
    return hashlib.sha256(Path(path).read_bytes()).hexdigest()


def local_imports(relative):
    """Local modules imported by a file (experiments.*, scripts.*, src.* and top-level .py)."""
    tree = ast.parse((ROOT / relative).read_text(encoding="utf-8"))
    names = set()
    for node in ast.walk(tree):
        if isinstance(node, ast.ImportFrom) and node.module and node.level == 0:
            names.add(node.module)
        elif isinstance(node, ast.Import):
            names.update(a.name for a in node.names)
    found = set()
    for name in names:
        path = ROOT.joinpath(*name.split(".")).with_suffix(".py")
        if path.is_file():
            found.add(path.relative_to(ROOT).as_posix())
    return found


def main():
    source_bytes = SOURCE.read_bytes()
    v2 = json.loads(source_bytes)
    order = json.loads(ORDER.read_bytes())
    scope = dict(v2["scope"])
    if order["order_seed"] != 20261202 or len(order["runs"]) != scope["planned_run_count"]:
        raise ValueError("order file does not match the approved scope")
    names = set(v2["artifacts_sha256"]) | set(NEW_MODULES) | set(NEW_DATA)
    # Close over static local imports of the new modules (transitively).
    frontier = list(NEW_MODULES)
    while frontier:
        for dep in local_imports(frontier.pop()):
            if dep not in names:
                names.add(dep)
                frontier.append(dep)
    hashes = {}
    for name in sorted(names):
        path = (ROOT / name).resolve(strict=True)
        if not path.is_relative_to(ROOT) or not path.is_file():
            raise ValueError(f"Unsafe or missing artifact: {name}")
        hashes[name] = digest(path)
    changed = {n: {"v2": old, "current": hashes[n]} for n, old in v2["artifacts_sha256"].items() if hashes[n] != old}
    added = sorted(set(hashes) - set(v2["artifacts_sha256"]))
    scope["execution_order"] = {"file": R + "grade_candidata_900_20261202.json",
                                "sha256": hashes[R + "grade_candidata_900_20261202.json"],
                                "order_seed": 20261202,
                                "rule": "shuffled (instance, seed) blocks; 5 methods per block in shuffled order"}
    data = {
        "schema": "candidate-review-v3-not-executable",
        "status": "draft_not_frozen_not_authorized",
        "author_decisions_2026_12_05": [
            "Parameters of v2 scope confirmed by the author (not by Prof. Pericles).",
            "Execution order: 2026-12-02 shuffled draft (order_seed 20261202).",
            "Single repetition only for listed technical causes; secondary-only HV failure keeps primary eligible.",
        ],
        "scope": scope,
        "source_files_sha256": {SOURCE.relative_to(ROOT).as_posix(): hashlib.sha256(source_bytes).hexdigest()},
        "added_since_v2": added,
        "changed_since_v2": changed,
        "artifacts_sha256": hashes,
        "reference_calibration_provenance_sha256": v2["reference_calibration_provenance_sha256"],
        "limitations": v2["limitations"] + [
            "Added modules are experimental; protocols/master manifest are not yet generated.",
            "Import closure is static and approximate.",
        ],
    }
    with OUTPUT.open("x", encoding="utf-8", newline="\n") as f:
        json.dump(data, f, ensure_ascii=False, indent=2)
        f.write("\n")
    if SOURCE.read_bytes() != source_bytes or any(digest(ROOT / n) != h for n, h in hashes.items()):
        raise RuntimeError("Inputs changed during generation; v3 is invalid")
    for p, h in v2["reference_calibration_provenance_sha256"].items():
        if digest(ROOT / p) != h:
            raise RuntimeError(f"Calibration provenance changed: {p}")
    print(json.dumps({"artifacts": len(hashes), "added": added, "changed": sorted(changed),
                      "sha256": digest(OUTPUT)}, indent=1))


if __name__ == "__main__":
    main()
