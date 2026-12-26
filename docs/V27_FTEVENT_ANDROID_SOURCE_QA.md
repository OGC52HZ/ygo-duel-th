# FreeType 2.10.0 and libevent 2.1.11 source QA — Android component evidence only

2026-12-26. Portable source provenance candidates for the original Android application's font and asynchronous local event libraries. No copyrighted game assets, client binary, public network test, or APK distributed.

Pinned public sources: [FreeType 2.10.0](https://github.com/freetype/freetype/tree/fbbcf50367403a6316a013b51690071198962920), [libevent 2.1.11-stable](https://github.com/libevent/libevent/tree/4c908dde58ef780eeefcc9df4db3063ca62ea862). Build with NDK 28.2.13676358, arm64-v8a, min API28, static PIC archives, Android 16 KiB LOAD and RELRO alignment. FreeType optional external compressed-font/image shaping dependencies disabled for this candidate; individual glyph rendering is not entire UI shaping validation. libevent tests only isolated local socketpair and timer, no external hosts.

First run [51951262541](https://github.com/OGC52HZ/ygo-duel-th/actions/runs/51951262541) failed in CMake FindThreads, before Android test. Android Bionic places pthread APIs in libc instead of a separate libpthread. Commit `353894f8e036ff5a9c5b310fc4d693f114b11a87` added an independent ARM64 API28 linker probe for pthread_create, pthread_join and mutex lock/unlock with actual libc dependency observed before configuring the source CMake platform. It did not substitute a runtime pass.

## Observed second run

[Run 51951544862](https://github.com/OGC52HZ/ygo-duel-th/actions/runs/51951544862), job160624341537, workflow commit `f4a7b16b39d7f58685a2c9480bf4d869271a5451`: build, sign, align, real emulator install, activity launch and native component test all **passed**. x86_64-host translated arm64-v8a process, API36, 16384-byte guest pages; not physical ARM64.

| Source-built candidate | SHA-256 |
|---|---|
| libft2.a | 0b024d61f2ed8ca0f2f72c7057bde8eceb6d17eb8a6aa79797750d501297ae48 |
| libevent_core.a | 66c90e0e522e20326f0b91dcdb72453e8a8d51d1327ec5685a4dccaaf931d0a4 |
| libevent_pthreads.a | d774d7b0c535210ad9570377c48f834f8521007685c782995139a91c2546c8fb |
| Synthetic JNI smoke library | 9c02f924ce085beb1e6c5c936a3bd179cc5469860ad758d97561f3e6505b6b25 |

Observed native FreeType reported version 2.10.0. Licensed Noto Latin/Thai fonts were rasterized to nonempty grayscale glyphs:

| Codepoint | Width × height | Nonzero pixels |
|---|---:|---:|
| U+0041 | 17 × 18 | 135 |
| U+005A | 14 × 18 | 110 |
| U+0E01 | 13 × 15 | 120 |
| U+0E44 | 9 × 22 | 102 |
| U+0E49 | 9 × 6 | 36 |

Actual libevent reported 2.1.11-stable, epoll, exact four-byte local socketpair data and timer completion. Both app-private status file and runtime log reported PASS. Artifact17912838450 contains text evidence only (no APK/native binary). Old prebuilt versions and historical security/notice obligations still require review; a source rebuild is one provenance control, not release security certification.

Independent variables: source-built library, glyph inputs and event type; dependent variables: actual native raster sizes/nonzero counts, exact local bytes, timer and page size. Controls: exact source and toolchain, licensed font hash, fixed fixture and translated AVD. Confounders: old/prebuilt or new library/header differences, full text shaping/layout, original EDOPro UI/LAN integration, physical ABI/device. Full native-game linkage and original UI/gameplay gates remain outstanding. Preserve [FreeType license](https://github.com/freetype/freetype/blob/fbbcf50367403a6316a013b51690071198962920/docs/FTL.TXT), [libevent license](https://github.com/libevent/libevent/blob/4c908dde58ef780eeefcc9df4db3063ca62ea862/LICENSE) and font OFL notice in any corresponding package. Do not publish private resources or deliver this synthetic fixture as the game.
