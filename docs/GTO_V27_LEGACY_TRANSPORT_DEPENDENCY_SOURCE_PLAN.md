# GTO V27 — legacy dependency source migration boundary

2026-12-27 ICT. The pinned original Android build includes prebuilt static archives from its Android.mk modules: curl, libgit2, libssh2, libssl and libcrypto. Their checked pinned headers identify libcurl 7.71.1-DEV, libgit2 1.0.1 and OpenSSL 1.1.1g. Those are not acceptable as a blanket production security or exact-source certification. Existing successful UI/game QA remains associated with the old exact native fingerprints, not a future replacement build.

A separate source provenance migration is warranted. Official [OpenSSL release list](https://openssl-library.org/source/index.html) identifies 3.5.10, with the 3.5 LTS branch supported through April 2030. [Official curl downloads](https://curl.se/download.html) identify 8.24.0. [Official libgit2 releases](https://github.com/libgit2/libgit2/releases/tag/v1.9.8) identify 1.9.8. Official [libssh2](https://libssh2.org/) lists 1.11.1; its suitability as a final dependency remains unresolved and requires a current maintained-source review. No unsupported version is promoted for distribution.

Read-only official Git tag resolution, peeled commit identities:
- OpenSSL 3.5.10: 938b2b47eb2a7c2d12fd0f23aa14b560249883ca.
- curl 8.24.0: e84766b621302deca6061aa5687a24e73bfaabbe.
- libgit2 1.9.8: 22ebbe6b04048de51b74d4735de48503f9f3a7b6.
- libssh2 1.11.1: a312b43325e3383c865a87bb1d26cb52e3292641 (inventory only, not approved).

First isolated build candidate: OpenSSL 3.5.10 exact source, NDK28.2.13676358, Android API28 ARM64, static libraries. The official [Android build notes](https://github.com/openssl/openssl/blob/938b2b47eb2a7c2d12fd0f23aa14b560249883ca/NOTES-ANDROID.md) specify explicit Android target/API level and 16KiB linker alignment. Test build verifies archive ARM64 objects, version macros, source notice and both archive hashes, and an offline ordinary SSL initialization/digest link witness with undefined-symbol and ELF alignment checks. It does not execute transport, touch an external target or distribute binaries. Source-only tool 933e79a4d436a41b4768887fd121018051df2bfb; workflow 61643cdfaddfda6d5aebd122e6dbf76b6722f25e. Actual result pending.

Future candidate integration must use matching headers and archives, preserve required EDOPro APIs and certificate validation, verify source/notice obligations and build/link, then repeat applicable Android UI/game gates against the new exact native identities. No blanket compatibility or security guarantee, and no release solely because the isolated library compiles.
