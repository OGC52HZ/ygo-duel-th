# GTO V27 — actual native type/ATK filter partial evidence

[Run 52029135704](https://github.com/OGC52HZ/ygo-duel-th/actions/runs/52029135704), job 160871075650, head d52b88ae86bd7242abeafa1d2bd0554c9ac6caf7, translated ARM64 Android16 API36 / 16KiB. Same synthetic 180-card fixture and exact native client. CI concluded FAILURE on fourth measurement because Android text entry did not delete the previous ATK1900 value; actual field showed 20001900, not 2000. No positive ATK2000 test was performed in that state. Actual prior three controlled results passed, two stable frames each:

| Constant keyword QA CARD 008 | Observed actual result | Actual screenshot SHA-256 |
|---|---|---|
| Spell | zero | 4e6bc5733bea845fcca2be53eb3d23d37c82ae4b3ea7b1f26a723a6228d6bd32 |
| Monster | one, expected title ATK2000 | 87d71dfad0f86e2cfc6cf1abfc44507d56ef49cfdad06c00270cd860e363a4a8 |
| Monster ATK1900 | zero | 56f83334d8316416ee22bbf07b9157ff4efacb7ae84f93222c09d77cce2135e1 |
| Mistyped ATK20001900 | zero; invalid intended control | f24d07d726ff28c19ac1205a43ceadcd843db97ddbb5f85375079ebc66d30018 |

Artifact 17942969400, 1,156,540 bytes, SHA-256 `2f9f931a6205ad0961153794d59edcad8f1f5aeb966b8bb9cfd94df2a4572db5`. Independently downloaded, 55 entries CRC OK, screenshots decoded and visually verified. Main deck mask remained unchanged. Original category dialog correction worked.

Native COMBOBOX_MAINTYPE handler explicitly clears ATK field on a category change. New controlled test changes to Spell and back to Monster, verifies empty numeric field and restored result, then enters 2000 and requires exact digits (not substring). Independent old-screenshot detector confirmed blank, 1900 and 20001900 distinctly; Python compilation passed. Source fix 566d224792238c7710dd30a670f9312f01b36804 SHA-256 `4d5ef323447c5bd7c1fc785f7f8adddd00ea092fa5caaeee0b3c7d2041f1d050`, new workflow trigger 97bc4f1137dbf615188c441cb892da772388e2fe. Fresh run pending. No game source/fixture binary changes, no private data, physical device or final APK certification.
