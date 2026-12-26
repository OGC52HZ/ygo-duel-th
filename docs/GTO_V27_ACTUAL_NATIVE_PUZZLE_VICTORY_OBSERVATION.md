# GTO V27 — actual Android Single Mode one-turn victory observation

Run [52015784759](https://github.com/OGC52HZ/ygo-duel-th/actions/runs/52015784759), job 160828386746, workflow head 9ec08e6789fd544eed460d76132dc6ad3293ffab. The CI result is FAILURE: the initial automated LP detector misread a single zero as "(" despite the actual victory banner. Native build, exact eight native hashes, notice hashes, fixture packaging, signing, installation, startup and original UI selection succeeded. The actual app rendered the one-turn puzzle from the authored original fixture on translated ARM64 Android 16 API36 / 16KiB, 1024x640. Host LP8000, opponent LP800, attacker 2000 versus defender 1200, original menu ATTACK observed via OCR, legitimate target selected.

Evidence artifact 17939276386, 1,342,898 bytes, SHA-256 `7aac1b084193a792c800f60bd3409e207a253b898609cff8cf49297b8af814c3`; independently downloaded, 69 entries CRC passed. The actual victory images were decoded and visually inspected. Each shows the original native MSG_WIN player-0 label QA VICTORY, host LP8000, opponent LP0 on turn 1. Original detector failure not hidden or reclassified as CI success.

| Actual capture | SHA-256 | Independent yellow-glyph OCR | Blue LP-bar pixels |
|---|---|---:|---:|
| 05-ready-main.png | e81e503ecebe11b61cdf9292454504ab68f8bc893c9d957caca98f2c4cdfeeee | 800 | 464 |
| 09-resolution-00.png | (positive control) | 800 | 464 |
| 09-resolution-04.png | a5f3fecb972bfaae58294f2779ef3667fd097773c1289548bf23029d2001de93 | 0 | 0 |
| 09-resolution-05.png | 6b709eb55f2334134539be527561bef8c6c74832aa0aaa44af95e04d8f87688e | 0 | 0 |
| 09-resolution-06.png | f20ad433daf545a2a05c725c8d1aa998afe679b7b57380d91cbf77945ad54297 | 0 | 0 |

Corrected measurement isolates yellow glyphs, crops ink bounding box with padding, uses single-line numeric whitelist OCR, and requires zero blue bar plus two consecutive exact victory frames. Both positive controls and three victory frames passed independently with corrected detector; local ZIP isolation and Python compilation also passed. No change to game binary/fixture/gameplay. Tool commit c45563b378976f298733460e678c31d3a8d81cc6; regression stub b7524bd629e5513a28f0f442456980f9ccfab889; workflow re-run trigger 659905106a024fab20625b6d7f25e5e62be703c0. Fresh independent CI run pending.

This establishes an observed native synthetic puzzle victory; not full app gameplay, physical ARM64 device, all EDOPro rules, licensing or final APK.

## Fresh CI confirmation — 27 Dec 2026, 05:51 ICT

[Run 52019047916](https://github.com/OGC52HZ/ygo-duel-th/actions/runs/52019047916), job 160838818878, workflow head 659905106a024fab20625b6d7f25e5e62be703c0, completed **SUCCESS** with the corrected detector and unchanged native/game fixture. Fresh observed startup/board masks 2915 and 1567, host LP8000 exact, opponent LP800 via OCR, native ATTACK command via OCR; victory frames 2, 3, 4 each showed exact QA VICTORY, opponent numeric LP0, zero blue-bar pixels. The corrected two-consecutive-frame requirement passed.

Evidence artifact 17940332018, 1,347,055 bytes, SHA-256 `922c1ff91cc975ab28b38b50966c48a12a1ed85083c7012e96890f2325e9352e`. Independently downloaded; all 69 entries CRC OK, all PNGs decoded. Actual victory screenshot `09-resolution-03.png` SHA-256 `11efef6b932baf95bbe2887c5069f8f76ab25b09639e1841e567c136aae760d4` visually confirms host LP8000, opponent LP0, turn 1 and native victory label. Neighbor frames hashes `668db1b0dcb3c196632c2717e64c82080a767bef0409c30cce366d922ff291e0` and `b4272eb6547c4b7dd0d7abe92b5e0df0549559f940eb88d81fdbe861094258c8`. This confirms a repeated original Single Mode win on synthetic translated Android16 only; final release remains gated.
