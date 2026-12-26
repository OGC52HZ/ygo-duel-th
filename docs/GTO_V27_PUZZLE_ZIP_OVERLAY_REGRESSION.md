# GTO V27 — Single Mode QA ZIP overlay correction

2026-12-27 ICT. The second attempt of [run 52005300683](https://github.com/OGC52HZ/ygo-duel-th/actions/runs/52005300683), job 160805212911, passed native compile, AOT repeat, code-only assembly, all eight exact native identities and GTO application label. It failed before signing and emulator setup, during the synthetic fixture ZIP overlay comparison:

```
zipfile.BadZipFile: File name in directory 'assets/indexu.txt' and header b'assets/filelistu.txt' differ.
```

Cause: Python ZipFile.writestr mutates the passed ZipInfo instance, including its header offset. Reusing input ZipInfo objects in the output archive invalidated subsequent reads from the still-open input archive. This is a QA overlay-tool bug, not an observed installed application crash.

Controlled local reproduction: same existing overlay method, authored dummy archive with 14 entries, including eight mock native-file entries, compressed input, different-sized modified primary manifests and unchanged secondary manifests. Before fix: BadZipFile on input comparison. After fix (copy each ZipInfo before writestr): actual test passed, original input bytes unchanged; 12 unrelated entry contents and compression preserved; exact manifests and inserted Lua verified; CRC passed. No Android APK or runtime result from this regression.
- `tools/android_gto_puzzle_qa.py` fix commit 74cc62f1734169e1088de8fa9e35a7397f856028, SHA-256 68441c5050f98c5f77718f8cf48284c55296b337aafca2707043da43c8b0930f.
- `tools/test_puzzle_zip_overlay.py` commit 15f79eef91ddd3729ac6b6b66561ffd758becd64, SHA-256 a77416010264d23195ba283425d3d748f8973e4f9a7420e3dfbd8e7718f1a3d5.
- Workflow commit fcb4f783acdf2536d8219c0efff0e096c9ac0539 runs the local regression before native dependency checkouts and adds exact SHA-256 verification of three official .NET notices previously independently checked.

Native Android actual puzzle setup remains unverified until the new run completes. This is not a final APK or release approval.
