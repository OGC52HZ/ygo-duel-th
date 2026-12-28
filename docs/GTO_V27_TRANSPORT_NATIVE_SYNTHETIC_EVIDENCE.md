# GTO DUEL V27: source transport integration candidate

**Scope:** recovery branch only; not a release or private full edition. 28 December 2026.

- [Run 52301977601](https://github.com/OGC52HZ/ygo-duel-th/actions/runs/52301977601), job 161750843579, result SUCCESS including native compile, AOT, synthetic fixture signature, emulator preparation and actual local AI gameplay.
- Source commit: `a56fa9dcf366acb68752a351130489debff9c460`.
- Evidence-only artifact 18053413433 independently downloaded: 570,379 bytes, SHA-256 `bb618e6590edf609ada6dcc37c89aa3e5249bb07c844380e3b18e928b9389022`, all 54 ZIP members passed CRC. Expires 30 December 2026. No APK or native binary posted.
- Main was independently observed at `b9349f2e55d39de46d3b4a0e9e275cec12a8dc0b`.

## Controlled evidence

The changed variable is the pinned transport dependency build (curl 8.24.0, OpenSSL 3.5.10, libgit2 1.9.8, Debian libssh2 1.11.1-6), matching headers and standard repository ownership validation. The pinned original Android client and synthetic local duel fixture are controls; build runner paths and translated CPU environment may vary from previous runs. Observed outcomes are native build, app install/launch, original UI, AOT database loading and local AI duel.

`libcurl.a`: 193 objects, SHA-256 `93d6ed3e1cee69184881b8fb56469ee457e280fce8bd1369912a748affaab987`.
`libgit2.a`: 207 objects, SHA-256 `85ebadfcbfaa77bb555d01bf00fad54360a628237bc3af34ea4cd5fd740c8a49`.
`libssh2.a`: 26 objects, SHA-256 `87ec14dd0d32ee0b456d72f197691f1a95a8592c829a9940cb378ed997e5a3de`.
`libssl.a`: 94 objects, SHA-256 `ad51f8ce1285ea79a2272a89c6ef3f9b1fab3badd496a73d8f15ed2cbba7bff7`.
`libcrypto.a`: 1,012 objects, SHA-256 `0bc2c00cc9a6452d7318e790e34cf97c3cec1f2e5d9f05a124315a729285f293`.

Configuration confirms USE_HTTPS=OpenSSL, USE_SSH=libssh2. Five source license/notice hashes are recorded in the artifact. The resulting `libEDOProClient.so` SHA-256 is `3f18a1b79f4473394dfb3bbcf66147e9f68400f1c20eed476f8ebb7d3ed7e284`. Client, asset copier, core and OpenAL all passed LOAD >=16 KiB and RELRO checks. AOT repeat SHA-256 `46a7e4da2916fa42959cf76bcab11b019d6c889f1664a270724aeee9129140f5`.

Synthetic fixture SHA-256 `d2837ad150ae69b84498bc15be8b105b7da1499d6f5b42978d6d8038e14cabce`; QA signature v3 verified. Android 16/API 36 at 16,384-byte pages, x86_64 host with translated arm64-v8a, booted in 52,244 ms. Installed primaryCpuAbi=arm64-v8a. MainActivity, AssetCopy, AOT initialisation and database count=180, native 1024x640 menu, local AI seat, RPS, duel, turn 2 LP 8000 and one opponent monster, turn 4 LP 5500 and two opponent monsters were observed in runtime logs and exact visual masks. Final snapshot retained the live app PID and focused native activity. Emulator logs contain unrelated system-process warnings and one crash-dump helper error; this is not a claim of zero errors or exhaustive stability.

## HOLD

No actual HTTPS/SSH repository refresh or remote endpoint interoperability was exercised by this local duel; compile success is not network parity. No private 25,217-card pack, full rights review, complete multiplayer coverage, Android 9–16 physical ARM64 matrix or physical phone run. Current candidate changes hashes relative to earlier QA builds. Do not generalize old private APK evidence to this candidate. The source notices alone do not establish distribution compliance, and no claim of Konami authorization or release readiness is made. Final APK release gate remains HOLD.
