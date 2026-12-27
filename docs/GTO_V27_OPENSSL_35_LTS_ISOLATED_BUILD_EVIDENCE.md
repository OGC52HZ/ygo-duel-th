# OpenSSL 3.5.10 Android source candidate — isolated build evidence
Run [52032582808](https://github.com/OGC52HZ/ygo-duel-th/actions/runs/52032582808), job 160882348314, completed successfully on 2026-12-27. Build source 933e79a4d436a41b4768887fd121018051df2bfb; workflow 61643cdfaddfda6d5aebd122e6dbf76b6722f25e. Official source commit 938b2b47eb2a7c2d12fd0f23aa14b560249883ca (3.5.10), NDK 28.2.13676358, Android API 28 ARM64.

Actual compiler produced libssl.a (94 ARM64 objects) and libcrypto.a (1012 ARM64 objects). Link witness succeeded; four load segments each aligned to 16384 bytes. Version header macros confirmed 3.5.10. The offline witness was a link-only test, not executed, not an integration or certificate/network behavior test. No archive or binary distributed.
- LICENSE.txt SHA-256 7d5450cb2d142651b8afa315b5f238efc805dad827d91ba367d8516bc9d49e7a
- libssl.a SHA-256 ad51f8ce1285ea79a2272a89c6ef3f9b1fab3badd496a73d8f15ed2cbba7bff7
- libcrypto.a SHA-256 189fb3bb84c1e53c49eb4710b8b67bca673bfbfffe677bb9f0e6452045c3e011
- Evidence-only artifact 17945270563 SHA-256 b4e46b1c51dfcb953d6ec329ee07df9cf38fae2e0c4d836f4edf078367f2f9ce, size 67,518 bytes; independently downloaded, seven ZIP entries CRC verified.

The current client remains unchanged, including its legacy transport dependencies. A source candidate is not evidence of a secure or functioning release; downstream dependency/API compatibility, notices, certificate validation, client build and fresh runtime tests remain necessary. No external server contacted by the witness.
