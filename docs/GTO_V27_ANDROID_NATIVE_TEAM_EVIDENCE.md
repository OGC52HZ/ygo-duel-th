# GTO V27 native Android team room evidence (2026-12-29 ICT)

**Result: PASS for bounded team-room startup on an authored fixture. Release remains HOLD.**

- Run [52400573262](https://github.com/OGC52HZ/ygo-duel-th/actions/runs/52400573262), job 162087657059, all steps successful. Recovery source f6510a54249c9d782ec6c1a366e0cf71b0426c8d.
- Evidence artifact 18095397553: 2,377,621 bytes, SHA-256 `616752a2e939391e2c83861083b76b226af19aa9ae6ad76cf21039422f4d1d43`; downloaded, exact digest and ZIP CRC independently verified.
- Test runs on Android API 36, translated ARM64 emulator, 16 KiB page size, disposable authored QA assets. Actual MainActivity and original native activity launched; temporary authored system.conf sets the native team count keys and is restored at end.
- Changed factor: native team dimensions (1v2 versus 2v2). Controlled LP 8000, 40 main +5 extra per seat, authored fixture, package/engine, local transport, same device and UI, best-of-one.
- 1v2: independent peers assigned distinct seats 1 and 2; real join reports team sizes, best-of-one, LP 8000; peer and host ready events, native RPS/choice, core start all clients; first active peer seat 1.
- 2v2: distinct peer seats 1, 2, 3; same ready/RPS/core-start checks; first active peer seat 2.
- Independent visual inspection: native host room screenshots show QAPlayer and two/three distinct peer names (peers checked ready before host click); four-player duel frame shows both team names, both LP 8000, turn 1, five hand placeholders.
- Runtime log `native-team-peer-runtime.txt`: both PASS lines; diagnostic snapshot heading is generic, app PID and asset checkpoint present for both; deliberate force stops are recorded as USER REQUESTED, not crash evidence.
- No FFA, full team gameplay, public Internet server, hardware LAN, real device, complete Thai card data/effects or rights certification inferred. The synthetic APK is not the final distributable APK. No private resources, original artwork, authentic music or APK published by this workflow.
