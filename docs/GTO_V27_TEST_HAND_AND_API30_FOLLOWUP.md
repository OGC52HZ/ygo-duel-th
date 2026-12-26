# GTO V27: observed native Test Hand and Android 11 follow-up (2026-12-26 UTC)

The following are observed results of the free GitHub Actions synthetic-fixture jobs, not physical ARM64 device certification or a player-ready APK. No protected artwork, private database, proprietary music or APK is included in this report.

## Actual original native Deck Editor and Test Hand: PASS

- [Workflow run 51984453556](https://github.com/OGC52HZ/ygo-duel-th/actions/runs/51984453556), job 160728204396 completed successfully, source commit `0166b0813a099b36b6b2970e70681c2a206214e9`.
- Android 16 API36, 16 KiB, x86 host with translated ARM64; native client SHA-256 `decd6388490b2f3ca73df8b1097bd86b28230642ca0db88ebf4389cafc6b2b07`. App installed with primaryCpuAbi=arm64-v8a; actual MainActivity launched.
- Native Deck Editor displayed authored synthetic card grid (126720 measured colored pixels). Native Test Hand entry showed five-card opening hand (32064 colored pixels), exact LP8000 mask `5c1c75412919f3f48714ea02a5ccfcb981eb38d3d50b0989382433eaf3435086` stable for two frames; no external network.
- Evidence artifact 17925904861, runner and GitHub metadata digest SHA-256 `45387e8721524b67ab6da8902c661cbe26c1ccb8428800244396b1ce29dd80be` (206385 bytes). This is not an APK. Exact artifact digest is an observed GitHub metadata/log value.

## Full-app integer BMP candidate: PARTIAL; do not promote

- [Workflow run 51984570202](https://github.com/OGC52HZ/ygo-duel-th/actions/runs/51984570202), job 160728576032 failed the matrix; source commit `aebb9137c295f5f1480fbfb263640f07f8971c7f`.
- Controlled candidate wired the known integer BMP archive `284b1b6595282a495b437566eed89b3323740edcd6a660f32d396264b6a6a5ee`, client SHA-256 `35fb584d51c54a1da2aa19d4ec22bbead1c2bd6353ef72f2f04749713f88b3a2`; seven other native libraries remained fixed. Source, package, and signature checks passed.
- API30 Android 11 / 4096: APK installed, MainActivity launched, then SIGILL in Android translated native thread. The new rejected word is `0x5ea1b800`, not the original isolated BMP `0x5ea1b801`. Android's x86 translation decoder appears in the crash stack (`DecodeSimdScalarTwoRegMisc`). The isolated BMP repair passed its controlled test, but the full application still fails in this emulator. No inference about physical ARM64 correctness is justified.
- API36 Android 16 / 4096: actual menu and local AI observed; turn 2 LP8000, one opponent monster, turn 4 LP5500, two opponent monsters; exact masks and independent evidence check passed. This is a synthetic runtime observation, not final private data or full parity.
- Evidence artifact 17926913279, runner and GitHub metadata digest SHA-256 `c56a94e4bb3b3ae4de69aaf317b9073703fef9c980e412b045956bf6630b73cc` (1005160 bytes).
- Do not promote the candidate on the basis of the isolated BMP test or transfer older client results to it. The prior known client retains its six translated runtime passes. Keep the release gate closed. The remaining API30 translated-emulator compatibility issue and real device verification are separate requirements.

## Independent artifact review

Both ZIPs were downloaded separately, checked with ZIP CRC (all members), and SHA-256 matched the logged/metadata digests above. The Test Hand screenshots are 1024×640; visual review shows the authored 40-card deck, five magenta cards in the host hand, both LP counters at 8000, and turn 1. The candidate API36 turn-4 screenshot was also extracted at 1024×640. The candidate's native static inventory shows two remaining matching scalar conversions in the Half-Life scene animation and Vorbis psychoacoustic initialization functions; no runtime address correlation has established which is executed. A full-app emulator-specific workaround is not certified and should not be applied blindly. Prefer the last known six-environment client for further unrelated QA until real ARM64 verification and a controlled compatibility fix are available.

A separate bounded native replay test has been scheduled against the unchanged known client: workflow `.github/workflows/gto-v27-replay.yml` (commit `f2f8728ae0f758f9056e88e1a2605146cc21371f`). It tests only the application's own fresh synthetic Test Hand session, native save, then native replay opening via the original menu; no external inputs or replay files distributed. This is pending, not a pass.
