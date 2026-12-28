# GTO V27 native lobby runtime evidence — 29 Dec 2026 ICT

**PASS, bounded synthetic fixture only.** [GitHub Actions run 52343751694](https://github.com/OGC52HZ/ygo-duel-th/actions/runs/52343751694) retry after Maven HTTP 429 cooldown, job 161928910946, source 85ea8a1dd47cecf2bd167d8ee20aa490ccf80d01. All job steps succeeded. Downloaded evidence artifact 18076306333: 968098 bytes, SHA-256 `bceeccdc542e68ba15e53899a2699704ec26147c34b8b16c588250c31c6a9271`, ZIP CRC independently verified. Fixture APK SHA-256 `0c844b9549ce6337efca8f12df49ff95a9678fdda4ed6635690e67befaa56ae8`; one disposable signer, v3 verification. No APK or private data included in artifact.

Actual packaged ARM64 client installed on Android API36, x86_64 emulator translating ARM64, page size 16384; not a physical ARM64 device. MainActivity, AssetCopy, AOT/180 synthetic cards, native game UI actually ran. Native title crop independently OCR'd GTO DUEL V27. Local native bot duel repeated: turn2 LP8000 one opponent monster, turn4 LP5500 two opponent monsters.

## Controlled local HTTP room list
The server recorded one /api/getrooms request with 1448-byte authored response. Native screen updates:
| State | Native room rows | Independent OCR of saved row crops |
|---|---|---|
| Open only | OPENROOM | exact |
| Show locked | LOCKROOM, OPENROOM | exact |
| Show started | OPENROOM, LOCKROOM, LIVEROOM | exact |
| Hide locked, started still on | OPENROOM, LIVEROOM | exact |

The automated empty-row checks gave 0 pixels for unused rows; room-specific pixel counts OPENROOM282, LOCKROOM270, LIVEROOM217. Native lobby process remained present at final snapshot, with intentional force stops from earlier tests. Snapshot helper uses a generic 'failure snapshot' heading even for successful capture; job and runtime assertions explicitly PASS. Local native Git clone/fetch/offline cache and upgrade/repair user-config preservation also repeated successfully: initial HEAD 004e4de6d2ea5ad3bb85fe103feb0becb1a3efd3; updated 078920482a41240c3e6944519a9d66b68f671e32, exact 44-byte synthetic payload.

This verifies controlled local HTTP lobby listing/filter behavior, not remote matchmaking, join, real internet duel, reconnect, all player modes, production TLS/SSH, full authorized resources, or actual phone. No final release claim. No protected game artwork, music, private database, or signed user deliverable published.
