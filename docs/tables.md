# Tables generated from saved results

No algorithms are rerun. Reductions are per-configuration percentages, record/block then source means. Timing repetitions are collapsed by median. B = actual bytes; s = seconds. Negative reduction means growth.

## A. Fixed historical point outputs, encoding only

| Source | Raw reduction (%) | Same-zlib reduction (%) |
| --- | --- | --- |
| Temperature | 29.004775 | 20.244544 |
| EEG | 40.101224 | 14.617402 |

## B. Same shared format, new main cohort

| Source | BR vs points (%) | Joint vs BR (%) |
| --- | --- | --- |
| Temperature | 4.058537 | -0.842493 |
| EEG | 0.352463 | 0.000000 |

## C. Actual files with identical zlib transport

| Source | Product vs original (%) | Product vs re-encoded points (%) |
| --- | --- | --- |
| Temperature | 54.578399 | 2.973507 |
| EEG | 6.111080 | 0.849461 |

## Certification and time, 72 main configurations

| Method | Certified (objective-specific) | Median s | Maximum configuration median s |
| --- | --- | --- | --- |
| original | 0 | 0.013640 | 0.219660 |
| common04 | 72 | 0.053728 | 0.956803 |
| point04 | 54 | 0.120923 | 2.481195 |
| fast | 1 | 0.090210 | 2.202503 |
| br | 2 | 0.178993 | 5.000771 |
| br_all | 2 | 0.348844 | 5.001061 |
| joint | 4 | 2.915009 | 5.006555 |
| product | 0 | 0.277712 | 4.408998 |

Point/common certificates concern points, not bytes. Product has no global compressed certificate.

## Complete scale and large product rows

| Source | n | p | Product B | Original B | Reduction % | s |
| --- | --- | --- | --- | --- | --- | --- |
| Temperature | 512 | 2 | 662 | 3541 | 81.304716 | 4.551644 |
| Temperature | 512 | 4 | 1589 | 5012 | 68.296089 | 10.839728 |
| Temperature | 512 | 8 | 3646 | 8214 | 55.612369 | 12.452609 |
| Temperature | 2048 | 2 | 1792 | 12224 | 85.340314 | 11.577406 |
| Temperature | 2048 | 4 | 5554 | 16243 | 65.806809 | 13.177141 |
| Temperature | 2048 | 8 | 23900 | 27330 | 12.550311 | 14.120432 |
| EEG | 512 | 2 | 4268 | 4352 | 1.930147 | 0.858951 |
| EEG | 512 | 4 | 6390 | 6390 | 0.000000 | 2.183080 |
| EEG | 512 | 8 | 10262 | 10262 | 0.000000 | 4.712807 |
| EEG | 2048 | 2 | 16337 | 16410 | 0.444851 | 4.566510 |
| EEG | 2048 | 4 | 24308 | 24319 | 0.045232 | 10.972637 |
| EEG | 2048 | 8 | 38471 | 38471 | 0.000000 | 15.079646 |
| Temperature | 4096 | 8 | 53084 | 53084 | 0.000000 | 15.642658 |
| Temperature | 8192 | 8 | 153189 | 103111 | -48.567078 | 16.199970 |
| EEG | 4096 | 8 | 71781 | 71781 | 0.000000 | 12.775928 |
| EEG | 8192 | 8 | 139267 | 139267 | 0.000000 | 15.007043 |

CSV companions retain every main/scale configuration, method, bound, certification, validity, memory and measured total.
