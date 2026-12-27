# Original native Core gameplay on Linux ARM64
Run [52045706475](https://github.com/OGC52HZ/ygo-duel-th/actions/runs/52045706475), job 160924667708, success 2026-12-27. Workflow 31c3e562e2e9e4a8a78c0858fa1eec50279fa521. Standard public repository free ARM64 runner, uname aarch64, GCC 13.3.0. Exact core/Lua pins 9a0c558c2d686542f7914a6d529fd7aa57746aed / 6e22fedb74cf0c9b6656e9fce8b7331db847c605. Both compiled shared library and harness ELF report AArch64.

Executed exact locally authored one-turn puzzle, no real card data or external connection. Actual output:
```
loaded 1; field 1,1; decks 5,5; errors 0; unknown cards 0
PASS winner=0 turn=1 damage=800 attacks=1 choices=8 errors=0 misses=0
```
Repeat byte-identical to first and prior x86_64 host log SHA-256 46b9201e4ac4a5f9d56138266600b8a482e7d6f7dbc46deab5d202ab9b2c6640. Library SHA 470af5c4072373edd000278f3b195f904349665d29a91bcc749590fe37234a8d; harness SHA bdb7f31de12d9f84749f5ae01422163371a0ae799555a22ada829db3a5e564b1. Evidence artifact 17950740129 SHA 28388e944fb7b245cd905d7223fda31d25d14c22f95c55c16ceea1b3ff5795bb size 2,468 bytes, independently downloaded, 10 ZIP entries CRC verified.

This is actual native ARM64 **Linux host** Core evidence, not Android ABI integration, physical phone, or all card effects. No binaries distributed. Android 9–16 physical coverage remains a separate gate.
