# Original native SQLite corresponding-source and catalogue QA

2026-12-26. Legacy Android ARM64 database library `libsqlite.a`, blob `e9c310ae4fea9b4ac4e7a7cbdd408ab2004ad9a8`, was last updated at [bcd68c5f9cddad84b74219495f1439750108c35a](https://github.com/edo9300/edopro-android/commit/bcd68c5f9cddad84b74219495f1439750108c35a), explicitly updating to SQLite 3.36.0. Single sqlite3.o member, actual source ID and header fingerprints matched official public-domain release.

Verified local download from [official release](https://www.sqlite.org/releaselog/3_36_0.html) (2021-06-18):
- Archive SHA-256 `999826fe4c871f18919fdb8ed7ec9dd8217180854dd1fe21eea96aed36186729`.
- sqlite3.c SHA3-256 `2a8e87aaa414ac2d45ace8eb74e710935423607a8de0fafcb36bbde5b952d157`, exact official release hash.
- Source ID `2021-06-18 18:36:39 5c9a6c06871cb9fe42814af9c039eb6da5427a6ec28f187af7ebfb62eafa66e5`, observed in old ARM64 object and rebuilt source.
- Both legacy Android headers are byte-identical to official archive headers: sqlite3.h SHA-256 `001f26c0b2ca407a9a5d3f5e0690d7e576687b23110e18d2a08014dd774eb71c`, sqlite3ext.h `5be8b74802530d9e8fd1c767a21fda2b31a51476cf1c9a26b25b49903ffbe112`. Old object compiler metadata Android clang 8.0.7 and observed compile option strings SYSTEM_MALLOC, THREADSAFE=1. Exact historical flags and modifications not proven.

## Actual generated catalogue host regression PASS

Linux x86_64 GCC14.2, official sqlite3.c with `-DSQLITE_THREADSAFE=1`. Source test `qa/sqlite_android/sqlite_smoke.c` generated 25,217 synthetic IDs with EDOPro-shaped datas/texts tables, English-labelled names and independent Thai sample description/prompt fields, no user's private content. Actual transaction insert and query join counts, selected first/middle/last IDs/name/Thai effect/str1/str16 values, nonexistent ID, SQLite integrity_check, close/reopen readonly and rejected write, serialize/deserialize into readonly memory all passed. Two independent generated DB runs reproduced exact bytes: 4,268,032 B, SHA-256 `a9650bfbb2772d1575d801459b297d9a715f0a4e61fca7da8919358484bb3a2f`. This demonstrates same-scale source SQL behavior, not semantic verification of the user’s cards or actual Android UI.

Independent variable: on-disk write/read-only reopen vs in-memory roundtrip; controls fixed generated source, schema, ID count, pinned SQLite/flags, host; dependent counts, exact fields, integrity/read-only test and serialization. Confounders include platform libc/build options and real game queries/DB. Android JNI synthetic 16KiB test workflow prepared, actual result pending at checkpoint. No game content, binaries, generated database or APK published. SQLite public-domain source candidate must still be integrated into game and reviewed for historical-version security; AOT SQLitePCLRaw separate dependency and full release hold remain.
