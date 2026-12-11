# Data and documentation licence

Unless stated otherwise below, the data, protocols, analysis outputs, hash lists, reports and other
non-code material in this package are licensed under the
Creative Commons Attribution 4.0 International licence (CC BY 4.0):
https://creativecommons.org/licenses/by/4.0/

Source code (`*.py`, `*.ps1`, `*.cmd`) is licensed under the MIT licence in `LICENSE`.

## Third-party material

- **Cordeau DARP benchmark instances** (`benchmarks/cordeau_darp/official/`): created by J.-F. Cordeau and
  redistributed here for reproducibility. They are not covered by the licence above. Cite:
  J.-F. Cordeau, "A branch-and-cut algorithm for the dial-a-ride problem," *Operations Research*,
  vol. 54, no. 3, pp. 573-586, 2006. Original source cited in the literature:
  http://neumann.hec.ca/chairedistributique/data/darp/
- **Tight-time-window variants** (`benchmarks/cordeau_darp/janelas_apertadas_20261209/`): derived from the Cordeau
  instances by the rule in `experiments/ieee_access_readiness_review/gerar_janelas_apertadas_item18_20261209.py`;
  cite Cordeau (2006) as well.
- **UFRPE campus matrix** (`instances/v9_ufrpe_matrix.json`, `instances/v9_ufrpe_metadata.json`): distances and
  travel times derived from OpenStreetMap data, © OpenStreetMap contributors, available under the Open Database
  License (ODbL) 1.0, https://www.openstreetmap.org/copyright, with routing computed by OSRM
  (http://project-osrm.org/).
