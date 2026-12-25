# SPDX-License-Identifier: AGPL-3.0-or-later
"""Reproduce the approved V27 bundled Thai+Latin font byte-for-byte.
Input: public Debian fonts-noto-core_20201225-2_all.deb, SIL OFL 1.1.
No private archive or user data. The generated font remains OFL; full license
and copyright notices are copied into the APK independently of asset copy.
Use fontTools==4.61.1 and verify the exact output (not merely glyph count).
"""
import hashlib
import io
import pathlib
import sys
import fontTools
from fontTools.merge import Merger
from fontTools.ttLib import TTFont

DEB_URL = "https://deb.debian.org/debian/pool/main/f/fonts-noto/fonts-noto-core_20201225-2_all.deb"
DEB_SHA = "97978d09b68445fcf85342b106cd2e812d7813e3d5626f9884a5f344c3a55973"
LATIN_SHA = "89c3c497f618fdaa0b2d1e98fef93582f28c71debd2c4a8cdf41f190ced2909d"
THAI_SHA = "dfbd5ed0f1e68c3cbc51aa08f646d1ab0e68e7c4ceab70a69e465225ff701f93"
LICENSE_SHA = "075f91382875da1c4b491f1facf2586f55448705133264d98ce15cab6211b125"
FONT_SHA = "b69953e421b7e20ac633214ea248c80f154e7f575beb97886ea00f419e69c939"
CPP_SHA = "5a9563dc2a50a2ac723441605953459051e38a5604e080782e632e379ecdf3d3"


def sha(data):
    return hashlib.sha256(data).hexdigest()


def build(root, extracted, evidence):
    if fontTools.__version__ != "4.61.1":
        raise ValueError("Exact fontTools 4.61.1 required")
    latin = extracted / "usr/share/fonts/truetype/noto/NotoSans-Regular.ttf"
    thai = extracted / "usr/share/fonts/truetype/noto/NotoSansThai-Regular.ttf"
    license_path = extracted / "usr/share/doc/fonts-noto-core/copyright"
    license_bytes = license_path.read_bytes()
    assert sha(latin.read_bytes()) == LATIN_SHA
    assert sha(thai.read_bytes()) == THAI_SHA
    assert sha(license_bytes) == LICENSE_SHA
    f = Merger().merge([str(latin), str(thai)])
    # New, non-reserved family/PostScript names, deterministic old timestamp.
    for key, value in {1:"DMGX Thai Latin",2:"Regular",3:"DMGXThaiLatin-Regular-v1",
                       4:"DMGX Thai Latin Regular",6:"DMGXThaiLatin-Regular"}.items():
        f["name"].setName(value,key,3,1,1033)
    f["head"].created = f["head"].modified = 3881038267
    f.recalcTimestamp = False
    buf = io.BytesIO()
    f.save(buf)
    font = buf.getvalue()
    assert len(font) == 526876 and sha(font)==FONT_SHA
    parsed = TTFont(io.BytesIO(font))
    cmap = parsed.getBestCmap()
    assert all(i in cmap for i in range(32,127))
    assert sum(i in cmap for i in range(0x0e00,0x0e80))==87
    assert "GPOS" in parsed and "GSUB" in parsed
    assert parsed["name"].getDebugName(1)=="DMGX Thai Latin"
    header=("#include <stddef.h>\n"
            "extern const char* bundled_font_name;\n"
            "extern const size_t bundled_font_len;\n"
            "extern const unsigned char bundled_font[];\n"
            'const char* bundled_font_name = "DMGX-Thai-Latin.ttf";\n'
            f"const size_t bundled_font_len = {len(font)};\n"
            f"const unsigned char bundled_font[{len(font)+1}] = {{\n")
    cpp=(header+"".join(",".join(map(str,font[i:i+20]))+",\n"
                       for i in range(0,len(font),20))+"0};\n").encode()
    assert sha(cpp)==CPP_SHA
    destination=root/"deps/edopro/gframe/CGUITTFont/bundled_font.cpp"
    assert destination.parent.is_dir()
    destination.write_bytes(cpp)
    # A code-only APK carries the license outside defaults/update; neither the
    # font file nor game assets are copied from any private source.
    asset_license=root/"src/main/assets/licenses/DMGX-Thai-Latin-LICENSE.txt"
    asset_license.parent.mkdir(parents=True,exist_ok=True)
    asset_license.write_bytes(license_bytes)
    evidence.mkdir(parents=True,exist_ok=True)
    (evidence/"DMGX-Thai-Latin-LICENSE.txt").write_bytes(license_bytes)
    summary=(f"public_source={DEB_URL}\n"
             f"deb_sha256={DEB_SHA}\nlatin_sha256={LATIN_SHA}\nthai_sha256={THAI_SHA}\n"
             f"license_sha256={LICENSE_SHA}\nfonttools={fontTools.__version__}\n"
             f"font_sha256={sha(font)}\nbundled_font_cpp_sha256={sha(cpp)}\n"
             "ASCII=95; Thai block glyphs=87; GSUB/GPOS=present; family=DMGX Thai Latin\n"
             "PASS byte-identical approved font and C++ array; no private input\n")
    (evidence/"font-provenance.txt").write_text(summary,encoding="utf-8")
    print(summary,end="")


if __name__=="__main__":
    if len(sys.argv)!=4:
        raise SystemExit("Usage: patch_bundled_thai_font.py upstream deb-extracted-root evidence-dir")
    build(*(pathlib.Path(p) for p in sys.argv[1:]))
