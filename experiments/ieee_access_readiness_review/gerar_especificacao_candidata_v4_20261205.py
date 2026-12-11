"""Build candidate specification v4 = v3 + the serial orchestrator (review-only).

Same scope, parameters and order as v3 (author-confirmed). Adds
`experimental_orchestrator_20261205.py` (and any static local imports not yet
listed). Requires every v3 hash to still match the disk. Not executable, not frozen.
"""
import hashlib
import json
from pathlib import Path

from experiments.ieee_access_readiness_review.gerar_especificacao_candidata_v3_20261205 import local_imports

ROOT = Path(__file__).resolve().parents[2]
REVIEW = ROOT / "experiments/ieee_access_readiness_review"
SOURCE = REVIEW / "especificacao_candidata_nucleo_900_v3_20261205.json"
SOURCE_SHA = "85f08fe6955e81f25ee5b248212651c3dfa06f66832d237c92a96d046dcae7bd"
OUTPUT = REVIEW / "especificacao_candidata_nucleo_900_v4_20261205.json"
NEW = ["experiments/ieee_access_readiness_review/experimental_orchestrator_20261205.py"]


def digest(path):
    return hashlib.sha256(Path(path).read_bytes()).hexdigest()


def main():
    raw = SOURCE.read_bytes()
    if hashlib.sha256(raw).hexdigest() != SOURCE_SHA:
        raise ValueError("v3 specification changed")
    v3 = json.loads(raw)
    drift = [n for n, h in v3["artifacts_sha256"].items() if digest(ROOT / n) != h]
    if drift:
        raise ValueError(f"v3 artifacts changed: {drift}")
    names = set(v3["artifacts_sha256"]) | set(NEW)
    frontier = list(NEW)
    while frontier:
        for dep in local_imports(frontier.pop()):
            if dep not in names:
                names.add(dep)
                frontier.append(dep)
    hashes = {n: digest(ROOT / n) for n in sorted(names)}
    data = dict(v3)
    data.update({
        "schema": "candidate-review-v4-not-executable",
        "source_files_sha256": {SOURCE.relative_to(ROOT).as_posix(): SOURCE_SHA},
        "added_since_v3": sorted(set(hashes) - set(v3["artifacts_sha256"])),
        "changed_since_v3": {},
        "artifacts_sha256": hashes,
    })
    data.pop("added_since_v2", None)
    data.pop("changed_since_v2", None)
    data["author_decisions_2026_12_05"] = v3["author_decisions_2026_12_05"] + [
        "Generate v4 including the serial orchestrator; keep v3 protocol set as superseded."]
    with OUTPUT.open("x", encoding="utf-8", newline="\n") as f:
        json.dump(data, f, ensure_ascii=False, indent=2)
        f.write("\n")
    if any(digest(ROOT / n) != h for n, h in hashes.items()):
        raise RuntimeError("inputs changed during generation")
    print(json.dumps({"artifacts": len(hashes), "added": data["added_since_v3"], "sha256": digest(OUTPUT)}))


if __name__ == "__main__":
    main()
