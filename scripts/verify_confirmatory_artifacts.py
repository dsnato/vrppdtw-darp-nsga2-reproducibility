from __future__ import annotations

import argparse
import hashlib
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

import scripts.analyze_current_confirmatory_30seeds as confirmatory


ARTIFACTS = (
    "runs.csv",
    "statistics.csv",
    "statistics.json",
    "STATISTICAL_REPORT.md",
)


def sha256(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as handle:
        for chunk in iter(lambda: handle.read(1024 * 1024), b""):
            digest.update(chunk)
    return digest.hexdigest()


def main() -> None:
    parser = argparse.ArgumentParser(
        description="Regenera e verifica os artefatos confirmatorios de 30 sementes"
    )
    parser.add_argument(
        "--output-dir",
        type=Path,
        default=ROOT / "experiments/reproducibility_audit/regenerated_confirmatory",
    )
    args = parser.parse_args()
    canonical = (
        ROOT
        / "experiments/final_candidate/current_confirmatory_30seeds/combined_analysis"
    )
    args.output_dir.mkdir(parents=True, exist_ok=True)
    confirmatory.analysis.OUTPUT = args.output_dir
    confirmatory.analysis.main()
    rows = []
    for name in ARTIFACTS:
        expected = canonical / name
        regenerated = args.output_dir / name
        expected_hash = sha256(expected)
        regenerated_hash = sha256(regenerated)
        rows.append(
            {
                "artifact": name,
                "canonical_sha256": expected_hash,
                "regenerated_sha256": regenerated_hash,
                "identical": expected_hash == regenerated_hash,
            }
        )
    result = {
        "canonical_dir": str(canonical.relative_to(ROOT)),
        "regenerated_dir": str(args.output_dir.relative_to(ROOT)),
        "all_identical": all(row["identical"] for row in rows),
        "artifacts": rows,
    }
    (args.output_dir.parent / "verification.json").write_text(
        json.dumps(result, indent=2), encoding="utf-8"
    )
    print(json.dumps(result, indent=2))
    if not result["all_identical"]:
        raise SystemExit(1)


if __name__ == "__main__":
    main()
