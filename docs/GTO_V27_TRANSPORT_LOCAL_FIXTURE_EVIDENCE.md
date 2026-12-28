# Standalone transport runtime evidence — 28 December 2026

Run [52307019194](https://github.com/OGC52HZ/ygo-duel-th/actions/runs/52307019194), job 161767849956, source 69ac786852dbb0cc76b61ddf9c16868f7dc65457, completed SUCCESS. Evidence artifact 18055301509 independently downloaded, 62,313 bytes, SHA-256 `83f7962804146d8927e2a03cd40951659e3c2db4895d52a0df34194ff68b1e30`; all 13 members passed CRC. Expires 30 December 2026.

Exact five source transport static archive hashes repeat the prior integrated source candidate, documented in GTO_V27_TRANSPORT_NATIVE_SYNTHETIC_EVIDENCE.md. Standalone ELF SHA-256 `e263db7a992ae4e8fc1839cd43a5e4daa3778d562266dcd78f32b1faebe59964`. Android API 36, 16,384-byte pages, translated arm64-v8a on x86_64 emulator; boot completed in 45,606 ms.

Controlled variables: same pinned curl 8.24.0, OpenSSL 3.5.10, libgit2 1.9.8 with HTTPS/SSH features and Debian libssh2 1.11.1-6; runner-owned synthetic repository and response data. Variable under test is ordinary clone/fetch and HTTP/HTTPS request mechanism. Actual results:

- File-URL clone, expected initial main ref `9e1ad4e008105274dbe533c378c26b5c3030fd92`, matched.
- Updated same local synthetic repository, fetch, expected origin/main ref `642224bcb26172084ff357008fb223c35852ec9c`, matched.
- Two actual loopback requests through ADB reverse, HTTP and HTTPS, each returned status 200 and the exact 27-byte authored payload. Runner server logs independently confirm both requests. HTTPS used a disposable test CA with an IP SAN server certificate; peer and hostname validation enabled. No external application service contacted.
- No private database, protected art/music, native executable or APK in public artifacts.

**Limit:** this is a standalone ARM64 dependency runtime witness, not the real Android EDOPro repository UI, a live SSH session, production public repository or server interoperability, physical device, full card dataset, or complete app. It supplements (does not replace) the separately observed native UI and local AI fixture. Full release remains HOLD.
