# GTO V27: authored single-turn puzzle gameplay evidence

This is a separate original synthetic puzzle, not an alteration to the Android setup fixture currently running. Exact Linux Core revision `9a0c558c2d686542f7914a6d529fd7aa57746aed`; host library SHA-256 `12c63862c45e2c847af0f41996b694e23fdc370f08919797502e2844f670d063`. Same locally authored 180 normal-card database formula as the Android QA fixture. No copyrighted card text/art/music, external services, network or unsafe Lua libraries.

Controlled inputs: MR5/test/first-turn attack/simple AI, fixed seed, player LP 8000 and opponent LP 800, one 2000 attack monster versus one 1200 attack monster, both face-up attack, five cards in each deck. Start actual Core, select the legal Battle Phase, choose the available attacker and target according to the emitted Core prompts, resolve damage; no simulated or generated test output.

Actual output (repeat identical after recompilation):
```
loaded 1; field 1,1; decks 5,5; errors 0; unknown cards 0
PASS winner=0 turn=1 damage=800 attacks=1 choices=8 errors=0 misses=0
```

- Fixture `tools/fixtures/QA_Original_OneTurn.lua` SHA-256 `6745f15123b4abbdc8b250baa9d11633c46e1f236b159d5fea47606f16093f01`.
- Harness `tools/gto_puzzle_host_solve.cpp` SHA-256 `77c7852a754b71e8b402481caafa76c61526cef00f32f7cd23470a369f1a3c37`.
- Output SHA-256 `46b9201e4ac4a5f9d56138266600b8a482e7d6f7dbc46deab5d202ab9b2c6640`.

The original native Core can load and complete this one authored puzzle; it is not evidence that every puzzle, the Android app's UI, full private database, or physical devices have passed. The separate Android Single Mode setup attempt is still pending.
