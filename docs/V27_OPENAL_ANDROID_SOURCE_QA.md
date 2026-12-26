# Source-built OpenAL Android dependency test — not release certification

2026-12-26. Exact official OpenAL Soft 1.20.1 commit `f5e0eef34db3a3ab94b61a2f99f84f078ba947e7` ([source](https://github.com/kcat/openal-soft/tree/f5e0eef34db3a3ab94b61a2f99f84f078ba947e7)). Android NDK 28.2.13676358, arm64-v8a min API28, static C++ runtime, shared OpenAL and explicit 16 KiB LOAD/RELRO. Packaging-only patch removes desktop versioned SONAME for Android; pinned source and LGPL COPYING retained in synthetic test package, no package or library distributed publicly.

## Verified / pending
- [First build 51942284342](https://github.com/OGC52HZ/ygo-duel-th/actions/runs/51942284342): compiled native OpenAL and JNI; actual SONAME libopenal.so, JNI DT_NEEDED libopenal.so; 16 KiB LOAD and RELRO checks passed. Java compile failed on Android jar LambdaMetafactory. No APK install or sound result.
- [Second build 51942456706](https://github.com/OGC52HZ/ygo-duel-th/actions/runs/51942456706): replaced lambda with explicit Runnable, included all class files with d8, successfully compiled and signed synthetic package. Both native hashes exactly reproduced: libopenal.so `43c7b0b0a13c1be4ce5b976fc6a55029849324e90fdac01e1d2694c4487342e8`, libdmgx_openal_qa.so `e64c08cec99736f689244d30fd18de39246df0be335bcd23a27a2d7afbacf4f2`. APK installed successfully, primaryCpuAbi=arm64-v8a, Google APIs Android API36 16KiB page x86_64 translated device. Two MainActivity launches reported Status: ok. No expected application log output was observed for either backend; runtime failed. Do not infer a crash cause from absent logs or claim audio playback.
- [Third diagnostic 51943399204](https://github.com/OGC52HZ/ygo-duel-th/actions/runs/51943399204) adds explicit per-stage Java/native logs, internal status file and crash buffer, no incremental install, app-private state reset per test; pending at time of writing. Debuggable is synthetic harness only, not a release app setting.

## Method
Independent variable: forced null vs OpenSL backend across separate app runs. Controlled source, API, page mode, generated non-musical 1-second pulse, C JNI linkage and test conditions. Dependent results: confirmed selected native device string, advancing sample cursor, play/pause/resume/stop state transitions, selected actor logs and errors. Confounders include emulator host audio, Android native-bridge implementation, startup readiness, translation and scheduling. App installation, JNI library structure, and Java activity start alone are not audio runtime verification.

The host sfAudio/fmt four-format test remains separately passing ([host evidence](V27_AUDIO_SOURCE_HOST_SMOKE.md)). Source-built OpenAL is not yet integrated into the full EDOPro client. Complete corresponding source/relink/notice obligations and codecs, actual game Android audio, physical phone, content rights and final APK all remain release gates. No game/user resources or protected music involved.


## Third diagnostic observed result (18:52 ICT / 11:52 UTC)

[Run 51943399204](https://github.com/OGC52HZ/ygo-duel-th/actions/runs/51943399204) completed failure as a whole because the null-driver control selected OpenSL instead of No Output. The production OpenSL case **passed**: JNI load and actual selected device OpenSL, OpenAL version `1.1 ALSOFT 1.20.1`, guest 16384-byte pages, observed advancing sample cursor 7056, play/pause/resume/stop, and independently persisted PASS marker. APK installed non-incrementally and translated ARM64 ABI verified. This is an actual Android emulator native audio-control result, not an acoustic speaker test and not a full game.

Libopenal SHA-256 reproduced for the third build exactly `43c7b0b0a13c1be4ce5b976fc6a55029849324e90fdac01e1d2694c4487342e8`; JNI changed only for diagnostics, SHA `fe8020d3769a50b57d7658e876cded9d85aa88e1c3a981d83f6f3684678d3e37`. Null failure returned code 3 with exact observed OpenSL; likely Java-side environment did not propagate into translated guest runtime (hypothesis, not established). Fix commit `cece80dfa42870e5c01286f12948791bc096980e`: set and verify driver environment directly in native guest libc prior to first OpenAL API call, workflow retry `84d913029c10307abc881a906beb40bb27efe381`. Do not count full matrix pass until rerun.


## Fourth run 18:56 ICT / 11:56 UTC — PASS both actual Android native control cases

[CI run 51943914882](https://github.com/OGC52HZ/ygo-duel-th/actions/runs/51943914882), job 160600472927, completed success. Same source-built OpenAL library, SHA-256 again `43c7b0b0a13c1be4ce5b976fc6a55029849324e90fdac01e1d2694c4487342e8`; new JNI SHA-256 `f59a5d375922887cb8f45bae7cd3f2b099e63d7fc876667fd858e761e12dd1a9`; test APK SHA-256 `e524624121ebd50441e2c8dbcbd113f68b4ec5a9593700e2d4b247bba202f01d` (not distributed). Actual native guest setenv/getenv confirmed before first OpenAL API call. Both ARM64 native libraries passed 16KiB segment/RELRO, installed arm64-v8a on translated x86_64 Android36 16KiB.

| Forced backend in guest | Observed device | Initial advancing cursor | Control result |
| --- | --- | ---: | --- |
| null | No Output | 2646 | PASS |
| opensl | OpenSL | 882 | PASS |

Both version 1.1 ALSOFT 1.20.1 and guest_pages=16384. Actual play/pause/resume/stop plus status-file/log result all passed. The earlier null mismatch was resolved by setting and verifying driver in guest C runtime; no audio stack modification required. Text-only diagnostic artifact 17911070713. The source-built OpenAL output is now a reproducible candidate for a future client integration, still separate from game sound-file decoding on Android, physical phone acoustic test, LGPL compliance/release readiness and full APK.
