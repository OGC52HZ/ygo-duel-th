# Native dependency/license audit — V27/R13 handoff HOLD for public binaries

> **Update 2026-12-26:** the pinned Android repository contains the modified sfAudio source and fmt source. [83 pinned source/header/recipe blobs and host smoke](V27_AUDIO_SOURCE_HOST_SMOKE.md) are verified; 17 sfAudio and 1 fmt translation units compiled, four formats decoded, and null-backend playback control passed on Linux. This narrows the source discovery gap, but does not prove correspondence to the old ARM64 build, Android audio, or OpenAL static-link source/relink compliance. Release hold remains.


> **Additional observed source candidates (2026-12-26):** [FreeType/libevent Android component QA](V27_FTEVENT_ANDROID_SOURCE_QA.md) passed on translated ARM64 API36 16KiB: exact pinned source archives and licensed glyph/local event tests. [Modern native integration](V27_MODERN_NATIVE_INTEGRATION.md) compiled the original full ARM64 client with other source-built dependencies, but current AOT candidate and actual integrated UI remain under test. The candidate font/event static archives are not yet wired into a verified full client. The historical network libraries, complete notices/license/relink, dependency review, and actual asset rights remain unresolved release gates.

**Scope:** original Android source pin edo9300/edopro-android `36517642ce8151d9e6e5fb1acb801dfa7a8ef1f5`, original client edo9300/edopro `a56b9bbb4b28ead5b69f2faf0040d35f9314982a`, current recovery branch only. This is technical provenance and notice inventory, not legal advice or a certification. Do **not** publish new code-only APK until exact applicable notice/source obligations and restricted icon are resolved. Private internal assembly from authorized inputs can remain separate.

## Concrete public distribution blocker — original icon

The pinned original [client LICENSE](https://github.com/edo9300/edopro/blob/a56b9bbb4b28ead5b69f2faf0040d35f9314982a/LICENSE) explicitly restricts the LogicalNonsense original icon to official builds and reserves rights. Supporting resources may have separate licenses. V27 is unofficial. The pinned [Android LICENSE](https://github.com/edo9300/edopro-android/blob/36517642ce8151d9e6e5fb1acb801dfa7a8ef1f5/LICENSE) also distinguishes supporting-resource licenses. Original Android manifest refers to `@mipmap/ic_launcher` and `@mipmap/ic_launcher_round`. Pinned repo has adaptive XML in mipmap-anydpi-v26 plus regular/round/foreground/background PNGs in mdpi/hdpi/xhdpi/xxhdpi/xxxhdpi. A future release build must replace/remove all original restricted icon layers/variants and any native icon or other nonlicensed branding with original, independently licensed DMGX art; preserve original game UI behavior, not restricted artwork. Simply renaming app/package does not resolve icon rights. No replacement/icon binary built here.

## Static libraries from exact pinned Android recipe

The public [jni/Android.mk](https://github.com/edo9300/edopro-android/blob/36517642ce8151d9e6e5fb1acb801dfa7a8ef1f5/jni/Android.mk) lists Irrlicht, libevent2, clzma, SQLite3, FreeType, fmt, OpenSSL, libgit2, curl, sfAudio, nlohmann-json; [sfAudio Android.mk](https://github.com/edo9300/edopro-android/blob/36517642ce8151d9e6e5fb1acb801dfa7a8ef1f5/deps/sfAudio/Android.mk) additionally statically links OpenAL Soft, FLAC, Ogg, Vorbis/Vorbisfile, and [libgit2 Android.mk](https://github.com/edo9300/edopro-android/blob/36517642ce8151d9e6e5fb1acb801dfa7a8ef1f5/deps/libgit2/Android.mk) libssh2. The repo README identifies prebuilt NDK r21d, not source commit/build options for each archive. Public archive blobs are exact and reproducible as inputs; this does not imply exact corresponding source provenance.

| Component | Identified from pinned header/binary | Primary license/source notice | Exact source/notice gap |
|---|---|---|---|
| Irrlicht | header 1.9.0 alpha; binary 1.9.0 | Original client LICENSE describes modified [edo9300 Irrlicht fork](https://github.com/edo9300/irrlicht1-8-4), Irrlicht permissive license and IJG credit | Exact prebuilt fork commit/build options unresolved; embedded libpng1.6.37 observed in binary; JPEG/zlib exact versions and notice set unresolved |
| libevent | 2.1.11-stable header | [LICENSE release-2.1.11-stable](https://github.com/libevent/libevent/blob/release-2.1.11-stable/LICENSE), BSD-3; original client notice | Header matching release, exact build modifications unverified |
| SQLite | 3.36.0 header, source ID 2021-06-18 18:36:39 5c9a6c06871cb9fe42814af9c039eb6da5427a6ec28f187af7ebfb62eafa66e5 | [SQLite public domain](https://www.sqlite.org/copyright.html), original client notice | Source ID known, build configuration unverified |
| FreeType | 2.10.0 header | [version FTL](https://github.com/freetype/freetype/blob/VER-2-10-0/docs/FTL.TXT), existing client notices/FTL.txt | Exact compile options/modifications unverified |
| fmt | 8.0.1 header/recipe | [8.0.1 LICENSE.rst](https://github.com/fmtlib/fmt/blob/8.0.1/LICENSE.rst), MIT | Exact compile options unverified |
| OpenSSL | 1.1.1g header | [exact tag LICENSE](https://github.com/openssl/openssl/blob/OpenSSL_1_1_1g/LICENSE), old OpenSSL/SSLeay dual terms; same blob in client notices/LICENSE.openssl | Exact source build modifications and all notice obligations to verify |
| libgit2 | 1.0.1 header | [v1.0.1 COPYING](https://github.com/libgit2/libgit2/blob/v1.0.1/COPYING), GPLv2 linking exception; client notices/COPYING.libgit2 | Exact prebuilt source/build modifications unverified |
| curl | 7.71.1-DEV header | [nearby release 7.71.1 COPYING](https://github.com/curl/curl/blob/curl-7_71_1/COPYING), original client notice | DEV build exact source unknown; nearby release not byte-proven |
| nlohmann-json | 3.10.4 header embedded | [v3.10.4 LICENSE.MIT](https://github.com/nlohmann/json/blob/v3.10.4/LICENSE.MIT) | Header itself pinned; preserve its license |
| OpenAL Soft | 1.20.1 string in exact ARM64 libopenal.a | [openal-soft-1.20.1 COPYING](https://github.com/kcat/openal-soft/blob/openal-soft-1.20.1/COPYING), GNU Library GPL v2; official [project](https://github.com/kcat/openal-soft) | Static link: corresponding exact library source, modifications/build options and relink/notice obligations not established; a public prebuilt archive or version string alone is not certification |
| libFLAC | binary reference libFLAC 1.3.3 20190804 | [1.3.3 COPYING.Xiph](https://github.com/xiph/flac/blob/1.3.3/COPYING.Xiph), BSD-like library notices | Exact corresponding build unknown; not covered individually in original client license inventory |
| libogg | no exact version recovered from ARM64 archive strings | [Xiph Ogg](https://github.com/xiph/ogg) | Exact version/source/build and notice missing |
| libvorbis/libvorbisfile | libvorbis ARM64 strings 1.3.6 | [v1.3.6 COPYING](https://github.com/xiph/vorbis/blob/v1.3.6/COPYING), BSD-style | Exact source/build, vorbisfile archive version unverified |
| sfAudio | headers derived from SFML, Laurent Gomila copyright 2007–2019, zlib-style per-header notice | [pinned Sound.hpp notice](https://github.com/edo9300/edopro-android/blob/36517642ce8151d9e6e5fb1acb801dfa7a8ef1f5/deps/sfAudio/include/sfAudio/Sound.hpp), [SFML](https://github.com/SFML/SFML) | Exact fork/commit and matching audio subset source unknown; preserve altered-source notices; not equivalent to guessing an SFML release |
| minimp3 | pinned external header CC0 declaration | [pinned header](https://github.com/edo9300/edopro-android/blob/36517642ce8151d9e6e5fb1acb801dfa7a8ef1f5/deps/sfAudio/external/headers/minimp3/minimp3.h) | Header pinned; whether exact implementation linked in static subset requires build/source audit |
| libssh2 | ARM64 strings SSH-2.0-libssh2_1.9.0_DEV | [nearby libssh2-1.9.0 COPYING](https://github.com/libssh2/libssh2/blob/libssh2-1.9.0/COPYING), BSD-style | Exact DEV commit/source and notices unknown |
| OCGCore/Lua/LZMA | pinned source submodules/build recipe; client notice identifies Lua/core and LZMA public domain | [EDOPro client source and notices](https://github.com/edo9300/edopro/tree/a56b9bbb4b28ead5b69f2faf0040d35f9314982a) | Keep complete actual core/Lua/FFA source/own notices, not simply compiled binaries |
| AndroidX | direct dependencies appcompat1.6.1, localbroadcastmanager1.1.0, documentfile1.0.1 | [pinned Gradle recipe](https://github.com/edo9300/edopro-android/blob/36517642ce8151d9e6e5fb1acb801dfa7a8ef1f5/build.gradle), official AndroidX Apache2 source | Inventory actual transitive runtime dependencies and corresponding notices when assembling final APK; current recipe doesn't capture full dependency tree |
| NDK runtime | prior original native build NDK r21d; new JNI NDK28.2.13676358 | [Android NDK licenses/source](https://developer.android.com/ndk/downloads) | Include relevant runtime/third-party notices for actual bundled/linked NDK libraries; not all SDK tools distributed |

Actual observed Git blob SHA1s from pinned source tree (not SHA256 or source-equivalence claims):

- libcurl.a bfcee13d2d9b0a552842630629ac081d336d4b35
- libfmt.a e38997cf272a337a8651c1ff9d4392d3791f6b23
- libft2.a dd5656b68d887d9d8feae5127bb1ff0a631e460e
- libIrrlicht.a dd739c9db1fe941431ad337ab1c3f0ee32404c4e
- libevent_core.a 3d1ac477db8ab7839e0d1eb5f91031c08f09768e; libevent_pthreads.a ab2a9649c298cac0f3856ba6d1871af6f37237fe
- libgit2.a dfbe88856680b72e70f251de3b692b6d543f2059; libssh2.a f6056e09cdad919e7f39f5e9a5c73a545768e365
- libcrypto.a d9e7aba444d63dc5d87108c2c993a9a31bee0653; libssl.a b0475d37cc8d47cb067bc22bd1431776c0f96a32
- libFLAC.a 6f5d1a7ef155996f4282e506f4addb3bd55b6e90; libogg.a 7ea8226c8b47d015183779834a2cb4b4673c74cd; libopenal.a 43febbd25efa7b57de6ee1e311414dda4b8b0b19; libsfaudio.a 836614ed01c9c629c0825c8c172ba30c44d3c06c; libvorbis.a 663e6f8d9b2f1f2462c04a142a6c650eba8ce074; libvorbisfile.a 5216ca1785e3d3f836ec42d29b5dfd7d778de9f9
- libsqlite.a e9c310ae4fea9b4ac4e7a7cbdd408ab2004ad9a8

## New AOT components, verified notice locations

Pinned WindBot bffe6b62679c8b2fafea8f59740e03a132517da4 [LICENSE](https://github.com/ProjectIgnis/windbot/blob/bffe6b62679c8b2fafea8f59740e03a132517da4/LICENSE) explicitly AGPL3+ and original MIT notice; [COPYING](https://github.com/ProjectIgnis/windbot/blob/bffe6b62679c8b2fafea8f59740e03a132517da4/COPYING). Official [.NET runtime v10.0.16 MIT license](https://github.com/dotnet/runtime/blob/v10.0.16/LICENSE.TXT) and [THIRD-PARTY-NOTICES](https://github.com/dotnet/runtime/blob/v10.0.16/THIRD-PARTY-NOTICES.TXT). [Microsoft.Data.Sqlite/EF Core v10.0.16 MIT license](https://github.com/dotnet/efcore/blob/v10.0.16/LICENSE.txt). Exact official Android SQLitePCLRaw NuGet 2.1.14 package and SHA from migration recipe, metadata declares Apache-2.0 and SourceGear LLC copyright 2014–2024; [package](https://www.nuget.org/packages/SQLitePCLRaw.lib.e_sqlite3.android/2.1.14), [official source](https://github.com/ericsink/SQLitePCL.raw), metadata lacks exact source commit and matching repository tag not found during audit. Apache license, copyright and applicable notices must be included; do not falsely label a guessed source revision exact. SQLite itself is public-domain. Original Thai-Latin SIL OFL font license remains required. No user-uploaded media, cards or real game assets in public program artifact.

## Resolution path

Private R13 source/build recipe: [windbot-aot-migration.md](windbot-aot-migration.md). Before any external/public APK distribution, replace restricted icon and audit exact corresponding prebuilt sources/versions/build flags (especially LGPL static OpenAL/forked sfAudio, Irrlicht and embedded image codecs, DEV curl/libssh2), provide complete notices/relink/source materials required for actual linked dependencies, and inventory transitive AndroidX/NDK/.NET packages. If exact corresponding upstream binaries cannot be established, rebuild those dependencies from clearly pinned licensed source rather than misrepresent provenance; that changes native digests and requires full runtime/regression verification. Do not promote existing code-only QA artifacts to release. No new binary artifact published during this audit.

### 2026-12-26 OpenAL source-build milestone
[Actual source-built OpenAL Android dependency QA](V27_OPENAL_ANDROID_SOURCE_QA.md) now passes separately on translated Android API36 ARM64, 16 KiB pages: exact 1.20.1 source pinned and rebuilt as shared library, both null and OpenSL controlled runtime confirmed. This gives a reproducible corresponding-source candidate instead of the unknown old static OpenAL archive; not integrated into actual EDOPro client or all audio codecs yet. Preserve LGPL license/source/build patch and relink/replacement rights for the actual distributed application and revalidate native dependencies/client UI and physical audio. The public release hold remains, including all other archive provenance and asset gates.

### 2026-12-26 Irrlicht source provenance milestone
[Corroborated Irrlicht source candidate](V27_IRRLICHT_PROVENANCE.md): exact archive last update, 195/195 newline-normalized headers, 329/329 archive object basenames, static EGL method symbol and commit time strongly support fork pin `2d34ef898e59f5c0165b4bd13bd26d5c4e8756b5`. Bundled PNG 1.6.37, JPEG 9a, zlib 1.2.8 and bzip2 1.0.6 source headers match observed binary version strings. Legacy object metadata identifies Android clang 8.0.7 rather than proof of generic NDK r21d. Exact build flags/local changes and historical codec security remain unresolved; compile from pinned source, retain all applicable notices and revalidate. No native binary or user media published.

### 2026-12-26 source-built audio subset and codecs
[Android sfAudio/codec candidate](V27_SFAUDIO_ANDROID_SOURCE_QA.md) passed actual four-format decode and Null/OpenSL buffered/stream runtime on API34 4KiB and API36 16KiB translated ARM64. All six rebuilt static archives and shared OpenAL reproduced equal hashes across independent builds, now a source replacement path for the legacy audio subset. This is not historical archive equivalence or full EDOPro integration; retain actual source/license/relink obligations and historical-codec security review before release.

### 2026-12-26 exact SQLite source and historical toolchain groups
[SQLite source and generated 25,217-row QA](V27_SQLITE_SOURCE_QA.md) verified official public-domain 3.36.0 amalgamation SHA3, actual legacy source ID, both byte-identical headers and deterministic Linux SQL/integrity/readonly/Thai UTF-8 roundtrip. Separate Android source build pending at checkpoint; full application integration and historical-version security review still required. [Native archive history](V27_NATIVE_ARCHIVE_HISTORY.md) records all 17 legacy archive last-change commits and observed first-member compiler; multiple different old toolchains, vcpkg network-stack group with Android patch, exact DEV curl/libssh2 source still unresolved.

### 2026-12-26 Android Irrlicht and SQLite source runtime milestones
Both corresponding-source candidates now have actual separate translated Android16 16KiB evidence: Irrlicht compiled all 329 expected original archive members and PNG/JPEG original loader pixel checks passed; SQLite exact public-domain amalgamation compiled and 25,217 generated EDOPro-shaped rows tested in app-private file and memory, integrity and readonly passed. See [Irrlicht](V27_IRRLICHT_PROVENANCE.md) and [SQLite](V27_SQLITE_SOURCE_QA.md) actual hashes and source-build patches. Remaining work is actual complete client compile/link/runtime with matching toolchain, old network/other native dependencies, historical version security, notices and all asset/physical gates. Do not distribute new binaries while release hold remains.

### 2026-12-27 actual current client dependency linkage cross-check
Independent comparison of two later build-evidence archives (see [artifact details and SHA-256](GTO_V27_TRIBUTE_INITIAL_QA_EVIDENCE.md)) confirmed that their exact client dynamic section reports, source-replacement wiring reports, font/event reports and native structural reports match byte for byte. Actual client DT_NEEDED includes **libopenal.so** as a separate shared library, SHA-256 43c7b0b0a13c1be4ce5b976fc6a55029849324e90fdac01e1d2694c4487342e8, and libocgcore.so. OpenAL's own dynamic report lists platform libOpenSLES, libdl, liblog, libm and libc. This supersedes the original legacy static-OpenAL description for this **candidate** only; retain the corresponding library source and build changes, notices and applicable replacement rights. No final distribution or legal compliance inferred. The actual wiring logs also match the verified source-built archive identities below (SHA-256):

| Current candidate archive | SHA-256 |
|---|---|
| sfAudio | e92827abef534ad9abd8310da4ec7421392068d2d8a5fc6a6f927dbb51aa07c9 |
| fmt | 0f7994241e4d109d29ebffc397df0103317f99258b6ecde88162739630c0000a |
| Ogg | ea5644b457a19c20d45e396ebc346ca634b9fd94992dc31b5b53e6f620ab8925 |
| Vorbis | 7ead94bc949b30475cca8e2668284db135db0732349a740eb56577b67cb65854 |
| Vorbisfile | a7aebdb4fcf14bbcc92992b2aef07fbd0f4b423267bdef31b336d477b87acc87 |
| FLAC | 5662b76c1141577f4502b65a4371f5a35c241ff705e3508194639feeb84b472e |
| Irrlicht | fc3e58945cc5e35e0c4ac8535d2028918a4fdb76a7b405349d8c9470b364b37f |
| SQLite | 3fcbac43e4544642cc5026cd559eefdcdfd6227a0fc799ed2462d54767cf406c |
| FreeType | 0b024d61f2ed8ca0f2f72c7057bde8eceb6d17eb8a6aa79797750d501297ae48 |
| libevent core | 66c90e0e522e20326f0b91dcdb72453e8a8d51d1327ec5685a4dccaaf931d0a4 |
| libevent pthreads | d774d7b0c535210ad9570377c48f834f8521007685c782995139a91c2546c8fb |

These are build-log identities, not independently downloaded archive binaries. This corrects the status of the initial historical archive table: the above candidate groups have been wired and compiled in a reproducible source replacement, but final APK notice contents, contractual permissions, NDK/transitive obligations, actual network-stack corresponding sources and full runtime/physical gates remain unresolved. The separate transport library build candidates do not automatically replace the currently wired library versions.
