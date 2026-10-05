# Licenses, data and attribution

Original Relispline code, documentation and vector icon are MIT licensed, copyright © 2026 cabal312512. Historical project-owned code was developed as CrossGuard. The project license does not replace the licenses below. Paper PDFs and third-party fonts are not distributed.

## Data

**Appliances Energy Prediction** — Luis M. Candanedo, Véronique Feldheim and Dominique Deramaix. [UCI dataset](https://archive.ics.uci.edu/dataset/374/appliances+energy+prediction), dataset DOI [10.24432/C5VC8G](https://doi.org/10.24432/C5VC8G); study DOI [10.1016/j.enbuild.2017.01.083](https://doi.org/10.1016/j.enbuild.2017.01.083). [CC BY 4.0](https://creativecommons.org/licenses/by/4.0/). Source: [author's fixed CSV revision](https://github.com/LuisM78/Appliances-energy-prediction-data/blob/e3e4c27a4ae2b41b21f84b4c9ac2d822d3d0ace1/energydata_complete.csv). Selected original rows and T1–T8 columns retain native °C; calendar timestamps become minutes since the first source timestamp. No smoothing, normalization or temperature modification. The runtime development excerpt is zero-based rows [2048,2176) from one house.

**EEG Motor Movement/Imagery Dataset 1.0.0** — Gerwin Schalk and colleagues, Wadsworth Center; [PhysioNet source](https://physionet.org/content/eegmmidb/1.0.0/), DOI [10.13026/C28G6P](https://doi.org/10.13026/C28G6P). Schalk et al., *BCI2000: A General-Purpose Brain-Computer Interface (BCI) System*, IEEE TBME 51(6):1034–1043, 2004.

**MIT-BIH Arrhythmia Database 1.0.0** — George Moody and Roger Mark; [PhysioNet source](https://physionet.org/content/mitdb/1.0.0/), DOI [10.13026/C2F305](https://doi.org/10.13026/C2F305). Moody and Mark, *The impact of the MIT-BIH Arrhythmia Database*, IEEE Engineering in Medicine and Biology 20(3):45–50, 2001.

Both PhysioNet datasets specify [Open Data Commons Attribution License 1.0](https://opendatacommons.org/licenses/by/1-0/). PhysioNet attribution: Goldberger et al., *PhysioBank, PhysioToolkit, and PhysioNet: Components of a New Research Resource for Complex Physiologic Signals*, Circulation 101(23):e215–e220, 2000, DOI [10.1161/01.CIR.101.23.e215](https://doi.org/10.1161/01.CIR.101.23.e215).

Distributed samples and numerical records are derivatives: bounded prefixes, channel selection, rational digital-to-physical calibration followed by binary64 storage, and original sampling times. Retain this notice and accompanying provenance when redistributing extracts. Source headers retain acquisition metadata; no extra denoising, channel shifting or normalization was added. Relations between physiological channels are geometric, not diagnostic. Official source licenses were rechecked on 2026-09-30.

The evidence archive includes legally redistributable small source prefixes, derived CSVs, source URLs, range/retrieval records and SHA256 hashes, not full databases. The test EDF is the S001R01 development prefix; adjacent provenance records its source. Runtime ECG data are the MIT-BIH record-100 development excerpt. Synthetic examples are project-owned.

## Optional comparison source

Archived LTTB verification uses unmodified `jquery.flot.downsample.js` from Sveinn Steinarsson's [flot-downsample](https://github.com/sveinn-steinarsson/flot-downsample/tree/af872e0cbc0d45ee5f12f2be3faaf31ff1067667), copyright 2013 Sveinn Steinarsson, MIT. Its full license remains in the archived object and reconstructed file. It is optional research tooling, not runtime code. NumPy and test/plot packages are installed dependencies, not vendored or relicensed.

## Certificate-study data and optional codecs

**ElectricityLoadDiagrams20112014** — Artur Trindade (2015), [UCI source](https://archive.ics.uci.edu/dataset/321/electricityloaddiagrams20112014), DOI [10.24432/C58C86](https://doi.org/10.24432/C58C86), [CC BY 4.0](https://creativecommons.org/licenses/by/4.0/). Archived derived inputs retain selected MT001–040 client columns, native kW values and the stored nominal Portuguese 15-minute clock. Decimal comma values become binary64; source zero and daylight-saving conventions remain. No shifted channels, normalization or resampling.

The certificate evidence also includes calibrated EEGMMIDB S012–016 prefixes under the ODC-By-1.0 terms and citations above. Source licenses were checked against the official dataset pages on 5 October 2026. The archive's NOTICE records per-source attribution separately from the project MIT license. Full databases and third-party paper PDFs are not bundled.

FPZIP, Zstandard and optional ZFP bindings are installed dependencies with their own upstream licenses, not vendored or relicensed by this project.
