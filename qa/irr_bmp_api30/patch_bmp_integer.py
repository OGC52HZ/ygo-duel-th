#!/usr/bin/env python3
# SPDX-License-Identifier: AGPL-3.0-or-later
"""Diagnostic candidate: replace floating-point BMP row byte rounding with equivalent integer arithmetic for valid images."""
import hashlib,pathlib,sys
p=pathlib.Path(sys.argv[1]);b=p.read_bytes()
assert hashlib.sha256(b).hexdigest()=="75bbacce5df1dd9c69ee7db6a10f0b9e121483a821fc916c5853d36216331471"
old=b"\tf32 t = (header.Width) * (header.BPP / 8.0f);\r\n\ts32 widthInBytes = (s32)t;\r\n\tt -= widthInBytes;\r\n\tif (t!=0.0f)\r\n\t\t++widthInBytes;"
new=b"\t// Exact byte rounding for a valid positive BMP row, avoiding scalar SIMD conversion.\r\n\tif (header.Width <= 0 || header.BPP == 0) { delete [] paletteData; return 0; }\r\n\tconst unsigned long long widthBytes = (static_cast<unsigned long long>(header.Width) * header.BPP + 7ULL) / 8ULL;\r\n\tif (widthBytes > 0x7ffffffcULL) { delete [] paletteData; return 0; }\r\n\ts32 widthInBytes = static_cast<s32>(widthBytes);"
assert b.count(old)==1
p.write_bytes(b.replace(old,new))
print("Staged BMP integer-row compatibility candidate",hashlib.sha256(p.read_bytes()).hexdigest())
