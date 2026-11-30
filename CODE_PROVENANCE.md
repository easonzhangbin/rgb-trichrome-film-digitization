# Code provenance

This repository distributes an offline numerical reference for the RGB film-base metering and PWM adjustment described in the accompanying work. It builds no camera transport, firmware, live device control, GUI, or proprietary software. The CFA input is an already decoded, sensor-oriented crop. The caller must establish R/G/B exposure order, common exposure, registration, raw file identity, and valid black and white metadata. The reference confirms numerical results after those checks. The app also verifies these conditions during capture and validates archived RAW files and reports before profile reuse.

The verified upstream files below matched their respective installed bundles byte-for-byte. Paths are relative to the respective source trees. The SHA-256 identifiers refer to the full upstream input files, while this project includes the relevant excerpts and original adapters. An installed app or upstream checkout is unnecessary for execution.

| Source snapshot | Full upstream SHA-256 | Distributed portion |
| --- | --- | --- |
| PURE RGB 0.2.7 Build 77, `pure_rgb/rgb_light_balance.py` | `77a682e3b63645f0e44ad95e6302a1aba45b20425bcb95f286c30f323c6ff78d` | Exact region, linearization, CFA sampling, exposure statistics and film-base measurement functions in `rgb_balance_core/cfa.py`. Source lines 85–104, 143–151, 654–812. The offline adapter `meter.py` uses the exposure scope dispatch from source lines 976–982 and relative-error arithmetic from lines 1023–1025. |
| S1H Native Tether 0.1.17 Build 36, `experiments/native-tether/rgb_balance_measure.py` | `484e3087001ce51acbef56b2f32368ed6ba21c874ed4f7632f305da1f9a6798e` | Exact exposure scope, safety and partial-lamp recovery functions in `rgb_balance_core/guards.py`. Source lines 108–139. |
| S1H Native Tether 0.1.17 Build 36, `experiments/native-tether/rgb_balance_precision_session.py` | `0cf7cdbb2c829fc279ee64cabe71a81d124a24ef2905ac185fdf600c89d795b4` | Exact bounded solver functions and constants in `rgb_balance_core/solver.py`. Source lines 16–23 and 28–139. Exact exposure-recovery and tuning/confirmation passages in `source_excerpts/s1h-precision-state-machine.txt`. The offline `confirmation.py` adapter implements the threshold and reset rules from the excerpt and the stable-fast conditions in S1H `rgb_balance_session.py` lines 34–38 and 842–847. |

Extraction changes module placement, imports and section headers. The extracted numerical function bodies are unmodified. The standalone adapters provide no device side effects. Their synthetic arrays verify the numerical and state rules, without simulating PWM timing, sensor noise, optical registration, or capture freshness. Hardware measurements, when supplied separately, are empirical results.

## License

PURE RGB source is distributed under GNU GPL version 3. The combined reference code and new adapters and tests are distributed under GPL-3.0-only. See `LICENSE`. The identified S1H excerpts preserve the original MIT grant and copyright, printed in `LICENSE-S1H-MIT.txt`. Redistribution of the GPL-covered work must preserve notices and comply with GPL version 3. This source-only tree includes the preferred form for modification and its dependency declaration. Do not remove either source license or their attribution.

NumPy is a separately installed dependency. No upstream third-party binaries, fonts, data, RAW files, camera SDKs, or vendor code are included in this reference implementation.
