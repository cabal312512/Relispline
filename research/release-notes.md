Relispline 0.5.0 is the first unified public release of the project developed as CrossGuard. Original code and icon are MIT licensed, © 2026 cabal312512; datasets retain their own licenses.

- Strict relation-preserving simplification for 2–8 curves with independent original grids and per-curve error bounds.
- Exact common-grid solvers, separately named ordered event windows, independent auditors, CLI and an offline-capable local UI with three languages and light/dark themes.
- Shared-time byte encoding, exact per-curve byte best response, optional joint search and finite-budget file selection. CG04/CG05/CGZ1 remain compatible format identifiers.
- Integrated English methods, complete result tables, reproducible plots and one curated research archive with raw configuration records, source/data provenance, profiles, ablations and reconstructible historical code.

Same-format best response reduced main-cohort raw bytes by 4.06% on temperature and 0.35% on EEG compared with point-objective outputs. Joint search won/tied/lost against best response in 1/65/6 of 72 configurations. Large EEG file savings were zero; temperature 8×8192 produced a file 48.57% larger than the best original reference under its finite budget. These observations, representation changes and encoding-only gains are reported separately. Global compressed optimality is not claimed.

Install the attached wheel inside a virtual environment (`python -m pip install <downloaded-wheel>`); Python 3.10+ and NumPy are required. For offline installation, obtain a compatible NumPy wheel separately. No PyPI publication is made.

[Quick start](https://github.com/cabal312512/Relispline#install-and-run) · [Experiments](https://github.com/cabal312512/Relispline/blob/v0.5.0/docs/experiments.md) · [Reproduction](https://github.com/cabal312512/Relispline/blob/v0.5.0/docs/reproduction.md) · [Data licenses](https://github.com/cabal312512/Relispline/blob/v0.5.0/NOTICE.md)

Verify attachments against `SHA256SUMS`. The wheel and source distribution are built from the tagged source; the evidence archive preserves historical experiment identities rather than representing a new rerun under the renamed package.
