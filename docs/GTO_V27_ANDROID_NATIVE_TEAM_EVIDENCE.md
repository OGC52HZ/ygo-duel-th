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

## Active-seat rotation continuation

Run [52405184552](https://github.com/OGC52HZ/ygo-duel-th/actions/runs/52405184552), job 162103253608: all steps successful. Source 05e08b46b04c6033d56e0bf9f12a2a20080b8e55. Exact evidence artifact 18096583801, 2,683,321 bytes, SHA-256 `ed49d558fbbd62d567cfb166d6f2c065e8e6f866634f8e2bdbd503c0e523f5ac`; independently downloaded and ZIP CRC verified.

- 1v2 observed turns 1,2,3 through seats [1,0,2], legitimate surrender and result to all peers (winner 1).
- 2v2 observed turns 1,2,3,4 through seats [2,0,3,1], legitimate surrender and result to all peers (winner 0).
- Actual Android native host seat 0 acted using native End Phase control (38,496 magenta author-generated hand pixels); conventional local peers received the actual idle prompt and advanced through legal End Phase. Both cases followed their observed native seat schedule rather than a scripted simulated result.
- Independent screenshots: host highlighted at turn 2; four-player turn 4 both LP 8000, team labels visible; native final result overlay displayed. The winner number is a core-side value, not a player seat number.

This verifies actual team active-seat rotation and a native duel ending in the controlled synthetic fixture. It does not verify free-for-all, full competitive card interactions, physical devices, hardware LAN or external Internet.
