# Legacy Android native archive history and compiler evidence

Read-only 2026-12-26 from pinned Android Git tree `36517642ce8151d9e6e5fb1acb801dfa7a8ef1f5` and exact user-provided source archive; no binary or user data uploaded. Git history identifies last change of each ARM64 archive, and ELF `.comment` first real object establishes observed compiler, not whole-archive or exact build flag proof.

| Archive group | Last pinned update commit | Observed compiler | Object counts |
| --- | --- | --- | --- |
| curl, libgit2, libssh2, libcrypto, libssl | [144d8528cc1bed75e955e675460fc21d929cef6f](https://github.com/edo9300/edopro-android/commit/144d8528cc1bed75e955e675460fc21d929cef6f), 2020-07-27 | Android clang 9.0.8 build6454773 r365631c2 | 146, 184, 23, 620, 44 |
| FreeType | [ac8851db2c16a5054aa7f3946e4982b85f2c26c0](https://github.com/edo9300/edopro-android/commit/ac8851db2c16a5054aa7f3946e4982b85f2c26c0), 2019-12-22 | Android clang 5.0.300080 | 32 |
| Irrlicht | [dd6c700253445a065c0e9d85cd5d24d5d94356b7](https://github.com/edo9300/edopro-android/commit/dd6c700253445a065c0e9d85cd5d24d5d94356b7), 2023-06-30 | Android clang8.0.7 build5220042 r346389c | 329 |
| libevent core and pthreads | [8a6f0fe30b0e237d18047d63bae99102bb72b578](https://github.com/edo9300/edopro-android/commit/8a6f0fe30b0e237d18047d63bae99102bb72b578), 2020-11-09 | Android clang8.0.7 | 19, 1 |
| FLAC, Ogg, OpenAL, Vorbis, Vorbisfile | [bb854589a07f3362f69fddc0714e1d0b78dba978](https://github.com/edo9300/edopro-android/commit/bb854589a07f3362f69fddc0714e1d0b78dba978), 2020-11-09 | Android clang8.0.7 | 31, 2, 56, 20, 1 |
| sfAudio | [d0bd1c17cbf78fa031de219cca6daf1b317f5822](https://github.com/edo9300/edopro-android/commit/d0bd1c17cbf78fa031de219cca6daf1b317f5822), 2022-12-31 | Android clang8.0.7 | 17 |
| fmt | [64cf55da389c89c7abc7f8203d5b04823d142415](https://github.com/edo9300/edopro-android/commit/64cf55da389c89c7abc7f8203d5b04823d142415), 2021-11-07 | Android clang8.0.7 | 1 |
| SQLite | [bcd68c5f9cddad84b74219495f1439750108c35a](https://github.com/edo9300/edopro-android/commit/bcd68c5f9cddad84b74219495f1439750108c35a), 2021-11-07 | Android clang8.0.7 | 1 |

The first commit explicitly describes vcpkg-built OpenSSL/curl/libgit2 with SSH and an Android patch. This narrows provenance, but the exact vcpkg registry revision/port patch/triplet and DEV curl/libssh2 source remain unknown. Libevent commit identifies 2.1.11-5 packaging revision. sfAudio commit references client `c0b35074de4fece2586a4c40fc73d89aa60ac51c` but pinned Android source tree is separately verified. Do not assert a universal r21d prebuilt origin; compiler metadata supports multiple toolchains. Keep license/source/relink and historical dependency security review as release gates. Reproducible candidate replacements already tested as separate audio stack [evidence](V27_SFAUDIO_ANDROID_SOURCE_QA.md); Irrlicht candidate [evidence](V27_IRRLICHT_PROVENANCE.md) and SQLite exact source [evidence](V27_SQLITE_SOURCE_QA.md). No network security analysis or third-party target testing; this is software provenance only.
