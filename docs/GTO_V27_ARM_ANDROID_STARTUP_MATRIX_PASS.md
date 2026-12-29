# Native ARM Android startup matrix — 30 Dec 2026 ICT

[Run 52548224715](https://github.com/OGC52HZ/ygo-duel-th/actions/runs/52548224715), job 162583401593, source 374090698234991b01ba84888d0e057b028ef7c2. Overall SUCCESS: build, install/cold-warm runtime and evidence steps all succeeded. SHA-256 same-run signed synthetic APK **37630c2b656e0a56f730a38c66eabcf6919106f78594d928aebe0d4a678dafc9**; identical copied APK hash on ARM API28,29,33, no APK/binaries publicly uploaded. Eight rebuilt native libraries passed exact byte identity and ELF 16KiB structural gates; signature v3 and alignment checked; 180 synthetic records, two authored decks. This is not the final private full game.

| Native ARM Android container | Normal install | Marker 27 | Asset bytes | Native cold/warm |
|---|---|---|---|---|
| Android 9 / API28 | PASS | PASS | 4/4 | PASS |
| Android 10 / API29 | PASS | PASS | 4/4 | PASS |
| Android 13 / API33 | PASS | PASS | 4/4 | PASS |

API28 six passive preinstall health checks succeeded with the unchanged stock system. Previous system-server error did not recur in this controlled retry. No OS protection or package permissions changed. File hashes matched on all three: cards.cdb dd3db2981f87c11a219fdc5b80748fecd380ddae7dbe47d3df785cace1018a5f; deck/QA40.ydk 1814cb70b1f17c4e2f37f79453384522d9164d180f72b61a2ade2b2b112f214c; config/strings.conf 9895a6636c9cb9abdcd2b110cd9ac788d8a4cf04077120de6c8aea7c663bf6d4; script/constant.lua a59d42bba55cad286d7b5d60721d5a1566f99663f1c60df9a0017a041e32e691. Independent variable: API image (and API28 explicit 60s service readiness); dependent variable install, marker, SHA equality, actual resumed native activity; controlled source/build, signed APK and authored resources. Confounders: fresh host and stock container configuration. No gameplay assertion.

Artifact 18168795730 independently downloaded 417131 bytes, SHA-256 f01b0d0a3651013f95e8ac90392f51c1e691fb9e1f35777bac36e2b02cc29bd7, **72/72 ZIP entries CRC pass**. No binary published.

Remaining: integrated rights-reviewed full dataset and assets, public-distribution clearance, full effects, physical Android and actual external WAN, final private one-APK test/signature and delivery. Prior emulator evidence remains separate. Existing synthetic APK launcher label still DMGX (native GTO title); standalone tools/patch_gto_android_label.py commit 2e5e6aaf5f180bb3bcdf3a217e54237e92f17979 changes exactly the application label anchor on pinned source manifest, verified XML non-label equality and repeat refusal. Apply before next authorized full APK build and verify badging/install; do not claim this new label was in the tested APK. No duplicate expensive synthetic startup run just for the label.
