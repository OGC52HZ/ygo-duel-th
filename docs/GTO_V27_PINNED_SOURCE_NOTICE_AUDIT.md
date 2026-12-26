# GTO V27 pinned source notice index (partial release gate)

The current synthetic native QA workflow checks out exact upstream revisions, then applies recovery changes. The companion [machine-readable source notice index](GTO_V27_PINNED_SOURCE_NOTICE_INDEX.json) contains 27 independently verified original source-notice file identities covering the Android wrapper, client, original and FFA cores, Lua revisions, WindBot, OpenAL Soft, Xiph codecs, FreeType, libevent, Irrlicht and selected embedded codecs. Each source path was fetched at the pinned commit, and the returned bytes were independently checked against its Git blob SHA-1 before recording SHA-256 (27/27 matched). This index contains metadata and links, not redistribution of original artwork or license text.

The observed core/FFA license notices describe AGPL terms and upstream MIT notices; Android and client describe AGPL/GPL modules. OpenAL's pinned source provides LGPL/LGPLv2-era library terms, Xiph notices provide permissive redistribution conditions, FreeType offers its stated licensing alternatives, and other dependencies have their own notices. These facts do not constitute an opinion that the assembled APK is legally cleared. The GTO original icon has replaced the reserved official-only icon in the known native QA candidate, but all other artwork, text, audio and data rights remain separate. A source URL alone is not a substitute for distribution obligations.

Before any release:
- Assemble the complete corresponding source and exact recovery patches/build scripts for the *same* final binary and dependency revisions; retain all applicable notices.
- Resolve the original-source path/gaps for Irrlicht embedded components and any remaining historical prebuilt archives (curl, libssh2, OpenSSL, libgit2 and related libraries). The SHA-256 index is not evidence of identical historical binary source.
- Account for actual AndroidX/NDK/.NET and AOT runtime transitive packages and licenses, and applicable OpenAL shared-library/relink obligations.
- Verify the actual APK's notice inventory and allowlisted asset rights; preserve the distinction between code licenses and card images, card database text and audio. No original GX music or unverified resources may be published.
- Run the existing actual-runtime and release gates against the same final hash; no release approved on this partial inventory.

This is a technical provenance milestone only, with no claim of legal advice, asset permission, final signed APK, or physical Android verification. All changes are confined to the recovery branch.
