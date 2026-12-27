# Private QA reproducibility checkpoint

27 December 2026. The cloud workspace was restored using authorized local copies of four existing private inputs and the exact previously recorded font/notice and source tool versions. `tools/rebuild_gto_private_qa_options.py` reproduced all eight expected SHA-256 values. Independent post-recovery verification:

| QA-only result | Integrity |
|---|---|
| Pinned names DB | 25,217 rows, SQLite integrity OK |
| Revised Thai locale DB | 25,217 rows, SQLite integrity OK |
| Original UI base option | 21,605 ZIP entries, CRC pass |
| Original UI delta option | 5,112 ZIP entries, CRC pass |
| Font fallback option | 21,611 ZIP entries, CRC pass |
| Revised Thai menu option | 21,611 ZIP entries, CRC pass |
| Original text reference tiles | 25,217 ZIP entries, CRC pass |
| Original text reference delta | 30,329 ZIP entries, CRC pass |

All eight byte hashes match their pinned values. The source-only orchestrator contains no private file payloads and performs no uploads. No original art was copied into the reference tiles. Neither the private asset alternatives nor any APK is approved for distribution. No phone, full gameplay, or rights certification is implied.
