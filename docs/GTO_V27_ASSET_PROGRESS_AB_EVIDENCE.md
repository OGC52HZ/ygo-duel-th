# AssetCopy progress A/B actual emulator evidence

27 December 2026. [Run 52048685569](https://github.com/OGC52HZ/ygo-duel-th/actions/runs/52048685569), job 160934297621, success. Translated ARM64 on Android 16/API36 (16 KiB), not a physical phone. Exact same eight native library bytes, Android manifest, and authored synthetic asset entries, differing Java candidate. 52,000 inert paths grouped 25,500 / 21,000 / 5,500; 173,056,000 bytes. Both candidate and baseline first/warm verified exact counts, path sizes and 300 deterministic sample hashes/bytes; warm user config/sentinel preservation passed.

| Measure | Baseline | Candidate |
|---|---:|---:|
| First startup incl. asset copy | 165.72 s | 49.59 s |
| Warm startup | 5.61 s | 3.09 s |
| Install | 30.97 s | 3.17 s |

Candidate coalesced 52,229 file progress events into 346 updates across 45,011 ms. Actual native launch passed. Visual review: baseline 10 s and 30 s displays filenames; candidate 10 s and 30 s shows Thai preparation progress, 14,792/52,229 (28%) and 34,337/52,229 (65%). Baseline then candidate on one emulator; order/caching/runtime load confounds both installation and timings. Ratio 0.2992 in this run only; no general speedup guarantee.

Artifact 17952356661: SHA-256 `d9a5da04d716a803a9fba04413c0dc496a5560fa70b7c0c3e7b8d339800e9e57`, 170,886 bytes, 54 entries, independent ZIP CRC and SHA verified. Source-only patch `tools/patch_asset_progress_throttle.py` and A/B workflow retain previous first/warm/repair/upgrade/recovery policies. This is a passed bounded large synthetic startup case, not a full real-data or physical-device release gate.
