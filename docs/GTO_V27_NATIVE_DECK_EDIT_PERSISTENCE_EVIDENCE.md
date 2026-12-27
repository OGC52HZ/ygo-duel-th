# Actual native deck edit and save/relaunch evidence
Run [52036076999](https://github.com/OGC52HZ/ygo-duel-th/actions/runs/52036076999), job 160893723868, completed successfully on 2026-12-27. Tester commit be99ad89c930226aadaefead1a9fe672cf7d3f52, workflow e946f32533e2ce6913573c0d852373b991badd0e. Android 16 API36 translated ARM64 16 KiB, exact eight prior branded native libraries, client SHA-256 decd6388490b2f3ca73df8b1097bd86b28230642ca0db88ebf4389cafc6b2b07. Synthetic 180-card fixture, disposable QA signer. Not a physical device.

Actual original native Deck Editor, selected QA40 deck:
- 40 monsters, magenta mask 112640, cyan 0.
- Search QA CARD090 (visible 1200/1000); ordinary drag into main deck, MON41, magenta 111744, cyan 2752.
- Native SAVE button; force-stop/actual MainActivity relaunch without reinstall, reopened MON41 and exact same cyan mask.
- Native drag cyan card back out to results, MON40, magenta 112640, cyan 0.
- Native SAVE again, actual relaunch, reopened MON40 and exact restored masks.
Each measured grid passes two stable frames, exact count and expected identifier colour. First save popup OCR not observed; persistence proved by actual relaunch. Second completion popup OCR observed. No direct deck-file reading, user data or network operations involved.

Artifact 17946972210, SHA-256 d718189f9e9522e9a6aae46b2ae9447ddda98943f61aec210953449986843853, 1,426,349 bytes. Independently downloaded; 61 ZIP entries CRC pass and five actual screenshots visually inspected. Fixture SHA-256 120ad70e333e7234cf013383c8075f6ab7b80407d884776c511da9420c8a2841. No APK distributed. This certifies only bounded add/remove/save persistence for this fixture, not all deck legality, import/export formats, actual private data, other Android versions or full game parity.
