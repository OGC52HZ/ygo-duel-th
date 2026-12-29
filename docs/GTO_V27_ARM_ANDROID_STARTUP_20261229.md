# GTO V27 — native ARM Android startup checkpoint (2026-12-29)

Run [52515582284](https://github.com/OGC52HZ/ygo-duel-th/actions/runs/52515582284), job 162471854810, recovery source 8a4487a54b9bdb958d5c7cf7f68b313cfe8065db. Build step succeeded; overall job failed because API 28 did not complete install. Evidence artifact 18152882194 contains 67 text files, GitHub reported 365085 bytes and SHA-256 8b8ed09a163f08463d4a68e9d72d750762a1a304a81bcbf0b4b0c74fdfd1fe84. No APK uploaded.

Same-run signed synthetic APK SHA-256 5a2003f96b9ecda460e4405ee6e33d30976fa12ca3b6c5689932585f4afca5d9. Eight rebuilt native libraries passed byte/ELF 16KiB structural checks; 180 authored synthetic normal card records and two test decks, not the private full catalog.

| Native ARM container | Installation | Assets | Native activity | Status |
|---|---|---|---|---|
| API 33 (Android 13) | Success | exact 4/4 via independent backing-file audit, app marker 27 | cold/warm resumed, PIDs 1982/2514 | 0 |
| API 29 (Android 10) | Success | exact 4/4 read by app UID, app marker 27 | cold/warm resumed, PIDs 1796/2030 | 0 |
| API 28 (Android 9) | failed before app launch, package service Broken pipe (32) | not tested | not tested | 24 |

API 33 diagnostic: run-as on external FUSE path denied; administrator inspected the corresponding app-owned synthetic backing files without changing app permissions. API 29 read exact via app UID. Independent variable: Android container image/API; controlled APK exact digest and authored files, native ARM host and test method. Confounder: Android 9 image system package service, different container storage implementation. No claims of physical-device compatibility, gameplay, all card effects, or release-ready APK. Do not treat initial Android 9 package service failure as a proven game defect.

Assets matching both successful runs:
- cards.cdb dd3db2981f87c11a219fdc5b80748fecd380ddae7dbe47d3df785cace1018a5f
- deck/QA40.ydk 1814cb70b1f17c4e2f37f79453384522d9164d180f72b61a2ade2b2b112f214c
- config/strings.conf 9895a6636c9cb9abdcd2b110cd9ac788d8a4cf04077120de6c8aea7c663bf6d4
- script/constant.lua a59d42bba55cad286d7b5d60721d5a1566f99663f1c60df9a0017a041e32e691

Next isolate API28 system readiness/package service using a standalone minimal control before another expensive source rebuild. Release remains HOLD: full rights ledger, integrated authorized resources, Android 9 full runtime, physical device, full catalog gameplay and external WAN.
