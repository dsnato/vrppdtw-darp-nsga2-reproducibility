from pathlib import Path
import sys

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

import scripts.analyze_current_confirmatory_10seeds as analysis


BASE = ROOT / "experiments/final_candidate"

analysis.SOURCES = (
    BASE / "current_confirmatory_10seeds/combined_analysis/runs.csv",
    BASE / "current_confirmatory_30seeds/additional_20seeds/runs.csv",
)
analysis.OUTPUT = BASE / "current_confirmatory_30seeds/combined_analysis"
analysis.SEEDS = tuple(range(15101, 15131))


if __name__ == "__main__":
    analysis.main()
