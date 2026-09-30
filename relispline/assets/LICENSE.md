# Phase 3 data attribution

The data are derivatives (prefix selection and documented digital-to-physical
unit decoding) of two independently collected databases, hosted by PhysioNet.
Both official version 1.0.0 pages specify the **Open Data Commons Attribution
License v1.0**: <https://opendatacommons.org/licenses/by/1-0/>.
Keep this attribution and the accompanying source/provenance records with copies.
The code license does not replace the data license.

- EEG Motor Movement/Imagery Dataset, Gerwin Schalk and colleagues, 2009.
  Version 1.0.0, DOI <https://doi.org/10.13026/C28G6P>.
  Source: <https://physionet.org/content/eegmmidb/1.0.0/>.
  Original publication: Schalk et al., BCI2000: A General-Purpose Brain-Computer
  Interface (BCI) System, IEEE TBME 51(6):1034–1043, 2004.
- MIT-BIH Arrhythmia Database, George Moody and Roger Mark, version 1.0.0.
  DOI <https://doi.org/10.13026/C2F305>.
  Source: <https://physionet.org/content/mitdb/1.0.0/>.
  Original publication: Moody GB, Mark RG, The impact of the MIT-BIH Arrhythmia
  Database, IEEE Engineering in Medicine and Biology 20(3):45–50, 2001.

PhysioNet attribution: Goldberger et al., PhysioBank, PhysioToolkit, and
PhysioNet: Components of a New Research Resource for Complex Physiologic Signals,
Circulation 101(23):e215–e220, 2000, DOI <https://doi.org/10.1161/01.CIR.101.23.e215>.

No added smoothing, interpolation, normalization, lead time shifting, or noise.
Header calibration is decoded to physical units using rational intermediates,
then represented in binary64. ECG lead equality is only a mathematical relation
between projections, not a diagnostic event. Analysis concerns the piecewise
linear interpolation of captured samples, not continuous physiological truth.
Individual provenance JSON files record exact source bytes, range, units,
channel mapping, decoding, timestamps, hashes and publisher acquisition filters.
