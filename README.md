# Reproducibility package — Multiobjective Optimization for VRPPDTW/DARP

[![DOI](https://zenodo.org/badge/github/1493243449.svg)](https://doi.org/10.5281/zenodo.25107523)

Archived on Zenodo: version 1.0.0, doi:[10.5281/zenodo.25107524](https://doi.org/10.5281/zenodo.25107524); all versions, doi:[10.5281/zenodo.25107523](https://doi.org/10.5281/zenodo.25107523).

This package accompanies the article *Multiobjective Optimization for VRPPDTW/DARP: Validation on Cordeau Instances
and an Applied UFRPE Campus Study* (R. Samico, C. Garrozi, P. Miranda; The manuscript is currently in preparation and has not yet been submitted to IEEE Access.). It contains
the code, instances, frozen protocols, analysis outputs, hash lists, and compressed raw data needed to inspect and
re-run every experiment reported in the article.

**Version 1.0.0** (December 2026). This is the version archived on Zenodo for the submitted manuscript.

## Contents

| Path | What it is |
|---|---|
| `*.py` (root), `src/`, `scripts/` | Solver, decoder, route scheduler, independent route validator, and supporting code |
| `experiments/ieee_access_readiness_review/` | Executors, launchers, freeze scripts, pre-declared analyses, and unit tests for each experiment; frozen protocols (`PROTOCOLO_CONGELADO_*.json`), analysis outputs (`resultado_*/analise_*.json`), hash lists (`resultado_*/sha256_*.txt`), and result reports (`RESULTADO_*.md`, in Portuguese) |
| `experiments/article_vrppdtw/` | Factorial solver (`run_ablation_study.py`), UFRPE study executor (`run_v9_ufrpe_visual_study.py`), and aggregated outputs of the historical batteries |
| `experiments/final_candidate/` | Freeze protocol and aggregated outputs of the historical Cordeau comparison |
| `experiments/reproducibility_audit/` | Earlier artifact audit (manifest and report) |
| `benchmarks/cordeau_darp/official/` | The 48 Cordeau DARP instances (third party; see `LICENSE-DATA.md`) |
| `benchmarks/cordeau_darp/janelas_apertadas_20261209/` | Synthetic tight-time-window variants derived from Cordeau instances |
| `instances/v9_ufrpe*` | Applied UFRPE campus instance, distance/time matrix, and metadata |
| `raw_data/*.zip` | Raw run outputs of the December 2026 campaigns, one archive per campaign |
| `SHA256SUMS.txt` | SHA-256 of every file in the package |

## Article sections, experiments, and files

`R/` = `experiments/ieee_access_readiness_review/`. Each frozen protocol records the SHA-256 of every file it
depends on; each launcher refuses to run if any of them differs.

| Article section | Experiment | Protocol | Analysis output | Report | Raw data |
|---|---|---|---|---|---|
| Controlled Factorial Ablation | 2×2 ablation, 900 runs | `R/especificacao_candidata_nucleo_900_v4_20261205.json`, `R/protocolos_nucleo_900_v4_20261205/` | `R/resultado_campanha_v4/` | `R/RESULTADO_CAMPANHA_V4_20261206.md` | `campanha_v4_ablacao_2x2.zip` |
| Heuristic-Sampling Baseline | item 10, 180 runs | `R/PROTOCOLO_CONGELADO_ITEM10_20261207.json` | `R/resultado_item10/` | `R/RESULTADO_ITEM10_20261207.md` | `campanha_item10.zip` |
| Budget Curves | item 9, 360 runs | `R/PROTOCOLO_CONGELADO_ITEM9_20261207.json` | `R/resultado_item9/` | `R/RESULTADO_ITEM9_20261208.md` | `campanha_item9.zip` |
| Further Instances and Tighter Time Windows | item 18, 720 runs | `R/PROTOCOLO_CONGELADO_ITEM18_20261209.json` | `R/resultado_item18/` | `R/RESULTADO_ITEM18_20261210.md` | `campanha_item18.zip` |
| Comparison with an ALNS | item 17, 360 runs | `R/PROTOCOLO_CONGELADO_ITEM17_20261210.json` | `R/resultado_item17/` | `R/RESULTADO_ITEM17_20261210.md` | `campanha_item17.zip` |
| k-PD Under Matched CPU Time | item 11, 540 runs | `R/PROTOCOLO_CONGELADO_ITEM11_20261208.json` | `R/resultado_item11/` | `R/RESULTADO_ITEM11_20261208.md` | `campanha_item11.zip` |
| Three-Objective Formulations and NSGA-III | item 16, 540 runs | `R/PROTOCOLO_CONGELADO_ITEM16_20261208.json` | `R/resultado_item16/` | `R/RESULTADO_ITEM16_20261209.md` | `campanha_item16.zip` |
| Exact Distance–Inconvenience Fronts | item 15, 3 fronts + 90 runs | `R/PROTOCOLO_CONGELADO_ITEM15_20261209.json` | `R/resultado_item15/` | `R/RESULTADO_ITEM15_20261210.md` | `campanha_item15.zip` |
| Distance-Only Exact Reference | exact model, UFRPE instance | `R/ESPECIFICACAO_REFERENCIA_EXATA_V9.md` | `R/v9_exact_ridebound_symmetry_warm_60s_20261126/`, `R/v9_scip_warm_audit_20261126/` | `R/RESULTADO_EXATO_V9_EXPLORATORIO_20261126.md` | (included) |
| Cordeau Results (historical comparison) | 360 runs | `experiments/final_candidate/FREEZE_PROTOCOL.md` | `experiments/final_candidate/current_confirmatory_30seeds/combined_analysis/` | `STATISTICAL_REPORT.md` there | aggregated `runs.csv` only |
| Larger instances (k-PD battery, gaps) | historical, 10 seeds | `PROTOCOL.md` in `experiments/article_vrppdtw/large_benchmark_suite_*` | `FINAL_*_SUMMARY.csv` there; `R/gaps_grandes_condicionais_20261201/` | — | not included |
| Applied UFRPE Results | UFRPE study and k-PD battery | — | `experiments/article_vrppdtw/v9_ufrpe_visual_study/`, `.../kpd_confirmatory_v9_30seeds/` | `V9_UFRPE_VISUAL_STUDY_REPORT.md` there | not included |

## Environment

- **Platform:** the December 2026 campaigns ran on Windows 11 (x86-64), Python 3.12.14, with `numpy==2.3.5`
  (`requirements-lock.txt`). Most code is plain Python plus NumPy.
- **Solvers (exact models only):** HiGHS, PuLP/CBC, and SCIP. Install them as `requirements-solvers.txt`
  explains; the scripts look for them in `R/solver_deps/` and `R/scip_deps/`.
- **CPU pinning:** the launchers pin each run to one logical CPU (0, 2, 4, 6, 8, 10 on the original machine),
  using Windows APIs. On another OS or machine, pinning must be adapted.
- **Hardware dependence:** the item-11 comparison fixes a CPU-time budget (120 s), so its results depend on the
  hardware.

## How to verify and re-run

All commands run from the package root.

1. **Verify the package:** `sha256sum -c SHA256SUMS.txt` (or an equivalent tool on Windows).
2. **Unit tests**, for example:
   `python -m unittest experiments.ieee_access_readiness_review.test_paired_analysis_guard`. Also available for the
   ALNS (`test_alns_item17_20261209`), item 18 (`test_item18_20261209`), item 15 (`test_item15_20261209`, which
   needs the solvers), and the neutral hypervolume.
3. **Check a frozen protocol without running anything:**
   `python -m experiments.ieee_access_readiness_review.lancar_item18_20261209 --phase campaign --protocol-sha256 <SHA-256 of R/PROTOCOLO_CONGELADO_ITEM18_20261209.json> --dry-run`.
   Item 17 also needs `--protocol PROTOCOLO_CONGELADO_ITEM17_20261210.json`.
4. **Re-run a campaign:** run the same command without `--dry-run`. Outputs are written to a new
   `R/campanha_item<N>_<date>/` folder; the launcher skips completed runs and stops at an incomplete one.
5. **Re-run an analysis on the published data:**
   - unzip the campaign archive at the package root; its paths are relative to it;
   - then run, for example, `python -m experiments.ieee_access_readiness_review.analisar_item18_20261209 --analisar`.
   - The analyses write a new time-stamped file and never overwrite the published one.
   - The hash lists in `R/resultado_*/sha256_*.txt` let you check the unzipped files first.

## Limitations of this package

- **Hashes:** frozen protocols carry local SHA-256 hashes recorded before each campaign. They are not an
  independent preregistration.
- **Absolute paths in the factorial ablation:** the 905 frozen protocols and the analysis outputs record absolute
  output paths of the original machine, and are kept byte-identical so that their hashes still match.
  - Re-running the ablation elsewhere requires regenerating the protocols with
    `R/gerar_protocolos_nucleo_900_v4_20261205.py`, which yields new hashes.
  - For the same reason, 8 of the 12 tests in `R/test_lancar_bloco_campanha_v4_20261205.py` fail outside the
    original pre-campaign state; they fail in the original repository too.
- **Historical batteries:** raw outputs of the historical Cordeau, larger-instance, and UFRPE batteries are not
  included because of their size (about 2.1 GB); only aggregated outputs are.
- **Exact model of the UFRPE instance:** the model code, its 60 s run outputs, and the SCIP audit are included, but
  the exact command line that produced that run was not recorded.
- **Language:** reports and many code comments are in Portuguese; this README and the article are the English
  reference.
- **Pairing by seed:** seeds pair runs only nominally, because different methods consume random numbers
  differently.

## Licence and citation

Code: MIT (`LICENSE`). Data and documentation: CC BY 4.0, with the third-party exceptions listed in
`LICENSE-DATA.md` (Cordeau instances; OpenStreetMap/ODbL data in the UFRPE matrix). Please cite the article and this
package (`CITATION.cff`).
