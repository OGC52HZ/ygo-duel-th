# Pixel-controlled 4KiB matrix — actual evidence, 2026-12-26
Run 51969217497 job 160680009093, exact latest eight native identities. Artifact 17921810235 downloaded independently; SHA-256 81306e441952936d7807d108afadb6b15b8573ba717b2a0baaa4a5e3eb2e1d23 matches GitHub digest, ZIP CRC passed. Five actual successful API cases, each 14 PNGs including 1024x640 turn 2 and turn 4, boot API/translated arm64-v8a/4096 page, installed package, original MainActivity AssetCopy, AOT DB180, original menu/LAN/AI seat/RPS and actual two board states. Turn 2 LP8000, one opponent monster; turn 4 LP5500, two opponent monsters; exact field masks 1567/0 then 1603/1564; host hand 38496 then 43008; EP616 confirmed by stable frames.

| API | actual result, translated ARM64 |
|---|---|
| 30 | FAIL: native thread SIGILL in system libndk_translation SIMD scalar decoder; AOT load/init and DB180 logged, but process crashed. Two PNGs only. |
| 31 | PASS |
| 32 | PASS |
| 34 | PASS |
| 35 | PASS |
| 36 | PASS |

Job was correctly red due to API30. Earlier 16KiB API36 evidence is separate. Same native client has passed five 4KiB environments plus API36 16KiB; no physical-device claim. The API30 translation-stack SIGILL was observed twice; it is not a proven actual ARM64 crash. Next bounded diagnostic holds the other seven native hashes fixed and tests the prior exact client 50a9c679476e1b02a01c1564cbad4f8a77d21f15ebd756281804c08855aace10 with Pixel profile on API30. Workflow f3592a9ea553c8f3f3062f13181a95940bc24c44, diagnostic only, not a release or dependency rollback. API28,29,33 translated ARM64 and physical device remain unverified; private APK/runtime, artwork and other release gates remain outstanding. No private assets or APK published.
