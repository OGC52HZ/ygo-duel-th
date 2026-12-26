# GTO V27 — actual native Single Mode puzzle setup

Run [52012126605](https://github.com/OGC52HZ/ygo-duel-th/actions/runs/52012126605), job 160816708220, workflow head fcb4f783acdf2536d8219c0efff0e096c9ac0539, completed SUCCESS on 2026-12-27 ICT. Exact GTO ARM64 client SHA-256 decd6388490b2f3ca73df8b1097bd86b28230642ca0db88ebf4389cafc6b2b07 and all seven other native identities preserved. Android 16 API36 x86-host translated ARM64, 16KiB pages, 1024x640 viewport. Synthetic 180-record fixture, original native Single Mode UI only, disposable QA signing.

Observed actual sequence: native main menu, Single Mode puzzle list, authored puzzle row selected, native field. Stable two frames; host magenta field mask 2917, opponent cyan field mask 1680; host LP8000 mask verified; independently viewed screenshot shows opponent LP1000, both monsters ATK1200/DEF1000, five cards per deck, turn 1. Native startup AOT library load page=16384, initialization and 180 database records observed. Actual puzzle setup, not puzzle victory.

Artifact 17937965079, 175235 bytes, SHA-256 `6224a6408178b6d6602fb0513ed793f686ac8eeab7410523cd18fe7e1297b820`. Independently downloaded; 41 archive entries all CRC OK, five PNGs decoded 1024x640, board screenshot SHA-256 `067ef1a6d0846d485f35dd52a862585f3491bffde8ca24cfe5c11443a65ce31f`; visually checked. The three official .NET notice source files also matched independent pinned hashes in this actual run. ZIP regression step and actual archive overlay passed.

A different original single-turn puzzle previously won in the Linux Core harness. Android full puzzle victory needs a separate run; no claim of physical Android performance, full private data/card behavior, complete license clearance, or final APK.
