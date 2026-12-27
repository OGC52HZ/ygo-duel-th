# Native deck type and exact ATK filters — verified
Run [52032345703](https://github.com/OGC52HZ/ygo-duel-th/actions/runs/52032345703), job 160881578448, completed successfully on 2026-12-27. Tester commit 566d224792238c7710dd30a670f9312f01b36804; workflow commit 97bc4f1137dbf615188c441cb892da772388e2fe. Android 16 API 36, translated ARM64, 16 KiB pages, eight exact prior native libraries, original native MainActivity and Deck Editor. Client SHA-256 decd6388490b2f3ca73df8b1097bd86b28230642ca0db88ebf4389cafc6b2b07. Synthetic 180-card data and a disposable QA signature; not a release build or a physical device.

Controlled variable: unchanged keyword QA CARD 008 (ATK 2000, DEF 1000), 40-card main deck, fixture, emulator, screen geometry and original native search path. Changed variable: selected main type then exact ATK. Observed result count via stable two-frame result colour masks and native UI text:
- Initial keyword: one result (2816 magenta pixels).
- SPELL: zero.
- MON: one.
- MON, ATK 1900: zero.
- SPELL then MON: zero then one; numeric edit blank confirmed visually.
- MON, ATK 2000: one, correct visible result card and exact numeric input. Main deck unchanged throughout.
The earlier attempt entered 20001900, not 2000. This run resets via the actual main-type selector and validates exact digits. The prior partial result is retained separately, not silently rewritten.

Artifact 17944444238, SHA-256 c8428d50b0c52ed537009dee300aa59ca60e244bb391b19ffb83210e5a0be5eb, size 1,547,180 bytes. Independently downloaded, 61 ZIP entries CRC verified; five relevant screenshots independently visually inspected. Fixture SHA-256 06f8010853485d4e69952e71c13618d0853c8d6a7fc3bea69892fdaaa11d4d0a. No APK or protected card images distributed. This bounded result does not certify all filters, actual private card data, Android versions or final app parity.
