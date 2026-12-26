# GTO V27 — actual original Native Deck Editor search evidence

Run [52022574097](https://github.com/OGC52HZ/ygo-duel-th/actions/runs/52022574097), job 160850096662, workflow head 694ffb1a988ae94d4c2e8f6774d3b4f7395b217f, completed **SUCCESS** on Android16 API36 translated ARM64 AVD, 16KiB pages, 1024x640, exact eight approved QA native identities, synthetic 180-record fixture and disposable signing.

Original visible Deck Editor input: three controlled plain keyword searches, same deck and database. Each observed two stable frames, exact displayed keyword, two positive result titles via OCR and pixel masks. Main deck grid mask unchanged 112640.

| Query | Actual result | Image mask (magenta, cyan, rest) | Actual screenshot SHA-256 |
|---|---|---|---|
| QA CARD 008 | one, exact displayed title; ATK2000/DEF1000 | 2816,0,0,0 | 2aae5ca9a986c528b8cb7a0392cab7abdf1a838ec8699ffa637e3d64a10baee0 |
| QA CARD 090 | one, exact displayed title; ATK1200/DEF1000 | 0,2816,0,0 | b9fce6f6ce7024380d60ead770276d1be343c73a3c8190e823a20e635ad11f7c |
| QA CARD 999 | zero | 0,0,0,0 | e3a0c6dd4c0d0ffd53fbd4c0b119a8d771095b9373d79de000cad6cb3a7a41 |

Artifact 17942065369, 968145 bytes, SHA-256 `8d219a552a559cf45c077d0af0aeb9fb2b2c4b16a8dd610805e9f44b34e12bf1`. Independently downloaded; all 51 entries CRC OK, all screenshot PNGs decoded, three results visually confirmed. This test did not modify the deck or exercise external input files, network, real card database, or full filters. It is not a release APK or physical ARM64 device certification.

Next independent controlled UI filter test holds keyword QA CARD 008 constant, selects Spell versus Monster, then ATK1900 versus ATK2000. Source commit a956c9d7bfb306aa8b17ec755e97cdbb6641e042; workflow 6258b89d0c8a9954914891c7cb0e37394e110878. Local synthetic seven-label ZIP overlay regression and Python compile passed; actual filter UI pending.
