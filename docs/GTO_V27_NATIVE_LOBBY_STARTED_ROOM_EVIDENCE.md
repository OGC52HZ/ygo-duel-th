# Native local lobby started-room observation — 29 December 2026 ICT

[Run 52338453048](https://github.com/OGC52HZ/ygo-duel-th/actions/runs/52338453048), job 161875251667, source 408106ee43ed51d47757fdd5a83fdfe745c86d13. Overall FAILED because the last OCR for started room returned LIVERODM rather than LIVEROOM. Artifact 18070265113 independently downloaded 899,645 bytes, SHA-256 `73696a15664917e534d4ecaa0a5bd57f0dc1510de033fa496fa00af8497e5440`; ZIP CRC passed.

Actual native client HTTP request to runner-only room API (1,448 bytes), open-only and locked-room-toggle assertions both passed. Started-room-toggle actual screenshot visually contains OPENROOM, LOCKROOM, LIVEROOM; both locked and started checkboxes visibly checked. The started row has a different gray-green background (102,122,111), lowering foreground contrast. On the same downloaded actual three screenshots, an independently tested RGB distance threshold of 50 vs previous 65, preserving all other OCR parameters, detects correct row names and empty rows:

- Open-only: OPENROOM (282 foreground pixels); two empty rows (0 each).
- Locked: LOCKROOM (270), OPENROOM (282), one empty row (0).
- Active: OPENROOM (282), LOCKROOM (270), LIVEROOM (217).

This is actual visual evidence for first three cases, but final hide-locked assertion not reached and entire CI not yet green. Updated test source 85ea8a1dd47cecf2bd167d8ee20aa490ccf80d01 uses threshold 50 and reruns the full sequence. No join, duel connection to an external server, private full pack, physical phone or release claim.
